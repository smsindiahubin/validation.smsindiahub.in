# Validation.SMSIndiaHub.in --- Project Implementation Plan

**Product:** Unified OTP Authentication & Verification Platform\
**Company:** Cloud Wireless Technologies (I) Pvt. Ltd. \| **Brand:**
SMSIndiaHub\
**Domain:** `validation.smsindiahub.in`\
**Basis:** Uploaded PRD and the 15 business decisions confirmed by the
product owner.

## 1. Product objective

Build a multi-tenant SaaS platform for businesses and resellers to
generate, deliver, and verify OTPs through SMS, WhatsApp, Voice, Email,
and Missed Call Verification. The three account levels are Super Admin,
Reseller, and Customer. The platform owns OTP generation and
verification and provides a common wallet, billing, API, reporting, and
provider-management foundation.

## 2. Confirmed decisions and implementation impact

  -------------------------------------------------------------------------
  Decision                  Agreed direction        Implementation
  ------------------------- ----------------------- -----------------------
  OTP                       Platform manages both   Central OTP engine is
  generation/verification                           authoritative

  Customer OTP logic        Customer can configure  Safe policy
                            logic                   configuration only; no
                                                    arbitrary customer code
                                                    execution

  Recharge                  Manual only             Customer request →
                                                    admin verification →
                                                    approval → ledger
                                                    credit

  Reseller hierarchy        No nested resellers     Only Super Admin
                                                    creates resellers

  Reseller pricing          Full control of         Enforce ownership,
                            customer selling price  preserve price
                                                    snapshots; decide
                                                    below-cost policy

  Templates                 Customer configurable   Validate
                                                    provider/channel
                                                    requirements and
                                                    approvals

  Channel fallback          Yes                     Policy-driven fallback
                                                    orchestrator

  Same OTP on fallback      Customer option         `reuse_same_otp` or
                                                    `generate_new_otp`
                                                    policy

  Billing                   Submission rule only    Bill on
                                                    provider-confirmed
                                                    acceptance; define each
                                                    accepted fallback/retry
                                                    as a separate billable
                                                    submission unless
                                                    business approves
                                                    otherwise

  Applications              One defined application One application per
                                                    customer in MVP

  Sandbox                   Not mandatory           Internal staging and
                                                    provider mocks; no
                                                    public sandbox launch
                                                    dependency

  White label               Basic                   Logo, company name,
                                                    colors, login/dashboard
                                                    and notification
                                                    branding

  Customer sub-users        No                      Excluded from MVP

  Logs                      3 months                90-day operational log
                                                    retention;
                                                    financial/audit records
                                                    have separate retention

  Payment gateway           None                    No online payment
                                                    gateway
  -------------------------------------------------------------------------

### Decisions to finalize before implementing billing

1.  **Below-cost reseller prices:** Recommended default is to prevent
    selling below purchase price unless Super Admin explicitly enables
    it.
2.  **Fallback billing:** Recommended interpretation: each distinct
    provider-accepted submission is billable. Definitive provider
    rejection is not. An ambiguous timeout is reconciled before retry or
    final billing.
3.  **API keys:** One application per customer is confirmed. Recommended
    implementation is multiple independently revocable credentials scoped
    to that single application, allowing safe rotation without downtime.
    Confirm whether overlapping active keys are permitted and whether
    keys need environment labels.
4.  **Custom OTP logic:** Safe policy configuration is consistent with
    platform-managed OTP. Customer-owned OTP generation/verification
    callbacks would be a separate mode and require a new
    security/business decision.

## 3. Scope

### First technical vertical slice

The first end-to-end engineering milestone proves that one enabled customer can securely request, receive, and verify an SMS OTP through a mock provider and then a real provider. It is not, by itself, the complete commercial MVP.

- Identity, authentication, role enforcement, tenant isolation, and one application per customer.
- API credential authentication and lifecycle.
- Central OTP lifecycle and safe policy configuration.
- One SMS provider adapter, delivery attempts, callbacks where supported, and reconciliation.
- Wallet reservation and submission-billing mechanics, tested with controlled test funds.
- Request status lookup, correlation IDs, safe operational logs, and automated tests.

### Commercial MVP / core release

Before accepting real paid customer traffic, the commercial MVP must additionally include:

- Super Admin, Reseller, and Customer account operations and required role permissions.
- Customer/reseller ownership and tenant isolation, including reseller customer management.
- One application per customer; multiple credentials for that application only if the approved key-rotation policy permits them.
- Wallet ledger, atomic reservations, manual recharge requests, independent admin verification, approval/rejection, and audit trail.
- Platform/reseller/customer pricing, price snapshots, and approved below-cost pricing policy.
- SMS provider integration as the first production channel.
- Provider adapter contract, delivery-attempt records, callback verification, and reconciliation.
- Submission-based billing and financial reconciliation.
- Minimum operational customer, reseller, and admin screens needed to operate the service.
- Customer-configurable SMS templates subject to provider/channel approval.
- API logs, usage reports, API documentation, request-status lookup, and a safe API test console.
- Basic white-label branding if required for the first reseller launch.
- 90-day operational log retention with separate financial, security, and legal retention policies.

### Subsequent releases

-   WhatsApp, Voice, Email and Missed Call integrations
-   Automated channel fallback and configurable OTP reuse/regeneration
-   Provider failover/routing
-   Advanced reporting/export
-   Support tickets, custom reseller domains, webhooks and advanced
    fraud detection

### Explicitly not MVP

Online payment gateway, nested resellers, customer sub-users, multiple
applications, arbitrary customer scripts, public sandbox as a launch
blocker, and microservices.

## 4. Recommended architecture

Start with a **modular monolith**. Use one Django codebase with
domain-separated apps and separately scalable API and worker processes.

``` text
Next.js + TypeScript
        |
     HTTPS
        |
Django REST Framework API
        |
Authentication / RBAC / Tenant Scope
        |
Accounts | OTP | Wallet | Billing | Pricing | Resellers | Reporting
        |                       |
        +------ PostgreSQL -----+  (source of truth)
                     |
             Transactional Outbox
                     |
                 RabbitMQ
                     |
                Celery Workers
                     |
              Provider Adapters
       SMS / WhatsApp / Voice / Email / Missed Call

Redis: cache, rate limits, short-lived state and coordination.
```

-   PostgreSQL is authoritative for business and financial state.
-   Redis is not the financial ledger and not the sole durable task
    queue.
-   RabbitMQ + Celery handles asynchronous delivery, retries, callbacks
    and reconciliation.
-   Use a transactional outbox to avoid committing a DB record without
    publishing its corresponding job.
-   OTP engine is independent of channel/provider.
-   Integrate each provider through a stable adapter interface.
-   Do not split into microservices until measured scaling or team needs
    justify it.

## 5. Repository layout

``` text
validation-smsindiahub/
├── frontend/
│   └── src/{app,components,features, hooks,lib,services,types,tests}/
├── backend/
│   ├── config/
│   ├── apps/{accounts,tenants,authentication,api_keys,applications,otp,
│   │         delivery,providers,templates,wallet,billing,pricing,
│   │         resellers,reporting,notifications,audit}/
│   ├── common/
│   └── tests/
├── infrastructure/{docker,nginx,monitoring}/
├── docs/{architecture,database,api,security,operations}/
├── .github/workflows/
├── docker-compose.yml
├── .env.example
└── README.md
```

