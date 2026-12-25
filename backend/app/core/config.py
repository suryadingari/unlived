from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    APP_NAME: str = "Unlived"
    APP_ENV: str = "development"

    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str
    DB_USER: str
    DB_PASSWORD: str

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    SARVAM_API_KEY: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    SARVAM_LLM_BASE_URL: Literal["https://api.sarvam.ai/v2", "https://api.sarvam.ai/v1"] = "https://api.sarvam.ai/v2"
    SARVAM_LLM_MODEL: Literal["sarvam-105b", "sarvam-105b-conversations"] = "sarvam-105b"
    SARVAM_REQUEST_TIMEOUT: float = Field(default=30, gt=0, le=120)
    SARVAM_MAX_RETRIES: int = Field(default=2, ge=0, le=3)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        hide_input_in_errors=True
    )

    @property
    def DATABASE_URL(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.DB_USER,
            password=self.DB_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME
        )


settings = Settings()