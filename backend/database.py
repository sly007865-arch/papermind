"""
PaperMind 数据库模块
支持本地 SQLite 和外部 Postgres。
"""
import sqlite3
import os
from datetime import datetime
import secrets
import string

BASE_DIR = os.path.dirname(__file__)


def load_env_file():
    """加载 backend/.env，方便本地 start.bat 共享线上配置。"""
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(env_path):
        return

    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export "):].strip()
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception as e:
        print(f"[Database] Failed to load .env: {e}")


load_env_file()

DATABASE_URL = os.getenv("PAPERMIND_DATABASE_URL") or os.getenv("DATABASE_URL") or ""
USE_POSTGRES = DATABASE_URL.startswith(("postgresql://", "postgres://"))

DATABASE_PATH = os.getenv(
    "PAPERMIND_DATABASE_PATH",
    os.path.join(BASE_DIR, "tokens.db")
)

if not USE_POSTGRES:
    database_dir = os.path.dirname(DATABASE_PATH)
    if database_dir:
        os.makedirs(database_dir, exist_ok=True)


def db_sql(sql: str) -> str:
    """把 SQLite 的 ? 占位符转换成 psycopg 使用的 %s。"""
    return sql.replace("?", "%s") if USE_POSTGRES else sql


def dict_or_none(row):
    return dict(row) if row else None


def get_env_admin_config():
    password = os.getenv("PAPERMIND_ADMIN_PASSWORD") or os.getenv("ADMIN_PASSWORD")
    minimax_key = os.getenv("PAPERMIND_MINIMAX_KEY") or os.getenv("MINIMAX_API_KEY")
    llama_key = os.getenv("PAPERMIND_LLAMA_KEY") or os.getenv("LLAMA_API_KEY")

    if not any([password, minimax_key, llama_key]):
        return None

    return {
        "id": 1,
        "password": password or "",
        "minimax_key": minimax_key,
        "llama_key": llama_key,
        "updated_at": "environment"
    }


def get_db_connection():
    """获取数据库连接"""
    if USE_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row

        postgres_url = DATABASE_URL
        if postgres_url.startswith("postgres://"):
            postgres_url = "postgresql://" + postgres_url[len("postgres://"):]
        return psycopg.connect(postgres_url, row_factory=dict_row)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """初始化数据库表"""
    conn = get_db_connection()
    try:
        if USE_POSTGRES:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS admin_config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    password TEXT NOT NULL,
                    minimax_key TEXT,
                    llama_key TEXT,
                    updated_at TIMESTAMPTZ
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS tokens (
                    id TEXT PRIMARY KEY,
                    token TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    max_uses INTEGER DEFAULT 3,
                    used_count INTEGER DEFAULT 0,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    last_used_at TIMESTAMPTZ,
                    last_used_ip TEXT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS usage_logs (
                    id BIGSERIAL PRIMARY KEY,
                    token_id TEXT NOT NULL REFERENCES tokens(id) ON DELETE CASCADE,
                    action TEXT NOT NULL,
                    file_name TEXT,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                    ip_address TEXT
                )
            """)
        else:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS admin_config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    password TEXT NOT NULL,
                    minimax_key TEXT,
                    llama_key TEXT,
                    updated_at DATETIME
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tokens (
                    id TEXT PRIMARY KEY,
                    token TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    max_uses INTEGER DEFAULT 3,
                    used_count INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    is_active INTEGER DEFAULT 1,
                    last_used_at DATETIME,
                    last_used_ip TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS usage_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    token_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    file_name TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    ip_address TEXT,
                    FOREIGN KEY (token_id) REFERENCES tokens(id)
                )
            """)

            # 迁移：检查并添加缺失的列
            try:
                cursor.execute("SELECT action FROM usage_logs LIMIT 1")
            except sqlite3.OperationalError:
                cursor.execute("ALTER TABLE usage_logs ADD COLUMN action TEXT")
                print("[Database] Migrated: added 'action' column to usage_logs")

            try:
                cursor.execute("SELECT created_at FROM usage_logs LIMIT 1")
            except sqlite3.OperationalError:
                cursor.execute("ALTER TABLE usage_logs ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP")
                print("[Database] Migrated: added 'created_at' column to usage_logs")

        conn.commit()
    finally:
        conn.close()

    if USE_POSTGRES:
        print("[Database] Initialized with Postgres")
    else:
        print(f"[Database] Initialized at {DATABASE_PATH}")


def generate_token(length: int = 6) -> str:
    """生成随机访问令牌"""
    alphabet = string.ascii_uppercase + string.digits
    # 排除易混淆字符
    for c in '0OI1L':
        alphabet = alphabet.replace(c, '')
    return ''.join(secrets.choice(alphabet) for _ in range(length))


# ============ 房东配置操作 ============

def get_admin_config():
    """获取房东配置"""
    env_config = get_env_admin_config()
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM admin_config WHERE id = 1").fetchone()
    conn.close()
    config = dict_or_none(row) or {}

    if env_config:
        for key, value in env_config.items():
            if value not in (None, ""):
                config[key] = value

    return config or None


def save_admin_config(password: str, minimax_key: str = None, llama_key: str = None):
    """保存房东配置"""
    conn = get_db_connection()
    now = datetime.now().isoformat()
    if USE_POSTGRES:
        conn.execute("""
            INSERT INTO admin_config (id, password, minimax_key, llama_key, updated_at)
            VALUES (1, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                password = EXCLUDED.password,
                minimax_key = EXCLUDED.minimax_key,
                llama_key = EXCLUDED.llama_key,
                updated_at = EXCLUDED.updated_at
        """, (password, minimax_key, llama_key, now))
    else:
        conn.execute("""
            INSERT OR REPLACE INTO admin_config (id, password, minimax_key, llama_key, updated_at)
            VALUES (1, ?, ?, ?, ?)
        """, (password, minimax_key, llama_key, now))
    conn.commit()
    conn.close()


