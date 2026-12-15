import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from app.src.main import app, settings


@pytest.fixture
def mock_redis(monkeypatch):
    mock = AsyncMock()
    mock.ping.return_value = True
    mock.get.return_value = b"sample_cache_value"
    mock.setex.return_value = True
    monkeypatch.setattr("app.src.main.get_redis_client", lambda: mock)
    return mock


@pytest.fixture
def failing_redis(monkeypatch):
    mock = AsyncMock()
    mock.ping.side_effect = ConnectionError("down")
    mock.get.side_effect = ConnectionError("down")
    mock.setex.side_effect = ConnectionError("down")
    monkeypatch.setattr("app.src.main.get_redis_client", lambda: mock)
    return mock


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def api_key(monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "s3cret")
    return "s3cret"
