# Live API performance baseline — 2026-12-16

## Environment

- Service: `https://tayar-ai-api.onrender.com`
- Backend: Render free-tier service
- Backend data path: Firebase/Firestore
- Probe: 20 concurrent requests per endpoint from the development workstation
- Measurement: end-to-end HTTPS elapsed time, including platform scheduling and network

## Results

| Endpoint | Statuses | Minimum | p50 | p95 | Interpretation |
|---|---:|---:|---:|---:|---|
| `/health` | 200 | ~14.9 s | ~15.6 s | ~16.2 s | Very high free-tier/platform wake-up latency |
| `/v1/questions?exam_id=rrb_ntpc&limit=1&offset=0` | 200 | ~5.2 s | ~6.6 s | ~7.5 s | Correct content, but too slow for a high-quality learner experience |

These timings are a baseline, not an SLA. They include public-internet and
free-tier scheduling effects and should be repeated after the service is warm,
after deployment, and from a second region/device before making capacity
decisions.

## P1 actions

1. Add a warm-up/synthetic probe during the release observation window.
2. Capture application-level timing separately from network/platform timing.
3. Record cache hit/miss counters for question pages, counts, individual
   questions, and AI hints.
4. Repeat the probe at warm, cold, and post-deploy intervals.
5. Compare free-tier behavior against the provisional target of warm non-AI
   p95 <=500 ms; do not claim the target is met from this baseline.
6. If latency remains unacceptable, evaluate an always-on or geographically
   closer hosting option only after cost approval; do not silently introduce
   paid infrastructure.

## Release impact

The API is functionally healthy and returns correct, non-leaking question data,
but the observed cold/free-tier latency is a P1 production-readiness risk.
Production release requires an explicit owner decision about whether the free
tier is acceptable for the first release or whether deployment configuration
must change.
