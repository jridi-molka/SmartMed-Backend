import pytest

from app.core.config import settings


def test_swagger_and_cors(client):
    assert client.get("/docs").status_code == 200
    assert "/auth/login" in client.get("/openapi.json").json()["paths"]
    for origin in settings.allowed_origins:
        response = client.options("/admin/users", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        })
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


def test_unknown_origin(client):
    response = client.options("/admin/users", headers={
        "Origin": "https://unknown.invalid",
        "Access-Control-Request-Method": "GET",
    })
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_no_wildcard(monkeypatch):
    monkeypatch.setattr(settings, "CORS_ORIGINS", "*")
    with pytest.raises(ValueError):
        _ = settings.allowed_origins


def test_login_limit(client):
    data = {"email": "nobody@example.com", "password": "wrong-password"}
    for _ in range(10):
        assert client.post("/auth/login", json=data).status_code == 401
    assert client.post("/auth/login", json=data).status_code == 429
    assert client.get("/").status_code == 200


def test_short_secret_rejected():
    from pydantic import ValidationError
    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(SECRET_KEY="too-short")
