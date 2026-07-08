"""
Application configuration management
"""

from urllib.parse import quote

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    # Application
    app_name: str = "surveillance-system"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    log_format: str = "text"  # "text" or "json"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4
    # Comma-separated list of allowed CORS origins; empty disables CORS
    cors_origins: str = ""
    # Optional API key; when set, all /api endpoints require X-API-Key header
    api_key: str | None = None

    # ClickHouse (clickhouse-connect speaks HTTP: 8123 plain / 8443 TLS)
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    clickhouse_database: str = "surveillance"
    clickhouse_secure: bool = False

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str | None = None
    redis_stream_name: str = "camera_events"
    redis_consumer_group: str = "event_processors"
    redis_dead_letter_stream: str = "camera_events_dlq"
    redis_stream_maxlen: int = 1_000_000
    redis_batch_size: int = 100
    redis_block_time: int = 5000  # milliseconds

    # Worker
    worker_batch_size: int = 1000
    worker_flush_interval: int = 5  # seconds
    # Reclaim messages stuck in another consumer's pending list after this long
    worker_claim_min_idle_ms: int = 60_000
    # Move a message to the dead-letter stream after this many failed deliveries
    worker_max_retries: int = 5
    # Prometheus metrics port for the worker (0 disables the metrics server)
    worker_metrics_port: int = 9091

    # Performance
    max_connections: int = 100
    connection_timeout: int = 30
    request_timeout: int = 60

    @field_validator("api_key", "redis_password", mode="before")
    @classmethod
    def empty_string_is_none(cls, v: str | None) -> str | None:
        """Treat empty env values (e.g. API_KEY= in .env) as unset"""
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {sorted(allowed)}")
        return upper

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list"""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def redis_url(self) -> str:
        """Build Redis connection URL (password URL-escaped)"""
        auth = f":{quote(self.redis_password, safe='')}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def is_production(self) -> bool:
        """Check if running in production"""
        return self.app_env.lower() == "production"


# Global settings instance
settings = Settings()
