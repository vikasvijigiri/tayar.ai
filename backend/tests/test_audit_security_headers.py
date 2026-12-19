from fastapi.testclient import TestClient

from app.main import app


def test_api_security_headers_and_nonpublic_cache():
    with TestClient(app) as client:
        for path in ("/health", "/not-an-api-route"):
            response = client.get(path)
            assert response.headers["cross-origin-resource-policy"] == "same-origin"
            assert response.headers["x-content-type-options"] == "nosniff"
            assert "no-store" in response.headers["cache-control"]
