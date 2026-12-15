from fastapi import status


def test_liveness_probe(client):
    response = client.get("/healthz")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "healthy"
    assert "service" in data


def test_readiness_probe_healthy(client, mock_redis):
    response = client.get("/readyz")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["ready"] is True
    assert data["checks"]["redis"] == "connected"


def test_readiness_probe_unhealthy(client, failing_redis):
    response = client.get("/readyz")
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    data = response.json()
    assert data["ready"] is False
    assert data["checks"]["redis"] == "unavailable"


def test_prometheus_metrics(client):
    client.get("/healthz")
    response = client.get("/metrics")
    assert response.status_code == status.HTTP_200_OK
    assert b"http_requests_total" in response.content


def test_metrics_use_route_template_not_raw_path(client, mock_redis):
    client.get("/api/v1/cache/unique-high-cardinality-key-123")
    client.get("/definitely/not/a/route")
    body = client.get("/metrics").text
    assert 'endpoint="/api/v1/cache/{key}"' in body
    assert "unique-high-cardinality-key-123" not in body
    assert "/definitely/not/a/route" not in body
    assert 'endpoint="unmatched"' in body


def test_system_info(client):
    response = client.get("/api/v1/info")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "operational"
    assert "version" in data
    assert "hostname" in data


def test_cache_get_success(client, mock_redis):
    response = client.get("/api/v1/cache/demo-key")
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["value"] == "sample_cache_value"


def test_cache_get_not_found(client, mock_redis):
    mock_redis.get.return_value = None
    response = client.get("/api/v1/cache/missing")
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_cache_get_key_too_long(client, mock_redis):
    response = client.get("/api/v1/cache/" + "k" * 129)
    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_cache_get_redis_down_does_not_leak_error(client, failing_redis):
    response = client.get("/api/v1/cache/x")
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert "down" not in response.text


def test_cache_post_success(client, mock_redis):
    payload = {"key": "test_key", "value": "test_val", "ttl": 60}
    response = client.post("/api/v1/cache", json=payload)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["message"] == "Value stored successfully"
    mock_redis.setex.assert_awaited_once_with("test_key", 60, "test_val")


def test_cache_post_accepts_empty_string_and_default_ttl(client, mock_redis):
    response = client.post("/api/v1/cache", json={"key": "k", "value": ""})
    assert response.status_code == status.HTTP_200_OK
    mock_redis.setex.assert_awaited_once_with("k", 3600, "")


def test_cache_post_validation(client, mock_redis):
    bad_payloads = [
        {"value": "v"},
        {"key": "", "value": "v"},
        {"key": "k", "value": "v", "ttl": 0},
        {"key": "k", "value": "v", "ttl": 10**9},
        {"key": "k", "value": "x" * 2000},
    ]
    for payload in bad_payloads:
        response = client.post("/api/v1/cache", json=payload)
        assert response.status_code == 422, payload
    mock_redis.setex.assert_not_called()


def test_cache_post_redis_down(client, failing_redis):
    response = client.post("/api/v1/cache", json={"key": "k", "value": "v"})
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


def test_cache_post_requires_api_key_when_configured(client, mock_redis, api_key):
    payload = {"key": "k", "value": "v"}
    assert client.post("/api/v1/cache", json=payload).status_code == 401
    bad = client.post("/api/v1/cache", json=payload, headers={"X-API-Key": "nope"})
    assert bad.status_code == 401
    ok = client.post("/api/v1/cache", json=payload, headers={"X-API-Key": api_key})
    assert ok.status_code == 200


def test_cors_blocks_unknown_origin(client):
    response = client.get("/healthz", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_cors_allows_configured_origin(client):
    origin = "https://nexus-cloudops-platform-app.vercel.app"
    response = client.get("/healthz", headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin


def test_root_dashboard(client):
    response = client.get("/")
    assert response.status_code == status.HTTP_200_OK
    assert "Nexus CloudOps" in response.text


def test_root_fallback_redirect(client, monkeypatch):
    import app.src.main as main_module

    monkeypatch.setattr(main_module, "STATIC_DIR", "/non_existent_path")
    response = client.get("/", follow_redirects=False)
    assert response.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert response.headers["location"] == "/api/docs"