def verify_admin_password(password: str) -> bool:
    """验证房东密码"""
    config = get_admin_config()
    if not config:
        return False
    return config['password'] == password


def has_admin_config() -> bool:
    """检查是否已配置房东密码"""
    config = get_admin_config()
    return config is not None and config['password'] is not None


# ============ 令牌操作 ============

def get_all_tokens():
    """获取所有令牌"""
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM tokens ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_token_by_id(token_id: str):
    """根据 ID 获取令牌"""
    conn = get_db_connection()
    row = conn.execute(db_sql("SELECT * FROM tokens WHERE id = ?"), (token_id,)).fetchone()
    conn.close()
    return dict_or_none(row)


def get_token_by_code(token: str):
    """根据令牌代码获取令牌"""
    conn = get_db_connection()
    row = conn.execute(db_sql("SELECT * FROM tokens WHERE token = ?"), (token,)).fetchone()
    conn.close()
    return dict_or_none(row)


def create_token(name: str, max_uses: int = 3) -> dict:
    """创建新令牌"""
    import uuid
    token_id = str(uuid.uuid4())
    token_code = generate_token()

    conn = get_db_connection()
    conn.execute(db_sql("""
        INSERT INTO tokens (id, token, name, max_uses, used_count, is_active)
        VALUES (?, ?, ?, ?, 0, ?)
    """), (token_id, token_code, name, max_uses, True if USE_POSTGRES else 1))
    conn.commit()
    conn.close()

    return {
        "id": token_id,
        "token": token_code,
        "name": name,
        "max_uses": max_uses,
        "used_count": 0,
        "is_active": True
    }


def update_token(token_id: str, name: str = None, max_uses: int = None, is_active: bool = None):
    """更新令牌"""
    conn = get_db_connection()
    if name is not None:
        conn.execute(db_sql("UPDATE tokens SET name = ? WHERE id = ?"), (name, token_id))
    if max_uses is not None:
        conn.execute(db_sql("UPDATE tokens SET max_uses = ? WHERE id = ?"), (max_uses, token_id))
    if is_active is not None:
        active_value = bool(is_active) if USE_POSTGRES else (1 if is_active else 0)
        conn.execute(db_sql("UPDATE tokens SET is_active = ? WHERE id = ?"), (active_value, token_id))
    conn.commit()
    conn.close()


def delete_token(token_id: str):
    """删除令牌"""
    conn = get_db_connection()
    conn.execute(db_sql("DELETE FROM usage_logs WHERE token_id = ?"), (token_id,))
    conn.execute(db_sql("DELETE FROM tokens WHERE id = ?"), (token_id,))
    conn.commit()
    conn.close()


def verify_guest_token(token: str, client_ip: str = None) -> tuple:
    """
    验证租客令牌
    返回: (成功bool, 错误信息str, 令牌数据dict)
    """
    token_data = get_token_by_code(token)

    if not token_data:
        return False, "令牌不存在", None

    if not token_data['is_active']:
        return False, "令牌已禁用", None

    remaining = token_data['max_uses'] - token_data['used_count']
    if remaining <= 0:
        return False, "额度已用完", None

    return True, None, token_data


def use_token(token_id: str, action: str, file_name: str = None, ip_address: str = None):
    """
    使用令牌（扣减额度并记录）
    返回: (成功bool, 错误信息str, 剩余额度int)
    """
    conn = get_db_connection()
    try:
        select_sql = "SELECT * FROM tokens WHERE id = ?"
        if USE_POSTGRES:
            select_sql += " FOR UPDATE"
        token = conn.execute(db_sql(select_sql), (token_id,)).fetchone()

        if not token:
            conn.rollback()
            return False, "令牌不存在", 0

        if not token['is_active']:
            conn.rollback()
            return False, "令牌已禁用", 0

        remaining = token['max_uses'] - token['used_count']
        if remaining <= 0:
            conn.rollback()
            return False, "额度已用完", 0

        # 扣减额度
        now = datetime.now().isoformat()
        conn.execute(db_sql("""
            UPDATE tokens
            SET used_count = used_count + 1,
                last_used_at = ?,
                last_used_ip = ?
            WHERE id = ?
        """), (now, ip_address, token_id))

        # 记录使用日志
        if USE_POSTGRES:
            conn.execute("""
                INSERT INTO usage_logs (token_id, action, file_name, ip_address, created_at)
                VALUES (%s, %s, %s, %s, %s)
            """, (token_id, action, file_name, ip_address, now))
        else:
            # 兼容旧 SQLite 数据库的列名 action_type/used_at
            try:
                conn.execute("""
                    INSERT INTO usage_logs (token_id, action, file_name, ip_address, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (token_id, action, file_name, ip_address, now))
            except (sqlite3.OperationalError, sqlite3.IntegrityError):
                conn.execute("""
                    INSERT INTO usage_logs (token_id, action_type, file_name, ip_address, used_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (token_id, action, file_name, ip_address, now))

        conn.commit()
        new_remaining = remaining - 1
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return True, None, new_remaining


def get_token_usage_logs(token_id: str):
    """获取令牌使用记录"""
    conn = get_db_connection()
    rows = conn.execute(db_sql("""
        SELECT * FROM usage_logs
        WHERE token_id = ?
        ORDER BY created_at DESC
    """), (token_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# 启动时初始化数据库
init_database()
