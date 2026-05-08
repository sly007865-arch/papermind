"""
PaperMind 认证模块
房东密码验证、租客令牌验证
"""
from fastapi import HTTPException, Request
from fastapi.security import APIKeyHeader
from typing import Optional
from database import (
    get_admin_config,
    verify_admin_password,
    has_admin_config,
    verify_guest_token,
    get_token_by_id,
    get_token_by_code,
    get_all_tokens,
    create_token,
    update_token,
    delete_token,
    use_token,
    get_token_usage_logs,
    save_admin_config
)

# 简单的密码验证装饰器（生产环境应使用更安全的方式）
ADMIN_PASSWORD_HEADER = APIKeyHeader(name="X-Admin-Password", auto_error=False)


def get_admin_keys():
    """获取房东的 API Key"""
    config = get_admin_config()
    if config:
        return config.get('minimax_key'), config.get('llama_key')
    return None, None


def require_admin_auth(password: str = None):
    """验证管理员权限"""
    if not has_admin_config():
        raise HTTPException(status_code=401, detail="管理员未配置")

    if password is None:
        raise HTTPException(status_code=401, detail="需要管理员密码")

    if not verify_admin_password(password):
        raise HTTPException(status_code=403, detail="密码错误")

    return True


def require_guest_token(token: str = None):
    """验证租客令牌"""
    if token is None:
        raise HTTPException(status_code=401, detail="需要访问令牌")

    valid, error, token_data = verify_guest_token(token)
    if not valid:
        raise HTTPException(status_code=403, detail=error)

    return token_data


def extract_guest_token(request: Request) -> Optional[str]:
    """从请求中提取租客令牌"""
    return request.headers.get("X-Guest-Token") or \
           request.cookies.get("guest_token") or \
           None


def extract_admin_password(request: Request) -> Optional[str]:
    """从请求中提取管理员密码"""
    return request.headers.get("X-Admin-Password") or \
           request.cookies.get("admin_password") or \
           None


class TokenContext:
    """令牌上下文，存储当前请求的令牌信息"""

    def __init__(self, token_data: dict = None):
        self.token_data = token_data
        self.token_id = token_data.get('id') if token_data else None
        self.token_name = token_data.get('name') if token_data else None
        self.token_remaining = token_data.get('max_uses', 0) - token_data.get('used_count', 0) if token_data else 0

    def remaining(self) -> int:
        """获取剩余额度"""
        if not self.token_data:
            return 0
        return self.token_data['max_uses'] - self.token_data['used_count']


# 导出数据库操作函数供 main.py 使用
__all__ = [
    'get_admin_config',
    'verify_admin_password',
    'has_admin_config',
    'get_admin_keys',
    'verify_guest_token',
    'get_token_by_id',
    'get_token_by_code',
    'get_all_tokens',
    'create_token',
    'update_token',
    'delete_token',
    'use_token',
    'get_token_usage_logs',
    'save_admin_config',
    'require_admin_auth',
    'require_guest_token',
    'extract_guest_token',
    'extract_admin_password',
    'TokenContext'
]