Create modules incrementally. Do not scaffold every possible module,
model, endpoint, and screen in one pass.

## 6. Implementation phases and exit criteria

### Phase 0 --- Discovery and engineering foundation

-   Review PRD and decision register.
-   Finalize billing edge cases, below-cost pricing, and API-key count.
-   Define role/permission matrix, tenant ownership, state machines and
    reviewed ERD.
-   Define data classification, retention matrix, deletion/archival rules,
    backup policy, RPO/RTO, and restore-test plan.
-   Define API conventions, error contract, idempotency semantics and
    OpenAPI baseline.
-   Define database access patterns for high-volume endpoints and create
    an initial index register; validate important query plans with
    representative data as models are implemented.
-   Define workload units separately: API ingress RPS, OTP send acceptance
    RPS, OTP verification RPS, provider TPS, callback rate, wallet
    transaction rate, and worker completion throughput.
-   Set up monorepo, Docker Compose, PostgreSQL, Redis, RabbitMQ,
    Celery, CI, formatting, linting and tests.
-   Document secrets, environments, backup, deployment, monitoring and
    incident-response approach.

**Exit:** Architecture, tenant boundaries, wallet invariants, OTP
lifecycle, retention, recovery objectives, API contracts, and initial
capacity test definitions are documented; local environment and CI work.

### Phase 1 --- Identity, tenancy and access control

-   Create custom Django user model before first migration.
-   Implement Super Admin, Reseller and Customer roles.
-   Implement profiles, account statuses, tenant ownership and
    server-side authorization.
-   Implement authentication, password reset, session/token lifecycle
    and suspension.
-   Create one application per customer.
-   Implement API credentials: secure random generation, one-time
    display, hashed storage, rotation, revocation and optional IP rules.
-   Audit privileged actions.

**Exit:** Cross-customer/reseller access tests fail safely; suspended
accounts and revoked keys cannot use protected APIs.

### Phase 2 --- Wallet, manual recharge and pricing

-   Implement wallet and immutable append-only ledger.
-   Implement manual recharge request, independent payment verification,
    admin approval/rejection with mandatory reason, and audit trail.
-   Implement atomic reserve/capture/release and compensating entries.
-   Implement platform, reseller purchase, and customer selling prices.
-   Snapshot applied prices and provider costs on every billable
    transaction.
-   Add idempotency, reconciliation, wallet history, and a periodic
    ledger-to-balance consistency check.
-   Define whether a displayed balance is a transactionally maintained
    projection; the ledger remains the financial record.

**Exit:** Concurrent sends cannot overspend; duplicate approvals cannot
credit twice; every balance mutation has a corresponding ledger entry;
reservations reach a valid terminal/reconciliation state; manual recharge
is auditable; and automated reconciliation detects injected discrepancies.

### Phase 3 --- OTP engine and first SMS integration

-   Generate OTP using a cryptographically secure generator.
-   Store keyed HMAC/digest, never plaintext.
-   Implement expiry, single use, attempts, cooldowns, rate limits and
    idempotency.
-   Define OTP state transitions and provider adapter interface.
-   Define OTP validity start explicitly: recommended policy is to start
    the customer-visible TTL when the provider confirms submission
    acceptance (or the documented equivalent for that provider), not
    while the request waits in the internal queue.
-   Enforce a maximum queue age before provider submission. If the
    request exceeds that limit, do not send a stale OTP; expire/cancel
    it safely and reconcile any wallet reservation.
-   Persist the policy snapshot and the timestamps needed to explain
    generated, queued, submitted, accepted, delivered, and expired states.
-   Integrate one SMS provider.
-   Implement delivery attempts, provider callbacks and reconciliation.
-   Implement wallet reservation and submission billing.
-   Publish API docs and internal provider mocks.

Suggested initial endpoints:

- `POST /api/v1/otp/send/`
- `POST /api/v1/otp/verify/`
- `POST /api/v1/otp/resend/` (only if resend semantics, billing, and
  idempotency are explicitly defined)
- `GET /api/v1/otp/requests/{request_id}/` — required before live
  production traffic so clients can resolve timeouts and ambiguous
  provider outcomes without blindly sending again.

Example request:

``` json
{
  "application_id": "app_public_id",
  "recipient": "919XXXXXXXXX",
  "channel": "sms",
  "template_id": "template_public_id",
  "reference_id": "customer_reference",
  "idempotency_key": "client-generated-unique-value"
}
```

The server derives customer, tenant, permissions and price from
authenticated records. Never trust client-supplied price or provider
credentials.

**Exit:** One customer can send and verify via SMS; no OTP is logged;
duplicate requests cannot create duplicate billable sends;
wallet/provider states reconcile.

### Phase 4 --- Dashboards

-   Customer: profile, API keys, OTP policies, templates, wallet, logs
    and usage.
-   Reseller: customer management, pricing, wallet/usage and branding.
-   Super Admin: accounts, services, providers, pricing, recharge
    approvals, reports and audit.
-   Add pagination, filters, export and accessible loading/error/empty
    states.

**Exit:** UI permissions match API permissions; server remains
authoritative.

### Phase 5 --- Additional channels

Integrate Email, WhatsApp, Voice and Missed Call one at a time. Verify
each provider's onboarding, callbacks, pricing, regional rules, template
approval and delivery semantics. Missed Call is event-based
verification, not conventional message delivery; model it separately
behind a common verification result contract.

**Exit:** Each channel can be independently enabled/disabled; one
provider outage does not break other channels.

### Phase 6 --- Fallback and basic white label

-   Add customer channel priority and fallback eligibility.
-   Support same-OTP reuse or new-OTP policy.
-   Reconcile ambiguous provider outcomes before retry.
-   Store every attempt separately.
-   Add logo, company name, colors and notification branding.

**Exit:** No uncontrolled fallback loops or unintended multiple valid
OTPs; every accepted submission is charged once.

### Phase 7 --- Production readiness

-   Security/threat review and tenant-isolation tests.
-   OTP brute-force, replay, rate-limit and idempotency tests.
-   Wallet concurrency and reconciliation tests.
-   Simulate provider timeout, duplicate callback, queue outage and
    worker crash.
-   Load test; configure monitoring, alerts, backups and restore tests.
-   Configure TLS, secrets, WAF, deployment rollback and runbooks.
-   Review applicable telecom/DLT, WhatsApp, privacy and provider
    requirements with qualified compliance/legal advisors.

**Exit:** No unresolved critical/high security findings; restore and
rollback are tested; billing reconciliation passes; operational alerts
work.

## 7. Initial domain model inventory

  -----------------------------------------------------------------------
  Domain                              Candidate entities
  ----------------------------------- -----------------------------------
  Identity                            User, Role, CustomerProfile,
                                      ResellerProfile

  Tenancy                             Tenant, TenantSettings,
                                      TenantBranding

  API access                          CustomerApplication, ApiCredential,
                                      ApiIpRule

  OTP                                 OtpRequest, OtpPolicy,
                                      OtpVerificationAttempt

  Delivery                            DeliveryAttempt, DeliveryProvider,
                                      ProviderCallback, ProviderRoute

  Templates                           MessageTemplate, TemplateVersion

  Wallet                              Wallet, WalletLedgerEntry,
                                      WalletReservation

  Recharge                            RechargeRequest, RechargeApproval

  Pricing                             ServicePrice, PricingVersion,
                                      AppliedPriceSnapshot

  Operations                          ApiRequestLog, AuditLog,
                                      Notification
  -----------------------------------------------------------------------

