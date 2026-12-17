import jwt, os, requests, httpx, hashlib, yaml
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.cloud import firestore

# ruleid: tayar-python-auth-unverified-jwt
jwt.decode(token, options={"verify_signature": False})
# ok: tayar-python-auth-unverified-jwt
jwt.decode(token, key, algorithms=["RS256"])

# ruleid: tayar-python-hardcoded-secret
api_key = "fake-example-key-123456"
# ok: tayar-python-hardcoded-secret
api_key = os.getenv("API_KEY")

# ruleid: tayar-python-sensitive-log
logger.info(access_token)
# ok: tayar-python-sensitive-log
logger.info("Request completed")

# ruleid: tayar-python-sql-interpolation
cursor.execute(f"SELECT * FROM users WHERE id={user_id}")
# ok: tayar-python-sql-interpolation
cursor.execute("SELECT * FROM users WHERE id=%s", (user_id,))

# ruleid: tayar-python-nosql-raw-filter
collection.find(request.json())
# ok: tayar-python-nosql-raw-filter
collection.find({"id": validated_id})

# ruleid: tayar-python-public-write
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)
# ok: tayar-python-public-write
app.add_middleware(CORSMiddleware, allow_origins=["https://example.invalid"], allow_credentials=True)

# ruleid: tayar-python-ssrf-request-url
requests.get(request.query_params["url"], timeout=5)
# ok: tayar-python-ssrf-request-url
requests.get(approved_url, timeout=5)

# ruleid: tayar-python-json-unchecked
requests.get(url, timeout=5).json()
# ok: tayar-python-json-unchecked
response = requests.get(url, timeout=5)
response.raise_for_status()
response.json()

# ruleid: tayar-python-timeout
requests.get(url)
# ok: tayar-python-timeout
requests.get(url, timeout=5)

# ruleid: tayar-python-weak-hash
hashlib.md5(data)
# ok: tayar-python-weak-hash
hashlib.sha256(data)

# ruleid: tayar-python-unsafe-yaml
yaml.load(data, Loader=yaml.Loader)
# ok: tayar-python-unsafe-yaml
yaml.safe_load(data)

# ruleid: tayar-python-bare-except
try:
    run()
except:
    pass
# ok: tayar-python-bare-except
try:
    run()
except ValueError:
    recover()

# ruleid: tayar-python-debug
FastAPI(debug=True)
# ok: tayar-python-debug
FastAPI(debug=False)

# ruleid: tayar-python-backend-boundary
firestore.Client(project="test")
# ok: tayar-python-backend-boundary
get_firestore_client()
