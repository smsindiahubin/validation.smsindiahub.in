# **Validation.SMSIndiaHub.in --- Corrected Engineering Implementation Plan**

**Product:** Unified OTP Authentication & Verification SaaS\
 **Company:** Cloud Wireless Technologies (I) Pvt. Ltd.\
 **Brand:** SMSIndiaHub\
 **Domain:** validation.smsindiahub.in\
 **Document status:** Draft --- Awaiting Technical and Business Review\
 **Version:** 2.3 --- Two-Role Product Scope (Admin and Customer), Sprint 8 Baseline and Sprint 9 DLT/Telephony Architecture\
 **Date:** 26 November 2026

This plan is an implementation roadmap, not evidence that the system has been built, security-audited, or proven at 10,000 RPS. Sprint estimates and performance thresholds must be validated against the actual team, provider contracts, environment, and workload.

---

## **1. Purpose and authority**

This document turns the product requirements and confirmed business decisions into an executable engineering sequence. It retains useful parts of the Antigravity-generated plan but corrects design choices that could compromise OTP correctness, financial integrity, tenant isolation, or delivery reliability.

### **1.1 Canonical inputs**

Treat these project documents as read-only:

1. `MAIN_PROJECT-REQUIREMENT_PLAN.docx` --- original product requirements.
2. `Validation_SMSIndiaHub_Engineering_and_10K_RPS_Rules_v2.md` --- engineering, security, architecture, and capacity rules.
3. `Validation_SMSIndiaHub_Project_Implementation_Plan_v4.md` --- confirmed decisions, release scope, detailed invariants, API/error contract, and acceptance gates.

This corrected plan supplements those documents. It does not overwrite them. If a conflict is discovered, stop and record it in the decision register. Preserve explicit business decisions and the safety/data-integrity requirements. Do not silently choose a convenient interpretation.

### **1.2 Document precedence**

- Confirmed business decisions govern product behavior.
- The engineering rules govern implementation quality, security, and architecture.
- Implementation Plan v4 governs the agreed implementation sequence and detailed technical invariants.
- This document translates those requirements into sprint-level work and adds corrections to the Antigravity draft.
- The original PRD remains the source for the complete intended product capability set; sequencing SMS first does not cancel the other channels.

### **1.4 Owner-approved product scope change — 26 November 2026**

The product owner has changed the role model to exactly two product roles:

1. **Admin** — privileged platform administration.
2. **User/Customer** — customer account and tenant-scoped product usage.

The reseller role and all reseller-facing product capabilities are out of scope. This removes reseller dashboards/panels, reseller profiles and ownership relationships, reseller hierarchy, reseller commissions, reseller wallets, reseller purchase/selling-price spreads, and reseller-specific white-label controls.

This owner-approved scope decision supersedes reseller-related product requirements and implementation instructions in earlier drafts for this implementation plan. The three canonical source documents listed in Section 1.1 remain read-only and are not silently rewritten. Any conflicting reseller language in those sources must be recorded as superseded for the current product scope; update those canonical documents only through a separately approved document revision.

This change does **not** remove customer tenancy, customer-specific pricing where approved, wallet/ledger controls, manual recharge, provider management, DLT ownership/authorization, or Admin audit controls. It also does not authorize deleting existing reseller-related code or database records. Existing implementation must first be inspected for dependencies and data-migration implications.

### **1.3 Execution status**

Do not mark this plan Approved for Execution yet. Approval requires:

- technical review of the architecture, state machines, data model, and API contract;
- business approval of the unresolved commercial decisions in Section 18;
- confirmation of the actual provider's API, callback, idempotency, acceptance, and DLT behavior;
- agreement on the first release scope and measurable test workload.

---

## **2. Product objective and scope**

Build a secure multi-tenant SaaS platform that generates and verifies OTPs centrally and delivers them through independent channel/provider adapters.

### **2.1 Roles**

- **Admin:** platform-wide administration, customer/account management, provider configuration, customer pricing, manual recharge approval, audit, security controls and operational oversight.
- **User/Customer:** manages their own account, one application, API credentials, permitted OTP policies, approved templates, wallet/recharge requests, usage and request logs.

There is no reseller role, reseller hierarchy, reseller panel, reseller commission, reseller wallet, or reseller-to-customer ownership layer in the product scope. Authorization must be enforced on the backend for every read and mutation. Hiding a page or button in the frontend is not authorization. Admin privileges must be restricted to explicitly authorized administrative identities; customer access must be tenant-scoped.

### **2.2 Channel scope**

The product is designed for five channels:

1. SMS
2. WhatsApp
3. Voice
4. Email
5. Missed Call Verification

Implementation sequence: build and prove one complete SMS workflow first. Add the other channels incrementally through the same provider-independent OTP and delivery contracts. Missed Call is event-driven verification and must not be forced into a conventional message-delivery state model.

### **2.3 Release definitions**

- **Technical vertical slice:** one enabled customer can create an OTP request, dispatch through a mock SMS adapter and then one real SMS provider, check status, and verify the OTP. It proves the core lifecycle; it is not permission to accept general paid traffic.
- **Commercial MVP:** the operationally complete paid SMS service. It additionally includes Admin and Customer operations, customer ownership and tenant isolation, wallet ledger and manual recharge approval, platform-managed customer pricing, submission billing/reconciliation, approved templates, request-status lookup, logs/reports, API documentation, safe API test console, audit, backup/restore, monitoring, and production controls.
- **Multi-channel release:** subsequent channel integrations, policy-driven fallback, and provider routing, delivered after the SMS path is stable.

### **2.4 MVP exclusions**

Unless explicitly re-approved, do not include:

- online payment gateway;
- reseller accounts, reseller hierarchy, reseller panels, reseller commissions, and reseller-specific wallet/pricing workflows;
- customer sub-users;
- multiple customer applications;
- arbitrary customer code execution or customer-controlled OTP generation;
- public sandbox as a launch blocker;
- microservices;
- emergency overdraft/credit line;
- Elasticsearch, Kubernetes, or other major infrastructure added without measured need.

---

## **3. Confirmed business decisions**

| Area                      | Agreed direction                                                   | Implementation consequence                                                                                                 |
| ------------------------- | ------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| **OTP ownership**         | Platform generates and verifies OTPs                               | One central OTP domain; channels only deliver or provide channel-specific verification events                              |
| **Customer OTP behavior** | Safe policy configuration                                          | Allow bounded settings; never execute customer scripts                                                                     |
| **Recharge**              | Manual only                                                        | Request → independent verification → approve/reject → ledger entry                                                         |
| **Account model**         | Admin and Customer only                                            | Admin manages platform and customer accounts; customers are isolated tenants; no reseller ownership layer                  |
| **Customer pricing**      | Admin-controlled platform/customer pricing                         | Resolve platform default and approved customer-specific price; preserve immutable applied-price snapshots                  |
| **Templates**             | Customer configurable, subject to provider/channel rules           | Version templates and enforce approval/status                                                                              |
| **Channel fallback**      | Supported in product direction                                     | Later release; explicit attempt and OTP reuse/regeneration policy                                                          |
| **Fallback OTP**          | Customer policy chooses reuse or regenerate                        | Prevent unintended multiple simultaneously valid OTPs                                                                      |
| **Billing**               | Submission-based                                                   | Bill only on provider-confirmed acceptance; definitive rejection is not billable; ambiguous result requires reconciliation |
| **Applications**          | One application/customer in MVP                                    | Do not build multi-application management                                                                                  |
| **API credentials**       | Multiple keys may be considered for rotation under one application | Confirm overlap/environment-label policy; each key separately revocable                                                    |
| **Sandbox**               | Public sandbox not mandatory                                       | Internal staging and provider mocks are required                                                                           |
| **White label**           | Basic                                                              | Company name, logo, colors, login/dashboard and notification branding                                                      |
| **Customer sub-users**    | Excluded                                                           | One customer login identity model for MVP unless changed                                                                   |
| **Logs**                  | 90 days operational                                                | Financial ledger, security audit, accounting and legally required records have separate retention                          |
| **Payment gateway**       | None in MVP                                                        | No online recharge flow                                                                                                    |

### **3.1 Commercial decisions that remain open**

Do not hardcode these assumptions:

- whether each distinct accepted fallback submission is separately billable;
- whether multiple API keys may overlap during rotation and whether keys need environment labels;
- exact resend semantics and whether resend creates a new OTP request or a new delivery attempt;
- precise provider acceptance semantics and reconciliation window.

Recommended defaults are stated later, but these require owner approval.

---

## **4. Technology baseline and version policy**

### **4.1 Confirmed stack**

| Layer                  | Technology                                                      | Responsibility                                                  |
| ---------------------- | --------------------------------------------------------------- | --------------------------------------------------------------- |
| **Frontend**           | Next.js App Router, React, TypeScript strict mode               | Admin and customer dashboards                                   |
| **UI**                 | Tailwind CSS and accessible reusable components                 | Presentation and interaction                                    |
| **Frontend data**      | TanStack Query where useful; React Hook Form + Zod where useful | Server state and validated forms                                |
| **Backend**            | Python, Django, Django REST Framework                           | Business rules and REST APIs                                    |
| **API docs**           | drf-spectacular / OpenAPI                                       | Versioned, testable API contract                                |
| **Primary database**   | PostgreSQL                                                      | Authoritative business, OTP and financial records               |
| **Cache/coordination** | Redis                                                           | Cache, rate limits, cooldowns and short-lived coordination only |
| **Durable broker**     | RabbitMQ                                                        | Asynchronous delivery event transport                           |
| **Workers**            | Celery                                                          | Delivery, callbacks, reconciliation and scheduled work          |
| **Local environment**  | Docker Compose                                                  | Reproducible local services                                     |
| **Ingress**            | Nginx or managed ingress/load balancer                          | TLS termination, routing and request limits                     |
| **CI**                 | GitHub Actions or existing approved CI                          | Tests, lint, type checks, migration checks                      |
| **Observability**      | Structured logs, metrics, tracing, error tracking               | Operational visibility                                          |

### **4.2 Version selection --- do not copy arbitrary version combinations**

The generated plan's mixture of Python 3.13, Django 5, Node 24, Next.js 14/15, PostgreSQL 16/18 and RabbitMQ 3.13 is not an approved compatibility matrix.

Before Sprint 0:

1. Select a supported Python release compatible with the selected Django release and required packages.
2. Select a Django release and DRF version with a supported security lifecycle.
3. Select a Node.js LTS release supported by the chosen Next.js version.
4. Select one PostgreSQL major version supported by the hosting provider and drivers.
5. Select compatible Redis, RabbitMQ and Celery versions.
6. Pin direct dependencies and lock transitive dependencies.
7. Record the exact versions in `docs/architecture/version-matrix.md`.
8. Run clean-install, migration, CI, and deployment smoke tests against that matrix.

Do not use ranges such as "PostgreSQL 16/18" in deployment configuration. A project environment must use one explicit major version. Upgrade versions through a reviewed change, not by opportunistic agent edits.

---

## **5. Target architecture**

Start with a modular monolith. Keep one Django codebase with clear domain boundaries. Run API, workers, scheduler, and outbox relay as separate process types so they can be scaled independently.

```
Clients / Dashboard
       |
     HTTPS
       |
WAF / Load Balancer / Ingress
       |
Stateless Django REST API
       |
Authentication → RBAC → Tenant Scope → Validation
       |
Accounts | Tenants | Applications | API Keys
OTP | Delivery | Providers | Templates
Wallet | Billing | Pricing
Reporting | Notifications | Audit
       |
  PostgreSQL (source of truth)
       |
Transactional Outbox
       |
Outbox Relay → RabbitMQ → Celery Workers
                           |
                     Provider Adapters
                           |
             SMS / WhatsApp / Voice / Email
                   / Missed Call Events
```

Redis: cache, rate limits, cooldowns and ephemeral coordination.

### **5.1 Architectural invariants**

- PostgreSQL is authoritative for OTP, tenant, wallet, billing, provider-attempt, and audit state.
- Redis is never the sole authoritative store for OTP verification or financial state.
- RabbitMQ/Celery transports durable asynchronous work; Celery task delivery is treated as at-least-once.
- Every task handler and callback processor must therefore be idempotent.
- Commit business state and its outbox event in the same PostgreSQL transaction.
- Never hold a database transaction open while waiting for an external provider network call.
- Provider-specific payloads, status codes, callback formats, and quirks remain inside provider adapters.
- The OTP engine owns OTP generation, validity, attempts, one-time use, and verification.
- Delivery status and OTP verification status are separate domains/state machines.
- API and worker processes are stateless where practical and independently scalable.
- Do not introduce microservices until measured scaling, reliability, ownership, or team boundaries justify the operational cost.

### **5.2 Process types**

Deploy independently as needed:

- Django API web processes;
- Celery delivery workers, separated by queue/provider where isolation is required;
- outbox relay;
- callback/reconciliation workers;
- Celery Beat or another single-coordinator scheduler for periodic work.

Ensure only one logical scheduler is active for each scheduled task, or use distributed locking/leader coordination with clear failure semantics.

---

## **6. Repository layout and module boundaries**

Create modules incrementally. Do not generate empty apps, models, endpoints, and dashboards merely to fill a tree.

