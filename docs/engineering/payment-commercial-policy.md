# Payment commercial policy

Owner confirmed INR 99 monthly, INR 799 annually, individual course purchases,
and proprietary licensing. No open-source license is authorized.

Product identifiers in billing_catalog.py are proposed internal identifiers,
not verified Play Console products. Course prices and course SKU mappings
remain unset. Do not accept arbitrary client prices or grant access based on
client purchase callbacks. Play localized prices are authoritative at checkout.

Production purchase launch remains disabled. No Google Play developer account
is configured. Receipt verification, acknowledgment, token custody, authenticated
notifications, reconciliation, entitlement enforcement and native checkout must
be integrated and verified before launch.

The reconciliation policy requires an explicitly trusted product allowlist. These helpers and mocked tests are not provider acceptance, a checkout activation, or an entitlement integration.