Use database constraints, not just application checks. Use opaque public
IDs, UTC timestamps, and integer paise or fixed-precision decimals for
money---never floating point. Ledger records are append-only; correct
mistakes with compensating entries.

For every high-volume query, document tenant scope, filters, joins, sort
order, pagination, expected cardinality, and read/write frequency. Add
indexes only for measured access patterns. Review B-tree/composite,
unique, partial, and specialized PostgreSQL indexes as appropriate;
validate material query plans with `EXPLAIN` and safe, representative
`EXPLAIN (ANALYZE, BUFFERS)` runs. Do not add every possible index:
indexes consume storage and increase write cost. Include the index
register and query-plan review in the schema/migration review gate.

## 8. Critical workflows

### Send OTP

1.  Authenticate API credential and resolve its customer/application.
2.  Check account, service, policy, template, recipient and request
    limits.
3.  Resolve price server-side and reserve wallet funds atomically.
4.  Generate OTP and store keyed digest/expiry.
5.  Commit OTP request and outbox event in one DB transaction.
6.  Worker submits through provider adapter.
7.  Persist attempt and provider response.
8.  Capture once on confirmed acceptance; release on definitive
    rejection.
9.  Keep ambiguous outcome pending reconciliation.
10. Return request/transaction IDs, never OTP.

### Verify OTP

1.  Authenticate and resolve request ownership.
2.  Lock or safely transition the OTP record.
3.  Check expiry, prior use and remaining attempts.
4.  Compare against keyed digest using constant-time comparison.
5.  Atomically mark verified and invalidate on success.
6.  Increment attempts atomically on failure.
7.  Never log supplied OTP.

### Manual recharge

Customer submits amount and UTR/reference → pending request → admin
independently verifies payment → approve/reject with reason → exactly
one ledger credit on approval → notification and audit event. A receipt
upload alone is not proof of settled funds.

### Submission billing and fallback

-   Provider-confirmed accepted submission is the billing event, using
    provider-specific documented semantics.
-   Later delivery failure does not automatically reverse a submission
    charge.
-   Definitive rejection is not charged.
-   Under the recommended interpretation, an accepted fallback
    submission is separately billable.
-   Unknown timeout is not rejection; reconcile before final action.
-   Keep provider cost, customer charge and reseller margin as separate
    transaction facts.

## 9. QA and release management

Required tests: unit, API, permissions/tenant isolation, database
constraints, concurrency, idempotency, provider contract, frontend, E2E,
load and security tests. Test failures, duplicates, timeouts, retries,
concurrent actions and revoked credentials---not only happy paths.

Every task should include requirement/acceptance criteria, data
migration, permission scope, API contract, implementation, tests,
observability, documentation, security review and deployment notes.

PR gates: - Tests, lint and type checks pass. - Migrations reviewed. -
No secrets committed. - Tenant authorization tested. - API contract
documented. - No unrelated refactor or duplicate implementation.

Do not promise a calendar duration until team size, provider onboarding
and compliance scope are known. Estimate after Phase 0.

## 10. First engineering sprint

1.  Create monorepo and Docker Compose.
2.  Scaffold Next.js/TypeScript and Django/DRF.
3.  Configure PostgreSQL, Redis, RabbitMQ, Celery and health checks.
4.  Create custom user model and initial migration.
5.  Implement roles and tenant ownership.
6.  Implement authentication and server-side permission enforcement.
7.  Add CI, tests, lint, formatting and type checks.
8.  Record architecture/security decisions.

Do not start with dashboard polish or all five provider integrations.
Establish identity, tenant isolation and financial invariants first.



# Customer API Error Code Catalogue

This catalogue is the initial public contract for customer-facing API errors. The implementation must map only relevant codes to each endpoint and keep the OpenAPI documentation and tests synchronized.

## Standard response envelope

```json
{
  "status": "error",
  "error": {
    "code": "INSUFFICIENT_BALANCE",
    "message": "Your wallet does not have enough available balance.",
    "details": {
      "required_amount": "0.20",
      "available_amount": "0.10",
      "currency": "INR"
    },
    "retryable": false,
    "request_id": "req_public_id",
    "documentation_url": "https://validation.smsindiahub.in/docs/errors#insufficient-balance"
  }
}
```

Contract:
- `code`: stable uppercase identifier; do not change it when wording changes.
- `message`: concise plain-language explanation.
- `details`: optional allowlisted fields only.
- `retryable`: guidance, not a substitute for idempotency.
- `request_id`: correlation ID for support and log tracing.
- `documentation_url`: optional link to the relevant explanation.
- Never expose OTPs, API keys, passwords, provider credentials, raw provider payloads, SQL, stack traces, or internal infrastructure details.
- Use correct HTTP status codes. Do not return HTTP 200 for synchronous errors.
- Validation errors may include safe `field_errors`.
- Map provider/internal failures to stable public codes; never pass raw provider error text directly to customers.

## A. Authentication and account

| Code | HTTP | Meaning and customer action | Retry |
|---|---:|---|---|
| `AUTHENTICATION_REQUIRED` | 401 | Credentials are missing. Send the API key using the documented authentication header. | After correction |
| `INVALID_API_KEY` | 401 | API key is not recognized. Check the key or generate a replacement. | After correction |
| `API_KEY_REVOKED` | 401 | Key was revoked. Use an active key. | No, until corrected |
| `API_KEY_EXPIRED` | 401 | Key expired. Rotate the key. | No, until corrected |
| `API_KEY_SCOPE_DENIED` | 403 | Key lacks permission. Ask the account admin to correct its scope. | No, until corrected |
| `IP_NOT_ALLOWLISTED` | 403 | Request IP is not allowed. Add the server's outbound IP to the allowlist. | After correction |
| `ACCOUNT_INACTIVE` | 403 | Account is inactive. Contact the account admin/support. | No |
| `ACCOUNT_SUSPENDED` | 403 | Account is suspended. Contact platform support. | No |
| `APPLICATION_NOT_FOUND` | 404 | Application ID is not available to this account. Check the configured application. | After correction |

## B. Request validation and API usage

| Code | HTTP | Meaning and customer action | Retry |
|---|---:|---|---|
| `VALIDATION_ERROR` | 400 | One or more fields are invalid. Read `field_errors` and correct them. | After correction |
| `INVALID_JSON` | 400 | JSON body is malformed. Correct JSON syntax. | After correction |
| `UNSUPPORTED_CONTENT_TYPE` | 415 | Content type is unsupported. Use the documented content type, normally JSON. | After correction |
| `REQUEST_TOO_LARGE` | 413 | Payload exceeds the limit. Reduce its size. | After correction |
| `INVALID_RECIPIENT` | 400 | Phone/email format is invalid for the selected channel. Correct the recipient. | After correction |
| `UNSUPPORTED_CHANNEL` | 400 | Channel value is unsupported. Use a documented channel. | After correction |
| `INVALID_REQUEST_ID` | 400 | Request ID format is invalid. Use the ID returned by the API. | After correction |
| `RESOURCE_NOT_FOUND` | 404 | Resource does not exist or is not visible to this account. Check ID and ownership. | After correction |
| `METHOD_NOT_ALLOWED` | 405 | HTTP method is not supported. Use the documented method. | After correction |
| `IDEMPOTENCY_KEY_REQUIRED` | 400 | Idempotency key is required. Supply a unique key for the logical operation. | After correction |
| `IDEMPOTENCY_CONFLICT` | 409 | Same key was reused with different data. Use a new key for a new operation. | After correction |
| `REQUEST_ALREADY_PROCESSED` | 409 | Operation was already processed. Use the original request/result. | No |
| `RATE_LIMIT_EXCEEDED` | 429 | Too many requests. Wait for `Retry-After`, then retry with backoff. | Yes, after delay |
| `QUOTA_EXCEEDED` | 429 | Account usage quota reached. Review usage or ask admin to adjust quota. | After quota reset/change |

