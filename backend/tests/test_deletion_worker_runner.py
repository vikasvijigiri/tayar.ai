import httpx
import pytest

from app import deletion_worker

REQUEST_ID = "11111111-1111-4111-8111-111111111111"


@pytest.mark.parametrize("case,expected", [
    ("idle","idle"), ("empty_body","unavailable"), ("success","revoked"), ("provider_error","pending"),
    ("wrong_lease","invalid_job"), ("bad_job","invalid_job"),
    ("claim_error","unavailable"), ("finish_error","unavailable"),
    ("false_completion","invalid_result"),
])
def test_runner(monkeypatch, case, expected):
    # Exercise the historical REST adapter explicitly; Firebase/Firestore is
    # the production path and has its own durable lease boundary.
    monkeypatch.setattr(deletion_worker, "firestore_enabled", lambda: False)
    calls = []
    revoked = []
    lease = []
    def revoke(items):
        revoked.append(items)
        return case not in {"provider_error","false_completion"}
    monkeypatch.setattr(deletion_worker,"revoke_identities",revoke)
    def handler(request):
        import json
        payload = json.loads(request.content)
        calls.append(request.url.path)
        assert request.headers["apikey"] == "test-service"
        if request.url.path.endswith("/claim_account_revocation"):
            lease.append(payload["p_lease"])
            if case == "claim_error":
                return httpx.Response(503)
            if case == "idle":
                return httpx.Response(200,content=b"null",headers={"Content-Type":"application/json"})
            if case == "empty_body":
                return httpx.Response(200)
            if case == "bad_job":
                return httpx.Response(200,json={"unexpected":True})
            return httpx.Response(200,json={"request_id":REQUEST_ID,
                "lease_id":"wrong" if case=="wrong_lease" else lease[0],
                "identities":[{"provider":"firebase","subject":"synthetic"}]})
        assert request.url.path.endswith("/finish_account_revocation")
        assert payload == {"p_request":REQUEST_ID,"p_lease":lease[0],
                           "p_success":case not in {"provider_error","false_completion"}}
        if case == "finish_error":
            return httpx.Response(503)
        return httpx.Response(200,json="pending" if case=="provider_error" else "revoked")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert deletion_worker.run_once(client,"https://db.example","test-service")==expected
    assert len(revoked)==(0 if case in {"idle","empty_body","wrong_lease","bad_job","claim_error"} else 1)
    assert len(calls)==(2 if revoked else 1)


def test_runner_keeps_request_pending_when_isolated_provider_delete_fails(monkeypatch):
    monkeypatch.setattr(deletion_worker, "firestore_enabled", lambda: False)
    monkeypatch.setenv("ISOLATED_PROVIDER_ERASURE_ENABLED", "true")
    monkeypatch.setattr(deletion_worker, "revoke_identities", lambda items: True)
    monkeypatch.setattr(deletion_worker, "erase_provider_accounts", lambda *args: False)

    def handler(request):
        import json
        payload = json.loads(request.content)
        if request.url.path.endswith("/claim_account_revocation"):
            return httpx.Response(200, json={"request_id": REQUEST_ID,
                "lease_id": payload["p_lease"], "identities":[{"provider":"firebase","subject":"synthetic"}]})
        assert request.url.path.endswith("/finish_account_revocation")
        assert payload["p_success"] is False
        return httpx.Response(200, json="pending")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert deletion_worker.run_once(client, "https://db.example", "test-service") == "pending"
