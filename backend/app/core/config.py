"""应用配置：从仓库根目录 .env 读取。"""

from __future__ import annotations

import secrets
import warnings
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py 位于 backend/app/core/，向上三层是仓库根目录
_REPO_ROOT = Path(__file__).resolve().parents[3]

# 开发环境兜底用的随机 JWT 密钥（进程内只生成一次，避免同进程内签名不一致）
_dev_jwt_secret: str | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: str = "dev"

    db_host: str = "127.0.0.1"
    db_port: int = 13306
    db_user: str = "erp"
    db_password: str = "erp_123456"
    db_name: str = "erp"
    db_test_name: str = "erp_test"

    redis_url: str = "redis://127.0.0.1:16379/0"
    redis_test_url: str = "redis://127.0.0.1:16379/15"

    jwt_secret: str = ""
    jwt_access_expire_minutes: int = 30
    jwt_refresh_expire_days: int = 7
    bcrypt_rounds: int = 12

    cors_origins: str = "http://localhost:5173"
    mock_platform_base_url: str = "http://127.0.0.1:8000"
    seed_admin_password: str = "admin123456"

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def db_name_effective(self) -> str:
        return self.db_test_name if self.is_test else self.db_name

    @property
    def redis_url_effective(self) -> str:
        return self.redis_test_url if self.is_test else self.redis_url

    @property
    def bcrypt_rounds_effective(self) -> int:
        # 测试环境每个用例都重新灌种子，12 轮 bcrypt 会拖慢全部测试
        return 4 if self.is_test else self.bcrypt_rounds

    @property
    def jwt_secret_effective(self) -> str:
        if self.jwt_secret:
            return self.jwt_secret
        if self.is_production:
            raise RuntimeError("生产环境必须设置 JWT_SECRET")
        global _dev_jwt_secret
        if _dev_jwt_secret is None:
            warnings.warn("JWT_SECRET 未设置，开发环境使用随机值（重启后旧令牌失效）", stacklevel=2)
            _dev_jwt_secret = secrets.token_hex(32)
        return _dev_jwt_secret

    @property
    def async_db_url(self) -> str:
        return (
            f"mysql+aiomysql://{self.db_user}:{quote_plus(self.db_password)}"
            f"@{self.db_host}:{self.db_port}/{self.db_name_effective}?charset=utf8mb4"
        )

    @property
    def sync_db_url(self) -> str:
        return (
            f"mysql+pymysql://{self.db_user}:{quote_plus(self.db_password)}"
            f"@{self.db_host}:{self.db_port}/{self.db_name_effective}?charset=utf8mb4"
        )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
