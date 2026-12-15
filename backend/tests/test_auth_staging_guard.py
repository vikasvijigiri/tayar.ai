import httpx
import pytest

from scripts.auth_staging_e2e import validate_staging_url, verify_staging_identity

STAGING = "https://tayar-test.example"
SHA = "a" * 40


@pytest.mark.parametrize("url,approved", [
    ("https://tayar-ai-api.onrender.com", "https://tayar-ai-api.onrender.com"),
    ("http://tayar-test.example", STAGING),
    ("https://other.example", STAGING),
    (STAGING, None),
    (STAGING + "/v1", STAGING + "/v1"),
    (STAGING + "?x=1", STAGING + "?x=1"),
    ("https://user:secret@tayar-test.example", "https://user:secret@tayar-test.example"),
])
def test_staging_origin_denied(url, approved):
    with pytest.raises(ValueError):
        validate_staging_url(url, approved)


def test_exact_staging_origin_allowed():
    assert validate_staging_url(STAGING + "/", STAGING) == STAGING


@pytest.mark.parametrize("status,body", [
    (404, {}),
    (200, {"environment": "production", "revision": SHA}),
    (200, {"environment": "staging", "revision": "b" * 40}),
    (200, {"environment": "staging", "revision": SHA, "unexpected": True}),
])
def test_staging_identity_mismatch(status, body):
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/health/identity"
        return httpx.Response(status, json=body)
    with httpx.Client(base_url=STAGING, transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError):
            verify_staging_identity(client, SHA, "staging")


def test_staging_identity_exact_match():
    with httpx.Client(base_url=STAGING, transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json={"environment": "staging", "revision": SHA})
    )) as client:
        verify_staging_identity(client, SHA, "staging")
