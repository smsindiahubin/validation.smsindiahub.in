# Complete Hostinger KVM VPS Deployment Guide (Start to Finish)

**Target Production URL:** `https://validation.smsindiahub.in`  
**Local Development URL:** `http://localhost:3000`  
**Production Stack:** Next.js 14 + TypeScript (`frontend/`) • Django 5.1 REST API + Gunicorn + WhiteNoise (`backend/`) • PostgreSQL 16 • Redis 7.2 • Docker Compose • Nginx • Let's Encrypt SSL

> Use this guide from purchasing your Hostinger VPS all the way to taking `https://validation.smsindiahub.in` live cleanly with Docker, PostgreSQL, Redis, Nginx SSL, automated backups, and webhooks.

---

## 1. Hostinger Plan, Location & Ubuntu OS Selection (What to Choose at Checkout)

> **Important:** Do **NOT** buy Hostinger Shared Web Hosting or WordPress/hPanel Cloud Hosting—those only support PHP/MySQL and cannot run Docker, PostgreSQL 16, Redis 7.2, Gunicorn, or Next.js SSR. Buy a **Hostinger KVM VPS**.

### Recommended Plan from Hostinger VPS Lineup
| Criteria | Recommended Choice (`KVM 2`) | Upgrade Choice (`KVM 4`) | Avoid (`KVM 1`) |
| :--- | :--- | :--- | :--- |
| **Spec** | **2 vCPU (AMD EPYC) • 8 GB RAM • 100 GB NVMe • 8 TB Bandwidth • 1 Gbps** | 4 vCPU • 16 GB RAM • 200 GB NVMe • 16 TB Bandwidth | 1 vCPU • 4 GB RAM • 50 GB NVMe |
| **Included Extras** | **Free Weekly Backups**, Edge Firewall Management, AI Web Console | Same | Too small for Docker builds + Postgres + Redis + Django + Next.js |
| **Verdict** | **Best ROI & Launch Choice** | Choose only if running heavy concurrent traffic or Celery workers soon | Skip |

### Exact Hostinger Setup Selections (When Purchasing & Onboarding)
1. **Plan:** **KVM 2** *(India datacenter has ₹0 extra location fee)*.
2. **Server Location:** **India (Mumbai)** — keeps OTP gateway round-trips (`cloud.smsindiahub.in`, Omni WhatsApp, Voice IVR, Missed Call webhooks) at ~5–25 ms.
3. **OS / Image Selection Screen (`Plain OS` | `Control panel` | `Applications`):**
   - Click **`Plain OS`** *(selected in black — do **not** pick `Control panel` or `Applications`)*, then select **`Ubuntu 24.04 LTS` (64-bit)** *(or `Ubuntu 22.04 LTS`)*.
   - Why `Plain OS`: Control panels like cPanel/CyberPanel/aaPanel waste RAM and conflict with Nginx on ports `80`/`443`; Docker + our Nginx config already manage everything cleanly.
4. **Root SSH Access:** Set a strong **root password** (and add your SSH public key in Hostinger hPanel if desired).
5. **Note Your Server Details:** Copy your new **VPS Public IPv4 Address** (shown in hPanel → VPS → Overview) and turn ON **Free Weekly Backups**.

---

## 2. Architecture & Docker Image Guide (What Runs Where)

### Why Single Monorepo (`backend/` + `frontend/`)
Keep both `backend/` and `frontend/` in **one private GitHub repository** (`git pull origin main` updates API serializers and UI forms atomically, and `docker-compose.prod.yml` builds everything from one root).

### Container & Image Breakdown (`docker-compose.prod.yml`)
When you deploy with Docker Compose, four isolated services run together on your VPS:

