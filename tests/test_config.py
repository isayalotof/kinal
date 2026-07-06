"""
Tests for application configuration
"""

import pytest

from app.core.config import Settings


def test_cors_origins_parsing():
    s = Settings(cors_origins="https://a.example, https://b.example")
    assert s.cors_origins_list == ["https://a.example", "https://b.example"]


def test_cors_origins_empty():
    s = Settings(cors_origins="")
    assert s.cors_origins_list == []


def test_log_level_normalized():
    s = Settings(log_level="debug")
    assert s.log_level == "DEBUG"


def test_invalid_log_level_rejected():
    with pytest.raises(ValueError):
        Settings(log_level="verbose")


def test_redis_url_with_password():
    s = Settings(redis_host="r", redis_port=6380, redis_password="pw", redis_db=1)
    assert s.redis_url == "redis://:pw@r:6380/1"


def test_is_production():
    assert Settings(app_env="production").is_production
    assert not Settings(app_env="development").is_production
