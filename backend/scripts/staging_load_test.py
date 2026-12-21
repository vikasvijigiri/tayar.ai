"""Low-impact staging-only API load test. Never targets production or writes data."""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

MAX_WORKERS = 20
REQUEST_INTERVAL_SECONDS = 0.25
ENDPOINTS = (("/health", 200), ("/v1/config", 200))
PRODUCTION_HOSTS = {"api.tayar.ai", "app.tayar.ai", "tayar.ai", "www.tayar.ai", "tayar-ai-api.onrender.com"}
@dataclass(frozen=True)
class Phase:
    name: str
    workers: int
    duration_seconds: int
PROFILES = {
    "smoke": (Phase("smoke", 2, 10),),
    "ramp": (Phase("ramp-2", 2, 20), Phase("ramp-5", 5, 30), Phase("ramp-10", 10, 30)),
    "spike": (Phase("spike-20", 20, 15),),
    "soak": (Phase("soak-10", 10, 120),),
    "release": (Phase("ramp-2", 2, 20), Phase("ramp-5", 5, 30), Phase("ramp-10", 10, 30), Phase("spike-20", 20, 15), Phase("soak-10", 10, 120)),
}
def validate_staging_url(value: str) -> str:
    parsed = urlsplit(value.strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    labels = host.split(".") if host else []
    if parsed.scheme != "https" or not host or parsed.username or parsed.password:
        raise ValueError("STAGING_API_BASE_URL must be HTTPS and contain no embedded credentials.")
    if parsed.query or parsed.fragment or parsed.path not in ("", "/") or parsed.port not in (None, 443):
        raise ValueError("STAGING_API_BASE_URL must be an HTTPS origin on the default port.")
    if host in PRODUCTION_HOSTS:
        raise ValueError("Production hosts are explicitly blocked.")
    if host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local and internal hostnames are not valid staging targets.")
    staging_tokens = {"staging", "preview", "test", "qa"}
    if not any(staging_tokens.intersection(label.split("-")) for label in labels):
        raise ValueError("Target hostname must contain a distinct staging, preview, test or qa label.")
    return value.strip().rstrip("/")


def validate_staging_target(value: str, approved_url: str, revision: str) -> str:
    target = validate_staging_url(value)
    if not approved_url or target != validate_staging_url(approved_url):
        raise ValueError("Exact approved QA origin required.")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Exact immutable candidate SHA required.")
    return target


async def verify_staging_identity(client: httpx.AsyncClient, base_url: str, revision: str) -> None:
    response = await client.get(f"{base_url}/health/identity")
    if response.status_code != 200 or response.json() != {"environment": "staging", "revision": revision}:
        raise RuntimeError("Staging identity or revision mismatch; refusing load.")
def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered)-1, max(0, int((len(ordered)-1)*fraction + 0.999999)))
    return ordered[index]
async def run_phase(client: httpx.AsyncClient, base_url: str, phase: Phase) -> dict:
    latencies, failures, statuses = [], [], {}
    attempts = 0
    failed_requests = 0
    deadline = time.monotonic() + phase.duration_seconds
    async def worker(worker_id: int) -> None:
        nonlocal attempts, failed_requests
        index = worker_id
        while time.monotonic() < deadline:
            path, expected = ENDPOINTS[index % len(ENDPOINTS)]
            started = time.perf_counter()
            attempts += 1
            request_failures = []
            try:
                response = await client.get(f"{base_url}{path}")
                latencies.append(time.perf_counter()-started)
                statuses[str(response.status_code)] = statuses.get(str(response.status_code), 0)+1
                if response.status_code != expected:
                    request_failures.append(f"{path}: HTTP {response.status_code}")
                if not response.headers.get("X-Request-ID"):
                    request_failures.append(f"{path}: missing X-Request-ID")
                if path == "/v1/config" and not response.headers.get("Cache-Control", "").startswith("public"):
                    request_failures.append("/v1/config: unsafe cache policy")
            except httpx.HTTPError as exc:
                request_failures.append(f"{path}: {type(exc).__name__}")
            if request_failures:
                failed_requests += 1
                failures.extend(request_failures)
            index += 1
            await asyncio.sleep(REQUEST_INTERVAL_SECONDS)
    await asyncio.gather(*(worker(i) for i in range(phase.workers)))
    return {
        "phase": phase.name, "workers": phase.workers, "duration_seconds": phase.duration_seconds,
        "requests": attempts, "status_counts": statuses, "error_count": failed_requests,
        "error_rate": round(failed_requests/max(1,attempts),4),
        "latency_ms": {
            "p50": round(percentile(latencies,.50)*1000,2),
            "p95": round(percentile(latencies,.95)*1000,2),
            "p99": round(percentile(latencies,.99)*1000,2),
            "max": round(max(latencies,default=0)*1000,2),
        },
        "sample_failures": failures[:10],
    }
async def main() -> int:
    expected_sha = os.environ.get("STAGING_EXPECTED_SHA", "")
    base_url = validate_staging_target(os.environ.get("STAGING_API_BASE_URL", ""),
                                       os.environ.get("QA_APPROVED_API_BASE_URL", ""), expected_sha)
    profile_name = os.environ.get("LOAD_PROFILE", "smoke")
    if profile_name not in PROFILES:
        raise ValueError("Invalid LOAD_PROFILE; choose smoke, ramp, spike, soak or release.")
    p95_limit = float(os.environ.get("STAGING_LOAD_P95_LIMIT_MS", "2000"))
    max_error_rate = float(os.environ.get("STAGING_LOAD_MAX_ERROR_RATE", "0.01"))
    report = {
        "target_host": urlsplit(base_url).hostname, "revision": expected_sha, "profile": profile_name,
        "method_policy": "GET only; no authenticated routes; no writes; no metrics endpoint",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()), "phases": [],
    }
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10,connect=5),
        limits=httpx.Limits(max_connections=MAX_WORKERS,max_keepalive_connections=MAX_WORKERS),
        follow_redirects=False,
    ) as client:
        for phase in PROFILES[profile_name]:
            await verify_staging_identity(client, base_url, expected_sha)
            result = await run_phase(client,base_url,phase)
            report["phases"].append(result)
            print("{}: requests={} p95={}ms errors={:.2%}".format(
                phase.name,result["requests"],result["latency_ms"]["p95"],result["error_rate"]))
        await verify_staging_identity(client, base_url, expected_sha)
    output = Path(os.environ.get("STAGING_LOAD_REPORT","qa-artifacts/staging-load-report.json"))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    failed = any(p["latency_ms"]["p95"] > p95_limit or p["error_rate"] > max_error_rate for p in report["phases"])
    print("Report: {}; thresholds p95<={}ms, errors<={:.2%}; result={}".format(
        output,p95_limit,max_error_rate,"FAIL" if failed else "PASS"))
    return 1 if failed else 0
if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
