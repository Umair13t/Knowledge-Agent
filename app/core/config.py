from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    JWT_SECRET_KEY: str

    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    GEMINI_API_KEY: str

    EMBEDDING_MODEL: str = "gemini-embedding-2"

    EMBEDDING_DIMENSIONS: int = 768
    GENERATION_MODEL: str = "gemini-3.8-flash"


settings = Settings()
