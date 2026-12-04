# Complete Hostinger Production Deployment & Dual-Environment Walkthrough
**Target Domain:** `https://validation.smsindiahub.in`  
**Local Testing URL:** `http://localhost:3000`  
**Stack:** Next.js 14 (`frontend/`) + Django 5.1 REST API (`backend/`) + PostgreSQL 16 + Redis 7.2 + Nginx + Let's Encrypt SSL

---

## 1. Repository Architecture Decision: Single Repo vs. Separate Repos

### Recommendation: **Keep a Single Monorepo (`backend/` + `frontend/`) on GitHub**
You should deploy from a **single GitHub repository** rather than splitting `frontend/` and `backend/` into two separate repositories.

| Criteria | Single Monorepo (**Recommended**) | Separate Frontend & Backend Repos |
| :--- | :--- | :--- |
| **Hostinger KVM VPS GitHub Pull** | One `git pull origin main` updates UI + API atomically in one step. | Must pull and coordinate 2 repos on every release. |
| **API Contract Sync** | Frontend CRM changes and backend serializer changes stay in the exact same commit. | Version skew risks breaking Admin CRM or OTP dashboard forms. |
| **Docker Compose Support** | `docker-compose.prod.yml` builds both images cleanly from one root. | Requires extra cross-repo Docker context or private registries. |
| **Secrets Safety** | Root `.gitignore` already blocks `.env` and `.env.*` across both folders. | Double `.gitignore` & CI setup overhead. |

> **When to consider splitting:** Only split into two repos if you later decide to host Next.js on a separate static/edge host (e.g. Vercel) while hosting Django on VPS. Because you are deploying the complete system on **Hostinger**, a **single GitHub repository** is simpler, faster, and safer.

---

## 2. How Both Environments Work Side-by-Side (Localhost + Production Domain)

This repository is engineered so **one codebase runs identically on both environments without overwriting each other**:

| Setting | Your PC (`http://localhost:3000`) | Hostinger VPS (`https://validation.smsindiahub.in`) |
| :--- | :--- | :--- |
| **Git Status of `.env`** | Ignored by `.gitignore` (stays only on your PC) | Ignored by `.gitignore` (stays only on Hostinger VPS) |
| **`DJANGO_ENV`** | `local` (`DEBUG=True`) | `production` (`DEBUG=False`, strict security headers) |
| **`ALLOWED_HOSTS`** | `localhost,127.0.0.1` | `validation.smsindiahub.in,www.validation.smsindiahub.in,127.0.0.1,localhost,backend` |
| **Cookies (`SESSION`/`CSRF`)** | Works over local HTTP | Enforces `Secure`, `HttpOnly`, `SameSite=Lax`, HSTS (HTTPS only) |
| **Webhook Secrets** | Optional locally (`WEBHOOK_REQUIRE_SECRET=False`) | Mandatory (`WEBHOOK_REQUIRE_SECRET=True`) |
| **Frontend API URLs** | Uses relative `/api/...` + dynamic `window.location.origin` | Same relative `/api/...` + `https://validation.smsindiahub.in` |

> **Important Hostinger Hosting Note:** Hostinger **Shared Web Hosting (hPanel)** only provides PHP/MySQL and cannot run PostgreSQL, Django/Gunicorn, Next.js SSR, or Redis. Use **Hostinger KVM VPS (Ubuntu 22.04 / 24.04)**.

---

## 3. Hostinger DNS Setup (Before Touching the VPS)

1. Open **Hostinger hPanel → Domains → `smsindiahub.in` → DNS / Nameservers**.
2. Add/verify the `A` record:
   - **Type:** `A`
   - **Name / Host:** `validation`
   - **Points to:** `<YOUR_HOSTINGER_VPS_IP>`
   - **TTL:** `300`

---

## 4. Prepare & Push Your Code to GitHub (From Your Windows PC)

