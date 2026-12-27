from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    FIREBASE_CREDENTIALS: str | None = None
    ADMIN_EMAIL: str | None = None
    ADMIN_PASSWORD: str | None = None

    CORS_ORIGINS: str = "http://localhost:53923,http://127.0.0.1:53923"

    @property
    def allowed_origins(self) -> list[str]:
        origins = [value.strip() for value in self.CORS_ORIGINS.split(",") if value.strip()]
        if any("*" in origin for origin in origins):
            raise ValueError("CORS_ORIGINS exige des origines explicites.")
        return origins

    model_config = SettingsConfigDict(env_file=".env", hide_input_in_errors=True)


settings = Settings()