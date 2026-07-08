"""
Tests for application configuration
"""

import pytest

from app.core.config import Settings


def make_settings(**kwargs) -> Settings:
    """Build Settings isolated from any local .env file"""
    return Settings(_env_file=None, **kwargs)


def test_cors_origins_parsing():
    s = make_settings(cors_origins="https://a.example, https://b.example")
    assert s.cors_origins_list == ["https://a.example", "https://b.example"]


def test_cors_origins_empty():
    s = make_settings(cors_origins="")
    assert s.cors_origins_list == []


def test_log_level_normalized():
    s = make_settings(log_level="debug")
    assert s.log_level == "DEBUG"


def test_invalid_log_level_rejected():
    with pytest.raises(ValueError):
        make_settings(log_level="verbose")


def test_redis_url_with_password():
    s = make_settings(redis_host="r", redis_port=6380, redis_password="pw", redis_db=1)
    assert s.redis_url == "redis://:pw@r:6380/1"


def test_redis_url_escapes_special_chars():
    s = make_settings(redis_host="r", redis_password="p@ss/w:rd")
    assert s.redis_url == "redis://:p%40ss%2Fw%3Ard@r:6379/0"


def test_empty_api_key_means_disabled():
    """API_KEY= (empty) in .env must not enable auth with an empty key"""
    assert make_settings(api_key="").api_key is None
    assert make_settings(api_key="  ").api_key is None
    assert make_settings(api_key="secret").api_key == "secret"


def test_empty_redis_password_means_none():
    s = make_settings(redis_host="localhost", redis_port=6379, redis_db=0, redis_password="")
    assert s.redis_password is None
    assert s.redis_url == "redis://localhost:6379/0"


def test_is_production():
    assert make_settings(app_env="production").is_production
    assert not make_settings(app_env="development").is_production
