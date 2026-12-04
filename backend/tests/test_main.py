from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def test_health_and_swagger_openapi() -> None:
    with TestClient(app) as client:
        health = client.get("/health")
        openapi = client.get("/openapi.json")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert openapi.status_code == 200
    schema = openapi.json()
    assert schema["info"]["title"] == settings.app_name
    assert schema["info"]["description"]
    assert any(
        security_scheme["type"] == "http"
        and security_scheme["scheme"] == "bearer"
        for security_scheme in schema["components"]["securitySchemes"].values()
    )
    assert schema["paths"]["/api/projects"]["get"]["security"]
    assert "application/json" in schema["paths"]["/api/auth/login"]["post"][
        "requestBody"
    ]["content"]


def test_cors_allows_only_configured_frontend_origin() -> None:
    with TestClient(app) as client:
        allowed = client.options(
            "/health",
            headers={
                "Origin": settings.frontend_url,
                "Access-Control-Request-Method": "GET",
            },
        )
        disallowed = client.options(
            "/health",
            headers={
                "Origin": "http://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.headers["access-control-allow-origin"] == settings.frontend_url
    assert "access-control-allow-origin" not in disallowed.headers