1. Verify `.env` files are **NOT** staged before committing:
   ```powershell
   cd d:\validation_smsindiahub_in
   git status
   ```
   Confirm `backend/.env`, `.env`, and `frontend/.env.production` do **not** appear in untracked/modified lists (`.gitignore` excludes them while keeping `.env.example`, `backend/.env.production.example`, and `frontend/.env.production.example` tracked).
2. Commit and push to your private GitHub repository:
   ```powershell
   git add .
   git commit -m "Production-ready CRM, APIs, Docker, Nginx, and Hostinger deployment config"
   git push -u origin main
   ```

---

## 5. Hostinger VPS Initial Server & Security Setup

SSH into your Hostinger VPS as root (or sudo user):
```bash
ssh root@<YOUR_HOSTINGER_VPS_IP>
```

Install system packages, Nginx, Certbot SSL, Firewall (`ufw`), PostgreSQL, and Redis (or Docker):
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git curl ufw nginx certbot python3-certbot-nginx

# Enable firewall (only SSH, HTTP, HTTPS allowed publicly; ports 8000/3000/5432/6379 stay private!)
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable
```

Clone your GitHub repository into `/var/www/validation`:
```bash
sudo mkdir -p /var/www/validation
sudo chown -R $USER:$USER /var/www/validation
git clone https://github.com/<YOUR_GITHUB_ORG>/<YOUR_REPO>.git /var/www/validation
cd /var/www/validation
```

---

## 6. Generate Production Secrets & Create Server `.env` Files

Run these commands on the VPS to generate cryptographically strong random secrets (never reuse dev values):
```bash
python3 -c "import secrets; print('DJANGO_SECRET_KEY=' + secrets.token_urlsafe(64))"
python3 -c "import secrets; print('OTP_SECRET_PEPPER=' + secrets.token_hex(32))"
python3 -c "import secrets; print('OTP_ENCRYPTION_KEY=' + secrets.token_hex(32))"
python3 -c "import secrets; print('DLR_WEBHOOK_SECRET=' + secrets.token_urlsafe(32))"
python3 -c "import secrets; print('MISSED_CALL_WEBHOOK_SECRET=' + secrets.token_urlsafe(32))"
python3 -c "import secrets; print('AUDIT_PURGE_SECRET=' + secrets.token_urlsafe(32))"
```

Create `/var/www/validation/backend/.env` from `backend/.env.production.example`:
```bash
cp /var/www/validation/backend/.env.production.example /var/www/validation/backend/.env
chmod 600 /var/www/validation/backend/.env
nano /var/www/validation/backend/.env
```
Fill in all `REPLACE_WITH_...` values and verify these exact production settings:
- `DJANGO_ENV=production`
- `DJANGO_SETTINGS_MODULE=config.settings.production`
- `DEBUG=False`
- `ALLOWED_HOSTS=validation.smsindiahub.in,www.validation.smsindiahub.in,127.0.0.1,localhost,backend`
- `CORS_ALLOWED_ORIGINS=https://validation.smsindiahub.in`
- `CSRF_TRUSTED_ORIGINS=https://validation.smsindiahub.in`
- `TRUSTED_PROXY_IPS=127.0.0.1,::1,172.16.0.0/12`
- `WEBHOOK_REQUIRE_SECRET=True`
- `SENDGRID_API_KEY=SG.<YOUR_PLATFORM_SENDGRID_KEY>`
- `DEFAULT_FROM_EMAIL=support@cwtipl.com` *(must be verified in your SendGrid account)*
- `ADMIN_NOTIFICATION_EMAIL=info@smsindiahub.in`
- `PLATFORM_PORTAL_URL=https://validation.smsindiahub.in`

---

## 7. Choose Your Deployment Method (Option A: Docker Compose **or** Option B: Direct Ubuntu VPS)

### Option A — Deploy with Docker Compose (**Easiest & Cleanest**)
Docker Compose (`docker-compose.prod.yml`) automatically runs PostgreSQL 16, Redis 7.2, Django + Gunicorn + WhiteNoise, and Next.js 14 behind host Nginx.

