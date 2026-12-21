import os
from typing import List, Union
from pydantic import AnyHttpUrl
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "DevPilot AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "dev_secret_key_change_in_production_32bytes_min_length"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    BACKEND_CORS_ORIGINS: List[Union[AnyHttpUrl, str]] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "https://fyp-psi-lemon.vercel.app"
    ]

    DATABASE_URL: str = "postgresql+psycopg2://postgres:12345@localhost:5432/devpilot_db"

    AI_PROVIDER: str = "gemini"
    AI_AUTO_FALLBACK: bool = True

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    SMTP_EMAIL: str = ""
    SMTP_APP_PASSWORD: str = ""


    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""

    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()