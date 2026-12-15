"""Real Admin SDK against loopback Auth emulator; no cloud credentials or writes."""
import os
import time

import httpx

from app.firebase_auth import FirebaseTokenError, get_firebase_app, verify_firebase_id_token

HOST = "127.0.0.1:9099"
PROJECT = "demo-tayar-auth"


def main():
    if os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") != HOST or os.environ.get("FIREBASE_PROJECT_ID") != PROJECT:
        raise RuntimeError("Dedicated loopback demo emulator required")
    if os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        raise RuntimeError("Cloud credentials prohibited")
    ids = []
    tokens = []
    with httpx.Client(base_url="http://" + HOST, timeout=5, trust_env=False) as client:
        for i in range(30):
            try:
                response = client.get("/")
                if response.status_code < 500:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Auth emulator unavailable")
        for label in ("a", "b"):
            response = client.post(
                "/identitytoolkit.googleapis.com/v1/accounts:signUp",
                params={"key": "demo-key"},
                json={"email": f"learner-{label}@example.test", "password": "ci-only-password-123",
                      "returnSecureToken": True},
            )
            response.raise_for_status()
            body = response.json()
            claims = verify_firebase_id_token(body["idToken"], check_revoked=True)
            assert claims["uid"] == body["localId"]
            assert claims["aud"] == PROJECT
            ids.append(claims["uid"])
            tokens.append(body["idToken"])
        assert ids[0] != ids[1]
        try:
            verify_firebase_id_token("invalid-emulator-token", check_revoked=True)
        except FirebaseTokenError:
            pass
        else:
            raise AssertionError("Invalid token accepted")
    assert get_firebase_app().project_id == PROJECT
    print("Two distinct emulator users and Admin SDK verified claims; malformed token rejected.")
    print("Emulator tokens are unsigned: cloud signature, real provider login and revocation are not certified.")


if __name__ == "__main__":
    main()
