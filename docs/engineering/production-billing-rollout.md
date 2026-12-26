# Production billing and identity rollout

Decision: Google Play Billing for the Play distribution, Razorpay for direct APK/web. Do not expose Razorpay links or checkout in a Play build unless an eligible alternative-billing programme is separately approved and implemented. Monthly INR 99 (9900 paise), annual INR 799 (79900 paise). Do not accept prices or provider plan IDs from clients; fetch and verify merchant-side plan definitions and show actual provider pricing at checkout.

## Current implementation boundary

- Play: product catalog, authoritative Publisher receipt validation with account HMAC, receipt ownership journal, acknowledgment transport and reconciliation policy. No client checkout or paid entitlement writer is enabled.
- Razorpay: raw-byte HMAC-SHA256 signature validation and durable inbox. The inbox atomically deduplicates event ID and signed-body digest in separate merchant/mode scopes. It does not grant entitlements. No public webhook route, checkout creation API, reconciliation worker or paid entitlement writer is enabled.
- Both: retries are bounded and restricted to confirmed-aborted Firestore transactions. Unknown commit outcomes are not blindly retried.
- Sandbox-only, disabled-by-default checkout reservation: active Firebase identity and stable idempotency key are bound atomically to the server-owned product and distribution channel (Play or Razorpay). No provider calls, checkout route, payment/entitlement writes, verified merchant plan binding or live-mode support. Ambiguous reservation commits are surfaced; repeating the same key reconciles the reservation.
- Native persistence: follow the authenticated emulator restart and explicit sign-out acceptance tests. The production API smoke separately validates hosted bearer auth on an isolated synthetic user.

## Account-owner provisioning

1. Google Play Console: create or reuse the developer account and app package ai.tayar.adaptive, configure the two subscription products and base plans, link least-privilege Publisher API identity, and provision test track/license tester.
2. Razorpay Dashboard: complete merchant activation and settlement verification; create immutable test-mode monthly/yearly plans with INR pricing above. Later create separate live plans with the same verified definitions. Use distinct API credentials and webhook secrets for each mode; choose a randomly generated high-entropy webhook secret of at least 32 bytes. Never use production customer data as test data.
3. Keep secrets in protected infrastructure secret storage only. No Git commits, chat messages, workflow inputs, client bundle, query parameters, or logs. Restrict mutation access and audit changes.

## Required before enabling either checkout

- Implement authenticated server-side checkout intent and durable owner/provider/plan/channel binding. A unique idempotency key is consumed atomically; repeated identical requests return the same intent and conflicting requests fail. Never assume a provider accepts an undocumented idempotency header. For an ambiguous create response, retain a pending intent and reconcile before any repeat provider create.
- Wire a signed, bounded-body webhook receiver only when a durable reconciliation worker is in place. Verify signatures before parsing; return success only after inbox persistence. Inbox entries are notifications, not access decisions. Protect worker claims with renewable leases and audit state transitions. Independently verify current subscription/payment/refund/dispute status from provider APIs. Never trust checkout callbacks or event arrival ordering.
- Atomically fulfill one paid period once per provider transaction, bound to its active Firebase user. Acknowledge Play initial purchases only after durable fulfillment, then confirm acknowledgment. Support renewals, recovery, expiry, cancellation, refunds and disputes; stale or terminal events must not restore revoked access.
- Enforce entitlement server-side on premium endpoints; show consistent status, cancellation instructions, receipts and recoverable errors on the client. Protect against users simultaneously purchasing the same access on both channels; require explicit confirmation of any overlap.
- Test sandbox: successful purchase, failure/abandonment, duplicate concurrent deliveries, altered signature, wrong merchant, wrong account/plan/amount, replay, out-of-order events, ambiguous provider response, renewal, downgrade/expiry, refund, worker crash, repeated reconciliation, sign-out/in and device restart. No production test charges without explicit amount/account authorization.
- Enable live configuration only after sandbox acceptance and verified deployment of the exact main commit, then perform a controlled approved production purchase/restore/refund lifecycle as applicable. Keep a kill switch for new checkout without breaking existing paid entitlements. Monitor pending queue age, provider errors, duplicate conflicts, reconciliation and acknowledgment lag without emitting identifiers/tokens.

## Identity and signing

See [production synthetic Firebase auth smoke](production-auth-smoke.md). The owner creates a dedicated empty production account in Firebase Authentication, provisions the short-lived ID token in a main-only GitHub environment, runs the manual workflow, and deletes the secret. This does not substitute for a real-device signed release restart test.

Run the existing Android signing bootstrap from a trusted owner-controlled computer with GitHub CLI authentication and an encrypted private durable backup. Never create a replacement signing key to retry a partial setup; recover the original. Dispatch the main production APK workflow and verify the actual certificate fingerprint and signing persistence before releasing.

## Provider references

- https://support.google.com/googleplay/android-developer/answer/9858738
- https://developer.android.com/google/play/billing/integrate
- https://razorpay.com/docs/webhooks