| Service | Container Name | Image / Build Source | Internal / Bound Port | Exact Responsibility |
| :--- | :--- | :--- | :--- | :--- |
| **PostgreSQL 16** | `val_prod_postgres` | `postgres:16-alpine` (Docker Hub) | Internal `5432` *(persistent volume `prod_postgres_data`)* | ACID system of record: tenants, API keys, encrypted provider credentials, OTP hashes, immutable `WalletTransaction` ledger (`select_for_update`), and audit logs. |
| **Redis 7.2** | `val_prod_redis` | `redis:7.2-alpine` (`--appendonly yes`, volume `prod_redis_data`) | Internal `6379` *(persistent volume `prod_redis_data`)* | Sub-millisecond shared cache across all 4 Gunicorn workers enforcing distributed **login brute-force lockouts (`5` fails → `30 min`)** and **password-reset OTP limits (`5 / 30m` email, `10 / 30m` IP)**. |
| **Django Backend** | `val_prod_backend` | Custom build from `backend/Dockerfile` (`python:3.12-slim`) | `127.0.0.1:8000` *(private host loopback only)* | Automatically runs `migrate --noinput`, `collectstatic --noinput`, and starts **Gunicorn** (`4` workers, `--timeout 30`, `--forwarded-allow-ips='*'`) + **WhiteNoise** for `/api/*` and `/static/*`. |
| **Next.js Frontend** | `val_prod_frontend` | Custom multi-stage build from `frontend/Dockerfile` (`node:20-alpine`) | `127.0.0.1:3000` *(private host loopback only)* | Builds optimized `.next` SSR bundle (`BACKEND_INTERNAL_URL=http://backend:8000`) and serves `/` (Customer Developer Portal + API Errors List), `/admin` (Super Admin CRM), and `/api_verification_demo` (Super Admin 4-Channel Live Demo). |
| **Host Nginx + SSL** | Host Ubuntu service | Ubuntu `nginx` + `certbot` (`deploy/nginx/validation.smsindiahub.in.conf`) | Public **`80` & `443`** | Terminates HTTPS TLS (`validation.smsindiahub.in`), passes `X-Forwarded-For` / `X-Forwarded-Proto`, routes `/api/` & `/static/` to `127.0.0.1:8000`, and `/` & `/admin` to `127.0.0.1:3000`. |

> **Security Isolation:** PostgreSQL (`5432`) and Redis (`6379`) have **no public port bindings**, and Backend (`8000`) + Frontend (`3000`) bind strictly to `127.0.0.1` so only Nginx on HTTPS port `443` is exposed to the internet.

---

## 3. Dual-Environment Safety (Local Windows PC vs. Hostinger VPS)

| Setting | Local PC (`http://localhost:3000`) | Hostinger VPS (`https://validation.smsindiahub.in`) |
| :--- | :--- | :--- |
| **Git Status of `.env`** | Ignored by `.gitignore` (stays on PC) | Ignored by `.gitignore` (stays only on VPS) |
| **`DJANGO_ENV` / `DEBUG`** | `local` / `True` | `production` / `False` (`config.settings.production`) |
| **Cookies & HSTS** | Local HTTP allowed | `Secure`, `HttpOnly`, `SameSite=Lax`, HSTS (`31536000s`), SSL redirect enforced |
| **Webhook Secrets** | `WEBHOOK_REQUIRE_SECRET=False` | `WEBHOOK_REQUIRE_SECRET=True` (enforced) |
| **Database Starting State** | Local dev/test DB | **Fresh VPS starts with `0` users & empty tables** until you run `createsuperuser` or restore a dump |

---

## 4. Domain DNS Setup (Before Touching the VPS)

1. Open **Hostinger hPanel → Domains → `smsindiahub.in` → DNS / Nameservers** (or your DNS registrar).
2. Add/update the `A` record:
   - **Type:** `A`
   - **Name / Host:** `validation`
   - **Points to:** `<YOUR_HOSTINGER_VPS_IP>`
   - **TTL:** `300`
3. *(Optional)* If you also want `www.validation.smsindiahub.in` to resolve, add an `A` record for `www.validation` pointing to `<YOUR_HOSTINGER_VPS_IP>` (otherwise issue SSL only for `validation.smsindiahub.in`).

---

## 5. Push Your Local Code to GitHub (From Your Windows PC)

