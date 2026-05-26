from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    bot_token: SecretStr
    owner_telegram_id: int

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "tadbirkorbot"
    postgres_user: str = "postgres"
    postgres_password: SecretStr

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""

    fernet_key: SecretStr

    log_level: str = "INFO"
    debug: bool = False

    @property
    def database_url(self) -> str:
        pwd = self.postgres_password.get_secret_value()
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{pwd}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/0"
        return f"redis://{self.redis_host}:{self.redis_port}/0"


settings = Settings()  # type: ignore[call-arg]
