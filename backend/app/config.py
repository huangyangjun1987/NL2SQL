"""应用配置：从 .env 加载并集中暴露。"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, List

from pydantic import Field, field_validator
from pydantic_settings import (
    BaseSettings,
    NoDecode,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)


BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    dashscope_api_key: str = Field(default="", alias="DASHSCOPE_API_KEY")
    llm_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        alias="LLM_BASE_URL",
    )
    llm_model: str = Field(default="qwen3-max", alias="LLM_MODEL")

    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    business_db_path: str = Field(
        default="app/data/business.db", alias="BUSINESS_DB_PATH"
    )
    session_db_path: str = Field(
        default="app/data/sessions.db", alias="SESSION_DB_PATH"
    )

    memory_max_messages: int = Field(default=24, alias="MEMORY_MAX_MESSAGES")
    memory_max_chars_per_message: int = Field(
        default=6000, alias="MEMORY_MAX_CHARS_PER_MESSAGE"
    )
    sql_agent_max_iterations: int = Field(default=12, alias="SQL_AGENT_MAX_ITERATIONS")
    sql_top_k: int = Field(default=10, alias="SQL_TOP_K")
    sse_sql_result_max_rows: int = Field(default=50, alias="SSE_SQL_RESULT_MAX_ROWS")

    cors_origins: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        alias="CORS_ORIGINS",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @property
    def business_db_abspath(self) -> Path:
        return BACKEND_ROOT / self.business_db_path

    @property
    def session_db_abspath(self) -> Path:
        return BACKEND_ROOT / self.session_db_path

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """调整加载顺序：让 `backend/.env` 覆盖操作系统环境变量。

        pydantic-settings 默认顺序下，同名变量会以 **OS 环境变量优先**，
        导致用户在 `.env` 里改成 `ecom.db` 后，若系统里仍残留
        `BUSINESS_DB_PATH=app/data/business.db`，会一直连错库。
        """
        return (
            init_settings,
            dotenv_settings,
            env_settings,
            file_secret_settings,
        )


def get_settings() -> Settings:
    """每次构造，便于修改 `.env` 后下一请求即生效（无需重启）。

    注意：`main.py` 里模块级 `settings = get_settings()` 仍只在 import 时取一次，
    仅影响启动时的 CORS 等；业务路径请始终通过本函数读取。
    """
    return Settings()