```
validation-smsindiahub/
├── frontend/
│   ├── src/app/
│   ├── src/components/
│   ├── src/features/
│   ├── src/hooks/
│   ├── src/lib/
│   ├── src/services/
│   ├── src/types/
│   └── tests/
├── backend/
│   ├── config/
│   ├── apps/
│   │   ├── accounts/
│   │   ├── tenants/
│   │   ├── applications/
│   │   ├── api_keys/
│   │   ├── otp/
│   │   ├── delivery/
│   │   ├── providers/
│   │   ├── templates/
│   │   ├── wallet/
│   │   ├── billing/
│   │   ├── pricing/
│   │   ├── resellers/
│   │   ├── reporting/
│   │   ├── notifications/
│   │   └── audit/
│   ├── common/
│   ├── tests/
│   └── manage.py
├── infrastructure/
│   ├── docker/
│   ├── ingress/
│   └── monitoring/
├── docs/
│   ├── architecture/
│   ├── api/
│   ├── database/
│   ├── security/
│   └── operations/
├── .github/workflows/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

Use service/use-case functions for domain operations. Keep views/controllers thin. Avoid circular imports and cross-app direct mutation of another domain's internal state. Define explicit service interfaces for wallet operations, OTP lifecycle, delivery submission, and provider callbacks.

---

## **7. Domain model and data ownership**

The final ERD must be reviewed before implementation. The following is a logical model, not a demand to create every table in Sprint 0.

### **7.1 Identity and tenancy**

- `users`
- `role_assignments` or a clearly defined role model
- `reseller_profiles`
- `customer_profiles`
- `tenants` / account ownership records
- `reseller_customers` (explicit ownership relationship)
- `customer_applications` (one per customer in MVP)
- `api_credentials`
- `api_ip_rules`

Define the Admin-to-Customer ownership and tenant boundary. Each customer is an independently scoped account/tenant. Admin access is explicitly privileged and audited. Do not rely on a client-supplied tenant ID.

### **7.2 OTP and delivery**

- `otp_requests`
- `otp_verification_attempts`
- `otp_policy_versions` or policy snapshots
- `delivery_attempts`
- `delivery_providers`
- `provider_callbacks` / provider event inbox
- `message_templates`
- `message_template_versions`
- `outbox_events`
- `idempotency_records`

Keep normalized provider response metadata with sensitive fields filtered or encrypted where necessary. Store a provider correlation ID and platform request ID.

### **7.3 Wallet, billing and pricing**

- `wallets` (transactionally maintained balance projection, if used)
- `wallet_ledger_entries` (immutable financial record)
- `wallet_reservations`
- `recharge_requests`
- `recharge_approvals`
- `service_prices` / `pricing_versions`
- `applied_price_snapshots`
- `billable_events` or equivalent unique billing identity

Represent INR amounts in integer paise or a rigorously defined fixed-precision decimal type. Never use binary floating point for money. Store the applied unit price, currency, quantity, pricing version, and amount on each billable event so future price edits cannot rewrite history.

### **7.4 Audit and reporting**

- `audit_logs`
- `api_request_logs`
- `usage_aggregates` (derived, rebuildable)
- `notifications`
- `notification_preferences`

Operational logs are not the financial ledger. Aggregates are projections and must be rebuildable from authoritative records.

---

## **8. Critical domain designs**

### **8.1 OTP generation and verification**

Generate OTPs using Python's `secrets` module. Store a keyed HMAC/digest using a server-held secret key; do not store plaintext or an ordinary unsalted hash. Use constant-time comparison. Restrict access to the HMAC key and support key rotation/versioning.

Required controls:

- configurable but bounded OTP length (e.g. 4/6/8 digits);
- expiry and maximum queue age;
- attempt limit and lockout;
- resend cooldown and resend semantics;
- one-time successful verification;
- tenant/API-key/recipient rate limits;
- idempotency for send requests;
- policy snapshot at request creation;
- no OTP in logs, traces, analytics, error messages, dashboards, exports, or ordinary admin views;
- retention/deletion behavior documented for OTP metadata and digests.

**Validity timing:** create and persist the OTP request before dispatch, but do not silently consume the full customer-visible validity period while waiting in an internal queue. Recommended policy: start OTP TTL at provider-confirmed acceptance, using the provider timestamp when trustworthy, otherwise the platform's recorded acceptance-response time. Enforce a maximum queue age; if exceeded, cancel/expire safely and release or reconcile the reservation.

**Verification authority:** PostgreSQL remains authoritative. Redis may cache non-authoritative data or coordinate rate limits, but it must not be the only place where the OTP digest, attempt count, or verified state lives. Do not perform Redis-only verification followed by an asynchronous PostgreSQL update. That creates a crash window in which a code may be accepted twice or a successful verification is lost.

A verification operation must atomically enforce:

1. request belongs to the authenticated tenant/application;
2. request is in a verifiable state;
3. current time is within validity window;
4. request is not already verified or locked;
5. attempt count is below the maximum;
6. digest matches;
7. success consumes the OTP exactly once.

Use a short database transaction and appropriate row locking or a conditional atomic update. Keep the transaction short. If measured database contention later justifies a different design, propose a correctness-preserving architecture with failure analysis and tests before implementation.

### **8.2 OTP state machine --- separate from delivery**

Suggested OTP lifecycle:

```
CREATED
  └─> QUEUED
        ├─> EXPIRED (queue age exceeded / cancelled before dispatch)
        └─> AWAITING_PROVIDER_RESULT
               ├─> ACTIVE (provider acceptance recorded; TTL starts)
               │     ├─> VERIFIED
               │     ├─> LOCKED (attempt limit)
               │     └─> EXPIRED
               ├─> REJECTED (definitive submission rejection)
               └─> RECONCILIATION_REQUIRED (outcome ambiguous)
```

The exact transitions must be finalized in the state-transition document. A provider delivery failure after acceptance does not automatically imply that the OTP was never accepted or that its charge should be reversed; apply the documented billing policy.

### **8.3 Delivery attempt state machine --- separate from OTP**

Suggested per-attempt lifecycle:

```
CREATED → QUEUED → SUBMITTING
                    ├─> ACCEPTED
                    ├─> REJECTED
                    └─> UNKNOWN / RECONCILIATION_REQUIRED

ACCEPTED → DELIVERY_PENDING (if supported)
         ├─> DELIVERED
         ├─> DELIVERY_FAILED
         └─> DELIVERY_STATUS_UNKNOWN
