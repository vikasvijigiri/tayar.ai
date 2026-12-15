import time
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi.testclient import TestClient

from app import firebase_auth, main
from app.account_lifecycle import recent_authentication

USER = "11111111-1111-4111-8111-111111111111"
REQ = "22222222-2222-4222-8222-222222222222"


@pytest.mark.parametrize("value,expected", [(700, True), (699, False), (1030, True), (1031, False), (True, False), ("999", False), (None, False)])
def test_recent_authentication(value, expected):
    assert recent_authentication({"auth_time": value}, 1000) is expected


@pytest.mark.parametrize("case,status", [
    ("success",202), ("stale",403), ("invalid",401), ("missing",401),
    ("confirmation",422), ("forged_owner",422), ("disabled",404),
    ("guard_off",503), ("conflict",409), ("outage",503), ("bad_receipt",502),
])
def test_deletion_request_contract(monkeypatch, case, status):
    for key,value in {"ACCOUNT_DELETION_REQUESTS_ENABLED":"true","ACCOUNT_ACCESS_ENFORCED":"true","FIREBASE_AUTH_ENABLED":"true","SUPABASE_URL":"https://db.example","SUPABASE_SERVICE_ROLE_KEY":"service"}.items():
        monkeypatch.setenv(key,value)
    if case == "disabled":
        monkeypatch.setenv("ACCOUNT_DELETION_REQUESTS_ENABLED","false")
    if case == "guard_off":
        monkeypatch.setenv("ACCOUNT_ACCESS_ENFORCED","false")
    calls = []
    def verify(token, check_revoked):
        assert check_revoked is True
        if case == "invalid":
            raise firebase_auth.FirebaseTokenError("private")
        return {"uid":"verified","auth_time":int(time.time())-(301 if case=="stale" else 0)}
    monkeypatch.setattr(firebase_auth,"verify_firebase_id_token",verify)
    def handler(request):
        import json
        calls.append(request.url.path)
        if request.url.path == "/rest/v1/user_identities":
            assert request.url.params["provider_subject"] == "eq.verified"
            return httpx.Response(200,json=[{"app_user_id":USER}])
        assert request.url.path == "/rest/v1/rpc/request_account_deletion"
        assert json.loads(request.content)=={"p_user":USER,"p_request":REQ}
        if case=="conflict":
            return httpx.Response(409,json={"code":"23505","message":"private"})
        if case=="outage":
            return httpx.Response(500,json={"message":"private"})
        return httpx.Response(200,json={"request_id":REQ,"status":"complete" if case=="bad_receipt" else "pending"})
    @asynccontextmanager
    async def pool(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            yield client
    monkeypatch.setattr(main,"pooled_http_client",pool)
    headers={"Idempotency-Key":REQ}
    if case!="missing":
        headers["Authorization"]="Bearer verified-token"
    body={"confirmation":"DELETE MY ACCOUNT" if case!="confirmation" else "yes"}
    if case=="forged_owner":
        body["learner_id"]=USER
    with TestClient(main.app) as client:
        response=client.post("/v1/me/deletion-requests",headers=headers,json=body)
    assert response.status_code==status
    assert "private" not in response.text
    if status==202:
        assert response.json()=={"request_id":REQ,"status":"pending"}
        assert response.headers["Cache-Control"]=="no-store"
    if case in {"stale","invalid","missing","confirmation","forged_owner","disabled","guard_off"}:
        assert not calls


@pytest.mark.parametrize("case,status", [
    ("success",202), ("stale",403), ("invalid",401), ("missing",401),
    ("confirmation",422), ("forged_owner",422), ("disabled",404),
    ("guard_off",503), ("conflict",409), ("outage",503), ("bad_receipt",502),
])
def test_recovery_request_contract(monkeypatch, case, status):
    for key,value in {"ACCOUNT_RECOVERY_REQUESTS_ENABLED":"true","ACCOUNT_ACCESS_ENFORCED":"true","FIREBASE_AUTH_ENABLED":"true","SUPABASE_URL":"https://db.example","SUPABASE_SERVICE_ROLE_KEY":"service"}.items():
        monkeypatch.setenv(key,value)
    if case == "disabled":
        monkeypatch.setenv("ACCOUNT_RECOVERY_REQUESTS_ENABLED","false")
    if case == "guard_off":
        monkeypatch.setenv("ACCOUNT_ACCESS_ENFORCED","false")
    calls = []
    def verify(token, check_revoked):
        assert check_revoked is True
        if case == "invalid":
            raise firebase_auth.FirebaseTokenError("private")
        return {"uid":"verified","auth_time":int(time.time())-(301 if case=="stale" else 0)}
    monkeypatch.setattr(firebase_auth,"verify_firebase_id_token",verify)
    def handler(request):
        import json
        calls.append(request.url.path)
        if request.url.path == "/rest/v1/user_identities":
            assert request.url.params["provider_subject"] == "eq.verified"
            return httpx.Response(200,json=[{"app_user_id":USER}])
        assert request.url.path == "/rest/v1/rpc/request_account_recovery"
        assert json.loads(request.content)=={"p_user":USER,"p_request":REQ}
        if case=="conflict":
            return httpx.Response(409,json={"code":"23505","message":"private"})
        if case=="outage":
            return httpx.Response(500,json={"message":"private"})
        return httpx.Response(200,json={"request_id":REQ,"status":"complete" if case=="bad_receipt" else "review"})
    @asynccontextmanager
    async def pool(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            yield client
    monkeypatch.setattr(main,"pooled_http_client",pool)
    headers={"Idempotency-Key":REQ}
    if case!="missing":
        headers["Authorization"]="Bearer verified-token"
    body={"confirmation":"REQUEST ACCOUNT RECOVERY" if case!="confirmation" else "yes"}
    if case=="forged_owner":
        body["learner_id"]=USER
    with TestClient(main.app) as client:
        response=client.post("/v1/me/recovery-requests",headers=headers,json=body)
    assert response.status_code==status
    assert "private" not in response.text
    if status==202:
        assert response.json()=={"request_id":REQ,"status":"review"}
        assert response.headers["Cache-Control"]=="no-store"
    if case in {"stale","invalid","missing","confirmation","forged_owner","disabled","guard_off"}:
        assert not calls
