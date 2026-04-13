from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "GenAI Platform"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Security
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24h
    ALGORITHM: str = "HS256"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./genai_platform.db"

    # OpenSearch
    OPENSEARCH_HOST: str = "localhost"
    OPENSEARCH_PORT: int = 9200
    OPENSEARCH_USER: str = "admin"
    OPENSEARCH_PASSWORD: str = "admin"
    OPENSEARCH_USE_SSL: bool = True
    OPENSEARCH_VERIFY_CERTS: bool = False

    # LLM defaults
    ANTHROPIC_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    AWS_REGION: str = "eu-west-1"

    # Token cost table (USD per 1k tokens)
    TOKEN_COSTS: dict = {
        "claude-3-opus-20240229":      {"input": 0.015,  "output": 0.075},
        "claude-3-sonnet-20240229":    {"input": 0.003,  "output": 0.015},
        "claude-3-haiku-20240307":     {"input": 0.00025,"output": 0.00125},
        "claude-sonnet-4-6":           {"input": 0.003,  "output": 0.015},
        "gpt-4o":                      {"input": 0.005,  "output": 0.015},
        "gpt-4o-mini":                 {"input": 0.00015,"output": 0.0006},
        "gpt-4-turbo":                 {"input": 0.01,   "output": 0.03},
    }

    class Config:
        env_file = ".env"


settings = Settings()