## C. OTP lifecycle and verification

| Code | HTTP | Meaning and customer action | Retry |
|---|---:|---|---|
| `OTP_REQUEST_NOT_FOUND` | 404 | OTP request is missing or inaccessible. Check request ID and account. | After correction |
| `OTP_EXPIRED` | 400 | OTP validity period ended. Request a new OTP. | New request |
| `OTP_INVALID` | 400 | Code does not match. Check input; retry only while attempts remain. | Within limits |
| `OTP_ALREADY_VERIFIED` | 409 | Request was already verified. Use the existing success result. | No |
| `OTP_ATTEMPTS_EXCEEDED` | 429 | Maximum verification attempts reached. Wait for policy lock or create a new request if allowed. | After lock/policy |
| `OTP_LOCKED` | 423 | Verification temporarily locked. Wait for lock expiry. | After lock |
| `OTP_RESEND_COOLDOWN` | 429 | Resend cooldown is active. Wait for the remaining interval. | After delay |
| `OTP_REQUEST_LIMIT_EXCEEDED` | 429 | OTP request limit reached. Wait for the limit window to reset. | After delay |
| `OTP_POLICY_INVALID` | 400 | OTP settings are outside platform limits. Correct length, TTL, attempts or cooldown. | After correction |
| `OTP_NOT_DELIVERED` | 409 | Delivery path did not complete successfully. Check status/configuration before a new send. | Depends on status |
| `OTP_STATE_CONFLICT` | 409 | OTP is not in a state that allows this action. Fetch current status. | After status check |

## D. Wallet, billing and pricing

| Code | HTTP | Meaning and customer action | Retry |
|---|---:|---|---|
| `INSUFFICIENT_BALANCE` | 402* | Available wallet balance is too low. Submit a manual recharge request and wait for approval. | After recharge |
| `WALLET_INACTIVE` | 403 | Wallet is restricted. Contact account admin/support. | No |
| `WALLET_LIMIT_EXCEEDED` | 409 | Transaction exceeds wallet limit. Reduce amount or contact admin. | After correction |
| `PRICING_NOT_CONFIGURED` | 409 | No active price exists for this service/account. Contact reseller/platform admin. | After configuration |
| `SERVICE_NOT_ENABLED` | 403 | Channel is not enabled. Ask admin to enable it. | After enablement |
| `RECHARGE_REQUEST_PENDING` | 409 | Recharge request is already awaiting review. Check its status. | No |
| `RECHARGE_REQUEST_NOT_FOUND` | 404 | Recharge request ID is unknown. Check the ID. | After correction |
| `RECHARGE_NOT_APPROVED` | 409 | Recharge is not approved/credited. Wait for admin verification. | After approval |
| `BILLING_PENDING_RECONCILIATION` | 202 | Provider outcome is unknown and billing is being reconciled. Check original request; do not send again. | Check status |
| `BILLING_FAILED` | 500 | Billing could not complete. Check request status and contact support before retrying. | After status check |

*HTTP 402 is a platform-specific choice for insufficient wallet balance. Document consistently; alternatively use 409 if the API team prefers conventional conflict semantics.

## E. Templates and channel configuration

| Code | HTTP | Meaning and customer action | Retry |
|---|---:|---|---|
| `TEMPLATE_NOT_FOUND` | 404 | Template is unavailable to this account. Check template ID/ownership. | After correction |
| `TEMPLATE_INACTIVE` | 409 | Template is inactive. Activate/select an active template. | After correction |
| `TEMPLATE_VALIDATION_FAILED` | 400 | Template content/placeholders are invalid. Correct them using documented syntax. | After correction |
| `TEMPLATE_NOT_APPROVED` | 403 | Required channel/provider approval is missing. Complete approval or select an approved template. | After approval |
| `SENDER_NOT_APPROVED` | 403 | Sender identity is not approved/configured. Configure an approved sender. | After correction |
| `CHANNEL_CONFIGURATION_MISSING` | 409 | Required channel settings are incomplete. Complete configuration or contact admin. | After correction |

## F. Provider, delivery and fallback

| Code | HTTP / lifecycle | Meaning and customer action | Retry |
|---|---:|---|---|
| `PROVIDER_UNAVAILABLE` | 503 | Provider is temporarily unavailable. Check original request status before retrying. | After status check |
| `PROVIDER_REJECTED_REQUEST` | 502 | Provider rejected submission. Check recipient, sender, template and channel settings. | After correction |
| `PROVIDER_TIMEOUT` | 202 | Provider did not respond in time; acceptance is unknown. Check original request status. | Do not blindly retry |
| `PROVIDER_RESPONSE_INVALID` | 502 | Provider response was unexpected. Give request ID to support. | Usually no immediate retry |
| `DELIVERY_FAILED` | Async status | Delivery failed after processing. Review recipient and delivery details; a new send may be billable. | New operation if desired |
| `DELIVERY_STATUS_UNKNOWN` | 202 / async | Final delivery status is not confirmed. Poll status or wait for callback. | Check status |
| `FALLBACK_NOT_AVAILABLE` | 409 | No eligible fallback is configured/available. Configure an enabled fallback channel/template. | After correction |
| `FALLBACK_LIMIT_REACHED` | 409 | Maximum fallback attempts reached. Review result; do not loop sends. | No |
| `PROVIDER_CONFIGURATION_ERROR` | 503 | Platform provider configuration is invalid. Contact support; do not request provider secrets. | After fixed |

`PROVIDER_CALLBACK_INVALID` is an internal callback/operations event, not normally a customer API error. Record and alert on it without exposing provider callback internals.

## G. Platform and unexpected failures

| Code | HTTP | Meaning and customer action | Retry |
|---|---:|---|---|
| `SERVICE_TEMPORARILY_UNAVAILABLE` | 503 | API temporarily unavailable. Retry with exponential backoff and jitter. | Yes |
| `REQUEST_TIMEOUT` | 504 | API timed out; operation may still be processing. Check request ID/status first. | After status check |
| `INTERNAL_ERROR` | 500 | Unexpected platform failure. Contact support with request ID. | After status check |
| `MAINTENANCE_IN_PROGRESS` | 503 | Service is under maintenance. Retry after announced window. | After delay |
| `FEATURE_NOT_AVAILABLE` | 501 | Feature is not enabled/available in this release. Check docs or contact support. | No |
| `CONFLICTING_OPERATION` | 409 | Another operation changed the resource. Fetch latest state before proceeding. | After status check |

