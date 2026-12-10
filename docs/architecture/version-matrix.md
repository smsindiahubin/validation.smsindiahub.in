# Validation.SMSIndiaHub.in — Version Matrix & Compatibility Baseline
**Document Version:** 1.1  
**Status:** Production Baseline  

---

## 1. Pinned Technology Stack Matrix

| Component | Target Version | Host/Container State | Compatibility Notes |
|---|---|---|---|
| **Python** | `3.13.15` | Verified at `C:\Users\CC\AppData\Local\Programs\Python\Python313\` | Core backend runtime. Supported by Django 5.1+. |
| **Django** | `5.1.15` (`>=5.1.3,<5.2`) | Pinned range in `backend/requirements/base.txt` | Modern release with async view support & connection pooling (`CONN_MAX_AGE`). |
| **Django REST Framework** | `3.15.2` | Pinned in `backend/requirements/base.txt` | REST API layer with OpenAPI schema generation. |
| **Database Driver** | `psycopg[binary] 3.2.3` | Pinned in `backend/requirements/base.txt` | Modern Psycopg 3 with native connection pooling and async support. |
| **Node.js** | `v24.19.0` | Verified at `C:\Program Files\nodejs\node.exe` | High-performance JS runtime. Compatible with Next.js 14/15. |
| **npm** | `v11.17.0` | Verified at `C:\Program Files\nodejs\npm.cmd` | Package manager for frontend dependencies. |
| **Next.js** | `14.2.18` (or `15.0.3`) | Pinned in `frontend/package.json` | React App Router framework for enterprise dashboards. |
| **React** | `18.3.1` | Pinned in `frontend/package.json` | Strict mode enabled. |
| **TypeScript** | `5.6.3` | Pinned in `frontend/package.json` | Strict typing enabled (`noImplicitAny`, `strictNullChecks`). |
| **PostgreSQL** | `16-alpine` (Docker Prod/Dev) / `18` (Host) | Primary relational DB (`val_prod_postgres`) | Primary relational database & ACID transactional truth store. |
| **Redis** | `7.2.6-alpine` | Containerized service in `docker-compose.yml` | Ephemeral state, rate limiting, cooldowns. |
| **RabbitMQ** | `3.13.7-management-alpine` | Containerized service in `docker-compose.yml` | Durable message broker with management UI on port `15672`. |
| **Celery** | `5.4.0` | Pinned in `backend/requirements/base.txt` | Background delivery tasks and outbox consumers. |
| **Tailwind CSS** | `3.4.15` | Pinned in `frontend/package.json` | Design tokens, utility classes for high-density CRM UI. |

---

## 2. Dependency Pinning Policy
- Direct dependencies must be explicitly pinned in `requirements/base.txt` and `package.json`.
- Lockfiles (`requirements.lock` / `package-lock.json`) must be checked into version control.
- No loose version ranges (e.g., avoid `^` or unbounded `*`).
