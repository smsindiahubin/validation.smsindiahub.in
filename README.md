# Validation.SMSIndiaHub.in

> **Unified Multi-Channel OTP Authentication & Verification SaaS Platform**  
> **Brand:** SMSIndiaHub · **Organization:** Cloud Wireless Technologies (I) Pvt. Ltd. · **Production Domain:** `https://validation.smsindiahub.in`

---

## Table of Contents
1. [Overview](#1-overview)
2. [Core Technology Stack — Why Each Component Exists](#2-core-technology-stack--why-each-component-exists)
3. [Supported Verification Channels & Provider Gateways](#3-supported-verification-channels--provider-gateways)
4. [Platform Capabilities & Architecture](#4-platform-capabilities--architecture)
5. [Repository Structure](#5-repository-structure)
6. [Quick Start — Local Development (`localhost:3000`)](#6-quick-start--local-development-localhost3000)
7. [API Quick Reference](#7-api-quick-reference)
8. [Scheduled Maintenance & Operations Commands](#8-scheduled-maintenance--operations-commands)
9. [Security Model](#9-security-model)
10. [Production Deployment (Hostinger VPS + GitHub + PostgreSQL)](#10-production-deployment-hostinger-vps--github--postgresql)
11. [Specifications & Operational Docs](#11-specifications--operational-docs)

---

## 1. Overview

**Validation.SMSIndiaHub.in** is a multi-tenant OTP verification, fallback orchestration, and missed-call verification platform backed by an immutable prepaid wallet ledger. Businesses integrate a single unified REST API (`X-API-Key`) to dispatch, verify, and fail over OTPs across **SMS, WhatsApp, Voice IVR/TTS, Email, and Missed Call**, while administrators manage accounts, pricing, templates, DID inventory, wallets, and security alerts through a dedicated Super Admin CRM.

---

## 2. Core Technology Stack — Why Each Component Exists

| Layer | Technology | Why We Added It & What It Does |
| :--- | :--- | :--- |
| **Backend** | **Python / Django 5.1 + DRF + Gunicorn + WhiteNoise** (`backend/`) | Acts as the **authoritative API engine and security boundary**. Enforces API key & session auth, generates/hashes OTPs (`HMAC-SHA256`), encrypts sensitive credentials/keys (`AES-256-GCM`), executes two-phase prepaid wallet reservations (`reserve → capture / release`), orchestrates channel fallback, processes carrier DLR/Missed Call webhooks, serves OpenAPI docs (`/api/docs/`), and powers Super Admin CRM endpoints. |
| **Frontend** | **Next.js 14.2 + React 18 + TypeScript + Tailwind CSS** (`frontend/`) | Delivers three tailored interfaces: the **Customer Developer Dashboard** (`/`) for API keys, live OTP testing, an **API Errors & Fixes** diagnostic guide, multi-provider channel credentials/templates with live previews, wallet balance/recharges, reports, and missed-call logs; the **Super Admin CRM** (`/admin`) for tenant provisioning, team managers, custom pricing, wallet adjustments, traffic analytics, and alert sweeps; and the **Super Admin Live API Demo** (`/api_verification_demo`) for live 4-channel client demonstrations. Also proxies `/api/*` to Django cleanly via `next.config.mjs`. |
| **PostgreSQL** | **PostgreSQL 16** (`postgres`) | Serves as the **durable system of record and concurrency barrier**. Provides ACID transactions and row-level locking (`select_for_update`) so concurrent OTP requests can never overspend a tenant wallet or leave duplicate active OTP codes. Stores immutable wallet ledger entries (`WalletTransaction`), encrypted API keys, audit logs (`AuditLog`), OTP request states, DLT templates, and missed-call DID mappings. |
| **Redis** | **Redis 7.2** (`redis`) | Provides **sub-millisecond in-memory caching** (`django.core.cache.backends.redis.RedisCache`). Enforces distributed brute-force protection across workers—tracking failed login lockouts (`5` attempts → `30-minute` lockout per email+IP) and password-reset OTP rate limits (`5` / `30 min` per email and `10` / `30 min` per IP)—and acts as `CELERY_RESULT_BACKEND` when async workers are enabled. |
| **RabbitMQ** | **RabbitMQ 3.13** (`rabbitmq`, dev stack) | Included in `docker-compose.yml` (`5672` AMQP / `15672` Management UI) and wired as `CELERY_BROKER_URL` (`celery[redis,rabbitmq]`) to support **decoupled asynchronous message queuing and background retries** as traffic scales. Currently, HTTP OTP dispatch & fallback run synchronously with persistent `OutboxEvent` / `DeliveryAttempt` tracking and scheduled CLI reconcilers (`reconcile_pending_deliveries`), with RabbitMQ ready whenever dedicated Celery worker processes are attached. |

---

## 3. Supported Verification Channels & Provider Gateways

| Channel | Upstream Provider / Endpoint | Key Capabilities |
| :--- | :--- | :--- |
| **SMS OTP** | SMSIndiaHub MT (`https://cloud.smsindiahub.in/api/mt/SendSMS`) | HTTPS `GET` query dispatch with TRAI DLT validation (`Sender ID`, `DLTTemplateId`, `PEId`, `APIKey`), GSM-7 / Unicode segment calculation, and DLR webhook callback auto-fallback. |
| **WhatsApp OTP** | Omni / Meta Cloud API (`https://omni.smsindiahub.in/v23.0/{phone_number_id}/messages`) | Per-tenant Omni API key, Phone Number ID, WABA ID, language, optional `COPY_CODE` button, custom `{{OTP}}` body, and strict SSRF URL allowlisting (`omni.smsindiahub.in`, `graph.facebook.com`). |
| **Voice IVR / TTS OTP** | SMSIndiaHub Voice (`https://voice.smsindiahub.in/vb-api/v2/broadcasting`) | Text-to-Speech outbound verification calls (`userId`, `userToken`, `planId`, `language`, `repeat_count`) with pause-comma digit formatting (`1,,,,,2,,,,,3,,,,,4`), configurable spoken script (`{{OTP}}`), and character-length warnings. |
| **Email OTP (7 Providers)** | SendGrid · Zoho ZeptoMail (`.in`/`.com`) · Brevo · Resend · Mandrill · Gmail · Amazon SES / Custom SMTP | Per-tenant **active gateway selection** with independent encrypted credential/template storage (`provider_profiles`), optional provider template IDs/slugs or direct `##var##` HTML/text body, HTML/CRLF sanitization, Custom SMTP SSRF protection, plus failover via `authorized_email`. |
| **Missed Call** | Dedicated DID Inbound Webhook + Simulator | Tenant-isolated assigned DID numbers (`MissedCallNumber`), automatic **VERIFIED** inbound call ingestion (`InboundCallEvent`), per-verified-call wallet billing, verification badges, and authenticated dashboard test simulation (`/api/v1/telephony/missed-call/simulate/`). |

---

## 4. Platform Capabilities & Architecture

- **Single Unified Integration:** Customers authenticate server-to-server calls via `X-API-Key` (`val_live_<prefix>_<secret>`) with scoped permissions (`otp:send`, `otp:verify`, `reports:read`) and optional per-tenant IP allowlisting (`TenantIpRule`).
- **Atomic Prepaid Billing:** Every OTP send/fallback snapshots per-tenant channel rates (`ServicePrice`), reserves funds atomically under row lock, captures only on provider `ACCEPTED`, and releases automatically on `REJECTED` or timeout reconciliation.
- **Policy-Driven Fallback Engine:** Supports automatic failover (`auto_fallback: true`), carrier DLR failure failover (`/api/v1/delivery/callbacks/smsindiahub/`), manual fallback (`/api/v1/otp/fallback/`), zero dual-active codes, preserved abuse attempt counters, and anti-redirection rules.
- **PostgreSQL & Docker Reliability:** Persistent connection pooling (`DB_CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`), composite OTP/wallet/delivery reporting indexes, and bounded Docker container log rotation (`max-size: 20m`).
- **Notifications & Admin CRM:** Instant transactional emails (via SendGrid / SMTP with Admin `Bcc` replica) for account onboarding, wallet credits/debits, low-balance threshold alerts (`balance <= threshold`), account status actions (`Activate`, `Deactivate`, `Suspend`), password-reset OTPs, and multi-tier renewal alerts (`15d`, `7d`, `0d`, `EXPIRED`). Plus an exclusive Super Admin **Live 4-Channel API Demo** (`/api_verification_demo`).

---

## 5. Repository Structure

```text
validation_smsindiahub_in/
├── backend/                          # Django 5.1 + DRF Modular Monolith
│   ├── apps/
│   │   ├── accounts/                 # Users, auth, forgot-password OTP, impersonation, Admin CRM views
│   │   ├── api_keys/                 # X-API-Key generation, SHA-256 auth, scopes, IP allowlists
│   │   ├── applications/             # Tenant application metadata
│   │   ├── audit/                    # Immutable audit logs, support trace & retention purge
│   │   ├── delivery/                 # Fallback engine, DLR webhook, outbox relay & timeout reconciliation
│   │   ├── otp/                      # Core OTP engine, HMAC hashing, AES-256-GCM crypto, policy APIs
│   │   ├── pricing/                  # Channel base & per-tenant pricing resolution
│   │   ├── providers/                # Tenant SMS/WhatsApp/Voice & 7-provider Email adapters & config views
│   │   ├── reporting/                # Usage, delivery, ledger transaction reports & CSV exports
│   │   ├── telephony/                # Missed Call DID inventory, records, webhook & simulate API
│   │   ├── templates/                # Multi-service DLT & channel template management
│   │   ├── tenants/                  # Customer tenant lifecycle & team assignment
│   │   └── wallet/                   # Wallet balance, immutable ledger, recharge requests & alerts
│   ├── common/                       # Notifications, health checks, webhook & SSRF security, exceptions
│   ├── config/settings/              # base.py, local.py, production.py
│   ├── requirements/                 # base.txt, local.txt, production.txt
│   ├── tests/                        # Pytest suite covering auth, wallet, OTP, fallback & security
│   ├── .env.production.example       # Server environment blueprint
│   └── Dockerfile                    # Production Gunicorn container
├── frontend/                         # Next.js 14.2 Developer Portal & Admin CRM
│   ├── src/app/page.tsx              # Customer Dashboard UI (/)
│   ├── src/app/admin/page.tsx        # Super Admin CRM UI (/admin)
│   ├── src/app/api_verification_demo/page.tsx # Super Admin 4-Channel Live Demo (/api_verification_demo)
│   ├── next.config.mjs               # /api/* rewrite proxy to Django backend
│   ├── .env.production.example       # Frontend backend-proxy env blueprint
│   └── Dockerfile                    # Production Next.js container
├── deploy/nginx/                     # Hostinger / VPS Nginx reverse proxy configuration
├── docs/                             # Threat model, DR runbooks, architecture & failover guides
├── docker-compose.yml                # Local dev services (PostgreSQL, Redis, RabbitMQ)
├── docker-compose.prod.yml           # Full production stack (Postgres, Redis, Backend, Frontend)
├── DEPLOYMENT_GUIDE_WALKTHROUGH.md   # Complete Hostinger VPS + GitHub + PostgreSQL deploy guide
└── .env.example                      # Local development environment template
```

---

## 6. Quick Start — Local Development (`localhost:3000`)

### Prerequisites
- Python `3.11+`
- Node.js `20 LTS`
- Docker Desktop *(or local PostgreSQL 16 + Redis 7.2)*

### Step 1: Start Infrastructure Databases
```bash
docker compose up -d
```
*(Starts PostgreSQL on `5432`, Redis on `6379`, and RabbitMQ on `5672` / `15672`.)*

### Step 2: Configure Environment & Start Backend (`http://127.0.0.1:8000`)
Copy `.env.example` to `.env` (or `backend/.env`), then run:

**Windows PowerShell:**
```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements\local.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements/local.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

### Step 3: Start Frontend (`http://localhost:3000`)
```bash
cd ../frontend
npm install
npm run dev
```

Open:
- **Customer Portal:** `http://localhost:3000/`
- **Super Admin CRM:** `http://localhost:3000/admin`
- **Super Admin API Demo:** `http://localhost:3000/api_verification_demo`
- **Interactive OpenAPI Swagger Docs:** `http://localhost:3000/api/docs/`
- **Health Check:** `http://localhost:3000/api/health/`

---

## 7. API Quick Reference

All server-to-server OTP endpoints use `http://localhost:3000` (local) or `https://validation.smsindiahub.in` (production) with header `X-API-Key: <YOUR_SECRET_KEY>`.

| Purpose | Method & Path | Scope / Auth |
| :--- | :--- | :--- |
| **Send OTP** | `POST /api/v1/otp/send/` | `otp:send` |
| **Verify OTP** | `POST /api/v1/otp/verify/` | `otp:verify` |
| **Manual Channel Fallback** | `POST /api/v1/otp/fallback/` | `otp:send` |
| **Request Status / History** | `GET /api/v1/otp/requests/` · `GET /api/v1/otp/requests/{request_id}/` | `reports:read` |
| **Wallet Balance & Alerts** | `GET /api/v1/wallet/balance/` · `POST /api/v1/wallet/alert-settings/` | Tenant Auth |
| **Usage & Delivery Reports** | `GET /api/v1/reports/usage/` · `GET /api/v1/reports/delivery/` · `/export/` | Tenant Auth |
| **Tenant Email Config (7 Providers)** | `GET/POST /api/v1/providers/email-config/` | Tenant Auth |
| **Live Multi-Provider Email Dispatch** | `POST /api/v1/providers/email-dispatch/` | Tenant Auth |
| **Super Admin API Demo Config/Test** | `GET/POST /api/v1/admin/customers/demo-config/` · `POST .../demo-otp/send/` · `.../verify/` | Super Admin |
| **SMS DLR Webhook** | `GET/POST /api/v1/delivery/callbacks/smsindiahub/` | Webhook Secret |
| **Missed Call Webhook** | `GET/POST /api/v1/telephony/missed-call/webhook/` | Webhook Secret |

---

## 8. Scheduled Maintenance & Operations Commands

Run from `backend/` (with `DJANGO_SETTINGS_MODULE=config.settings.production` in production):

| Command | Schedule | Purpose |
| :--- | :--- | :--- |
| `python manage.py send_renewal_and_low_balance_alerts` | Daily (`0 9 * * *`) | Dispatches `15d`, `7d`, `0d`, and `EXPIRED` renewal emails + 24h cooldown low-balance alerts with Admin `Bcc`. |
| `python manage.py reconcile_pending_deliveries --stale-minutes 10` | Every 10 min (`*/10 * * * *`) | Releases wallet reservations for timed-out `UNKNOWN` delivery attempts. |
| `python manage.py rotate_encryption_key --old-key ... --new-key ...` | On key migration | Atomically re-encrypts `ApiKey`, customer admin passwords, and active OTP materials under a new `OTP_ENCRYPTION_KEY`. |

---

## 9. Security Model

- **Secrets & Key Separation:** `DJANGO_SECRET_KEY`, `OTP_SECRET_PEPPER`, and `OTP_ENCRYPTION_KEY` (`AES-256-GCM` with per-tenant HKDF context) are strictly separated. `config/settings/production.py` fails closed on startup if dev defaults remain.
- **API, Brute-Force & Webhook Protection:** Login lockout after `5` failed attempts (`30-minute` lock per email+IP with remaining time reporting), forgot-password rate limiting (`5 / 30 min` per email and `10 / 30 min` per IP + `60s` cooldown), constant-time `SHA-256` API key hashing, tenant suspension/expiry enforcement (`account_renewal_date` & `expires_at`), CIDR-aware `TRUSTED_PROXY_IPS`, SSRF allowlist on external WhatsApp URLs (`omni.smsindiahub.in`, `graph.facebook.com`) and private/loopback/metadata IP blocking on Custom SMTP hosts (`validate_safe_external_hostname`), HMAC/shared-secret validation on carrier webhooks (`WEBHOOK_REQUIRE_SECRET=True`), AES-256-GCM per-provider credential encryption (`provider_profiles`), and HTML/CRLF escaping across all 7 Email gateways.
- **Dual-Environment Isolation:** `.gitignore` ignores `.env` and `.env.*` (while keeping `.env.example` and `.env.production.example` tracked), allowing local testing on `localhost` and live deployment on `validation.smsindiahub.in` from the same GitHub repository without leaking or overwriting secrets.

---

## 10. Production Deployment (Hostinger VPS + GitHub + PostgreSQL)

See the complete step-by-step guide in **[DEPLOYMENT_GUIDE_WALKTHROUGH.md](./DEPLOYMENT_GUIDE_WALKTHROUGH.md)** covering:
- Single monorepo GitHub workflow
- Hostinger DNS, PostgreSQL & Redis setup (Docker Compose via `docker-compose.prod.yml` or bare-metal `systemd`)
- Server `.env` & strong secret generation
- Nginx reverse proxy + Let's Encrypt HTTPS (`deploy/nginx/validation.smsindiahub.in.conf`)
- Production cron jobs, backups & carrier webhook configuration

---

## 11. Specifications & Operational Docs

- [Deployment Guide Walkthrough](./DEPLOYMENT_GUIDE_WALKTHROUGH.md)
- [Threat Model](./docs/security/threat-model.md)
- [Provider Failover & Reconciliation Runbook](./docs/operations/provider-failover-and-reconciliation.md)
- [Disaster Recovery & Backup Runbook](./docs/operations/disaster-recovery-and-backup.md)
- [Incident Response & Key Rotation](./docs/operations/incident-response-and-rotation.md)
- [UI Design System](./docs/architecture/ui-design-system.md)
- [Version Matrix](./docs/architecture/version-matrix.md)