1. Verify `.env` files are **NOT** tracked before pushing:
   ```powershell
   cd d:\validation_smsindiahub_in
   git status
   ```
   Confirm `backend/.env`, `.env`, and `frontend/.env.production` do **not** appear (`.gitignore` excludes secrets while tracking `.env.production.example` templates).
2. Push your code to your private GitHub repository:
   ```powershell
   git add .
   git commit -m "Production-ready CRM, APIs, Docker, Nginx, and Hostinger deployment config"
   git push -u origin main
   ```

---

## 6. Hostinger VPS Initial Ubuntu Setup, Firewall & Docker Installation

### 6.1 Hostinger hPanel Firewall Check
In **Hostinger hPanel → VPS → Security → Firewall** (if enabled in hPanel), ensure inbound TCP rules allow:
- Port **`22`** (SSH)
- Port **`80`** (HTTP — needed for Let's Encrypt validation & HTTP→HTTPS redirect)
- Port **`443`** (HTTPS)

### 6.2 SSH Into Ubuntu 24.04 & Configure OS + UFW + Docker
Open PowerShell/Terminal on your PC and connect to your VPS:
```bash
ssh root@<YOUR_HOSTINGER_VPS_IP>
```

Update Ubuntu packages, install required utilities (`git`, `curl`, `ufw`, `nginx`, `certbot`), and enable UFW firewall:
```bash
apt update && apt upgrade -y
apt install -y git curl ufw nginx certbot python3-certbot-nginx

# Allow ONLY SSH, HTTP, and HTTPS publicly
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable
ufw status
```

Install **Docker Engine & Docker Compose Plugin** cleanly using Docker's official install script:
```bash
curl -fsSL https://get.docker.com | sh
systemctl enable --now docker
docker --version
docker compose version
```

### 6.3 Add 2 GB Swap Safety Buffer *(Recommended on 8 GB VPS during Docker builds)*
```bash
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
free -h
```

### 6.4 Clone Your Repository Into `/var/www/validation`
```bash
mkdir -p /var/www/validation
git clone https://github.com/<YOUR_GITHUB_ORG>/<YOUR_REPO>.git /var/www/validation
cd /var/www/validation
```
*(For a private GitHub repo, generate an SSH deploy key on the VPS via `ssh-keygen -t ed25519` and add `~/.ssh/id_ed25519.pub` under GitHub Repo → Settings → Deploy Keys, then clone using `git@github.com:<ORG>/<REPO>.git`.)*

---

## 7. Generate Production Secrets & Create `backend/.env`

Production settings (`backend/config/settings/production.py`) fail closed unless unique secrets are set for `DJANGO_SECRET_KEY`, `OTP_SECRET_PEPPER`, and `OTP_ENCRYPTION_KEY`.

1. Generate fresh random secrets on the VPS:
   ```bash
   python3 -c "import secrets; print('DJANGO_SECRET_KEY=' + secrets.token_urlsafe(64))"
   python3 -c "import secrets; print('OTP_SECRET_PEPPER=' + secrets.token_hex(32))"
   python3 -c "import secrets; print('OTP_ENCRYPTION_KEY=' + secrets.token_hex(32))"
   python3 -c "import secrets; print('DLR_WEBHOOK_SECRET=' + secrets.token_urlsafe(32))"
   python3 -c "import secrets; print('MISSED_CALL_WEBHOOK_SECRET=' + secrets.token_urlsafe(32))"
   python3 -c "import secrets; print('AUDIT_PURGE_SECRET=' + secrets.token_urlsafe(32))"
   ```

2. Create `/var/www/validation/backend/.env` from the template and lock permissions:
   ```bash
   cp /var/www/validation/backend/.env.production.example /var/www/validation/backend/.env
   chmod 600 /var/www/validation/backend/.env
   nano /var/www/validation/backend/.env
   ```

3. Replace every `REPLACE_WITH_*` value carefully. Verify these critical Docker Compose production lines:
   ```dotenv
   DJANGO_ENV=production
   DJANGO_SETTINGS_MODULE=config.settings.production
   DEBUG=False

   DJANGO_SECRET_KEY=<PASTE_GENERATED_SECRET>
   ALLOWED_HOSTS=validation.smsindiahub.in,www.validation.smsindiahub.in,127.0.0.1,localhost,backend

   # PostgreSQL (Note: host MUST be `postgres` for Docker Compose!)
   POSTGRES_DB=validation_smsindiahub
   POSTGRES_USER=validation_admin
   POSTGRES_PASSWORD=<CHOOSE_STRONG_DB_PASSWORD>
   DATABASE_URL=postgresql://validation_admin:<CHOOSE_STRONG_DB_PASSWORD>@postgres:5432/validation_smsindiahub

   # Redis (Note: host MUST be `redis` for Docker Compose!)
   REDIS_URL=redis://redis:6379/1

   # Cryptographic Secrets
   OTP_SECRET_PEPPER=<PASTE_64_HEX_PEPPER>
   OTP_ENCRYPTION_KEY=<PASTE_64_HEX_KEY>

   # Proxy, CORS, CSRF & TLS
   CORS_ALLOWED_ORIGINS=https://validation.smsindiahub.in
   CSRF_TRUSTED_ORIGINS=https://validation.smsindiahub.in
   TRUSTED_PROXY_IPS=127.0.0.1,::1,172.16.0.0/12
   SECURE_SSL_REDIRECT=True

   # Mandatory Webhook & Audit Secrets
   WEBHOOK_REQUIRE_SECRET=True
   DLR_WEBHOOK_SECRET=<PASTE_GENERATED_DLR_SECRET>
   MISSED_CALL_WEBHOOK_SECRET=<PASTE_GENERATED_MISSED_CALL_SECRET>
   AUDIT_PURGE_SECRET=<PASTE_GENERATED_PURGE_SECRET>

   # Platform System Email Dispatch
   SENDGRID_API_KEY=SG.<YOUR_PLATFORM_SENDGRID_KEY>
   DEFAULT_FROM_EMAIL=support@cwtipl.com
   ADMIN_NOTIFICATION_EMAIL=info@smsindiahub.in
   PLATFORM_PORTAL_URL=https://validation.smsindiahub.in
   ```
   > **CRITICAL:** Double-check that **`POSTGRES_PASSWORD` inside `DATABASE_URL` matches `POSTGRES_PASSWORD=` above it**, and keep hosts as **`@postgres:5432`** and **`redis://redis:6379/1`** when running Docker Compose. Never put spaces around `=` or unescaped `#`/`$` inside passwords (stick to alphanumeric characters `-` `_` for `POSTGRES_PASSWORD`).

---

## 8. Build & Launch Containers + Database Initialization

### Option A — Deploy with Docker Compose *(Recommended)*

1. Build all images (`val_prod_backend`, `val_prod_frontend`) and pull `postgres:16-alpine` + `redis:7.2-alpine`:
   ```bash
   cd /var/www/validation
   docker compose -f docker-compose.prod.yml up -d --build
   ```
   *Note: First build takes ~2–4 minutes (`pip install` + `npm run build`). On boot, `val_prod_backend` automatically runs `python manage.py migrate --noinput`, `collectstatic --noinput`, and starts Gunicorn.*

2. Verify all 4 containers are running and healthy:
   ```bash
   docker compose -f docker-compose.prod.yml ps
   docker compose -f docker-compose.prod.yml logs --tail=40 backend
   docker compose -f docker-compose.prod.yml logs --tail=30 frontend
   ```

3. **Initialize Database Users (Choose Fresh Install OR Local Data Migration):**
   - **Option 1 — Fresh Production Database (0 users initially):**
     ```bash
     docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
     ```
     Enter `info@smsindiahub.in` (automatically sets `role = SUPER_ADMIN`).
   - **Option 2 — Migrating Existing Local Data (`pg_dump`):**
     1. Export on your Windows PC:
        `pg_dump -U validation_admin -h localhost -d validation_smsindiahub -Fc -f local_backup.dump`
     2. Upload via `scp local_backup.dump root@<YOUR_HOSTINGER_VPS_IP>:/root/`
     3. Restore into `val_prod_postgres` and re-encrypt tenant API keys/secrets with your new production `OTP_ENCRYPTION_KEY`:
        ```bash
        cd /var/www/validation
        docker compose -f docker-compose.prod.yml stop backend
        docker compose -f docker-compose.prod.yml exec -T postgres pg_restore -U validation_admin -d validation_smsindiahub --clean --if-exists < /root/local_backup.dump
        docker compose -f docker-compose.prod.yml start backend
        docker compose -f docker-compose.prod.yml exec backend python manage.py rotate_encryption_key --old-key "<OLD_LOCAL_OTP_ENCRYPTION_KEY>" --new-key "<NEW_PROD_OTP_ENCRYPTION_KEY>"
        ```

4. **Verify Internal Health Checks Before Enabling Nginx:**
   Because `SECURE_SSL_REDIRECT=True` is active in production, pass `X-Forwarded-Proto: https` when testing locally on `127.0.0.1`:
   ```bash
   curl -i -H "X-Forwarded-Proto: https" http://127.0.0.1:8000/api/health/
   curl -i http://127.0.0.1:3000/
   ```
   Confirm both return `HTTP/1.1 200 OK` (plus check Redis ping):
   ```bash
   docker compose -f docker-compose.prod.yml exec redis redis-cli ping
   ```

---

### Option B — Deploy Directly on Ubuntu (`systemd`, Without Docker)
*Skip this section if you already used Option A (Docker Compose).*

1. **Install Python, Node 20, PostgreSQL, and Redis natively:**
   ```bash
   apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib redis-server build-essential libpq-dev
   curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
   apt install -y nodejs
   systemctl enable --now postgresql redis-server
   ```
2. **Create PostgreSQL User & Database:**
   ```bash
   sudo -u postgres psql -c "CREATE USER validation_admin WITH PASSWORD '<STRONG_DB_PASSWORD>';"
   sudo -u postgres psql -c "CREATE DATABASE validation_smsindiahub OWNER validation_admin;"
   sudo -u postgres psql -c "ALTER ROLE validation_admin SET timezone TO 'Asia/Kolkata';"
   ```
   In `/var/www/validation/backend/.env`, use `127.0.0.1` instead of Docker hostnames:
   `DATABASE_URL=postgresql://validation_admin:<STRONG_DB_PASSWORD>@127.0.0.1:5432/validation_smsindiahub` and `REDIS_URL=redis://127.0.0.1:6379/1`.
3. **Install Backend Dependencies, Migrate & Collect Static Files:**
   ```bash
   cd /var/www/validation/backend
   python3 -m venv venv
   source venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements/production.txt
   DJANGO_SETTINGS_MODULE=config.settings.production python manage.py migrate --noinput
   DJANGO_SETTINGS_MODULE=config.settings.production python manage.py collectstatic --noinput
   DJANGO_SETTINGS_MODULE=config.settings.production python manage.py check --deploy
   DJANGO_SETTINGS_MODULE=config.settings.production python manage.py createsuperuser
   ```
4. **Build Frontend:**
   ```bash
   cp /var/www/validation/frontend/.env.production.example /var/www/validation/frontend/.env.production
   cd /var/www/validation/frontend
   npm ci
   npm run build
   ```
5. **Create `systemd` Services:**
   - `/etc/systemd/system/validation-backend.service`:
     ```ini
     [Unit]
     Description=Validation SMSIndiaHub Django API
     After=network.target postgresql.service redis-server.service

     [Service]
     User=www-data
     Group=www-data
     WorkingDirectory=/var/www/validation/backend
     Environment=DJANGO_SETTINGS_MODULE=config.settings.production
     EnvironmentFile=/var/www/validation/backend/.env
     ExecStart=/var/www/validation/backend/venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 4 --timeout 30 --forwarded-allow-ips='*'
     Restart=always

     [Install]
     WantedBy=multi-user.target
     ```
   - `/etc/systemd/system/validation-frontend.service`:
     ```ini
     [Unit]
     Description=Validation SMSIndiaHub Next.js Portal
     After=network.target validation-backend.service

     [Service]
     User=www-data
     Group=www-data
     WorkingDirectory=/var/www/validation/frontend
     Environment=NODE_ENV=production
     ExecStart=/usr/bin/npm run start -- -H 127.0.0.1 -p 3000
     Restart=always

     [Install]
     WantedBy=multi-user.target
     ```
   - Start services:
     ```bash
     chown -R www-data:www-data /var/www/validation
     systemctl daemon-reload
     systemctl enable --now validation-backend validation-frontend
     ```

---

## 9. Configure Nginx Reverse Proxy + Let's Encrypt HTTPS (`validation.smsindiahub.in`)

This repository already ships the production Nginx config at [deploy/nginx/validation.smsindiahub.in.conf](deploy/nginx/validation.smsindiahub.in.conf).

1. Enable the Nginx site cleanly:
   ```bash
   cp /var/www/validation/deploy/nginx/validation.smsindiahub.in.conf /etc/nginx/sites-available/validation.smsindiahub.in
   ln -sf /etc/nginx/sites-available/validation.smsindiahub.in /etc/nginx/sites-enabled/validation.smsindiahub.in
   rm -f /etc/nginx/sites-enabled/default
   nginx -t && systemctl reload nginx
   ```
2. Issue your free Let's Encrypt SSL certificate and configure HTTPS redirect automatically:
   ```bash
   certbot --nginx -d validation.smsindiahub.in
   ```
   *(Enter `info@smsindiahub.in` when Certbot asks for an email.)*
3. Verify automatic SSL renewal:
   ```bash
   certbot renew --dry-run
   ```
4. Verify live public HTTPS URLs from your browser or terminal:
   ```bash
   curl -I https://validation.smsindiahub.in/
   curl -I https://validation.smsindiahub.in/admin
   curl -i https://validation.smsindiahub.in/api/health/
   ```

---

## 10. Schedule Automated Cron Jobs & PostgreSQL Backups

1. Create `/var/backups` and open `crontab -e`:
   ```bash
   mkdir -p /var/backups
   crontab -e
   ```
2. **If using Option A (Docker Compose)** — paste these 3 jobs:
   ```cron
   # Daily 09:00 AM — Low balance & account renewal alert emails
   0 9 * * * cd /var/www/validation && docker compose -f docker-compose.prod.yml exec -T backend python manage.py send_renewal_and_low_balance_alerts >> /var/log/validation-alerts.log 2>&1

   # Every 10 minutes — Reconcile stale pending deliveries & release uncaptured reservations
   */10 * * * * cd /var/www/validation && docker compose -f docker-compose.prod.yml exec -T backend python manage.py reconcile_pending_deliveries --stale-minutes 10 >> /var/log/validation-reconcile.log 2>&1

   # Daily 02:00 AM — Compressed PostgreSQL backup
   0 2 * * * docker exec val_prod_postgres pg_dump -U validation_admin validation_smsindiahub -Fc > /var/backups/validation_$(date +\%F).dump && find /var/backups -name "validation_*.dump" -mtime +14 -delete
   ```
3. **If using Option B (`systemd`)** — use:
   ```cron
   0 9 * * * cd /var/www/validation/backend && DJANGO_SETTINGS_MODULE=config.settings.production /var/www/validation/backend/venv/bin/python manage.py send_renewal_and_low_balance_alerts >> /var/log/validation-alerts.log 2>&1
   */10 * * * * cd /var/www/validation/backend && DJANGO_SETTINGS_MODULE=config.settings.production /var/www/validation/backend/venv/bin/python manage.py reconcile_pending_deliveries --stale-minutes 10 >> /var/log/validation-reconcile.log 2>&1
   0 2 * * * pg_dump -U validation_admin validation_smsindiahub -Fc -f /var/backups/validation_$(date +\%F).dump && find /var/backups -name "validation_*.dump" -mtime +14 -delete
   ```

---

## 11. Go-Live Production Verification & Carrier Webhooks

1. **Firewall & Ports Check:**
   Confirm `ufw status` shows ONLY `22/tcp`, `Nginx Full` (`80`, `443`) open; PostgreSQL (`5432`), Redis (`6379`), Gunicorn (`8000`), and Next.js (`3000`) are **never** exposed publicly.
2. **Sign In & Verify Portal Routes:**
   - Open `https://validation.smsindiahub.in/admin` → Sign in with your Super Admin credentials (`info@smsindiahub.in`) → verify Customers, Team Managers, Reports, Alerts, Pricing, and the **`API_DEMO`** (`/api_verification_demo`) 4-channel demo page load cleanly.
   - Create/open a customer tenant, log into `https://validation.smsindiahub.in/` as a customer, check **API Errors & Fixes** in the left sidebar, configure Email OTP (any of the 7 providers: SendGrid, ZeptoMail, Brevo, Resend, Mandrill, Gmail, or Custom SMTP), and verify Missed Call inbound calls appear **VERIFIED** with accurate billing.
3. **Configure Live Carrier Webhook URLs (Replace Secrets from `backend/.env`):**
   - **SMS DLR Callback URL:**  
     `https://validation.smsindiahub.in/api/v1/delivery/callbacks/smsindiahub/?secret=<YOUR_DLR_WEBHOOK_SECRET>`
   - **Missed Call Callback URL:**  
     `https://validation.smsindiahub.in/api/v1/telephony/missed-call/webhook/?secret=<YOUR_MISSED_CALL_WEBHOOK_SECRET>&who=%who&ChannelID=%channel&Circle=%circle&Operator=%operator&DateTime=%time`
4. **Verify Security Controls:**
   - Confirm `TRUSTED_PROXY_IPS` includes `172.16.0.0/12` (Docker bridge) and `127.0.0.1` so Redis login lockouts (`5` fails → `30-min` lock), forgot-password limits (`5 / 30m` email, `10 / 30m` IP), and customer **API Key IP Allowlist** rules read the caller's real IP rather than Docker's internal IP.

---

## 12. Ongoing Updates & Useful Docker Maintenance Commands

### Deploying Future Updates Safely (Without Touching `.env` or Database Data)
1. Test locally on Windows (`http://localhost:3000`) and push to GitHub (`git push origin main`).
2. SSH into your Hostinger VPS and pull + rebuild:
   - **Docker Compose (Option A):**
     ```bash
     cd /var/www/validation && git pull origin main && docker compose -f docker-compose.prod.yml up -d --build
     ```
   - **Bare-Metal `systemd` (Option B):**
     ```bash
     cd /var/www/validation && git pull origin main
     cd backend && source venv/bin/activate && pip install -r requirements/production.txt
     DJANGO_SETTINGS_MODULE=config.settings.production python manage.py migrate --noinput
     DJANGO_SETTINGS_MODULE=config.settings.production python manage.py collectstatic --noinput
     cd ../frontend && npm ci && npm run build
     systemctl restart validation-backend validation-frontend
     ```

### Everyday Docker Quick Reference
```bash
# View container status & resource usage
docker compose -f docker-compose.prod.yml ps
docker stats --no-stream

# Tail live backend or frontend logs
docker compose -f docker-compose.prod.yml logs -f backend
docker compose -f docker-compose.prod.yml logs -f frontend

# Run Django production check & verify migrations after updates
docker compose -f docker-compose.prod.yml exec backend python manage.py showmigrations --plan | grep '\[ \]' || echo "All migrations applied"
docker compose -f docker-compose.prod.yml exec backend python manage.py check --deploy

# Clean up old unused Docker images after several updates (never prune volumes!)
docker image prune -f
```