## HTTP and asynchronous behavior

- `400`: malformed/invalid request; `401`: unauthenticated; `403`: forbidden; `404`: unavailable resource; `405`: method not allowed.
- `409`: state/idempotency conflict; `413`: payload too large; `415`: unsupported media type; `423`: locked; `429`: rate/quota limit.
- `500`: internal error; `502`: upstream provider error; `503`: temporary unavailability; `504`: timeout.
- `202 Accepted` means asynchronous work was accepted and is pending. Return a request ID and current status.
- Delivery failure after acceptance is a later lifecycle outcome; it does not retroactively change the original HTTP response.
- A provider timeout is an unknown outcome, not proof of rejection.
- Include `Retry-After` when a meaningful retry delay exists.

## Customer retry guidance

1. Retry `429` only after `Retry-After`, using exponential backoff with jitter.
2. For `500`, `502`, `503`, or `504`, check original request status before retrying an operation that may have been accepted.
3. Reuse the same idempotency key only for an identical retry of the same logical operation.
4. Never reuse an idempotency key with a different payload.
5. Do not retry `400`, `401`, `403`, or `404` unchanged.
6. Do not create another OTP send simply because the client timed out.
7. Poll status for `202` or unknown provider outcomes.
8. Explain clearly that provider-accepted submissions may be billable even if final delivery later fails, according to the submission billing policy.

## Documentation and implementation requirements

For every endpoint, publish the exact errors it can return, HTTP status, meaning, common causes, corrective action, retry safety, possible billing impact, example response and status-lookup procedure. Maintain an endpoint-to-error-code matrix. Do not imply every catalogue code applies to every endpoint. Keep catalogue, backend mappings, OpenAPI, frontend error handling and automated tests synchronized.


---

# ADDENDUM: WHAT TO IMPLEMENT NOW — PRACTICAL MVP ROADMAP

## 1. Purpose of this addendum

This addendum converts the approved product direction into an implementation sequence. It does not remove or replace the original PRD requirements. It identifies what should be built first, what should wait until the core workflow is proven, and what should remain a later enhancement.

**Important distinction:** The PRD's Phase 1 lists all five communication channels. For engineering risk control, implement the shared platform foundation and one complete SMS OTP workflow first. Then add the other channels through the same provider-independent delivery interface. This is an implementation sequence, not a change to the intended product scope.

## 2. Implementation status categories

- **NOW — MVP foundation:** Required before the first end-to-end SMS OTP test.
- **NEXT — Core product:** Build after the foundation and SMS flow are stable.
- **LATER — Expansion:** Build after production behavior, provider reliability, and billing are proven.
- **DEFERRED — Not in the current business scope:** Do not implement unless the business decision changes.

## 3. What to implement NOW

### 3.1 Development environment and repository

Set up a single repository with separate frontend and backend applications.

Recommended structure:

