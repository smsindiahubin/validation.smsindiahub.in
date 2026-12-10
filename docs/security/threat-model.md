# Validation.SMSIndiaHub.in --- Threat Model & Security Architecture Review

**Target:** Unified Enterprise OTP Authentication & Verification SaaS  
**Brand:** SMSIndiaHub (`https://validation.smsindiahub.in`)  
**Parent:** Cloud Wireless Technologies (I) Pvt. Ltd.  
**Standard:** OWASP Top 10 API Security (2023) / NIST SP 800-63B / TRAI DLT Mandates  
**Status:** Production Baseline (Multi-Channel + 7 Email Providers)  

---

## 1. Asset Classification & Sensitivity Matrix

| Asset | Classification | Storage Protection | In-Transit Protection | Retention Policy |
| :--- | :--- | :--- | :--- | :--- |
| **Plaintext OTP Code** | Ephemeral Secret | **NEVER STORED** (Keyed HMAC-SHA256 only) | TLS 1.3 only | 0s (Discarded immediately after dispatch) |
| **HMAC Digest** | Sensitive | Encrypted at Rest (PostgreSQL AES-256) | TLS 1.3 | Max 15 mins (Purged at 90 days if verified) |
| **API Keys & Demo Keys** | Critical Secret | SHA-256 digest (`ApiKey`); AES-256-GCM (`ApiDemoConfiguration`) | TLS 1.3 | Active until rotated/revoked |
| **Provider Secrets (SMS/WA/Voice/7 Email Gateways)** | Critical Secret | AES-256-GCM envelope encryption via `OTP_ENCRYPTION_KEY` (masked in UI) | TLS 1.3 | Active until updated/rotated |
| **Prepaid Wallet Ledgers** | Financial Record | Append-only PostgreSQL tables + Constraints | TLS 1.3 | **Permanent (Legal retention requirement)** |
| **Audit Logs** | Compliance Evidence | Immutable PostgreSQL tables | TLS 1.3 | **Permanent (Legal retention requirement)** |
| **Customer Phone Numbers** | PII / Telecom Target | Masked in logs and API exports (`+9198****3210`) | TLS 1.3 | 90 days operational |

---

## 2. Threat Actors & Attack Surface

1. **Malicious External Actors / Botnets:**
   - *Attack Vectors:* Credential stuffing, brute-force OTP guessing, SMS toll fraud / telephony pumping, DDoS on public verification endpoints.
   - *Mitigations:*
     - Max 3–5 verification attempts before atomic row-level lockout (`OTP_LOCKED`).
     - Constant-time HMAC comparison (`hmac.compare_digest`) preventing timing attacks.
     - Strict rate limits and 60-second recipient cooldown preventing toll fraud.
     - Ephemeral TTL countdown starting strictly upon provider acceptance.

2. **Rogue Reseller or Customer (Tenant Impersonation / IDOR):**
   - *Attack Vectors:* BOLA/IDOR by tampering with tenant IDs, application IDs, or query parameters to inspect competitor OTPs, wallet balances, or DLT templates.
   - *Mitigations:*
     - Server-side tenant resolution (`resolve_tenant(request)`).
     - Client-supplied tenant IDs or application IDs are never trusted or bound.
     - Nested resellers strictly prohibited at model and view layer.

3. **Compromised Telecom Provider / Webhook Impersonation:**
   - *Attack Vectors:* Injected fake delivery acknowledgments, replay attacks on callback endpoints.
   - *Mitigations:*
     - Webhook shared-secret validation (`WEBHOOK_REQUIRE_SECRET=True` in production).
     - Replay protection via provider reference deduplication (`provider_reference_id` / inbound event tracking).
     - Strict SSRF defenses: external WhatsApp URL allowlisting (`omni.smsindiahub.in`, `graph.facebook.com`) and Custom SMTP host validation (`validate_safe_external_hostname`) blocking `localhost`, loopback, private, link-local, metadata (`169.254.169.254`), and reserved IP targets.
     - HTML escaping and CR/LF header sanitization across all 7 Email OTP providers (`EmailProviderAdapter`).
     - Redis-backed login brute-force lockout (`5` failures → `30-min` lock) and forgot-password rate limiting.

---

## 3. STRIDE Threat Analysis Matrix

| Threat Category | Potential Vector | Platform Defense Invariant | Verified By |
| :--- | :--- | :--- | :--- |
| **Spoofing** | Fake API requests using stolen prefix | Cryptographic SHA-256 digest lookup + secret verification; IP allowlisting | `TestApiKeyAuthenticationAndLifecycle` |
| **Tampering** | Modifying wallet balances or transaction rows | Append-only ledger `WalletTransaction`; DB `CHECK (balance_paise >= reserved_paise >= 0)` | `TestWalletAndPricing` |
| **Repudiation** | Denying an administrative action or recharge | Immutable `audit.AuditLog` recording actor email, role, IP, and timestamp | `CommercialSprint5Tests.test_audit_logging` |
| **Information Disclosure** | Leakage of plaintext OTP or API keys | Keyed HMAC-SHA256 digests; unmasking prohibited in APIs, exports, and traces | `test_support_traceability_redacts_secrets` |
| **Denial of Service** | Unbounded concurrent OTP requests | Two-phase balance reservation (`SELECT FOR UPDATE`); recipient cooldown (HTTP 429) | `test_concurrent_reservations_cannot_overspend` |
| **Elevation of Privilege** | Reseller attempting to administer other resellers | Super Admin authorization checks; backend queryset filtering | `TestTenancyInvariants.test_nested_reseller_is_strictly_prohibited` |

---

## 4. OWASP API Security Top 10 Coverage

1. **API1:2023 Broken Object Level Authorization (BOLA / IDOR):**
   - All models (`OtpRequest`, `Wallet`, `DltTemplate`, `ApiKey`, `AuditLog`) are filtered by server-resolved `tenant_id`. Cross-tenant queries return HTTP 404.
2. **API2:2023 Broken Authentication:**
   - API keys use high-entropy random generation (`secrets.token_urlsafe(32)`), stored as cryptographic hashes.
3. **API3:2023 Broken Object Property Level Authorization:**
   - DRF serializers enforce strict field allowlists with read-only protection on status, balance, and created_at.
4. **API4:2023 Unrestricted Resource Consumption:**
   - Enforced rate limiting, bounded pagination (max 1000 rows), and mandatory prepaid reservation.
5. **API5:2023 Broken Function Level Authorization:**
   - Super Admin endpoints (`/api/v1/audit/retention/purge/`, `/api/v1/admin/customers/demo-*`, recharge approvals) strictly require `is_super_admin` (`IsRootAdminOrSuperAdmin`).
6. **API8:2023 Security Misconfiguration:**
   - CORS strictly configured; debug mode disabled in production; security headers enabled.
7. **API9:2023 Improper Inventory Management:**
   - OpenAPI 3.0 schema generation (`drf-spectacular`) maintains versioned contracts.
