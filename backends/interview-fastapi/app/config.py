"""运行时配置（环境变量），对齐 interview-server 的常用键名。"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _project_root() -> Path:
    # backends/interview-fastapi/app/config.py → 仓库根
    return Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_project_root() / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    server_host: str = "127.0.0.1"
    server_port: int = 18082
    app_secret_key: str | None = None
    ai_interview_database_url: str | None = None
    web_dist_dir: str | None = None
    llm_api_key: str | None = None
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model: str = "qwen-plus"

    @property
    def database_path(self) -> Path:
        if self.ai_interview_database_url:
            raw = self.ai_interview_database_url
            if raw.startswith("sqlite:///"):
                return Path(raw.removeprefix("sqlite:///"))
            return Path(raw)
        return _project_root() / "instance" / "ai_interview_local.db"

    @property
    def spa_dist(self) -> Path:
        if self.web_dist_dir:
            return Path(self.web_dist_dir)
        return _project_root() / "frontend" / "dist"

    @property
    def upload_dir(self) -> Path:
        env = os.getenv("UPLOAD_DIR")
        if env:
            path = Path(env)
        else:
            path = _project_root() / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path


def load_settings() -> Settings:
    # 兼容 SERVER_HOST / SERVER_PORT 等大写环境变量（与 Java start.ps1 一致）
    host = os.getenv("SERVER_HOST")
    port = os.getenv("SERVER_PORT")
    overrides: dict[str, object] = {}
    if host:
        overrides["server_host"] = host
    if port:
        overrides["server_port"] = int(port)
    return Settings(**overrides)
