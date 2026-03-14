from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(
        default="postgresql+asyncpg://perpdex:perpdex@timescaledb:5432/perpdex",
        alias="DATABASE_URL",
    )

    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    ingest_interval_seconds: int = Field(default=120, alias="INGEST_INTERVAL_SECONDS")
    symbol_discovery_interval_seconds: int = Field(
        default=900,
        alias="SYMBOL_DISCOVERY_INTERVAL_SECONDS",
    )
    adapter_max_retries: int = Field(default=3, alias="ADAPTER_MAX_RETRIES")
    adapter_retry_backoff_seconds: float = Field(default=1.5, alias="ADAPTER_RETRY_BACKOFF_SECONDS")
    exchanges: str = Field(
        default="hyperliquid,extended,paradex,edgex,nado,variational", alias="EXCHANGES"
    )

    @property
    def enabled_exchanges(self) -> list[str]:
        return [item.strip().lower() for item in self.exchanges.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