```

Provider acceptance and final handset delivery are different facts. Some providers do not support reliable delivery receipts; preserve unknown rather than inventing a delivery result.

Each provider submission is a distinct `delivery_attempt` with a unique internal ID, provider correlation ID where available, timestamps, normalized result, and restricted raw diagnostics.

### **8.4 Wallet and billing invariants**

The wallet is a financial subsystem. A balance decrement query alone is not a complete wallet.

Mandatory rules:

- append-only immutable ledger;
- every financial mutation has a unique business-event/idempotency identity;
- wallet projection changes and corresponding ledger entries commit in the same database transaction;
- row locks or conditional updates prevent concurrent overspend;
- available balance cannot become negative;
- reservations, captures, releases, reversals and manual credits are explicit event types;
- every adjustment has actor, reason, timestamp, source and audit trail;
- historical price snapshots are immutable;
- reconciliation compares wallet projections against ledger totals;
- never delete financial records under the 90-day operational-log policy.

**Submission-billing lifecycle:**

1. Resolve the applicable price on the server and persist its snapshot.
2. Reserve the estimated charge atomically before provider submission.
3. Submit outside the database transaction.
4. On definitive provider acceptance, capture the reservation exactly once.
5. On definitive rejection, release the reservation exactly once.
6. On timeout/connection loss where provider acceptance is unknown, mark the attempt and reservation for reconciliation. Do not blindly retry and do not prematurely capture or release.
7. Reconcile using provider query/callback/reference data and a bounded operational process.
8. Each distinct accepted fallback/retry submission is separately billable only if the owner approves that commercial rule.

Do not use raw SQL balance deduction as a substitute for the ledger workflow. Raw SQL may be used inside a well-reviewed transaction if it preserves all invariants, but the application must still create the immutable ledger record, reservation/capture identity, audit/outbox event, and reconciliation data atomically.

No overdraft in MVP. Emergency credit changes the negative-balance invariant and creates a credit-risk product. Do not add it without a separately approved credit facility, limits, eligibility, ledger treatment, collections policy, audit, and legal/commercial review.

### **8.5 Manual recharge workflow**

Customer submits amount, payment reference/UTR, and permitted evidence. Admin independently verifies settlement using the approved finance process. Approval/rejection requires an authorized actor and reason. Approval creates exactly one immutable wallet credit entry with a unique recharge business key. Duplicate approval, callback, or admin retry cannot credit twice. Receipt upload alone is not proof of settled funds.

### **8.6 Platform and customer pricing**

Do not add one column per channel such as `custom_sms_rate` and `custom_whatsapp_rate` to customer profile tables.

Use normalized, versioned pricing records with explicit dimensions such as:

- account/customer;
- service/channel;
- provider or route when commercially required;
- currency;
- unit;
- effective start/end;
- purchase/base price;
- selling price;
- version/status;
- creator/approver and audit metadata.

Resolution follows the approved hierarchy: platform default → approved customer-specific override. Only authorized Admin identities can create or approve pricing changes. Customers cannot change their own billable rates. Persist the resolved price snapshot on every billable event.

Redis may cache pricing reads with explicit versioning/invalidation, but PostgreSQL remains authoritative. Cache is an optimization only; cache failure must not produce incorrect charges.

### **8.7 Provider adapter contract and retry policy**

Define a provider-neutral interface before integrating the first live SMS provider. It should cover:

- capability/configuration validation;
- submission request normalization;
- provider request/idempotency reference where supported;
- accepted/rejected/unknown outcome;
- provider message/reference ID;
- callback verification and normalization;
- delivery receipt support;
- status lookup/reconciliation support;
- timeout and error classification;
- rate limits and provider TPS;
- health/metrics.

Do not use blind exponential Celery retries for all failures:

- Retry only known transient failures where the provider contract makes retry safe.
- Use provider idempotency keys when supported.
- For ambiguous timeout, reconcile first; do not assume the provider did not accept the message.
- Bound retry count and age; use exponential backoff with jitter for safe retry classes.
- Route exhausted/poison tasks to a dead-letter or failed-work process with alerting and controlled replay.
- Make callbacks idempotent and replay-safe.
- Never hold DB transactions open across provider calls.

A circuit breaker may stop new submissions to a provider during a verified outage. Its thresholds must be based on observed provider behavior, not arbitrary constants. Provider failover is a later release and must not be triggered solely by a low callback rate: callback delay, missing DLR support, traffic mix, carrier behavior and provider semantics can make that metric misleading.

### **8.8 Transactional outbox and task processing**

Within one PostgreSQL transaction:

- create/update the domain record;
- create wallet reservation/ledger records required by the operation;
- create the outbox event;
- commit.

A separate relay claims pending outbox rows safely, publishes to RabbitMQ using publisher confirms where supported, and marks publication state. A crash between publish and marking may publish twice; consumers must be idempotent. Use bounded batch sizes, claim leases/locks, retry scheduling, monitoring and poison-event handling.

Celery is at-least-once in practical failure scenarios. Design each task around a stable event/attempt ID and a database-enforced uniqueness boundary. Do not claim exactly-once delivery across PostgreSQL, RabbitMQ, workers and an external SMS provider.

---

## **9. Public API contract**

The public API is versioned under `/api/v1/`. Use consistent trailing-slash conventions. The canonical OTP endpoints are:

| Method | Endpoint                             | Purpose                                                     |
| ------ | ------------------------------------ | ----------------------------------------------------------- |
| `POST` | `/api/v1/otp/send/`                  | Create an OTP request and durably enqueue delivery          |
| `POST` | `/api/v1/otp/verify/`                | Verify an issued OTP                                        |
| `POST` | `/api/v1/otp/resend/`                | Only after resend and billing semantics are approved        |
| `GET`  | `/api/v1/otp/requests/{request_id}/` | Tenant-authorized request status and timeout reconciliation |
| `GET`  | `/api/v1/wallet/balance/`            | Read available/reserved balance                             |
| `GET`  | `/api/v1/wallet/transactions/`       | Tenant-scoped ledger history                                |
| `POST` | `/api/v1/wallet/recharge-requests/`  | Submit manual recharge request                              |
| `GET`  | `/api/v1/reports/usage/`             | Usage summary                                               |
| `GET`  | `/api/v1/reports/delivery/`          | Delivery/attempt summary                                    |

Do not expose the generated plan's alternate `/otp/generate` path alongside `/otp/send/` unless a deliberate versioned API decision is approved. Keep endpoint names, OpenAPI, SDK examples, backend routes, frontend tester, and tests synchronized.

### **9.1 Send request requirements**

Illustrative shape (final field names must be agreed in OpenAPI):

```json
{
  "recipient": "+919XXXXXXXXX",
  "channel": "sms",
  "template_id": "tpl_public_id",
  "reference_id": "client_reference",
  "idempotency_key": "client-generated-unique-value"
}
```

Derive tenant, customer, application, permissions, provider route and price from the authenticated API credential and server-side records. Never trust client-supplied tenant ID, price, provider credentials, or privileged flags.

### **9.2 Response and asynchronous contract**

A successful durable acceptance returns `202 Accepted` with a platform request ID and current state. Do not return `202` until the request and outbox event are durably committed.

Use one documented success/error envelope. Include:

- stable machine-readable error code;
- safe human-readable message;
- platform request/correlation ID;
- retryable indicator and retry guidance;
- field details only where safe;
- `Retry-After` for applicable rate/quota responses.

A provider timeout is an unknown outcome, not a definitive rejection. Return or preserve a status that tells the client to query the original request. Clients must not create a second send merely because their HTTP connection timed out.

### **9.3 Idempotency rules**

- Require an idempotency key for send operations.
- Scope it to the authenticated customer/application and operation.
- Persist a payload fingerprint; same key + same payload returns the original logical result.
- Same key + different payload returns a conflict.
- Enforce uniqueness in PostgreSQL.
- Define retention based on the maximum retry/reconciliation window.
- Financial mutations and callback events have their own unique business identities; API idempotency alone is not enough.

### **9.4 Error catalogue**

Maintain a versioned error catalogue and endpoint-to-error matrix. At minimum cover:

- malformed request / invalid field;
- unauthenticated / invalid or revoked API key;
- forbidden scope / tenant ownership violation;
- account or service disabled;
- idempotency conflict;
- insufficient wallet balance;
- rate/quota limit;
- OTP expired / locked / already verified / invalid;
- provider definitive rejection;
- provider outcome unknown / reconciliation pending;
- provider unavailable / configuration error;
- request not found or not visible to this tenant;
- temporary platform unavailability;
- internal error.

Use correct HTTP semantics and keep internal provider details, credentials, OTPs, stack traces, and other tenants' data out of customer responses.

---

## **10. Security, privacy and abuse prevention**

Security controls must be delivered alongside the feature they protect, not postponed to the final sprint.

### **10.1 Identity and API credentials**

- Use Django's supported password hashing.
- Separate dashboard authentication from machine API-key authentication.
- Generate API secrets using a cryptographically secure random source.
- Display the full secret once; store a secure digest and a non-secret lookup prefix.
- Support revoke/rotate and overlapping credentials only if approved.
- Enforce key scope, account status, expiry if configured, and IP rules server-side.
- Never accept credentials in query strings.
- Never log or return secrets after creation.
- Protect privileged admin sessions with appropriate MFA/session controls according to deployment policy.

### **10.2 Tenant isolation and authorization**

- Every tenant-owned queryset and mutation must be scoped server-side.
- Resolve tenant ownership from authenticated identity/key, never request body alone.
- Test IDOR/BOLA across customer, wallet, logs, API keys, templates, provider settings and reports.
- Enforce Admin privilege boundaries and customer tenant ownership on every operation.
- Test object IDs changed in URL, body, filters, exports and bulk endpoints.
- Restrict support/admin impersonation and record it in audit logs if such a feature is introduced.

### **10.3 OTP abuse and toll-fraud defense**

The generated plan's fraud controls are useful as a direction but must be implemented as configurable risk controls, not simplistic heuristics.

MVP baseline:

- default country/region policy (India-only if business approves);
- explicit authorization and review for international destinations;
- per-key, per-customer, per-recipient, per-IP and per-country velocity limits;
- daily/hourly spend caps and anomaly alerts;
- per-recipient cooldowns and resend caps;
- global and tenant-level kill switches;
- recipient normalization and validation;
- deny/allow lists where operationally justified;
- monitoring for unusual destination mix, volume spikes, repeated failures and spend velocity.

Sequential mobile-number detection may be one risk signal, not a standalone blocking rule. Avoid false positives for legitimate bulk testing. Use a layered risk score, thresholds, and review/step-up controls. Do not disclose sensitive fraud rules in public error messages.

### **10.4 Provider and callback security**

- Store provider credentials in environment/secrets manager, not source control or frontend.
- Encrypt sensitive credentials at rest where appropriate and restrict access.
- Verify callback signatures/authenticity according to the provider's actual documented mechanism.
- Enforce timestamp/replay windows where supported.
- Persist callback event IDs and deduplicate.
- Reject malformed or unauthenticated callbacks safely.
- Do not trust callback tenant IDs or billing amounts without matching internal attempt records.
- Redact sensitive callback payload fields from logs.

### **10.5 Logs, privacy and retention**

- Operational OTP/API/provider logs: 90 days, subject to applicable law and privacy review.
- Financial ledger and accounting records: separate approved retention schedule.
- Security/admin audit records: separate retention schedule.
- Secrets and OTP values: never logged.
- Recipient identifiers: mask in UI and logs where full value is not operationally necessary.
- Define data export, deletion, backup retention, legal hold and incident access procedures.
- Restrict access to raw provider payloads and sensitive records.

### **10.6 Infrastructure security**

- HTTPS everywhere; secure headers and ingress request limits.
- WAF/rate limiting appropriate to deployment.
- Secret rotation and environment separation.
- Database least-privilege credentials and network restrictions.
- Dependency and container scanning in CI.
- Safe file upload handling for recharge evidence/logo assets.
- Encrypted backups and tested restore.
- Incident response and credential compromise procedures.

---

## **11. Dashboard and operator experience**

Build screens in the order needed to operate the validated workflow. API authorization is authoritative.

### **11.1 Admin**

Commercial MVP screens:

- customer account management and status;

- provider configuration and health;
- pricing/version management;
- recharge approval/rejection with evidence and reason;
- wallet ledger and reconciliation;
- OTP request and delivery-attempt trace;
- template status/approval;
- audit logs;
- operational metrics and reports.

### **11.2 Customer**

- profile and account/service status;
- one application;
- API key create/revoke/rotate;
- wallet balance, ledger and manual recharge request;
- safe OTP policy settings;
- template configuration/status;
- OTP request and delivery logs;
- usage reports and API documentation;
- basic branding only where authorized.

### **11.4 API test console and SDK examples**

Start with an internal/staff-only tester against mock/staging providers. Customer-facing tester comes after API contracts and safeguards are stable.

The tester must:

- clearly identify environment (mock/staging/production);
- require explicit production confirmation;
- enforce recipient allowlists or safe test numbers in staging;
- show estimated charge and current wallet impact before a real send;
- enforce per-user/API-key spend and rate caps;
- redact OTP and secrets from UI history;
- never expose provider credentials;
- record audit events;
- prevent accidental loops/bulk sends;
- use the same public API contract, not a privileged bypass.

SDK snippets may include placeholders and safe environment-variable usage. Never populate snippets with active credentials or embed a customer's live secret in generated code, browser history, saved logs, or shareable URLs. If the UI offers a copy action, show a short-lived one-time secret only at key creation; SDK output should use `YOUR_API_KEY` / environment variables.

### **11.5 DLT template validation**

Do not ship unverified hardcoded DLT constraints such as a universal placeholder length limit. Obtain current rules and implementation requirements from the actual operator/provider/DLT ecosystem and validate them against authoritative documentation and provider behavior.

Implement a versioned validator with:

- sender/header and template identifiers;
- variable/placeholder structure;
- encoding and segment estimation;
- provider-specific validation rules;
- clear distinction between local lint warnings and authoritative provider acceptance.

The validator is advisory unless the platform has a verified source of truth. Never promise that local validation guarantees delivery.

---

## **12. Sprint roadmap**

Sprint durations are planning estimates only. Each sprint has an explicit exit gate. Do not start the next dependent phase merely because code has been generated.

### **Sprint 0 --- Discovery, architecture and engineering foundation**

**Goal:** create a reproducible project foundation and settle design contracts before feature implementation.

**Tasks:**

1. Review canonical documents and record conflicts/open decisions.
2. Confirm repository layout, branch strategy and code ownership.
3. Confirm exact technology version matrix.
4. Create frontend/backend project shells.
5. Configure environment-based settings and `.env.example`.
6. Configure PostgreSQL, Redis, RabbitMQ and Celery in local Compose.
7. Configure separate local/test/production settings.
8. Add health/readiness endpoints.
9. Add formatting, linting, type checking, test runner and CI.
10. Define initial ERD, ownership graph, OTP state machine, delivery state machine and wallet invariants.
11. Define API versioning, idempotency, error envelope and OpenAPI baseline.
12. Define data classification, retention, backup, RPO/RTO proposal and restore-test approach.
13. Define workload units for future performance tests.

**Exit criteria:**

- clean checkout can install and start frontend/backend;
- clean database can migrate;
- Redis/RabbitMQ connectivity verified;
- Celery task can be published and consumed;
- CI runs lint/type/test/migration checks;
- no secrets committed;
- architecture, tenant boundaries, financial invariants and state machines reviewed;
- no unsupported version combinations remain.

### **Sprint 1 --- Identity, roles, tenant isolation and API credentials**

**Goal:** secure identity and ownership foundation.

**Tasks:**

1. Implement custom Django user model before the first migration.
2. Implement Admin and Customer roles/permissions.
3. Implement customer tenant/account ownership and explicit Admin authorization.
4. Implement authentication, password lifecycle, account suspension and session/token policy.
5. Implement one customer application.
6. Implement API key generation, prefix lookup, secure digest storage, one-time display, revocation and rotation policy.
7. Implement optional IP allowlist and API scopes.
8. Add audit events for privileged actions.
9. Add server-side permission/queryset scoping.

**Exit criteria:**

- automated cross-tenant IDOR/BOLA tests pass;

- customer cannot read another customer's wallet, OTP, template, API key, or logs;
- revoked/suspended credentials fail immediately according to documented cache invalidation;
- secrets never appear in logs or later API responses.

### **Sprint 2 --- Wallet, manual recharge foundation and pricing**

**Goal:** build a financially correct subsystem before live paid OTP traffic.

**Tasks:**

1. Implement wallet representation in paise or fixed precision.
2. Implement immutable append-only ledger.
3. Implement transactionally consistent available/reserved balance projection if required.
4. Implement atomic reserve/capture/release/credit/reversal operations.
5. Add row locking/conditional updates and database uniqueness constraints.
6. Add idempotency/business-event identity to every financial mutation.
7. Implement normalized/versioned pricing records and price resolution.
8. Persist applied price snapshots.
9. Implement manual recharge request, independent admin verification, approval/rejection, reason and audit.
10. Implement ledger-to-balance reconciliation and discrepancy alerts.
11. Test concurrent deductions, duplicate approvals, duplicate callbacks, reversals, and failure recovery.

**Exit criteria:**

- concurrent requests cannot overspend;
- available balance never becomes negative;
- duplicate approval cannot credit twice;
- every balance projection change has a ledger entry in the same transaction;
- historical transactions retain original price;
- reservations reach a valid captured/released/reconciliation state;
- reconciliation detects deliberately injected discrepancies.

### **Sprint 3 --- Central OTP engine and mock delivery**

**Goal:** prove OTP correctness without external provider dependencies.

**Tasks:**

1. Implement the bounded, versioned customer OTP settings and immutable policy snapshots defined in Section 23.
2. Implement secure generation and keyed digest storage.
3. Implement verification with PostgreSQL as authority.
4. Implement expiry, attempts, lockout, one-time use, cooldown and idempotency.
5. Implement maximum queue age and validity-start semantics.
6. Implement OTP state machine independently of delivery.
7. Implement mock provider/delivery adapter.
8. Implement request-status lookup.
9. Add safe logs and correlation IDs.
10. Add functional, concurrency, replay and security tests.

**Exit criteria:**

- correct OTP succeeds once only;
- incorrect attempts are counted atomically;
- expired/locked/already-verified OTPs fail;
- concurrent verification cannot consume the same OTP twice;
- Redis outage does not corrupt authoritative OTP state;
- duplicate send idempotency key does not create duplicate logical OTPs;
- no OTP appears in logs, traces or API responses other than the intended delivery path.

### **Sprint 4 --- Transactional outbox and first live SMS provider**

**Goal:** reliably submit SMS through one provider and reconcile all outcomes.

**Tasks:**

1. Implement outbox event model and relay.
2. Add safe RabbitMQ publishing and idempotent Celery consumers.
3. Define provider adapter contract.
4. Verify actual SMS provider API, credentials, TPS, timeouts, acceptance semantics, callback support, status lookup, DLT and sender requirements.
5. Implement one SMS adapter.
6. Implement per-attempt delivery records and provider correlation.
7. Implement definitive acceptance/rejection/unknown classification.
8. Implement callback signature verification and idempotent processing where supported.
9. Implement bounded retries for known-safe transient failures only.
10. Implement reconciliation workflow for ambiguous outcomes.
11. Connect reservation capture/release to provider-confirmed outcomes.
12. Add provider health metrics and operational alerts.

**Exit criteria:**

- committed request cannot lose its dispatch event;
- duplicate outbox publish/task delivery does not create duplicate billable submission;
- provider acceptance captures exactly once;
- definitive rejection releases exactly once;
- ambiguous timeout is reconciled without blind resend;
- provider callback replay does not duplicate state changes or billing;
- provider failure does not block API process indefinitely;
- OTP and delivery states remain distinct.

### **Sprint 5 --- Commercial MVP dashboards and operations**

**Goal:** provide minimum operational tools for Admin and Customer users.

**Tasks:**

1. Build Admin customer/account, provider, customer-pricing, recharge-approval, ledger, request-trace and audit screens.
2. Build Customer API key, wallet, recharge request, template, OTP policy configuration (Section 23), fallback configuration (Section 24), request-log and usage screens.

3. Implement pagination, filters and bounded exports.
4. Implement safe internal API tester first, then customer-facing tester.
5. Implement API docs and SDK examples using placeholders/environment variables.
6. Implement basic platform-level white-label branding under Admin control, if retained in the approved launch scope.
7. Implement notifications for recharge, low balance and important operational events.
8. Implement 90-day operational log lifecycle and separate financial/audit retention policy.
9. Complete support traceability without exposing OTPs or secrets.

**Exit criteria:**

- frontend permissions match backend permissions;
- every financial/admin action is audited;
- customer cannot see another tenant's data through filters, exports or search;
- test console cannot accidentally generate unbounded production traffic;
- generated SDK snippets contain no active secret;
- operational log expiry does not delete ledger/audit records.

### **Sprint 6 --- Production readiness, security and performance evidence**

**Goal:** prove the defined release workload and recovery behavior.

**Tasks:**

1. Complete threat model and security review.
2. Run OWASP-focused tests: injection, auth, IDOR/BOLA, CSRF where applicable, SSRF where applicable, file upload, rate limit and secret leakage.
3. Run functional, concurrency, billing and callback replay suites.
4. Run outbox/RabbitMQ/Celery failure and recovery tests.
5. Run PostgreSQL query-plan review with representative data.
6. Validate indexes with `EXPLAIN (ANALYZE, BUFFERS)` in a safe test environment.
7. Configure connection pooling and statement timeouts based on measured workload.
8. Run load, stress, spike, soak and recovery tests.
9. Verify backup restore and disaster-recovery procedure.
10. Complete runbooks, alerting, deployment rollback and incident response.
11. Obtain technical and business sign-off for commercial MVP.

**Exit criteria:**

- all release acceptance gates in Section 15 pass;
- no unresolved critical/high security finding;
- financial and OTP invariants survive concurrency and fault injection;
- provider failure/recovery is bounded and observable;
- measured capacity statement includes workload, environment, duration, latency and error rates;
- no unsupported 10K RPS claim.

### **Sprint 7+ --- Additional channels, routing and fallback [IMPLEMENTATION REPORTED; REUSE REQUIREMENT PENDING DESIGN APPROVAL]**

Deliver one channel at a time:

1. Email: `EmailProviderAdapter` with RFC 5322 regex validation and Django mail relay.
2. WhatsApp: `WhatsAppProviderAdapter` with E.164 phone validation and Cloud API response normalization.
3. Voice: `VoiceProviderAdapter` with outbound IVR / TTS call queuing.
4. Provider Factory: `ProviderFactory.get_adapter()` decoupling core OTP engine from channel implementations.

**Deep Engineering Audit, Security Remediation & Invariants Landed:**

- **Current HMAC Storage / REUSE Limitation (must be addressed before customer-configurable fallback is released):**
  - The reported implementation stores one-way keyed HMAC-SHA256 OTP digests and discards the raw OTP after generation.
  - An HMAC digest cannot be reversed to recover the original OTP. Therefore, the current implementation cannot support same-code `REUSE` using the digest alone.
  - The reported Sprint 7 code currently rejects `REUSE` and supports `REGENERATE` only. This is an implementation limitation, not the final product requirement.
  - The confirmed product requirement is that each customer can select `REUSE` or `REGENERATE` for channel fallback, subject to platform security policy.
  - Do not re-enable `REUSE` by storing plaintext OTPs. Design and review a short-lived authenticated-encryption mechanism for recoverable OTP material as specified in Section 24 before implementation.
- **Atomic Pre-Dispatch Invalidation & Verification Race Prevention:**
  - Old HMAC digest is marked invalidated and request transitioned to `AWAITING_PROVIDER_RESULT` inside the initial database transaction _before_ network dispatch starts, preventing concurrent verification race conditions.
- **Abuse Limit Invariance:**
  - `attempts_count` is preserved across channel switches (preventing brute-force counter resets).
- **Anti-Redirection & Recipient Authorization:**
  - Phone destinations cannot be altered (`custom_recipient != recipient` is rejected).
  - Cross-channel fallback from Phone to Email strictly requires pre-registered `authorized_email` in request metadata, rejecting arbitrary attacker-supplied emails.
- **Fallback Cooldown & Idempotency:**
  - Enforced tenant policy cooldown between fallback triggers (`RecipientCooldownException`).
  - Added mandatory `idempotency_key` handling on `POST /api/v1/otp/fallback/`.
- **Single Active OTP Guarantee:**
  - Enforced at most one active OTP per `(tenant, application, recipient)` context: generating a new OTP atomically expires any prior active OTPs.
- **Financial Ledger Immutability:**
  - `WalletTransaction` protected via `ImmutableQuerySet` and `ImmutableManager`, blocking `QuerySet.delete()` completely and blocking `QuerySet.update()` on all financial fields (`amount_paise`, `balance_after_paise`, `reserved_after_paise`, etc.).
- **Previously Reported Test Results (not independent production certification):**
  - `test_multichannel_sprint7.py`: **12 / 12 passed**, as reported by the implementation agent.
  - Full Platform Suite: **61 / 61 passed**, as reported by the implementation agent.
  - Record the exact commit, database engine, test command, environment, and test artifacts. These results do not by themselves prove PostgreSQL concurrency correctness, real-provider behavior, production security, or 10K RPS capacity. Re-run the relevant suite after the policy and fallback design is approved and implemented.
- **Frontend Verification:**
  - Next.js 14.2.18 production build compiles cleanly (`npm run build`, 0 errors, 17.3 kB first-load JS). Centered telemetry cards and IBM Plex Sans typography active.

### **Sprint 8 --- Customer-Configurable OTP Engine, Policy Management & Secure Same-Code REUSE [STATUS: ACCEPTED]**

**Objective:**
Deliver customer-configurable OTP policies, tenant-level parameter boundaries, and controlled channel fallback/resend actions (REGENERATE and secure same-code REUSE) while preserving platform authority, financial integrity, and single-active OTP guarantees.

**Key Deliverables Landed & Verified:**

1. **Customer-Configurable OTP Policies (`OtpPolicy`):**
   - Configurable code length (4, 6, 8 digits), alphabet (Numeric, Alphanumeric), generation rules.
   - Configurable TTL (30s to 900s), max attempts (1 to 10), resend limits (1 to 5), and resend cooldowns (15s to 300s).
   - Recipient rate-limit quotas (window and daily limits).
   - Immutable `policy_snapshot` JSON captured at request creation for tamper-proof lifetime execution.
2. **Secure Same-Code REUSE Cryptography (`crypto.py`):**
   - AES-256-GCM authenticated encryption for transient recoverable OTP material (`encrypted_otp_material`).
   - Master key rotation via multi-version key ring (`OTP_ENCRYPTION_KEYS = {version: key}`).
   - Production failure closure: system strictly refuses to boot in production (`DEBUG=False`) if encryption keys are missing; derivation from Django `SECRET_KEY` eliminated.
   - Ephemeral lifetime: encrypted material nullified on terminal state (VERIFICATION, EXPIRY, or LOCKOUT).
3. **PostgreSQL Concurrency & Anti-Race Protection (`services.py`):**
   - PostgreSQL transaction-level advisory locks (`pg_advisory_xact_lock(hashtext('otp_rate_limit:tenant:recipient'))`) serializing concurrent request bursts per recipient.
   - Rate limit and cooldown evaluations enclosed within database transactions to eliminate concurrent bypass windows. Multi-threaded concurrency verification (4 threads) confirmed zero quota leaks.
4. **REGENERATE & REUSE Failure Semantics:**
   - Formalized handling for carrier outcomes: `ACCEPTED` (capture reservation, activate OTP), `REJECTED` (release reservation, mark rejected, terminate session to prevent dual-active replay), and `UNKNOWN` (hold reservation, mark `RECONCILIATION_REQUIRED`).
5. **Acceptance Evidence:**
   - PostgreSQL 18.6 Engine: **81 / 81 passed (0 failed, 0 errors, 0 skipped)** in 312.69s.
   - SQLite In-Memory Engine: **80 passed, 1 skipped** (PostgreSQL-specific advisory lock test skipped).
   - Frontend Production Build: Next.js 14.2.18 compiled successfully with 0 errors and 0 warnings.
   - Formal Acceptance Gate: **ACCEPTED** on 25 November 2026.

### **Sprint 9 --- TRAI DLT Compliance, Carrier Header Routing and Live Telephony Verification [STATUS: ARCHITECTURE & PLANNING PROPOSAL]**

**Objective:**
Implement end-to-end Indian Telecom Regulatory Authority of India (TRAI) DLT compliance, multi-carrier sender header routing, real-time message template linting, asynchronous DLR webhook ingestion, and live telephony delivery verification for the SMSIndiaHub production gateway.

**Scope of Core Modules:**

1. **TRAI DLT Regulatory Compliance:** Principal Entity ID (PE ID), 6-character alphabetic sender header registration, 19-digit Content Template ID mapping, and pre-dispatch variable template matching.
2. **Carrier Header & Dynamic Routing:** Tenant-level header whitelisting, destination circle/operator routing, dynamic provider failover, and standardized outcome classification.
3. **DLR Webhook Ingestion Engine:** Asynchronous carrier delivery report processing, HMAC signature verification, callback deduplication, delivery attempt status updates (`ACCEPTED` -> `DELIVERED`/`DELIVERY_FAILED`), and reconciliation settlement.
4. **Database & API Design:** Schema additions for `CarrierHeader` and DLR audit logging; REST APIs for header/template management and webhook reception.
5. **Security & Financial Integrity:** Anti-spoofing header controls, immutable template audit, and submission billing preservation.
6. **Testing & Acceptance Strategy:** Unit, integration, mock provider, DLR webhook lifecycle, concurrency, and zero-regression gate across all 81 existing PostgreSQL tests.

---

## **13. Performance engineering and 10K RPS acceptance**

10,000 RPS is a target to test, not a current capability claim. The phrase is incomplete unless the workload is defined.

### **13.1 Separate capacity dimensions**

Measure independently:

1. API ingress RPS;
2. OTP send-request acceptance RPS;
3. OTP verification RPS;
4. provider submission TPS per channel/provider;
5. callback events per second;
6. wallet/ledger transaction rate;
7. outbox enqueue/publish rate;
8. worker completion throughput;
9. queue backlog and drain rate.

A load balancer accepting 10,000 HTTP requests/sec does not prove that 10,000 OTPs/sec are generated, submitted, accepted by providers, delivered, verified, and billed correctly.

### **13.2 Workload definition required before test**

Document:

- endpoint mix and read/write ratio;
- request/response sizes;
- authentication and tenant lookup work;
- tenant distribution and hot-tenant pattern;
- concurrency and geographic distribution;
- provider TPS/latency limits;
- sustained duration and burst profile;
- p50/p95/p99 latency targets by endpoint;
- error budget and acceptable error rate;
- database write rate, lock contention and connection use;
- queue arrival/completion rate and maximum backlog age;
- infrastructure sizing and exact test environment.

### **13.3 Architecture controls**

- Keep API request path short; return 202 only after durable acceptance.
- Scale stateless API and workers independently.
- Use PostgreSQL connection pooling, bounded queries and query-plan evidence.
- Use Redis for cache/rate limits, not authoritative financial or OTP state.
- Use RabbitMQ publisher confirms, idempotent consumers, bounded retries and poison-event handling.
- Use transactional outbox.
- Apply provider-specific rate limits, circuit breakers and bulkheads.
- Apply backpressure when downstream capacity is exhausted.
- Protect wallet operations with transaction and concurrency tests.
- Monitor queue lag, provider failures, DB pool saturation, lock waits, p95/p99 latency, rate-limit events and wallet anomalies.

### **13.4 No arbitrary P99 promises**

The Antigravity draft's P99 <50 ms verification and P99 <100 ms send acceptance are hypotheses, not approved SLAs. Keep them as candidate targets only if the owner and engineering team approve them after baseline testing. A target must state the endpoint, workload, environment, measurement window, percentile, error rate and dependency assumptions.

### **13.5 Acceptance evidence**

A valid 10K RPS report must include:

- test scripts and version/commit;
- infrastructure and database sizing;
- workload distribution and duration;
- endpoint-specific throughput;
- p50/p95/p99 latency;
- HTTP and business error rates;
- DB CPU, connections, lock waits and slow queries;
- Redis metrics;
- RabbitMQ queue depth, publish confirms and consumer lag;
- Celery worker throughput and retry/DLQ counts;
- provider TPS and response behavior (or clearly state provider is mocked);
- wallet correctness and duplicate-charge checks;
- OTP one-time verification checks;
- tenant-isolation checks;
- recovery after dependency outage;
- bottlenecks and remediation;
- repeatable results.

If provider TPS is not available in the test environment, report API and internal queue capacity separately. Do not label that result end-to-end OTP throughput.

---

## **14. Database performance and reliability**

- Establish an index register from actual query patterns.
- Add indexes for tenant-scoped filters, request status, provider correlation, idempotency uniqueness, ledger chronology and reconciliation queues.
- Avoid speculative indexing; every index has write/storage cost.
- Validate critical queries with representative data and `EXPLAIN (ANALYZE, BUFFERS)`.
- Use pagination and bounded export jobs.
- Avoid N+1 queries with appropriate `select_related`/`prefetch_related`.
- Use database constraints for invariants, not only application validation.
- Use transaction boundaries deliberately; do not make provider calls inside them.
- Consider partitioning only when table volume and maintenance/query evidence justify it.
- Read replicas are for lag-tolerant reads only; do not route OTP verification, wallet decisions or idempotency checks to a stale replica.
- Define connection pool size based on database capacity and process count.
- Configure statement/lock timeouts and observe slow queries.
- Test migrations on realistic data volume; avoid unsafe blocking changes.

---

## **15. Production acceptance gates**

No paid production launch until all applicable gates pass.

### **15.1 Product and API**

- OpenAPI matches deployed endpoints and SDK examples.
- Idempotency and status lookup behavior is tested.
- Error codes and retry guidance are consistent.
- Customer can trace a request without seeing OTP or secrets.
- One application/customer restriction is enforced.

### **15.2 Tenant and security**

- Cross-tenant and Admin/Customer authorization tests pass.
- API keys are securely generated, stored, rotated and revoked.
- Rate limits and spend caps are active.
- Provider credentials are protected.
- Callback authenticity and replay handling are tested.
- No sensitive OTP/key/provider data in logs or traces.
- Critical/high security findings are resolved or formally accepted with mitigation.

### **15.3 Wallet and billing**

- Ledger is immutable and append-only.
- Every balance change is transactionally paired with ledger entry.
- Duplicate request/approval/callback cannot duplicate charges or credits.
- Concurrent operations cannot overspend.
- Ambiguous provider outcome reconciliation is tested.
- Price snapshots remain stable after price changes.
- Manual recharge approval is auditable.
- Ledger reconciliation runs and alerts on discrepancy.

### **15.4 OTP and delivery**

- OTP is generated securely and stored as keyed digest.
- Verification is atomic, one-time and attempt-limited.
- OTP TTL and queue-age behavior is tested.
- Delivery and OTP state machines are separate.
- Provider acceptance is not confused with delivery.
- Outbox and worker retries are idempotent.
- Provider timeout is treated as unknown until reconciled.
- No uncontrolled fallback loops.

### **15.5 Operations**

- Monitoring and actionable alerts exist.
- Backups are encrypted and restore-tested.
- RPO/RTO are agreed and documented.
- Deployment rollback is tested.
- Incident, provider outage, credential rotation and reconciliation runbooks exist.
- Operational retention and financial/audit retention are distinct.
- Support team has safe request tracing tools.

### **15.6 Performance**

- Workload is documented.
- Load/stress/spike/soak/recovery tests are repeatable.
- Endpoint-specific results are reported.
- Provider capacity is separated from internal API capacity.
- No 10K RPS claim without full supporting evidence.

---

## **16. Testing strategy**

### **16.1 Unit tests**

- OTP generation, digest, expiry and policy boundaries;
- pricing resolution and snapshots;
- wallet reservation/capture/release;
- idempotency key and payload fingerprint;
- state transition guards;
- provider response normalization;
- error mapping.

### **16.2 Integration tests**

- API credential authentication and tenant resolution;
- PostgreSQL transaction and outbox atomicity;
- RabbitMQ publish/consume and Celery idempotency;
- mock provider acceptance/rejection/timeout;
- callback signature and duplicate callback;
- recharge approval and ledger credit;
- request status lookup.

### **16.3 Concurrency and fault-injection tests**

- concurrent sends against insufficient wallet funds;
- concurrent verification of one OTP;
- duplicate API request with same idempotency key;
- same key with different payload;
- duplicate recharge approval;
- duplicate provider callback;
- worker crash after provider submission but before local result persistence;
- outbox relay crash after publish but before marking published;
- RabbitMQ outage and recovery;
- Redis outage;
- PostgreSQL connection interruption;
- provider timeout with late callback;
- reconciliation replay.

### **16.4 Security tests**

- IDOR/BOLA across every tenant-owned resource;
- revoked key and suspended account;
- brute force and rate-limit bypass;
- injection and unsafe filtering/export;
- callback spoofing/replay;
- sensitive-data leakage;
- privilege escalation;
- file upload abuse;
- secret scanning and dependency scanning.

---

## **17. Operational metrics and runbooks**

Monitor at minimum:

- API request rate, latency percentiles and error rate by endpoint;
- OTP send acceptance and verification rate;
- invalid/expired/locked OTP counts;
- idempotency conflicts;
- provider acceptance/rejection/unknown rate and latency;
- callback delay and invalid callback count;
- delivery attempt state distribution;
- wallet reservation age and reconciliation backlog;
- ledger reconciliation discrepancy;
- outbox pending age and publish failures;
- RabbitMQ queue depth and oldest-message age;
- Celery task duration, retry and dead-letter counts;
- DB connection pool, CPU, locks and slow queries;
- Redis availability and latency;
- spend velocity, destination anomalies and rate-limit trips.

**Required runbooks:**

1. SMS provider outage/degradation;
2. provider timeout and unknown acceptance;
3. outbox/RabbitMQ backlog;
4. stuck wallet reservation and billing reconciliation;
5. suspected toll fraud / spend spike;
6. API key compromise and rotation;
7. database restore and disaster recovery;
8. incorrect pricing or duplicate billing incident;
9. callback signature failure;
10. deployment rollback.

---

## **18. Decision register --- owner approval required**

| ID       | Decision                   | Recommended default                                                                                        | Required before           |
| -------- | -------------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------- |
| **D-01** | Customer pricing authority | Admin-controlled platform default and customer-specific overrides; customers cannot self-assign rates      | Pricing implementation    |
| **D-02** | Accepted fallback billing  | Each distinct provider-accepted submission is billable; rejection is not; ambiguous result reconciled      | Billing implementation    |
| **D-03** | API key overlap            | Permit multiple independently revocable keys for one application during rotation; no multiple applications | API key implementation    |
| **D-04** | API key environments       | Decide whether keys are labeled test/live or environment-scoped                                            | API key implementation    |
| **D-05** | OTP validity start         | Start TTL at provider acceptance timestamp or platform acceptance-response time; enforce max queue age     | OTP implementation        |
| **D-06** | Resend                     | Define whether resend is a new OTP request or another delivery attempt, its idempotency and billing        | Resend endpoint           |
| **D-07** | India-only default         | Enable India-only by default if approved; international dispatch requires explicit review/limits           | First live traffic        |
| **D-08** | Provider semantics         | Obtain written provider details for acceptance, idempotency, callbacks, DLR, status lookup and TPS         | Live integration          |
| **D-09** | Operational retention      | 90 days; financial/security/legal records separate                                                         | Commercial launch         |
| **D-10** | Performance objectives     | Approve workload-specific latency/error objectives after baseline tests                                    | Capacity sign-off         |
| **D-11** | White-label scope          | Confirm whether basic platform-level white-label branding is required for launch                           | Commercial MVP            |
| **D-12** | Credit/overdraft           | Excluded from MVP                                                                                          | Any future credit feature |

Do not let an implementation agent silently resolve these decisions. Record the decision, owner, date, rationale and affected APIs/data model.

---

## **19. Corrections to the Antigravity-generated plan**

The following changes are mandatory before implementation:

| Generated-plan proposal                                                                | Decision             | Correct implementation                                                                                                             |
| -------------------------------------------------------------------------------------- | -------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Redis Lua is authoritative for OTP verification; PostgreSQL updated asynchronously** | **Reject**           | PostgreSQL remains authoritative; atomic verification/attempt/consume operation in DB. Redis is cache/rate-limit/coordination only |
| **Wallet raw SQL decrement plus ledger**                                               | **Incomplete**       | Atomic reservation/capture/release and immutable ledger/projection in one transaction with idempotency, audit and reconciliation   |
| **Channel-specific custom rate columns on Customer**                                   | **Reject**           | Normalized, versioned pricing records and immutable applied price snapshots                                                        |
| **Blind exponential Celery retries**                                                   | **Reject**           | Retry only known-safe transient outcomes; reconcile ambiguous timeout; idempotent task/attempt identity                            |
| **Mixed OTP and delivery state machine**                                               | **Reject**           | Separate OTP lifecycle and per-provider delivery-attempt lifecycle                                                                 |
| **Emergency overdraft/grace buffer**                                                   | **Exclude from MVP** | Maintain non-negative available balance; any credit facility requires separate approval and design                                 |
| **P99 <50 ms verify / <100 ms send as guaranteed targets**                             | **Unproven**         | Candidate targets only; validate against defined workload and environment                                                          |
| **Python/Django/Node/Next/PostgreSQL/RabbitMQ version mix**                            | **Unapproved**       | Build and pin a tested compatibility matrix                                                                                        |
| **85% callback threshold triggers provider failover**                                  | **Arbitrary**        | Defer provider failover; use provider-specific measured health and validated callback semantics                                    |
| **Hardcoded universal DLT placeholder limits**                                         | **Unverified**       | Validate current provider/operator requirements; version rules and distinguish lint from provider acceptance                       |
| **SDK snippets populated with active test credentials**                                | **Unsafe**           | Use placeholders/environment variables; never expose active secrets                                                                |
| **Customer-facing live API tester without spend safeguards**                           | **Unsafe**           | Internal mock/staging first; production confirmation, recipient controls, caps, audit and redaction                                |
| **`/otp/generate` alongside canonical `/otp/send/`**                                   | **Inconsistent**     | Use one documented `/api/v1/otp/send/` contract unless deliberately versioned                                                      |
| **All dashboards and channels delivered together**                                     | **Risky**            | Complete SMS vertical slice and commercial operations first; add channels incrementally                                            |

The generated plan's useful ideas should be retained where safe: clean repository boundaries, custom user model before first migration, API key prefix/secret pattern, concurrent wallet tests, mock provider, transactional outbox, provider adapter, circuit-breaker concept, operational dashboards, load testing, security review and fraud controls.

---

## **20. Agent execution rules**

Any coding agent (including Antigravity) must follow these rules:

1. Inspect the existing repository, dependencies, settings, models, migrations, routes, tests and current git diff before changing code.
2. Do not assume the repository is empty. Reuse existing code and architecture; do not duplicate modules or files.
3. Produce a short implementation plan and list affected files before a non-trivial change.
4. Implement only the current sprint/task. Do not scaffold future modules without a concrete dependency.
5. Do not modify the three canonical reference documents.
6. Do not change stack, major dependency, architecture, API contract or business decision without documenting impact and requesting approval.
7. Never weaken tenant isolation, financial invariants, OTP correctness or auditability to improve benchmark numbers.
8. Add tests with every domain behavior change. Include failure and concurrency cases for wallet, OTP, outbox and provider integration.
9. Use migrations safely; inspect generated migrations and test from a clean database and an existing database snapshot.
10. Do not store secrets in source code, frontend bundles, generated SDK examples, fixtures, logs or screenshots.
11. Do not claim tests, load tests, security reviews or provider integrations passed unless actually executed and evidence is recorded.
12. Keep generated artifacts and planning documents outside source packages. Do not commit local secrets, virtual environments, build outputs or runtime data.
13. At task completion report: files inspected, files changed, design decisions, tests executed and results, migrations, risks/open questions, and exact next step.
14. Stop and ask for review when an unresolved business decision or architecture conflict affects correctness.

---

## **21. First action after approval**

Start with **Sprint 0 only**.

Do not ask Antigravity to generate the complete application in one pass. Its first task should be repository inspection and a Sprint 0 implementation proposal. After approval, establish the version matrix, environment, custom user model plan, architecture records, state machines, ERD, API contract and CI. Only then proceed to Sprint 1.

### **Sprint 0 agent task boundary**

- **Allowed:** inspect repository and report current state; propose exact compatible dependency versions; create or minimally adjust project skeleton if the repository is confirmed empty or the change is approved; configure local services, environment templates, CI baseline and health checks; write architecture/API/data-model documents under `docs/`.
- **Not allowed:** implement live provider integration; implement Redis-authoritative OTP verification; implement wallet deductions without ledger invariants; add emergency overdraft; add unapproved pricing fields; generate all dashboard pages; claim 10K RPS readiness; alter canonical reference documents.

Sprint 0 is complete only when its exit criteria in Section 12 pass and the owner approves the design artifacts.

---

## **22. Final release principle**

The order of priorities is:

1. Correctness of OTP verification.
2. Financial integrity and idempotent billing.
3. Tenant isolation and authorization.
4. Reliable asynchronous delivery and reconciliation.
5. Provider-specific correctness and observability.
6. Usable commercial operations.
7. Measured performance and horizontal scaling.
8. Additional channels, fallback and advanced automation.

Do not trade the first five for a superficial performance claim or a larger feature count. The platform is ready for commercial traffic only when the complete SMS workflow is secure, auditable, recoverable, financially reconcilable and supported by repeatable test evidence.

---

## **23. Customer-configurable OTP engine settings**

### **23.1 Objective and policy ownership**

Customers must be able to configure supported OTP behavior for their application through the customer dashboard and, where approved, through a protected management API. The platform remains the sole authority for OTP generation, verification, expiry, attempt counting, and consumption.

Customer configuration is a bounded policy input. It is not permission to supply executable code, override platform security controls, select arbitrary random algorithms, bypass rate limits, or change the authoritative OTP state machine.

Reuse the existing OTP policy/domain model where it is suitable. Do not create duplicate or overlapping configuration models merely to satisfy the UI. The implementation proposal must identify the current source of truth and recommend the smallest coherent schema/API extension.

Each policy must be scoped to the authenticated customer and its single MVP application. Tenant/application ownership must be resolved server-side; never trust a customer-supplied tenant or application identifier without authorization checks.

### **23.2 Supported customer configuration**

The following table defines the intended customer-facing options. Exact bounds and defaults must be finalized in the platform policy configuration and documented before release.

| Configuration             | Customer-facing options                                                                                     | Required platform enforcement                                                                                 |
| ------------------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| **OTP length**            | 4, 6, or 8 digits                                                                                           | Allow only supported lengths; preserve leading zeroes; store and process OTPs as strings                      |
| **OTP validity**          | 30 seconds, 1 minute, 2 minutes, 5 minutes, or custom                                                       | Custom values must have platform-enforced minimum and maximum bounds                                          |
| **OTP type**              | Numeric; alphanumeric only if the selected delivery/verification channels support it                        | Validate channel/template compatibility and define case normalization if alphanumeric is enabled              |
| **OTP generation**        | Platform-managed cryptographically secure generation                                                        | Use a cryptographically secure random source; customers cannot supply OTP values or arbitrary generation code |
| **Resend limit**          | Supported presets such as 0, 1, 2, 3, or custom within platform limits                                      | Enforce across channels and requests according to the approved resend semantics                               |
| **Verification attempts** | Supported presets such as 3, 5, 10, or custom within platform limits                                        | Atomic server-side counter; no reset through resend or channel fallback                                       |
| **Resend timer/cooldown** | Customer-configurable interval within platform minimum/maximum                                              | Enforce server-side across channels; do not rely on frontend timers                                           |
| **Same-code reuse**       | Enabled/disabled where supported by the relevant fallback or resend action                                  | Must be represented unambiguously; requires the protected recoverable-material design in Section 24           |
| **OTP expiry**            | Automatic                                                                                                   | PostgreSQL remains authoritative for expiry and verification eligibility                                      |
| **Maximum requests**      | Per recipient within a defined time window                                                                  | Apply platform and tenant limits to normalized phone/email recipients and relevant abuse dimensions           |
| **Channel selection**     | SMS, WhatsApp, Voice, Email; Missed Call Verification only when its distinct event-driven flow is supported | Only channels enabled, provisioned, approved and priced for that tenant may be selected                       |

The UI may present friendly presets, but the backend must validate the actual value and enforce the same constraints regardless of whether the setting came from the dashboard, management API, internal admin tool, or background task.

### **23.3 OTP length and representation**

- Support 4-, 6-, and 8-digit numeric OTPs as the initial numeric options.
- Treat OTPs as strings, never integers. Leading zeroes are significant and must be preserved through generation, delivery, storage, verification, logs redaction, and tests.
- Do not allow customers to provide a fixed OTP, predictable sequence, static code, seed, or arbitrary generation algorithm.
- Calculate entropy and brute-force exposure for each permitted length and validity/attempt combination. Platform policy may prohibit combinations that fall below the approved security floor.
- If alphanumeric OTPs are supported, define the alphabet, case-sensitivity, normalization, encoding, channel compatibility, template validation, and entropy. Do not expose alphanumeric as an option until those behaviors are tested end to end.

### **23.4 OTP validity and expiry**

- Support the listed presets and a custom duration only within platform-defined minimum and maximum values.
- Store authoritative timestamps in PostgreSQL using timezone-aware values.
- Define exactly when validity begins. Preserve the existing validity-start decision in Section 18: the recommended start is provider-confirmed acceptance time, or the platform's recorded acceptance-response time when a trustworthy provider timestamp is unavailable.
- Enforce maximum queue age. A message that remains queued beyond the approved maximum must not later be dispatched with an unexpectedly shortened or stale OTP validity window.
- Same-code fallback or resend must not silently extend the original OTP expiry.
- A regenerated OTP must have a clearly defined relationship to the prior OTP's validity and state. Do not allow two valid codes for the same `(tenant, application, normalized recipient, purpose)` unless an explicitly approved use case and state model require it.
- Expiry cleanup must be idempotent. Correctness must not depend on a scheduled cleanup job running on time; verification must check expiry directly against authoritative timestamps.

### **23.5 Generation and verification security**

- Generate OTPs using a cryptographically secure random source (for Python, `secrets` or an equivalently reviewed cryptographic API).
- Store the authoritative verification representation as a keyed HMAC/digest with key versioning; never store plaintext OTPs or ordinary unsalted hashes.
- Use constant-time digest comparison where applicable.
- Verification, attempt increment, lockout, and one-time consumption must be atomic in PostgreSQL.
- The configured maximum verification-attempt count is snapshotted for each OTP request and cannot be reset by fallback, resend, provider switch, or policy edit.
- Enforce a platform minimum security baseline. Customer settings may be stricter but may not weaken platform-wide controls.
- Never expose OTPs through API responses, logs, traces, analytics, dashboards, exports, support tools, or exception messages. The only intended disclosure is the authorized delivery operation.
- Do not use Redis as the sole authority for the digest, attempt counter, expiry, or verified state.

### **23.6 Resend policy**

Resend behavior is distinct from channel fallback and must be defined separately.

The implementation design must specify:

1. Whether a resend is a new OTP request, a new delivery attempt for the existing OTP, or a policy-controlled operation that can do either.
2. Whether resend reuses the same code or generates a new code.
3. How resend count is incremented and whether provider rejection or an ambiguous provider outcome consumes a resend allowance.
4. Whether the resend cooldown is measured from request creation, provider acceptance, or the previous resend attempt.
5. How resend idempotency keys are scoped and retained.
6. How resend limits are enforced across SMS, WhatsApp, Voice, and Email rather than independently per channel in a way that permits limit bypass.
7. How wallet reservation, provider acceptance, definitive rejection, and UNKNOWN outcomes affect billing and resend eligibility.

Do not silently treat resend as fallback. The product policy must be explicit, and the API contract, dashboard labels, usage reporting, and billing records must use consistent terminology.

### **23.7 Verification-attempt policy**

- Offer supported presets such as 3, 5, and 10 attempts, plus a custom value within platform bounds.
- Increment attempts atomically in PostgreSQL.
- Preserve the attempt count across resend, fallback, channel changes, and regenerated OTPs unless a separately reviewed security design explicitly establishes a different counter scope.
- Lock the OTP request when the configured or platform-enforced maximum is reached.
- Rate-limit verification attempts by OTP request, recipient, tenant/application, API credential, and relevant abuse dimensions.
- Return safe, stable error codes without revealing whether a guessed recipient or OTP exists beyond the approved API contract.

### **23.8 Request-rate and recipient limits**

- Configure maximum OTP requests per normalized recipient over defined time windows.
- Apply controls to both phone numbers and email addresses, as well as tenant/application, API credential, IP/network and country where relevant.
- Apply shared limits across channels so a customer cannot bypass a recipient limit by switching from SMS to WhatsApp or Email.
- Keep platform-wide fraud/toll-abuse limits authoritative. Customer settings may lower their own limits but cannot raise them above platform maxima.
- Define how rejected, UNKNOWN, duplicate-idempotency, resend and fallback attempts count toward each quota.
- Include spend caps and destination/country controls from Section 10.3. A request-rate limit is not a substitute for wallet spend protection.

### **23.9 Channel selection and eligibility**

- A customer may select only channels enabled for that tenant/application by the platform.
- Channel eligibility must include provider configuration/health, approved destination, recipient availability, template approval, channel-specific content constraints, wallet/pricing availability, and any regulatory or operator requirements.
- The platform must validate the recipient format and authorization before dispatch.
- Do not infer that a phone number is authorized to receive email or that an email address is authorized to receive a voice call. Cross-channel destination changes require a separately verified, pre-registered destination and must not accept arbitrary values supplied at fallback time.
- Missed Call Verification has an event-driven verification lifecycle and must not be represented as an ordinary outbound message channel without a separately reviewed model.

### **23.10 Policy versioning and immutable request snapshots**

Every OTP request must retain an immutable snapshot of the effective policy used when it was created. At minimum, the snapshot must cover:

- policy identifier and version;
- OTP length and type;
- validity duration and validity-start rule;
- maximum verification attempts;
- resend action, limit and cooldown;
- request-rate/recipient-limit policy version or effective limit snapshot;
- enabled primary channel and ordered eligible fallback channels;
- fallback OTP action (`REUSE` or `REGENERATE`);
- same-code resend action, if supported;
- destination/recipient authorization reference where applicable;
- applicable platform policy version.

A customer policy edit applies to new OTP requests only. It must not silently change the expiry, attempt limit, resend count, fallback action, or channel eligibility of an already active request. Any exceptional migration of active requests requires an explicit, audited, reviewed operation with documented user impact.

Policy snapshots must not contain OTP values, API secrets, provider credentials, or other unnecessary sensitive data.

### **23.11 Dashboard and management API**

The customer dashboard should organize settings into clear sections, reusing existing UI components and policy APIs:

1. **OTP General:** policy name/status and enabled configuration.
2. **OTP Generation:** length, type, and platform-managed generation explanation.
3. **OTP Validity:** preset/custom duration and expiry behavior.
4. **Verification Security:** maximum attempts and lockout behavior.
5. **Resend and Request Limits:** resend count, cooldown, recipient/request limits.
6. **Channel Configuration:** enabled primary channel and eligible channels.
7. **Fallback Configuration:** ordered fallback channels and fallback OTP action.
8. **OTP Reuse Configuration:** separate fallback and resend reuse choices only if both are supported as distinct actions.

The backend must expose a versioned, authorized management contract if configuration is API-managed. Do not add public configuration endpoints merely for convenience. All reads and writes must be tenant-scoped and audited.

The UI must display platform-enforced bounds and explain when a requested setting is rejected or clamped. Prefer explicit validation errors over silently changing a customer's requested value.

### **23.12 Policy change audit**

For each policy create/update/disable operation, record:

- tenant and application;
- policy identifier and old/new version;
- changed field names and safe old/new values;
- actor identity and role;
- timestamp and request/correlation ID;
- approval actor if an approval workflow is required.

Do not record OTP values, encryption keys, API secrets, or provider credentials in audit details.

### **23.13 Acceptance tests for customer-configurable OTP settings**

At minimum, test:

- every supported OTP length, including leading-zero values;
- allowed and rejected validity durations at both boundaries;
- supported and unsupported OTP types per channel;
- secure generation and rejection of customer-supplied/static OTP values;
- policy snapshot stability after customer policy edits;
- attempt-limit enforcement and no counter reset across resend/fallback;
- resend cooldown and resend-count enforcement across channels;
- per-recipient limits across phone and email;
- cross-tenant policy read/write denial;
- customer cannot enable an unprovisioned channel or exceed platform limits;
- concurrent policy updates and OTP creation produce a deterministic policy version;
- expiry enforcement when scheduled cleanup is delayed or unavailable;
- no OTP or secret leakage in API responses, logs, traces, dashboard, exports, or audit.

Run concurrency tests against PostgreSQL using independent database connections. SQLite-only success is not sufficient evidence for production concurrency behavior.

---

## **24. Customer-configurable channel fallback and OTP reuse/regeneration**

### **24.1 Confirmed product requirement**

Each customer must be able to configure channel fallback behavior and choose the OTP action used when moving from the primary channel to a fallback channel.

Examples:

- **Customer A:** SMS primary → WhatsApp fallback → `REUSE` the same OTP.
- **Customer B:** SMS primary → Email fallback → `REGENERATE` a new OTP.

These are required customer-level policy capabilities, subject to platform security limits and channel eligibility. The implementation must not hardcode `REGENERATE` as the only supported action.

The policy is configured by an authorized customer for its application. The platform retains authority over OTP generation, verification, recipient authorization, delivery state, billing, and security enforcement.

### **24.2 Keep three policy decisions distinct**

Do not collapse the following into one ambiguous boolean or one generic "reuse" setting:

1. **OTP generation/verification policy:** length, type, expiry, attempt limit and one-time consumption.
2. **Resend policy:** what happens when the customer or end user asks to resend through the same or another channel.
3. **Channel fallback policy:** what happens when delivery through a primary channel is rejected, fails under a confirmed rule, or is otherwise eligible for fallback.

The design must recommend a coherent representation using the existing policy model. If fallback reuse and resend reuse are both supported, represent them as distinct action settings, for example `fallback_otp_action` and `resend_otp_action`, with explicit allowed values. Do not create redundant flags that can contradict each other. A generic `otp_reuse_enabled` may be used only as a clearly defined compatibility/security gate if the architecture requires it; it must not compete with the action fields as a second source of truth.

### **24.3 Supported fallback actions**

**`REUSE`**

- Deliver the exact same OTP value through the next eligible channel.
- Preserve the original OTP request identity, expiry, verification-attempt count, and one-time-use semantics.
- Do not extend validity or reset attempts.
- Do not create a second independently verifiable OTP for the same logical request.
- Use only when the protected recoverable OTP material is available and authorized for that request.
- If the protected material is missing, expired, undecryptable, or fails authentication, fail closed. Do not silently generate a different code while recording the action as `REUSE`.

**`REGENERATE`**

- Generate a new cryptographically secure OTP under the original request's snapshotted policy, subject to the state-machine rules.
- Invalidate the previous code at the precisely defined safe transition point.
- Preserve the cumulative verification-attempt and abuse counters; do not reset them.
- Define the old/new code validity relationship so two codes cannot unintentionally remain valid at the same time.
- Do not extend the overall validity window unless the snapshotted policy explicitly defines a new request/validity period and the business owner approves that behavior.
- Ensure a failed or ambiguous provider submission cannot leave the user with no usable code when the previous code may still be valid, unless the chosen security policy explicitly prefers fail-closed invalidation and the user-facing behavior is documented.

The design must distinguish same-code fallback reuse from same-code resend reuse. One setting must not implicitly enable the other.

### **24.4 Secure recoverable OTP material for REUSE**

The HMAC digest used for verification is one-way and cannot be used to reconstruct the original OTP. Supporting `REUSE` therefore requires a separate, temporary, encrypted representation of the OTP. This does not permit plaintext-at-rest storage.

The architecture proposal must evaluate and specify:

- authenticated encryption such as AES-256-GCM using a vetted cryptographic library;
- envelope encryption with a managed Key Encryption Key (KEK) held in an approved KMS/secrets-management system and separately protected Data Encryption Keys (DEKs);
- key identifiers/versions and a documented rotation/re-encryption strategy;
- unique nonces for every encryption operation under a given key, with collision-safe generation and validation;
- authenticated additional data (AAD) binding ciphertext to at least tenant ID, OTP request ID, and purpose/context;
- strict tenant/request authorization before decryption;
- a narrowly scoped decrypt service/interface so ordinary API, dashboard, admin, logging and reporting code cannot read recoverable OTP material;
- key access audit, least privilege, operational monitoring and emergency key-revocation behavior;
- short retention and deterministic deletion/cryptographic-erasure rules;
- behavior when KMS is unavailable, a key is rotated/revoked, ciphertext is corrupt, or authentication fails;
- backup and restore implications for encrypted material and key availability;
- a threat model covering database compromise, application compromise, insider access, cross-tenant access, logs, backups and key compromise.

The HMAC digest remains the authoritative verification representation. The encrypted copy exists only to support an approved same-code delivery operation. Never log, return, export, display, or persist the decrypted OTP beyond the minimum in-memory delivery operation. Do not place plaintext OTPs in task payloads, outbox records, broker messages, traces, exception messages, or provider diagnostics. The design must explain how a worker obtains the code without leaking it into durable queue storage.

Delete or render the recoverable encrypted material inaccessible when it is no longer needed, including after expiry, successful verification, lockout, terminal cancellation, or the end of the approved fallback/resend lifecycle. Define safe handling for delayed provider attempts and reconciliation so deletion does not break a still-authorized in-flight delivery. Do not retain encrypted OTP material for general support or analytics.

**No implementation of recoverable OTP storage is authorized by this plan alone.** The design, threat model, key-management approach, data lifecycle, and failure semantics must be reviewed and approved before schema or code changes.

### **24.5 Fallback eligibility and provider outcome handling**

Fallback must be driven by a normalized provider-attempt outcome and an explicit policy, not by a generic exception handler.

The design must separately handle:

- definitive provider rejection before acceptance;
- provider timeout or connection loss with UNKNOWN acceptance;
- provider acceptance followed by a delivery-pending state;
- confirmed downstream delivery failure where the provider supplies trustworthy evidence;
- callback delay, duplicate callback, callback replay and contradictory provider events;
- provider status lookup/reconciliation;
- manual fallback requested by an authorized actor;
- automatic fallback triggered by an approved, measured rule.

Do not automatically send to a second channel when the primary provider outcome is UNKNOWN. Reconcile the original attempt first where the provider supports lookup/callback reconciliation. Otherwise use a documented bounded decision policy that explicitly addresses duplicate delivery, billing, user experience and the possibility that the primary channel accepted the message.

Provider acceptance is not proof of handset delivery. A delayed or missing delivery receipt is not automatically a definitive failure. Never use a generic callback-rate threshold as the sole fallback trigger.

### **24.6 Fallback state machine and atomicity**

Before implementation, produce a transition table/state diagram covering at least:

- OTP request created and queued;
- primary provider submission pending;
- primary provider accepted, rejected or UNKNOWN;
- primary delivery pending, delivered, failed or status unknown where supported;
- fallback eligible, blocked, requested or in progress;
- fallback provider accepted, rejected or UNKNOWN;
- REUSE material available, unavailable, expired or decryption failed;
- REGENERATE prepared, prior code invalidated, new code active/pending;
- verification success, expiry, lockout and cancellation;
- duplicate API request, duplicate worker task and duplicate/late callback.

For each transition specify:

- current state and permitted event;
- next state;
- database transaction boundary and row/uniqueness locks;
- OTP digest and encrypted-material lifecycle;
- verification eligibility during the transition;
- provider attempt and correlation identity;
- wallet reservation/capture/release/reconciliation action;
- idempotency key and duplicate-event behavior;
- customer-visible status and safe retry guidance.

Do not hold a database transaction open during an external provider call. Use durable intent/outbox records and idempotent workers. A state transition must be safe under concurrent verify, resend, fallback, callback and worker-retry operations.

For REGENERATE, explicitly resolve the dangerous interval between invalidating the old OTP and receiving a definitive result for the new provider submission. The architecture must decide whether the old code remains valid until the new submission is accepted, whether a pending state blocks verification, or whether another safe protocol is required. Do not assume that invalidating before network dispatch is universally correct: if the new dispatch is rejected or UNKNOWN, that choice may leave the user without a usable code or may create inconsistent client expectations. Document the chosen trade-off and prove it with failure-injection tests.

### **24.7 Recipient authorization and cross-channel destination changes**

- The fallback destination must be authorized for the same customer/application and recipient identity.
- A phone number cannot be changed through a fallback request.
- SMS-to-Email fallback requires an email address that was previously registered and verified through an approved process, or another explicitly approved proof-of-control workflow.
- Never trust a caller-supplied `authorized_email`, metadata field, tenant ID, or recipient override unless the server verifies it against authoritative records.
- A fallback API must not permit arbitrary redirection to an attacker-controlled destination.
- Mask destination values in dashboards and logs; record only the minimum authorized reference needed for audit and dispatch.

### **24.8 Customer policy configuration and platform guardrails**

Customer fallback configuration should include, where supported:

- primary channel;
- ordered list of eligible fallback channels;
- fallback action (`REUSE` or `REGENERATE`);
- manual versus automatic fallback permission;
- maximum fallback transitions/attempts;
- cooldown between fallback attempts;
- eligible destination references and channel-specific authorization;
- policy version and effective date.

All settings are bounded by platform policy. The platform may disable a channel, prohibit a particular transition, impose stricter cooldown/attempt limits, or require manual fallback. Customer configuration cannot override global fraud controls, provider TPS, wallet controls, regulatory constraints, or platform security policy.

The effective fallback policy must be snapshotted onto the OTP request as described in Section 23.10. A later customer policy edit applies only to new requests unless an explicitly approved migration is performed.

### **24.9 Wallet and billing behavior**

- Resolve and snapshot the applicable price for each provider submission.
- Reserve the required amount atomically before dispatch.
- Do not hold a database transaction open during provider network calls.
- Capture only on provider-confirmed acceptance according to the approved submission-billing rule.
- Release on definitive rejection.
- Reconcile UNKNOWN outcomes before deciding whether to retry, fall back, capture or release.
- Treat each distinct provider submission as its own delivery attempt and billing identity.
- Do not double-capture because of duplicate fallback requests, worker retries or callbacks.
- The commercial decision on whether each distinct accepted fallback submission is separately billable remains governed by Section 18 (D-02) and must be approved before commercial billing.

### **24.10 Required tests before enabling customer-configurable fallback**

Run tests against PostgreSQL with independent connections and realistic transaction isolation. Include:

**Policy and authorization**

- Customer A can configure SMS → WhatsApp with REUSE.
- Customer B can configure SMS → Email with REGENERATE.
- Customer cannot select an unprovisioned channel or another tenant's policy.
- Cross-channel destination override is rejected unless the destination is server-verified and authorized.
- Policy edits do not mutate existing OTP request snapshots.
- Platform limits override customer settings.

**REUSE and cryptography**

- Fallback sends the exact same code when REUSE is selected.
- HMAC verification digest remains authoritative.
- Ciphertext authentication fails safely after tampering.
- AAD mismatch across tenant/request/purpose fails decryption.
- One tenant cannot decrypt another tenant's material.
- KMS/key unavailability and key revocation fail closed without plaintext fallback.
- Key rotation/version migration works without exposing OTP values.
- Encrypted material is deleted/inaccessible at the required lifecycle transitions.
- OTP values never appear in logs, traces, task payloads, outbox records, APIs or dashboards.

**REGENERATE and OTP state**

- New code is cryptographically generated.
- Old/new verification behavior matches the approved transition protocol.
- Attempt counters are preserved.
- Original expiry is not silently extended.
- Concurrent verify and fallback cannot both produce inconsistent success states.
- Provider rejection/UNKNOWN during regeneration follows the documented recovery path.
- No unintended dual-active OTP state exists.

**Provider, queue and billing**

- Definitive rejection, acceptance, UNKNOWN, late callback and duplicate callback.
- Fallback does not trigger blindly on UNKNOWN.
- Duplicate fallback idempotency key does not create another provider attempt.
- Worker crash before/after provider submission and before result persistence.
- Outbox publish duplication and task replay.
- Wallet reservation, capture and release occur exactly once per business event.
- A distinct accepted fallback submission follows the approved billing decision.
- Cooldown and maximum fallback count survive concurrency and channel switching.

**Abuse and resilience**

- Brute-force counters are not reset by fallback or resend.
- Recipient limits apply across channels.
- Fallback loops are prevented.
- Provider outage, KMS outage, Redis outage and PostgreSQL interruption have defined outcomes.
- No race allows verification of a code that the approved state machine has invalidated.

Passing unit tests alone is insufficient. Include PostgreSQL integration/concurrency tests, failure injection, provider sandbox tests where available, and evidence from the exact test command/commit.

### **24.11 Required design-review deliverables before implementation**

The implementation agent must first inspect the actual repository and produce:

1. Current OTP models, policy models, migrations, services, state transitions and API contracts.
2. Current provider adapter, callback, outbox, Celery and wallet/billing flows.
3. A gap analysis against Sections 23 and 24.
4. Recommended normalized policy schema and immutable snapshot structure.
5. Fallback and resend state diagrams plus transition tables.
6. REUSE encryption/key-management architecture and threat model.
7. REGENERATE transition protocol and failure analysis.
8. Recipient authorization and tenant-isolation design.
9. Wallet reservation/capture/release and UNKNOWN reconciliation sequence.
10. API and dashboard changes, including authorization and audit requirements.
11. Migration/backfill/rollback plan, including treatment of existing active OTP requests.
12. PostgreSQL concurrency, security, cryptography, provider and failure-injection test plan.
13. Complexity, operational dependencies, risks and unresolved business decisions.

**Implementation boundary:** this is an investigation and design-review gate. Do not modify application code, models, migrations, API contracts, frontend, provider configuration, or production data for Sections 23 and 24 until the owner has reviewed and explicitly approved the design proposal. Existing unrelated approved sprint work may continue only if it does not pre-empt or conflict with these requirements.

---

## **25. Implementation-plan change control history**

This section records major baseline revisions, architectural design expansions, and sprint transition milestones.

- **v2.0 (25 November 2026):** Initial corrected baseline incorporating confirmed business decisions, single-active OTP invariant, transactional outbox, and financial ledger immutability.
- **v2.1 (25 November 2026):** Added customer-configurable OTP policies, tenant parameter guardrails, and customer-selectable fallback actions (`REGENERATE` and secure same-code `REUSE`).
- **v2.2 (25 November 2026):** Recorded Sprint 8 final remediation and acceptance status (**ACCEPTED** with 81 passed tests on PostgreSQL 18.6). Added comprehensive Sprint 9 Architecture Discovery & Technical Implementation Plan for TRAI DLT Compliance, Carrier Header Routing, and Live Telephony Verification.\n- **v2.3 (26 November 2026):** Owner-approved scope change to Admin and Customer roles only. Removed reseller product scope, panel, ownership hierarchy, commissions, and reseller pricing workflows; revised architecture, data model, dashboards, sprint tasks, security tests, and decision register accordingly.

---

## **26. Sprint 8 Final Implementation and Verification Record (Accepted Baseline)**

**Project:** Validation.SMSIndiaHub.in  
**Company:** Cloud Wireless Technologies (I) Pvt. Ltd.  
**Brand:** SMSIndiaHub  
**Sprint:** 8  
**Acceptance Date:** 25 November 2026  
**Final Status:** **ACCEPTED**  
**Audit Reference:** `SPRINT_8_INDEPENDENT_VALIDATION_AND_ACCEPTANCE_REPORT.md`  
**Test Results Evidence:** `test_results_postgresql.xml` (81 passed) and `test_results.xml` (80 passed, 1 skipped)

### **26.1 Scope Delivered & Verified**

1. **Customer-Configurable OTP Policies (`apps.otp.models.OtpPolicy`):**
   - Configurable code length (4, 6, 8 digits), alphabet (Numeric, Alphanumeric), generation rules (`NUMERIC_STANDARD`, `ALPHANUMERIC_STANDARD`, `ALPHANUMERIC_NO_AMBIGUOUS`).
   - Configurable TTL (30s to 900s), max attempts (1 to 10), resend limits (1 to 5), and resend cooldowns (15s to 300s).
   - Recipient rate-limit quotas (window and daily limits).
   - Immutable `policy_snapshot` JSON captured at request creation for tamper-proof lifetime execution.

2. **Cryptographic Security for Same-Code REUSE (`apps.otp.crypto.py`):**
   - AES-256-GCM authenticated encryption for transient recoverable OTP material (`encrypted_otp_material`).
   - Initialization Vector (IV): 12-byte cryptographically secure random bytes generated per encryption.
   - Authentication Tag: 16-byte GCM authentication tag verifying ciphertext integrity.
   - Production failure closure: system strictly refuses to boot in production (`DEBUG=False`) if encryption keys are missing; derivation from Django `SECRET_KEY` eliminated.
   - Multi-version key rotation support (`OTP_ENCRYPTION_KEYS = {version: key}`). In-flight OTPs decrypt under older key versions; retired keys fail closed (`ValidationException`).
   - Ephemeral lifetime: encrypted material nullified on terminal state (VERIFICATION, EXPIRY, or LOCKOUT).

3. **PostgreSQL Concurrency Serialization & Advisory Locking (`apps.otp.services.py`):**
   - PostgreSQL transaction-level advisory locks (`pg_advisory_xact_lock(hashtext('otp_rate_limit:tenant:recipient'))`) serializing concurrent request bursts per recipient.
   - Rate limit and cooldown evaluations enclosed within database transactions to eliminate concurrent bypass windows.
   - Multi-threaded concurrency verification (4 threads) confirmed zero quota leaks or cooldown bypasses.

4. **REGENERATE & REUSE Failure Semantics:**
   - Formalized handling for carrier outcomes: `ACCEPTED` (capture reservation, activate OTP), `REJECTED` (release reservation, mark rejected, terminate session to prevent dual-active replay), and `UNKNOWN` (hold reservation, mark `RECONCILIATION_REQUIRED`).
   - Single-active OTP guarantee per `(tenant, application, recipient)` invariant strictly maintained.

5. **Financial Ledger Immutability:**
   - `WalletTransaction` guarded by `ImmutableQuerySet` and `ImmutableManager`, blocking updates to financial balances and blocking deletions entirely.

6. **Independent Verification Evidence:**
   - PostgreSQL 18.6 daemon verified running on port 5432 with SCRAM-SHA-256.
   - `test_results_postgresql.xml`: **81 of 81 tests executed and passed (0 failed, 0 errors, 0 skipped)** in 312.69s.
   - `test_results.xml`: **80 passed, 1 skipped** (PostgreSQL-specific advisory lock test skipped) in 196.98s.
   - Next.js 14.2.18 production build: Compiled with 0 errors and 0 lint warnings; 4/4 static pages prerendered.

---

## **27. Sprint 9 Architecture Discovery & Technical Implementation Plan: TRAI DLT Compliance, Carrier Header Routing and Live Telephony Verification**

**Project:** Validation.SMSIndiaHub.in  
**Company:** Cloud Wireless Technologies (I) Pvt. Ltd.  
**Brand:** SMSIndiaHub  
**Sprint:** 9  
**Status:** **ARCHITECTURE & PLANNING PROPOSAL — Awaiting explicit user approval before implementation**  
**Document Authority:** Section 27 supplements the v2.1 baseline without modifying canonical invariants.

---

### **27.1 Executive Summary & Telephony Background**

In India, commercial and transactional mobile communications are governed by the Telecom Regulatory Authority of India (TRAI) under the **Telecom Commercial Communications Customer Preference Regulations, 2018 (TCCCPR 2018)**.

Under this regulatory framework, SMS messages cannot be delivered through telecom carriers without strict pre-registration across enterprise telecom Distributed Ledger Technology (DLT) portals (e.g. Vilpower, Jio DLT, Airtel DLT, PingConnect, BSNL DLT).

Every commercial SMS delivery requires:

1. **Principal Entity ID (PE ID):** The 19-digit numerical corporate identifier of the enterprise.
2. **Sender Header (Header / Sender ID):** Exactly 6 alphabetic uppercase characters registered under Service Implicit or Service Explicit categories for OTP messages.
3. **Content Template ID:** The 19-digit approved numerical template identifier.
4. **Template Matching:** The exact SMS message text must match the approved template pattern with variable placeholders (`{#var#}` or `{%s%}`).

Any submission to a telecom gateway that violates these parameters results in immediate carrier drops, operator penalty fines, or gateway termination.

Sprint 9 establishes platform-grade DLT compliance, multi-carrier sender header routing, real-time message template linting, asynchronous DLR webhook ingestion, and live telephony delivery verification for the SMSIndiaHub production gateway.

---

### **27.2 Module 1: TRAI DLT Regulatory Compliance Architecture**

#### **1. Regulatory Entities & Parameters**

- **Principal Entity ID (PE ID):** 19-digit numerical corporate identifier registered with Indian telecom operators. Mandatory in all commercial telecommunication payloads.
- **Sender Header (Header / Sender ID):** Exactly 6 alphabetic uppercase characters (e.g. `SMSHUB`, `SIHOTP`, `VK-AUTH`) registered under Service Implicit or Service Explicit categories for OTP messages.
- **Content Template ID:** 19-digit numerical identifier approved on operator DLT portals.
- **Template Body & Variable Rules:** Approved template string containing variable placeholders (`{#var#}` or `{%s%}`). Variables must represent transient data (e.g. OTP code, expiry minutes, brand name) and must not exceed regulatory character limits (typically $\le 30$ characters per variable).

#### **2. Pre-Dispatch DLT Validation Engine (`DltValidationEngine`)**

- **Fail-Closed Principle:** Pre-dispatch validation must occur locally before network egress to the telecom gateway or queue dispatch.
- **Regex Pattern Generator:** Converts approved DLT template body (e.g., `Your OTP for SMSIndiaHub verification is {#var#} and is valid for {#var#} minutes. Do not share.`) into a strict regex:
  $$\text{Regex: } \verb|^Your OTP for SMSIndiaHub verification is ([A-Za-z0-9]{4,8}) and is valid for (\d{1,2}) minutes\. Do not share\.$|$$
- **Variable Sanitization:** Checks that extracted variables contain no illegal control characters, line breaks, or SQL/script injections.
- **Zero-Egress Rejection:** If the rendered message text does not match the approved DLT template regex, or if the header/template ID is not approved, the engine immediately rejects the request with `DLT_VALIDATION_ERROR`, transitions `OtpRequest` to `REJECTED`, and releases any reserved wallet balance without incurring carrier costs.

---

### **27.3 Module 2: Carrier Header Routing & Dynamic Provider Selection**

#### **1. Header Ownership & Whitelisting**

- **Model `CarrierHeader`:** Allows tenants to register their own approved 6-character sender headers or bind to platform-shared headers.
- **Tenant Isolation:** API requests specifying a custom `sender_id` must verify that the tenant owns the header and that its status is `APPROVED`. Unauthorized header requests are rejected with `HTTP 403 Forbidden` (`UNAUTHORIZED_SENDER_HEADER`).

#### **2. Routing Engine Architecture (`TelephonyRoutingEngine`)**

- **Destination-Aware Routing:** Recipient number analysis:
  - Country code: Domestic India (`+91`) vs International (E.164 without `+91`).
  - Domestic Indian traffic enforces DLT parameters. International traffic bypasses DLT checks and routes to global carrier providers (e.g., Infobip/Twilio) using international sender IDs.
- **Dynamic Provider Selection & Failover:**
  - Primary Route: SMSIndiaHub Live Gateway (`SmsIndiaHubLiveAdapter`) via `gwid=2` (transactional DLT route).
  - Secondary Route: Backup carrier gateway or mock adapter for test environments.
  - Automated Failover Policy: If primary gateway times out (`GATEWAY_HTTP_TIMEOUT`) or returns 5xx HTTP errors, routing engine assesses provider circuit-breaker state and routes subsequent outbox attempts through healthy secondary adapters.
- **Standardized Telecom Outcome Classification:**
  - Standardizes raw gateway responses into canonical `ProviderOutcome`:
    - `ACCEPTED`: ErrorCode `000` / HTTP 200 "Success" $\rightarrow$ Confirms message accepted into carrier SMSC queue.
    - `REJECTED`: ErrorCode `001`, `006`, `010`, "DND Block", "Invalid Header", "DLT Template Mismatch" $\rightarrow$ Permanent carrier failure.
    - `UNKNOWN`: Socket timeout, Connection reset, HTTP 502/503/504 $\rightarrow$ Ambiguous state requiring reconciliation.

---

### **27.4 Module 3: DLR Webhook Ingestion & Asynchronous Delivery Verification**

#### **1. Webhook Receiver Engine (`DlrWebhookReceiver`)**

- **Endpoint:** `POST /api/v1/telephony/dlr/webhook/` (and provider-specific alias `POST /api/v1/telephony/dlr/smsindiahub/`).
- **High-Throughput Asynchronous Ingestion:** Ingest raw callback payload directly into `DeliveryReportEvent` audit log and return `HTTP 200 OK` in $< 25\text{ ms}$ to prevent telecom carrier timeout/backlog.
- **Background Task Dispatch:** Trigger Celery task `process_dlr_event(event_id)` for asynchronous processing.

#### **2. Security, Signature & Token Verification**

- **Webhook Authentication:** Validate SHA-256 HMAC signature or secret webhook query token (`?token=<webhook_secret>`).
- Reject unauthorized webhook attempts with `HTTP 401 Unauthorized` without exposing internal gateway errors.

#### **3. Deduplication & Idempotent Processing**

- Telecom carriers frequently deliver duplicate DLRs due to network retries.
- Deterministic idempotency lock: `dlr_lock:{provider_name}:{provider_reference_id}:{dlr_status}`.
- Check whether `DeliveryAttempt` is already in a terminal delivery state (`DELIVERED` or `DELIVERY_FAILED`). If so, record callback as duplicate and safely exit.

#### **4. State Transitions & Delivery Lifecycle**

- Map carrier status codes to platform `DeliveryStatus`:
  - `DELIVRD` / `1` / "Delivered" $\rightarrow$ `DeliveryStatus.DELIVERED`
  - `UNDELIV` / `EXPIRED` / `REJECTD` / `FAILED` $\rightarrow$ `DeliveryStatus.DELIVERY_FAILED`
- **Lifecycle Invariant:**
  - Delivery state updates NEVER invalidate or revert an already `VERIFIED` OTP.
  - If an OTP was already verified by the user before DLR arrival, `DeliveryAttempt.status` updates to `DELIVERED` or `DELIVERY_FAILED`, but `OtpRequest.status` remains `VERIFIED`.

#### **5. Financial Settlement & Reconciliation**

- **Submission Billing Invariant:** Commercial pricing bills upon carrier acceptance (`ACCEPTED`). Telecom carriers charge for SMS submission regardless of handset delivery (e.g. handset switched off, out of coverage, or inbox full).
- If provider returns late `REJECTED` DLR (indicating non-chargeable network drop by carrier), trigger `DeliveryReconciliationService` to adjust/refund customer wallet.

---

### **27.5 Module 4: Database & API Design**

#### **1. Data Model Specifications**

##### **A. `CarrierHeader`**

- `id`: UUID (Primary Key)
- `tenant`: ForeignKey('tenants.Tenant', on_delete=CASCADE, related_name='carrier_headers')
- `header`: CharField(max_length=6) [Validated: Exactly 6 uppercase alphabetic characters]
- `pe_id`: CharField(max_length=19) [Validated: 19 digits]
- `category`: CharField(choices=[('SERVICE_IMPLICIT', 'Service Implicit (OTP)'), ('SERVICE_EXPLICIT', 'Service Explicit'), ('TRANSACTIONAL', 'Transactional')])
- `status`: CharField(choices=[('PENDING', 'Pending Approval'), ('APPROVED', 'Approved'), ('REJECTED', 'Rejected')])
- `is_default`: BooleanField(default=False)
- `created_at`, `updated_at`: DateTimeField

##### **B. `DltTemplate` Extensions**

- Add `carrier_header`: ForeignKey('CarrierHeader', on_delete=PROTECT, null=True, blank=True)
- Add `pe_id`: CharField(max_length=19, blank=True)
- Add `variable_count`: PositiveSmallIntegerField(default=1)
- Add `compiled_regex`: TextField(blank=True, help_text="Pre-compiled regular expression for rapid matching")

##### **C. `DeliveryReportEvent`**

- `id`: UUID (Primary Key)
- `provider_name`: CharField(max_length=64, db_index=True)
- `provider_reference_id`: CharField(max_length=128, db_index=True)
- `status_code`: CharField(max_length=32)
- `raw_payload`: JSONField(default=dict)
- `headers`: JSONField(default=dict)
- `client_ip`: GenericIPAddressField(null=True, blank=True)
- `is_processed`: BooleanField(default=False, db_index=True)
- `processed_at`: DateTimeField(null=True, blank=True)
- `error_message`: TextField(blank=True)
- `created_at`: DateTimeField(auto_now_add=True, db_index=True)

#### **2. REST API Specification**

- `GET /api/v1/dlt/headers/`: List tenant's registered sender headers.
- `POST /api/v1/dlt/headers/`: Register new 6-character sender header (Tenant-isolated).
- `GET /api/v1/dlt/templates/`: List tenant's approved DLT templates.
- `POST /api/v1/dlt/templates/`: Register new DLT template with `dlt_template_id`, `header`, and body. Automatically generates and validates regex.
- `POST /api/v1/telephony/dlr/webhook/`: Public carrier callback endpoint (asynchronous, rate-limited, token-authenticated).

---

### **27.6 Module 5: Security, Anti-Fraud & Financial Integrity**

1. **Anti-Spoofing & Header Isolation:**
   - Prevent Header Injection: Tenants cannot specify arbitrary `sender_id` strings. Every `sender_id` must match an approved `CarrierHeader` belonging to the tenant.
   - Cross-tenant header isolation: Header belonging to Tenant A cannot be used by Tenant B.
2. **Financial Accounting Invariants:**
   - Reservation upon submission (`WalletService.reserve_funds`).
   - Capture upon provider acceptance (`WalletService.capture_reservation` on `ACCEPTED`).
   - Release upon local DLT validation failure or carrier rejection (`WalletService.release_reservation` on `REJECTED`).
   - Audit Trail: Immutable ledger records with correlation IDs linking every wallet debit/credit to `DeliveryAttempt` and `CarrierHeader`.

---

### **27.7 Module 6: Testing & Verification Strategy**

1. **Test Suite Organization:**
   - `test_dlt_validation.py`: Unit tests for header validation, 19-digit numerical format, variable extraction, regex matching, and zero-egress rejection.
   - `test_carrier_header_routing.py`: Integration tests for header authorization, tenant isolation, operator routing, and failover mechanics.
   - `test_dlr_webhook.py`: Webhook receiver tests covering valid signatures, invalid tokens, duplicate callbacks, out-of-order delivery reports, and `DeliveryAttempt` status updates.
   - `test_telephony_concurrency.py`: Concurrency test simulating simultaneous DLR webhooks and OTP verification race conditions.
   - `test_telephony_financial_reconciliation.py`: Tests for reservation capture, carrier rejection refunds, and idempotent billing.
2. **Acceptance Gate Requirements:**
   - 100% pass across all new telephony tests.
   - Zero regressions across the 81 existing PostgreSQL 18.6 test suite.
   - Next.js production build succeeds with zero errors.

---

### **27.8 Module 7: Feature Classification & Baseline Traceability**

| Feature / Capability                     | Classification                 | Traceability / Rationalization                                                                              |
| ---------------------------------------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| **TRAI 6-character Header Validation**   | `REQUIRED`                     | Mandatory regulatory constraint under TRAI TCCCPR 2018.                                                     |
| **19-digit PE ID & Template ID Check**   | `REQUIRED`                     | Mandatory for Indian telecom SMSC acceptance.                                                               |
| **Pre-Dispatch Template Regex Matching** | `REQUIRED`                     | Protects customer wallet from carrier mismatch drop fines.                                                  |
| **SMSIndiaHub Live Adapter DLT Params**  | `REQUIRED`                     | Implements required parameters (`sid`, `templateid`, `gwid=2`).                                             |
| **DLR Webhook Receiver Endpoint**        | `REQUIRED`                     | Ingests delivery reports from telecom gateway.                                                              |
| **DLR Idempotency & Deduplication**      | `REQUIRED`                     | Prevents race conditions from carrier callback retries.                                                     |
| **Late DLR Reconciliation**              | `REQUIRED`                     | Resolves ambiguous UNKNOWN attempts and non-billable drops.                                                 |
| **Multi-Carrier Secondary Route**        | `OPTIONAL`                     | Enhances reliability if secondary carrier credentials exist.                                                |
| **Automated Direct DLT Portal API Sync** | `FUTURE SCOPE`                 | Direct telecom portal API sync requires carrier-side operator agreements.                                   |
| **Real-Time MNP SS7 HLR Querying**       | `FUTURE SCOPE`                 | Requires specialized SS7 telecom dip links.                                                                 |
| **Handset Failure Refund Policy**        | `BLOCKED BY BUSINESS DECISION` | Baseline is submission billing (`ACCEPTED`). Refund on handset failure requires commercial policy approval. |

---

## **28. Implementation-plan change control & sign-off**

Approval requirements for transitioning Sprint 9 from planning proposal to active execution:

1. Technical architecture review of DLT data models and DLR webhook state machine.
2. Confirmation of telecom gateway callback signature method and IP ranges.
3. Explicit user approval before authoring code or migrations.

Do not write Sprint 9 code or create migrations until explicit user approval is granted.

### **28.1 Two-role product scope guard**

The only product roles are **Admin** and **User/Customer**. No reseller panel, reseller role, reseller hierarchy, reseller commission, reseller wallet, or reseller-to-customer management workflow may be added unless the product owner approves a future scope change.

Before removing any existing reseller-related implementation, inspect references, migrations, financial records, permissions, API contracts, and customer ownership dependencies. Prefer safe deprecation and data-preserving migrations over destructive deletion. This plan change is documentation scope control; it is not authorization to modify the codebase or database.