1. Install Docker & Docker Compose plugin:
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER
   newgrp docker
   ```
2. Set `DATABASE_URL` and `REDIS_URL` inside `/var/www/validation/backend/.env` for Docker service DNS:
   ```dotenv
   POSTGRES_DB=validation_smsindiahub
   POSTGRES_USER=validation_admin
   POSTGRES_PASSWORD=<CHOOSE_STRONG_DB_PASSWORD>
   DATABASE_URL=postgresql://validation_admin:<CHOOSE_STRONG_DB_PASSWORD>@postgres:5432/validation_smsindiahub
   REDIS_URL=redis://redis:6379/1
   ```
3. Build and start containers:
   ```bash
   cd /var/www/validation
   docker compose -f docker-compose.prod.yml up -d --build
   ```
4. Initialize database:
   - **Fresh database:**
     ```bash
     docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
     ```
     *(Sign in on `/admin` with `info@smsindiahub.in` and verify `role` is `SUPER_ADMIN`.)*
   - **Migrating existing data from your local PC (`pg_dump`):**
     1. Export on local PC: `pg_dump -U validation_admin -h localhost -d validation_smsindiahub -Fc -f local_backup.dump`
     2. Copy `local_backup.dump` to VPS via `scp`, stop `backend`, restore into `val_prod_postgres`, start `backend`, and rotate encryption key:
        ```bash
        docker compose -f docker-compose.prod.yml exec -T postgres pg_restore -U validation_admin -d validation_smsindiahub --clean --if-exists < local_backup.dump
        docker compose -f docker-compose.prod.yml exec backend python manage.py rotate_encryption_key --old-key "<OLD_LOCAL_OTP_ENCRYPTION_KEY>" --new-key "<NEW_PROD_OTP_ENCRYPTION_KEY>"
        ```
5. Verify both containers are healthy:
   ```bash
   curl -i http://127.0.0.1:8000/api/health/
   curl -i http://127.0.0.1:3000/
   ```

---

### Option B — Deploy Directly on Ubuntu (`systemd` + Native PostgreSQL & Redis)
Use this if you prefer running services natively without Docker.

1. **Install Python, Node 20, PostgreSQL, and Redis:**
   ```bash
   sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib redis-server build-essential libpq-dev
   curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
   sudo apt install -y nodejs
   sudo systemctl enable --now postgresql redis-server
   ```
2. **Create Hostinger PostgreSQL Database & Role:**
   ```bash
   sudo -u postgres psql -c "CREATE USER validation_admin WITH PASSWORD '<STRONG_DB_PASSWORD>';"
   sudo -u postgres psql -c "CREATE DATABASE validation_smsindiahub OWNER validation_admin;"
   sudo -u postgres psql -c "ALTER ROLE validation_admin SET timezone TO 'Asia/Kolkata';"
   ```
   In `/var/www/validation/backend/.env`, set:
   ```dotenv
   DATABASE_URL=postgresql://validation_admin:<STRONG_DB_PASSWORD>@127.0.0.1:5432/validation_smsindiahub
   REDIS_URL=redis://127.0.0.1:6379/1
   ```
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
   ```bash
   sudo chown -R www-data:www-data /var/www/validation
   sudo systemctl daemon-reload
   sudo systemctl enable --now validation-backend validation-frontend
   ```

---

## 8. Configure Nginx Reverse Proxy + Let's Encrypt HTTPS (`validation.smsindiahub.in`)

This repository includes the ready-to-use config at `deploy/nginx/validation.smsindiahub.in.conf`:
```bash
sudo cp /var/www/validation/deploy/nginx/validation.smsindiahub.in.conf /etc/nginx/sites-available/validation.smsindiahub.in
sudo ln -sf /etc/nginx/sites-available/validation.smsindiahub.in /etc/nginx/sites-enabled/validation.smsindiahub.in
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx

