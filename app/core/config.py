from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    backend_env: str = Field(default="development", alias="BACKEND_ENV")
    vectorstore_path: str = Field(default="vectorstore/faiss_medibot_index", alias="VECTORSTORE_PATH")
    data_dir: str = Field(default="data", alias="DATA_DIR")
    gemini_chat_model: str = Field(default="gemini-1.5-flash", alias="GEMINI_CHAT_MODEL")
    gemini_embedding_model: str = Field(default="models/gemini-embedding-001", alias="GEMINI_EMBEDDING_MODEL")
    api_auth_token: str = Field(default="", alias="API_AUTH_TOKEN")

    @property
    def vectorstore_dir(self) -> Path:
        return Path(self.vectorstore_path)

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
