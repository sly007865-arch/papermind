"""
PaperMind 后端服务
FastAPI 入口文件
"""
import os
import uuid
import asyncio
import hashlib
import json
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Header, Request, Cookie
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from typing import Optional

from parser import parse_pdf
from analyzer import stream_judge_type, stream_analyze, stream_chat, translate_title, truncate_text
import database
import auth

app = FastAPI(title="PaperMind API")

def get_cors_origins():
    raw_origins = os.getenv("PAPERMIND_CORS_ORIGINS", "")
    configured = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        *configured
    ]


# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_origin_regex=os.getenv(
        "PAPERMIND_CORS_ORIGIN_REGEX",
        r"https://.*\.(ngrok-free\.dev|netlify\.app)"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 上传目录
UPLOAD_DIR = os.getenv("PAPERMIND_UPLOAD_DIR", os.path.join(os.path.dirname(__file__), "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

# 缓存目录
CACHE_DIR = os.getenv("PAPERMIND_CACHE_DIR", os.path.join(os.path.dirname(__file__), "cache"))
os.makedirs(CACHE_DIR, exist_ok=True)

# 存储解析后的文本（内存中，key 为 file_id）
parsed_texts = {}

# 缓存索引 (md5 -> {file_id, filename, text_length})
cache_index = {}


def get_file_md5(file_path: str) -> str:
    """计算文件的 MD5 哈希值"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def get_cache_path(md5_hash: str) -> str:
    """获取缓存文件路径"""
    return os.path.join(CACHE_DIR, f"{md5_hash}.txt")


def load_cache_index():
    """加载缓存索引"""
    global cache_index
    index_file = os.path.join(CACHE_DIR, "index.json")
    if os.path.exists(index_file):
        try:
            with open(index_file, "r", encoding="utf-8") as f:
                cache_index = json.load(f)
                print(f"[Cache] Loaded {len(cache_index)} cached files")
        except Exception as e:
            print(f"[Cache] Failed to load index: {e}")
            cache_index = {}


def save_cache_index():
    """保存缓存索引"""
    index_file = os.path.join(CACHE_DIR, "index.json")
    try:
        with open(index_file, "w", encoding="utf-8") as f:
            json.dump(cache_index, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Cache] Failed to save index: {e}")


# 启动时加载缓存索引
load_cache_index()


# ============ 认证路由 /api/auth ============

@app.post("/api/auth/admin/login")
async def admin_login(password: str = Form(...)):
    """房东登录"""
    if not database.has_admin_config():
        return JSONResponse({"error": "管理员未配置"}, status_code=401)

    if not database.verify_admin_password(password):
        return JSONResponse({"error": "密码错误"}, status_code=403)

    return {"success": True, "message": "登录成功"}


@app.post("/api/auth/admin/config")
async def admin_config(
    password: str = Form(...),
    minimax_key: str = Form(None),
    llama_key: str = Form(None),
    is_initial_setup: bool = Form(False)
):
    """设置/更新房东配置"""
    # 如果是初始设置，不需要验证密码
    if not is_initial_setup:
        if not database.has_admin_config():
            return JSONResponse({"error": "管理员未配置"}, status_code=401)
        if not database.verify_admin_password(password):
            return JSONResponse({"error": "密码错误"}, status_code=403)

    database.save_admin_config(password, minimax_key, llama_key)
    return {"success": True, "message": "配置已保存"}


@app.get("/api/auth/admin/status")
async def admin_status():
    """检查管理员配置状态"""
    has_config = database.has_admin_config()
    config = database.get_admin_config()
    return {
        "is_configured": has_config,
        "has_minimax_key": bool(config.get('minimax_key')) if config else False,
        "has_llama_key": bool(config.get('llama_key')) if config else False
    }


@app.post("/api/auth/guest/verify")
async def verify_guest_token(token: str = Form(...)):
    """验证租客令牌，返回剩余额度"""
    valid, error, token_data = database.verify_guest_token(token)
    if not valid:
        return JSONResponse({"error": error}, status_code=403)

    remaining = token_data['max_uses'] - token_data['used_count']
    return {
        "valid": True,
        "remaining": remaining,
        "name": token_data['name']
    }


# ============ 房东管理路由 /api/admin ============

@app.get("/api/admin/tokens")
async def admin_get_tokens(x_admin_password: str = Header(None)):
    """获取所有令牌"""
    if x_admin_password:
        try:
            auth.require_admin_auth(x_admin_password)
        except HTTPException:
            pass  # 如果没配置管理员密码，则允许访问

    if database.has_admin_config() and not database.verify_admin_password(x_admin_password or ""):
        return JSONResponse({"error": "密码错误"}, status_code=403)

    tokens = database.get_all_tokens()
    # 计算剩余额度
    for t in tokens:
        t['remaining'] = t['max_uses'] - t['used_count']
        t['is_active'] = bool(t['is_active'])
    return {"tokens": tokens}


@app.post("/api/admin/tokens")
async def admin_create_token(
    x_admin_password: str = Header(None),
    name: str = Form(...),
    max_uses: int = Form(3)
):
    """创建新令牌"""
    if database.has_admin_config():
        if not database.verify_admin_password(x_admin_password or ""):
            return JSONResponse({"error": "密码错误"}, status_code=403)

    token = database.create_token(name, max_uses)
    token['remaining'] = max_uses
    token['is_active'] = True
    return {"token": token}


@app.put("/api/admin/tokens/{token_id}")
async def admin_update_token(
    token_id: str,
    x_admin_password: str = Header(None),
    name: str = Form(None),
    max_uses: int = Form(None),
    is_active: bool = Form(None)
):
    """更新令牌"""
    if database.has_admin_config():
        if not database.verify_admin_password(x_admin_password or ""):
            return JSONResponse({"error": "密码错误"}, status_code=403)

    database.update_token(token_id, name, max_uses, is_active)
    return {"success": True}


@app.delete("/api/admin/tokens/{token_id}")
async def admin_delete_token(
    token_id: str,
    x_admin_password: str = Header(None)
):
    """删除令牌"""
    if database.has_admin_config():
        if not database.verify_admin_password(x_admin_password or ""):
            return JSONResponse({"error": "密码错误"}, status_code=403)

    database.delete_token(token_id)
    return {"success": True}


@app.get("/api/admin/tokens/{token_id}/logs")
async def admin_get_token_logs(
    token_id: str,
    x_admin_password: str = Header(None)
):
    """获取令牌使用记录"""
    if database.has_admin_config():
        if not database.verify_admin_password(x_admin_password or ""):
            return JSONResponse({"error": "密码错误"}, status_code=403)

    logs = database.get_token_usage_logs(token_id)
    return {"logs": logs}


# ============ 租客路由 /api/guest ============

@app.post("/api/guest/upload")
async def guest_upload(
    file: UploadFile = File(...),
    x_guest_token: str = Header(None)
):
    """租客上传 PDF（扣减额度，使用房东 API Key）"""
    token = x_guest_token
    if not token:
        return JSONResponse({"error": "需要访问令牌"}, status_code=401)

    valid, error, token_data = database.verify_guest_token(token)
    if not valid:
        return JSONResponse({"error": error}, status_code=403)

    # 获取房东的 API Key
    minimax_key, llama_key = auth.get_admin_keys()
    if not llama_key:
        return JSONResponse({"error": "房东未配置 LlamaParse API Key"}, status_code=500)

    if not file.filename.endswith(".pdf"):
        return JSONResponse({"error": "仅支持 PDF 格式"}, status_code=400)

    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.pdf")

    print(f"[GuestUpload] Received file: {file.filename}")

    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        print(f"[GuestUpload] File saved, size: {len(content)} bytes")

        # 计算 MD5 检查缓存
        md5_hash = get_file_md5(file_path)
        cache_file = get_cache_path(md5_hash)

        if md5_hash in cache_index and os.path.exists(cache_file):
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_text = f.read()
            parsed_texts[file_id] = cached_text
            print(f"[GuestUpload] Cache HIT!")

            # 使用令牌（扣减额度）
            client_ip = "unknown"
            success, error, remaining = database.use_token(
                token_data['id'], 'upload', file.filename, client_ip
            )
            if not success:
                # 清理文件
                os.remove(file_path)
                return JSONResponse({"error": error}, status_code=403)

            return {
                "file_id": file_id,
                "filename": file.filename,
                "remaining": remaining,
                "cached": True
            }

        # 解析 PDF
        print(f"[GuestUpload] Parsing PDF...")
        parsed_text = await asyncio.to_thread(parse_pdf, file_path, llama_key)
        parsed_texts[file_id] = parsed_text

        # 保存缓存
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                f.write(parsed_text)
            cache_index[md5_hash] = {"filename": file.filename, "text_length": len(parsed_text)}
            save_cache_index()
        except Exception as e:
            print(f"[Cache] Failed to save cache: {e}")

        # 使用令牌（扣减额度）
        client_ip = "unknown"
        success, error, remaining = database.use_token(
            token_data['id'], 'upload', file.filename, client_ip
        )
        if not success:
            return JSONResponse({"error": error}, status_code=403)

        return {
            "file_id": file_id,
            "filename": file.filename,
            "remaining": remaining,
            "cached": False
        }

    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        print(f"[GuestUpload] ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/guest/status")
async def guest_status(x_guest_token: str = Header(None)):
    """获取租客令牌状态"""
    token = x_guest_token
    if not token:
        return JSONResponse({"error": "需要访问令牌"}, status_code=401)

    valid, error, token_data = database.verify_guest_token(token)
    if not valid:
        return JSONResponse({"error": error}, status_code=403)

    remaining = token_data['max_uses'] - token_data['used_count']
    return {
        "valid": True,
        "remaining": remaining,
        "name": token_data['name']
    }


# ============ 原始路由（保留房东模式使用） ============

@app.post("/api/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    llama_key: str = Form(...)
):
    """上传 PDF 文件并解析（支持缓存）- 房东模式"""
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 格式")

    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.pdf")

    print(f"[Upload] Received file: {file.filename}")

    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        print(f"[Upload] File saved to: {file_path}, size: {len(content)} bytes")

        md5_hash = get_file_md5(file_path)
        print(f"[Upload] MD5: {md5_hash}")

        cache_file = get_cache_path(md5_hash)
        if md5_hash in cache_index and os.path.exists(cache_file):
            print(f"[Upload] Cache HIT! Using cached result for {file.filename}")

            with open(cache_file, "r", encoding="utf-8") as f:
                cached_text = f.read()

            parsed_texts[file_id] = cached_text

            return {
                "file_id": file_id,
                "filename": file.filename,
                "pages": len(cached_text.split("\n\n")),
                "text_length": len(cached_text),
                "cached": True
            }

        print(f"[Upload] Cache MISS. Starting PDF parsing...")
        parsed_text = await asyncio.to_thread(parse_pdf, file_path, llama_key)
        parsed_texts[file_id] = parsed_text

        print(f"[Upload] Parsing complete, text length: {len(parsed_text)}")

        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                f.write(parsed_text)
            cache_index[md5_hash] = {
                "filename": file.filename,
                "text_length": len(parsed_text)
            }
            save_cache_index()
            print(f"[Upload] Saved to cache: {cache_file}")
        except Exception as e:
            print(f"[Cache] Failed to save cache: {e}")

        return {
            "file_id": file_id,
            "filename": file.filename,
            "pages": len(parsed_text.split("\n\n")),
            "text_length": len(parsed_text),
            "cached": False
        }

    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        print(f"[Upload] ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/parsed-text/{file_id}")
async def get_parsed_text(file_id: str):
    """获取指定文件的解析文本"""
    if file_id not in parsed_texts:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")
    return {"text": parsed_texts[file_id]}


@app.post("/api/translate-title")
async def translate_paper_title(
    title: str = Form(...),
    minimax_key: str = Form(None),
    x_guest_token: str = Header(None)
):
    """翻译论文标题为中文"""
    title = title.strip()
    if not title:
        return {"translated_title": ""}

    if len(title) > 500:
        title = title[:500]

    if x_guest_token:
        valid, error, token_data = database.verify_guest_token(x_guest_token)
        if not valid:
            return JSONResponse({"error": error}, status_code=403)

        admin_minimax_key, _ = auth.get_admin_keys()
        if not admin_minimax_key:
            return JSONResponse({"error": "房东未配置 Minimax API Key"}, status_code=500)
        minimax_key = admin_minimax_key

    if not minimax_key:
        return JSONResponse({"error": "未配置 Minimax API Key"}, status_code=400)

    try:
        translated = await translate_title(title, minimax_key)
        return {"translated_title": translated}
    except Exception as e:
        print(f"[TranslateTitle] ERROR: {type(e).__name__}: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/analyze")
async def analyze(
    file_id: str,
    minimax_key: str,
    x_guest_token: str = Header(None)
):
    """SSE 流式分析论文"""
    # 如果是租客模式，使用房东的 API Key
    if x_guest_token:
        valid, error, token_data = database.verify_guest_token(x_guest_token)
        if not valid:
            return JSONResponse({"error": error}, status_code=403)

        admin_minimax_key, _ = auth.get_admin_keys()
        if not admin_minimax_key:
            return JSONResponse({"error": "房东未配置 Minimax API Key"}, status_code=500)

        minimax_key = admin_minimax_key

    if file_id not in parsed_texts:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

    text = parsed_texts[file_id]
    print(f"[Analyze] Starting analysis for file_id: {file_id}")

    async def event_generator():
        paper_type = "research"
        type_content = ""

        try:
            async for chunk in stream_judge_type(text, minimax_key):
                yield chunk
                if '"type"' in chunk and '"content"' in chunk:
                    try:
                        data = json.loads(chunk.replace("data: ", ""))
                        if data.get("type") == "type":
                            type_content = data.get("content", "").strip().lower()
                            print(f"[Analyze] Type content: {type_content}")
                    except:
                        pass

            if "review" in type_content:
                paper_type = "review"
            print(f"[Analyze] Final paper type: {paper_type}")

        except Exception as e:
            print(f"[Analyze] Error in type judgment: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': f'类型判断失败: {str(e)}'})}\n\n"
            return

        try:
            async for chunk in stream_analyze(text, paper_type, minimax_key):
                yield chunk
        except Exception as e:
            print(f"[Analyze] Error in content analysis: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            yield f"data: {json.dumps({'type': 'error', 'content': f'内容分析失败: {type(e).__name__}: {str(e)}'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.post("/api/chat")
async def chat(
    file_id: str = Form(...),
    question: str = Form(...),
    chat_history: str = Form(...),
    minimax_key: str = Form(...),
    parsed_text: str = Form(None),
    x_guest_token: str = Header(None)
):
    """SSE 流式问答"""
    # 如果是租客模式，使用房东的 API Key
    if x_guest_token:
        admin_minimax_key, _ = auth.get_admin_keys()
        if admin_minimax_key:
            minimax_key = admin_minimax_key

    text = parsed_text if parsed_text else parsed_texts.get(file_id)
    if not text:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

    try:
        history = json.loads(chat_history) if chat_history else []
    except json.JSONDecodeError:
        history = []

    async def event_generator():
        async for chunk in stream_chat(text, question, history, minimax_key):
            yield f"data: {chunk}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok"}


@app.get("/api/cache/stats")
async def cache_stats():
    """获取缓存统计"""
    return {
        "cached_files": len(cache_index),
        "cache_dir": CACHE_DIR
    }


@app.delete("/api/cache")
async def clear_cache():
    """清空所有缓存"""
    global cache_index
    try:
        for filename in os.listdir(CACHE_DIR):
            file_path = os.path.join(CACHE_DIR, filename)
            if os.path.isfile(file_path):
                os.remove(file_path)
        cache_index = {}
        save_cache_index()
        return {"message": "Cache cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