```text
validation-smsindiahub/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── lib/
│   │   ├── services/
│   │   └── types/
│   └── package.json
├── backend/
│   ├── config/
│   ├── apps/
│   │   ├── accounts/
│   │   ├── tenants/
│   │   ├── api_keys/
│   │   ├── applications/
│   │   ├── otp/
│   │   ├── delivery/
│   │   ├── providers/
│   │   ├── wallet/
│   │   ├── pricing/
│   │   ├── reporting/
│   │   └── audit/
│   ├── common/
│   ├── manage.py
│   └── requirements/
├── infrastructure/
│   ├── docker/
│   └── monitoring/
├── docs/
│   ├── architecture/
│   ├── database/
│   ├── api/
│   ├── security/
│   └── operations/
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

Create only the apps needed for the current milestone. Do not implement empty modules merely to make the folder structure look complete.

**Technology responsibilities**

| Technology | Responsibility now |
|---|---|
| Next.js + TypeScript | Login, account UI, customer dashboard shell, API tester later |
| Django + DRF | Business logic, REST APIs, authentication, authorization |
| PostgreSQL | Durable business records, OTP request metadata, wallet ledger, delivery records |
| Redis | Rate limits, cooldowns, short-lived coordination and cache |
| RabbitMQ | Durable asynchronous delivery task transport |
| Celery | Background workers that execute delivery tasks and scheduled jobs |

Use Docker Engine with Docker Compose if the development environment is WSL2/Linux. Docker Desktop is not an application requirement. Dockerfiles and Compose files describe/build/run services, but a container runtime (Docker Engine or a compatible runtime) must still exist.

### 3.2 Core platform foundation

Implement these items first:

1. Environment-based configuration and secret management.
2. Django project and DRF API setup.
3. PostgreSQL connection and migration workflow.
4. Custom user model before the first database migration.
5. User login, logout/session or token lifecycle, password reset, and account status.
6. Role model and server-side permission checks for Super Admin, Reseller, and Customer.
7. Tenant ownership and customer data isolation.
8. Health-check endpoint and structured application logging.
9. Automated tests and CI checks for linting, migrations, and test execution.
10. Development, test, and production settings separation.

Do not rely on frontend route hiding as authorization. Every protected operation must enforce permission and tenant scope on the backend.

### 3.3 First database models

Build the minimum data model required for the first end-to-end flow:

| Model | Purpose | Priority |
|---|---|---|
| User | Login identity and account status | NOW |
| Role / role assignment | Super Admin, Reseller, Customer permissions | NOW |
| Tenant / account | Customer or reseller ownership boundary | NOW |
| Customer profile | Company and contact details | NOW |
| API credential | Machine-to-machine API authentication | NOW |
| Customer application | One configured application per customer, per confirmed business decision | NOW |
| Wallet | Current available/reserved balance representation | NOW |
| Wallet ledger entry | Immutable credit/debit/reservation/reversal history | NOW |
| Service price | Effective service price for an account | NOW |
| OTP request | OTP lifecycle metadata and verification state | NOW |
| Delivery attempt | One record per provider submission attempt | NOW |
| Provider configuration | SMS provider configuration, with secrets protected | NOW |
| Idempotency record | Prevent duplicate processing of retried API requests | NOW |
| Transactional outbox event | Durable dispatch of committed business events | NOW |
| Audit log | Sensitive administrative and financial actions | NOW |
| API request log | Safe request metadata and correlation ID | NOW |
| Provider callback/event record | Idempotent callback intake and reconciliation | NOW for providers that support callbacks |
| Message template/version | SMS template and approved template metadata | Commercial MVP |
| Recharge request/approval | Manual recharge workflow | Commercial MVP; before real paid traffic |
| Reseller-customer relationship | Customer ownership and reseller scope | Commercial MVP; foundation in NOW if reseller pilot is planned |

Use database constraints and transactions for important invariants. Do not store money as floating-point values; use integer minor units (paise) or an explicitly defined fixed-precision decimal strategy. Store historical applied prices on transactions so future price changes cannot rewrite old charges.

### 3.4 Authentication and API key security

Implement:

- Dashboard authentication separately from customer API-key authentication.
- Cryptographically random API secrets.
- Show the full secret only once at creation.
- Store a secure one-way digest of the secret; retain a non-secret public prefix for lookup.
- Support revoke and rotate operations.
- Enforce key status, expiry if configured, scope, account status, and IP restrictions on the server.
- Never accept API credentials in URL query parameters.
- Never log API secrets or return them in later list/detail responses.

A customer can have one defined application under the confirmed scope. Multiple keys for rotation or separate environments should be added only if the product decision permits them; do not accidentally implement multiple application management.

### 3.5 Wallet and billing foundation

Implement the financial foundation before enabling real paid OTP traffic:

1. Wallet balance representation and immutable append-only ledger.
2. Manual recharge request, independent verification, admin approval/rejection, mandatory reason, and audit record.
3. Atomic reserve/capture/release operations in explicit database transactions.
4. Database constraints and row locking for concurrent balance changes.
5. Unique idempotency/business-event identity for every financial mutation.
6. Negative available-balance prevention.
7. Service price lookup and immutable price snapshot per billable event.
8. Reconciliation states for uncertain provider submissions.
9. Ledger-to-balance reconciliation and discrepancy alerts.
10. Automated tests for concurrent debits, duplicate callbacks, duplicate approvals, reversals, reservations, and insufficient balance.

The wallet's displayed available/reserved balances may be maintained as transactionally updated projections for efficient reads, but the immutable ledger is the financial record. Every projection must be reconcilable from ledger events. Never update a balance outside the same transaction that records its corresponding ledger mutation.

**Recommended charging lifecycle for the agreed submission-based billing policy:**

- Reserve the estimated charge before submitting to the provider.
- Capture the charge only when the provider confirms acceptance according to the provider adapter's documented semantics.
- Release the reservation after a definitive rejection.
- Keep ambiguous timeouts in a reconciliation state; do not blindly retry or charge twice.
- Record each distinct accepted fallback submission as its own billable event if the approved commercial policy says it is chargeable.

Do not treat provider acceptance as proof of final handset delivery. Submission status and delivery status must remain separate.

### 3.6 Central OTP engine

Implement one channel-independent OTP lifecycle:

1. Authenticate API credential.
2. Resolve customer and application.
3. Check account/service status and permissions.
4. Validate recipient and request parameters.
5. Enforce rate limits, request cooldown, and idempotency.
6. Check available wallet balance and reserve applicable charge.
7. Generate OTP using a cryptographically secure random generator.
8. Store a keyed digest/HMAC of the OTP, not plaintext.
9. Store expiry, attempt count, policy snapshot, and request state.
10. Create a delivery task through a transactional outbox.
11. Process provider submission asynchronously.
12. Verify OTP with constant-time comparison.
13. Enforce expiry, maximum attempts, one-time use, and state transitions.
14. Record safe audit and usage metadata.

OTP values must never appear in logs, analytics, exception traces, or ordinary database query output. Because OTPs have low entropy, an ordinary unsalted hash is not sufficient protection; use a server-held secret key with a keyed digest and compare safely.

Start with a controlled policy configuration: OTP length (4/6/8), validity, resend cooldown, maximum attempts, and request limits. Do not allow customers to execute arbitrary code to define OTP behavior.

### 3.7 First SMS provider integration

Build one SMS provider adapter and complete this vertical slice:

- Provider configuration and secret storage.
- Request/response normalization.
- Provider timeout and connection-error handling.
- Provider acceptance/rejection mapping.
- Delivery receipt/callback handling if the provider supports it.
- Signature/authenticity validation for callbacks where supported.
- Idempotent callback processing.
- Delivery attempt history.
- Billing reconciliation.
- Safe provider diagnostics without exposing credentials or OTP content.

Keep the OTP engine independent of the provider. The engine should call a common delivery interface; provider-specific request formats belong inside the SMS adapter.

### 3.8 First APIs

Implement and document these endpoints first:

| Endpoint | Purpose | Priority |
|---|---|---|
| `POST /api/v1/otp/send/` | Create OTP request and enqueue delivery | NOW |
| `POST /api/v1/otp/verify/` | Verify an issued OTP | NOW |
| `GET /api/v1/otp/requests/{request_id}/` | Retrieve authorized request status and resolve ambiguous outcomes | NOW |
| `GET /api/v1/wallet/balance/` | Read current wallet balance | NOW |
| `GET /api/v1/wallet/transactions/` | Read tenant-scoped ledger history | NEXT |
| `POST /api/v1/wallet/recharge-requests/` | Submit manual recharge request | NEXT |
| `GET /api/v1/reports/usage/` | Basic usage report | NEXT |

Use POST for operations that carry credentials, recipients, or OTP values. Define a consistent error response, HTTP status mapping, request ID, and idempotency behavior before publishing the API.

### 3.9 Minimum UI to build NOW

Do not build every dashboard screen at once. Implement only the screens required to operate and test the first flow:

**Super Admin**
- Login.
- Customer/account list and account detail.
- Activate/deactivate account.
- Configure SMS provider.
- Configure service price.
- View wallet and ledger.
- View OTP request and delivery attempt records.
- Perform audited manual wallet adjustment.

**Customer**
- Login.
- Basic profile and account status.
- API credential create/revoke.
- Wallet balance and transaction list.
- SMS service configuration/status.
- Basic OTP request log.

**Reseller**
- Do not build a complete reseller dashboard in the first coding sprint unless the pilot requires reseller onboarding immediately. Implement the tenant ownership and authorization foundations now so the reseller module can be added without redesign.

**API tester**
- Add a basic internal/staff-only test page first.
- Build the customer-facing API tester after API contracts and error handling are stable.

## 4. Recommended implementation sequence and exit criteria

### Sprint 0 — Architecture and local environment

Tasks:
- Confirm repository layout and branch strategy.
- Set up Next.js, Django/DRF, PostgreSQL.
- Set up WSL2/Linux container runtime if using Docker without Docker Desktop.
- Add Redis, RabbitMQ, and Celery services/configuration.
- Add `.env.example`, `.gitignore`, health checks, and README.
- Add CI and baseline automated tests.

Exit criteria:
- Frontend and backend start reliably.
- Database migrations run from a clean database.
- Redis and RabbitMQ are reachable.
- A Celery test task can be queued and consumed.
- No secrets are committed.

### Sprint 1 — Identity, roles, and tenant isolation

Tasks:
- Custom user model.
- Login and password management.
- Super Admin, Reseller, Customer role enforcement.
- Tenant/account ownership.
- Customer CRUD APIs.
- Permission and tenant-isolation tests.

Exit criteria:
- A customer cannot read or modify another customer's records by changing an ID.
- Reseller access is restricted to its own customers.
- Admin-only operations reject non-admin users.

### Sprint 2 — API credentials and wallet

Tasks:
- API credential generation, lookup, revocation, rotation.
- Wallet and immutable ledger.
- Manual admin adjustments.
- Pricing lookup and price snapshots.
- Idempotent financial operations.
- Concurrency and insufficient-balance tests.

Exit criteria:
- Duplicate requests cannot create duplicate financial entries.
- Concurrent deductions cannot overspend the wallet.
- Every adjustment has an actor, reason, timestamp, and audit trail.

### Sprint 3 — OTP engine without live delivery

Tasks:
- OTP send-request validation.
- Secure OTP generation and keyed digest storage.
- OTP verification, expiry, attempts, cooldown, and idempotency.
- OTP lifecycle state machine.
- Mock delivery adapter.
- Safe request logs.

Exit criteria:
- Correct OTP verifies once.
- Incorrect OTP increments attempts safely.
- Expired OTP fails.
- Replayed requests do not create unintended duplicate OTP requests.
- No OTP value appears in logs.

### Sprint 4 — SMS provider and asynchronous processing

Tasks:
- SMS provider adapter.
- Transactional outbox.
- RabbitMQ and Celery delivery worker.
- Provider timeout/rejection/acceptance handling.
- Callback processing if available.
- Billing reserve/capture/release/reconciliation.
- End-to-end SMS integration tests.

Exit criteria:
- API request is persisted before asynchronous delivery begins.
- Worker failure does not silently lose a committed delivery task.
- Provider callbacks are idempotent.
- An ambiguous provider timeout does not trigger duplicate billing or blind duplicate sends.

### Sprint 5 — Operational customer and admin UI

Tasks:
- Admin customer management and reseller-to-customer ownership operations required for the pilot.
- Customer API credential management.
- Wallet, ledger, recharge request, and approval screens.
- OTP/delivery status lookup and logs.
- Basic usage reporting.
- API documentation and examples.
- Internal API tester.
- Minimum approved SMS template management required by provider rules.

Exit criteria:
- Staff can operate the first SMS pilot without directly editing database records.
- Customer views are tenant-scoped.
- UI displays request IDs and clear processing/delivery states.

### Sprint 6 — Pilot hardening

Tasks:
- Security review and authorization tests.
- Rate-limit and abuse tests.
- Database backup and restore drill.
- Provider failure simulation.
- Queue backlog and worker restart tests.
- Monitoring, alerts, and operational runbooks.
- Pilot customer onboarding.

Exit criteria:
- Backup restore has been demonstrated.
- Failed provider calls and queue backlogs are observable.
- Financial and OTP lifecycle invariants pass automated tests.
- Operational staff can trace a request using its request ID.

## 5. What should be implemented NEXT

After the first technical SMS vertical slice is stable, complete the remaining
commercial-MVP capabilities before onboarding real paid customers:

1. Manual recharge request, independent verification, and admin approval workflow.
2. Reseller account operations and reseller-to-customer ownership if reseller sales are part of launch.
3. Reseller purchase price and customer selling price with margin reporting.
4. Customer-configurable approved SMS templates.
5. Customer-facing dashboard and operational workflow completion.
5. CSV exports and date/service filters.
6. Email notifications and dashboard notifications.
7. Approved SMS template management.
8. Customer-facing API tester.
9. Email OTP adapter.
10. WhatsApp OTP adapter.
11. Voice OTP adapter.
12. Missed Call verification adapter, after provider workflow and event capabilities are confirmed.

Each channel should implement the same delivery contract but retain its own provider-specific configuration, status mapping, callback behavior, and billing semantics.

## 6. What should remain LATER

- Automatic channel fallback and advanced retry orchestration.
- Automatic provider routing and provider failover.
- Public sandbox environment.
- Online payment gateway.
- Invoice generation and advanced tax workflows.
- Custom reseller domains and advanced white-label documentation.
- Support ticketing.
- Webhooks.
- Advanced analytics and fraud detection.
- International expansion.
- Customer sub-users and multiple API projects.

These are valid product capabilities, but they should not delay proving the secure, billable SMS OTP lifecycle.

## 7. Explicitly deferred or constrained by confirmed business decisions

| Capability | Current implementation decision |
|---|---|
| Wallet recharge | Manual admin-approved recharge; no payment gateway in current scope |
| Reseller hierarchy | Resellers cannot create other resellers |
| Reseller pricing | Reseller controls customer selling price; enforce a platform-defined minimum price guard if approved |
| Customer OTP logic | Customer selects allowed policy settings; no arbitrary customer code execution |
| OTP templates | Customer-configurable templates, subject to channel/provider approval |
| Fallback OTP behavior | Customer-configurable same-OTP reuse or new OTP policy |
| Failed delivery/retry billing | Submission-based billing policy with reconciliation for ambiguous provider outcomes |
| API applications | One defined application per customer |
| Sandbox | Not a mandatory MVP blocker; use internal staging and mocked providers |
| White label | Basic company name, logo, brand colors, and login/dashboard/email branding |
| Customer sub-users | Not in current scope |
| Operational logs | 90-day operational retention; financial ledger and required audit records follow separate retention rules |

## 8. Non-negotiable engineering controls

These controls must be implemented alongside the relevant feature, not postponed until launch:

- Tenant isolation and object-level authorization on every protected query and mutation.
- Secure password hashing and API-key digest storage.
- OTP keyed digest storage, expiry, attempt limits, one-time verification, and rate limits.
- No sensitive values in logs.
- Idempotency for OTP creation, provider callbacks, and financial operations.
- Immutable wallet ledger and atomic balance operations.
- Transactional outbox for reliable asynchronous delivery dispatch.
- Explicit distinction between provider acceptance and final delivery.
- Reconciliation for ambiguous provider outcomes.
- Secret management through environment/configuration or a secrets manager.
- Database backup and tested restore procedure.
- Automated functional, billing, security, concurrency, and queue-processing tests.

## 9. Definition of the first successful MVP

The first MVP is not all five channels and all three polished dashboards. The first MVP is a secure end-to-end SMS OTP product where:

1. An admin creates and activates a customer.
2. The customer receives an API credential.
3. The customer has an enabled SMS service and configured price.
4. The customer has sufficient wallet balance.
5. The customer calls the Send OTP API with an idempotency key.
6. The platform validates the request and securely creates the OTP request.
7. The delivery task is durably queued and processed by a Celery worker.
8. The SMS provider accepts or rejects the submission.
9. The system records delivery attempt and billing state correctly.
10. The customer submits the OTP to the Verify API.
11. The platform verifies it once, within its validity period and attempt limit.
12. Admin and customer can trace the request without seeing the OTP or API secret.

Once this vertical slice passes functional, billing, security, and failure-recovery tests, extend the same architecture to the remaining communication channels.

## 10. Immediate next action

Start with **Sprint 0 only**. Before generating application modules or UI pages, confirm the local development environment, create the repository, establish the Django custom user model plan, and document the first API contract and core state machines. Do not begin provider integration until the identity, tenant, wallet, and OTP lifecycle designs are reviewed.

---

# ADDENDUM: FINAL DESIGN GATES AND CROSS-DOCUMENT CONSISTENCY

## 11. Release definitions — avoid MVP ambiguity

Use these terms consistently in tickets, estimates, and release notes:

- **Technical vertical slice:** A controlled end-to-end SMS OTP flow, initially with a mock provider and then one real provider. It proves the architecture and core lifecycle; it is not authorization to accept commercial traffic.
- **Commercial MVP:** The minimum operationally complete paid service. It includes the manual recharge approval workflow, wallet reconciliation, pricing, required reseller/customer ownership operations, approved SMS templates, status lookup, support traceability, and production controls.
- **Multi-channel release:** Additional channels, fallback, and provider routing delivered incrementally after SMS is stable.

No document, task, or agent prompt may describe a NEXT item as optional if it is required by the commercial MVP or by the first paid-customer launch.

## 12. OTP timing, queue age, and resend contract

The OTP state machine must distinguish at least: created, queued, submitting, provider_accepted, delivery_confirmed (when supported), provider_rejected, expired, verified, locked, and reconciliation_required. Use provider-neutral internal states and retain provider-specific raw status separately in restricted operational records.

Recommended timing contract:

1. Create the OTP and keyed digest before dispatch, but do not let internal queue waiting silently consume the customer's full validity window.
2. Start the customer-visible OTP TTL at provider acceptance, using the provider acceptance timestamp where reliable; otherwise use the platform's recorded acceptance-response time.
3. Enforce a configurable maximum queue age. If the job exceeds it before submission, do not submit the stale OTP; expire/cancel the request and release or reconcile the reservation according to whether a provider submission occurred.
4. Verification is not allowed before the request reaches the state that the API contract defines as usable.
5. Keep a hard maximum lifetime from creation as an abuse and resource bound, even when the customer-visible TTL starts later.
6. Persist all relevant timestamps and the policy snapshot used for that request.

Define resend as a separate, explicit business operation. Specify whether it reuses the original OTP or creates a new OTP, how the old OTP is invalidated, whether the operation creates a new provider submission, how it is billed, and how it interacts with idempotency and cooldowns. Do not implement `/resend/` as an alias for `/send/`.

## 13. Database, indexing, and search implementation gate

The engineering rules contain the detailed PostgreSQL index and search guidance. This implementation plan makes those rules executable:

- Phase 0 must produce an initial ERD, data ownership map, retention matrix, and index/query access-pattern register.
- Each high-volume model/API must document its expected query patterns before production rollout.
- Review tenant-scoped composite indexes, uniqueness/idempotency constraints, and partial indexes where justified by the query.
- Validate important query plans using representative data and safe `EXPLAIN (ANALYZE, BUFFERS)` diagnostics.
- Include migration lock impact, index build strategy, rollback/forward-fix approach, and write-amplification impact in schema reviews.
- Start with PostgreSQL exact/prefix/full-text/trigram capabilities only where appropriate. A dedicated search engine requires measured evidence and an explicit consistency/reindexing design.
- Do not partition tables or add specialized indexes merely to appear scalable. Measure table growth, query latency, write rate, and maintenance impact first.

## 14. 10,000-RPS capacity definition and acceptance gates

The 10,000-RPS objective is a target to validate, not a guarantee or a single ambiguous number. Before performance testing, the product owner and engineering lead must define the workload mix and distinguish:

- API ingress requests per second.
- OTP send requests accepted per second.
- OTP verification requests per second.
- Provider submissions per second (TPS), separately for each provider/channel.
- Provider callback events per second.
- Wallet reservation/capture/ledger transactions per second.
- Outbox publication and queue enqueue rate.
- Worker completion throughput and queue age.
- Status/reporting read traffic.

A 10,000-RPS API benchmark does not prove 10,000 OTP sends per second. Provider contractual TPS, queue drain rate, database write capacity, wallet contention, and callback throughput can each be the limiting stage.

### Required performance evidence before claiming the target

1. **Baseline test:** establish latency and throughput at low load; capture CPU, memory, DB connections, query latency, Redis, queue, and provider-mock metrics.
2. **Load test:** test the agreed production-like request mix at the target rate.
3. **Stress test:** increase load beyond the target to identify saturation and failure behavior.
4. **Spike test:** introduce abrupt traffic increases and verify backpressure and recovery.
5. **Soak test:** sustain a representative load long enough to reveal leaks, queue growth, connection exhaustion, and database maintenance issues.
6. **Dependency degradation test:** simulate Redis, RabbitMQ, database, and provider failures independently.
7. **Recovery test:** verify queue drain, idempotent replay, reservation reconciliation, and stable service after recovery.
8. **Concurrency correctness test:** prove no duplicate OTP issuance/charges, no wallet overspend, no cross-tenant access, and no lost committed outbox events.

Record workload mix, dataset size, environment, test duration, offered load, achieved throughput, p50/p95/p99 latency, error rate, saturation points, queue age, database metrics, and recovery time. A performance result is valid only for the documented environment and workload.

Do not set an external SLA or claim 10K RPS until repeatable evidence and provider capacity support it. Apply the detailed acceptance requirements in Section 79 of the engineering rules.

## 15. Retention, privacy, and operational data

Create a data-retention matrix before production. At minimum, classify and set separate policies for:

- OTP request and verification metadata.
- Provider delivery attempts and callback payloads.
- API access/request logs.
- Security and administrative audit logs.
- Wallet ledger, recharge approvals, invoices, and financial reconciliation.
- Backups and archived records.

The 90-day rule applies to operational logs as confirmed; it does not mean all OTP, audit, or financial records are automatically deleted after 90 days. Minimize personal data, mask recipient identifiers in routine dashboards/logs, restrict exports, and retain financial/security records according to approved legal, contractual, and business requirements. Obtain qualified legal/compliance review for applicable Indian telecom/DLT, privacy, and channel-specific obligations.

## 16. API error catalogue and public contract hardening

The error catalogue is a useful starting contract. Before publishing it:

- Maintain an endpoint-to-error-code matrix; only return codes applicable to that endpoint.
- Define the exact schema for `field_errors`, pagination, request IDs, and status responses.
- Ensure `retryable` never encourages a duplicate send when the original outcome is unknown.
- Define status lookup behavior for `202`, provider timeout, and billing reconciliation.
- Decide and document the platform's use of HTTP 402 for insufficient balance; keep the choice consistent.
- Avoid returning exact wallet balance, required charge, or internal billing details unless the product explicitly approves that disclosure.
- Use stable public error codes while keeping provider-specific diagnostics internal.
- Test every documented status/code mapping and keep backend, OpenAPI, SDK examples, and frontend handling synchronized.

## 17. Final pre-production release gate

Do not enable real paid traffic until all applicable items pass:

- [ ] Commercial-MVP scope is complete; no required recharge, reseller, template, or operational workflow is incorrectly deferred.
- [ ] Tenant isolation and object-level authorization tests pass.
- [ ] API credential rotation/revocation and secret handling are verified.
- [ ] OTP expiry, queue-age, resend, replay, and verification-attempt semantics are documented and tested.
- [ ] Wallet ledger, reservations, captures, releases, compensating entries, and reconciliation pass concurrency tests.
- [ ] Provider acceptance, final delivery, callbacks, ambiguous timeouts, and duplicate events are handled correctly.
- [ ] Outbox publication and worker retry/replay are durable and idempotent.
- [ ] Database constraints, index register, important query plans, and migration rollout have been reviewed.
- [ ] Backup restore, RPO/RTO, alerting, runbooks, and incident response have been exercised.
- [ ] Retention, privacy, telecom/channel compliance, and customer-facing terms have been reviewed by responsible owners.
- [ ] Load/stress/soak/recovery results are documented for the actual target workload.
- [ ] No unresolved critical/high security issue remains.

## 18. Source-of-truth and document precedence

This implementation plan defines product scope, release sequencing, business workflows, and acceptance criteria. `Validation_SMSIndiaHub_Engineering_and_10K_RPS_Rules_v2.md` defines the engineering standards and detailed implementation controls.

If wording differs:
1. Confirmed product-owner business decisions and approved PRD requirements govern product behavior.
2. This implementation plan governs what is in each release and its exit criteria.
3. The engineering rules govern how the approved behavior is implemented.
4. Any conflict that affects security, financial correctness, tenant isolation, or reliability must be recorded as an explicit decision before implementation; do not silently choose the easier interpretation.