# Issue free Let's Encrypt SSL certificate and auto-configure HTTPS redirect
sudo certbot --nginx -d validation.smsindiahub.in
```
Verify SSL auto-renewal:
```bash
sudo certbot renew --dry-run
```

---

## 9. Schedule Automated Background Jobs (Alerts + Stale Delivery Reconciliation)

- **If using Docker Compose (Option A):** Add these two cron entries (`sudo crontab -e`):
  ```cron
  0 9 * * * cd /var/www/validation && docker compose -f docker-compose.prod.yml exec -T backend python manage.py send_renewal_and_low_balance_alerts >> /var/log/validation-alerts.log 2>&1
  */10 * * * * cd /var/www/validation && docker compose -f docker-compose.prod.yml exec -T backend python manage.py reconcile_pending_deliveries --stale-minutes 10 >> /var/log/validation-reconcile.log 2>&1
  ```
- **If using Bare-Metal `systemd` (Option B):** Add to `sudo crontab -u www-data -e`:
  ```cron
  0 9 * * * cd /var/www/validation/backend && DJANGO_SETTINGS_MODULE=config.settings.production /var/www/validation/backend/venv/bin/python manage.py send_renewal_and_low_balance_alerts >> /var/log/validation-alerts.log 2>&1
  */10 * * * * cd /var/www/validation/backend && DJANGO_SETTINGS_MODULE=config.settings.production /var/www/validation/backend/venv/bin/python manage.py reconcile_pending_deliveries --stale-minutes 10 >> /var/log/validation-reconcile.log 2>&1
  ```

---

## 10. Production Security & Carrier Webhook Checklist

1. **Firewall:** Confirm `ufw status` shows ONLY ports `22`, `80`, `443` exposed publicly; PostgreSQL (`5432`), Redis (`6379`), Gunicorn (`8000`), and Next.js (`3000`) are bound to `127.0.0.1` only.
2. **Nginx Routing Check:**
   - `/api/` routes to Django (`127.0.0.1:8000`)
   - `/` and `/admin` route cleanly to Next.js (`127.0.0.1:3000`)
3. **Configure Carrier Webhooks:**
   - **SMS DLR Callback URL:** `https://validation.smsindiahub.in/api/v1/delivery/callbacks/smsindiahub/?secret=<YOUR_DLR_WEBHOOK_SECRET>`
   - **Missed Call Callback URL:** `https://validation.smsindiahub.in/api/v1/telephony/missed-call/webhook/?secret=<YOUR_MISSED_CALL_WEBHOOK_SECRET>&who=%who&ChannelID=%channel&Circle=%circle&Operator=%operator&DateTime=%time`
4. **Live Channel Verification Before Opening External Traffic:**
   - Ensure each tenant's **WhatsApp** template name matches their approved Omni template (e.g. switch `smsindiahub_otp` → `otp_sms` on Tech Solution Pvt. Ltd.) and run 1 live test OTP on SMS, WhatsApp, Voice, and Email.
   - Confirm `DEFAULT_FROM_EMAIL` (`support@cwtipl.com`) is verified in SendGrid and test one password-reset email + one **Run Alert Emails Now** sweep.
5. **Automated Daily PostgreSQL Backup:**
   ```cron
   0 2 * * * pg_dump -U validation_admin validation_smsindiahub -Fc -f /var/backups/validation_$(date +\%F).dump
   ```

---

## 11. Ongoing Update Workflow (Test Locally → Push GitHub → Pull Hostinger)

1. Make and test changes locally on your Windows PC (`http://localhost:3000`).
2. Push clean code commits to GitHub (`git push origin main`).
3. SSH into Hostinger VPS and pull/rebuild without touching `.env` or PostgreSQL data:
   - **Docker Compose:**
     ```bash
     cd /var/www/validation && git pull origin main && docker compose -f docker-compose.prod.yml up -d --build
     ```
   - **Bare-Metal `systemd`:**
     ```bash
     cd /var/www/validation && git pull origin main
     cd backend && source venv/bin/activate && pip install -r requirements/production.txt
     DJANGO_SETTINGS_MODULE=config.settings.production python manage.py migrate --noinput
     DJANGO_SETTINGS_MODULE=config.settings.production python manage.py collectstatic --noinput
     cd ../frontend && npm ci && npm run build
     sudo systemctl restart validation-backend validation-frontend
     ```
