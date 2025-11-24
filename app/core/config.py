"""
Application configuration management
"""
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="allow"
    )

    # Application
    app_name: str = "surveillance-system"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4

    # ClickHouse
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 9000
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    clickhouse_database: str = "surveillance"
    clickhouse_pool_size: int = 10

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    redis_stream_name: str = "camera_events"
    redis_consumer_group: str = "event_processors"
    redis_batch_size: int = 100
    redis_block_time: int = 5000  # milliseconds

    # Worker
    worker_concurrency: int = 4
    worker_batch_size: int = 1000
    worker_flush_interval: int = 5  # seconds

    # Performance
    max_connections: int = 100
    connection_timeout: int = 30
    request_timeout: int = 60

    @property
    def clickhouse_url(self) -> str:
        """Build ClickHouse connection URL"""
        auth = f"{self.clickhouse_user}"
        if self.clickhouse_password:
            auth += f":{self.clickhouse_password}"
        return f"clickhouse://{auth}@{self.clickhouse_host}:{self.clickhouse_port}/{self.clickhouse_database}"

    @property
    def redis_url(self) -> str:
        """Build Redis connection URL"""
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def is_production(self) -> bool:
        """Check if running in production"""
        return self.app_env.lower() == "production"


# Global settings instance
settings = Settings()
