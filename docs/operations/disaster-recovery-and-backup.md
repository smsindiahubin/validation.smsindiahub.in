# Production Runbook: Disaster Recovery, Backups & High Availability

**Target:** PostgreSQL 16+ / Redis 7+ Database Infrastructure  
**System:** Unified OTP Verification SaaS (`validation.smsindiahub.in`)  
**Recovery Targets:**
- **Recovery Point Objective (RPO):** < 5 minutes (WAL archiving)
- **Recovery Time Objective (RTO):** < 15 minutes (Automated standby failover)

---

## 1. Backup Strategy Architecture

### 1.1 Production VPS Snapshots & Enterprise WAL Archiving
1. **Hostinger VPS Daily Database Backup (Current Production Cron):**
   - Executed daily at `02:00` via Docker:
     `docker exec val_prod_postgres pg_dump -U validation_admin validation_smsindiahub -Fc > /var/backups/validation_$(date +%F).dump`
   - 14-day local retention rotation (`find /var/backups -name "validation_*.dump" -mtime +14 -delete`), paired with Hostinger weekly VPS snapshots.
2. **Enterprise WAL / PITR Architecture (High-Volume Scale Target):**
   - Daily physical backup via `pg_basebackup` + continuous `archive_command = 'pgbackrest --stanza=smsindiahub archive-push %p'` to dual-region AES-256-GCM object storage for 30-day PITR.
3. **Retention & Immutability:**
   - Financial ledger (`wallet_wallettransaction`) and security audit logs (`audit_auditlog`) preserved permanently.

### 1.2 Verification and Automated Restore Drills
- Weekly automated test restore spins up an isolated sandbox database, replays WALs up to current timestamp, and runs ledger checksum invariants:
  ```sql
  -- Verify wallet ledger balance equality across all accounts
  SELECT w.id, w.balance_paise, COALESCE(SUM(t.amount_paise), 0) AS computed_balance
  FROM wallet_wallet w
  LEFT JOIN wallet_wallettransaction t ON w.id = t.wallet_id
  GROUP BY w.id, w.balance_paise
  HAVING w.balance_paise != COALESCE(SUM(t.amount_paise), 0);
  ```
  *Target Result: Exactly 0 rows.*

---

## 2. Recovery Execution Procedures

### 2.1 Restoring a Hostinger VPS `pg_dump` Backup
```bash
docker exec -i val_prod_postgres pg_restore -U validation_admin -d validation_smsindiahub --clean --if-exists < /var/backups/validation_YYYY-MM-DD.dump
docker compose -f docker-compose.prod.yml exec backend python manage.py check --deploy
```

### 2.2 Emergency Point-in-Time Recovery (Enterprise PITR)

1. **Step 1: Declare Disaster Incident**
   - Notify On-Call Lead and declare Severity 1 incident.
   - Divert ingress DNS traffic to maintenance page (HTTP 503 with Retry-After: 300).
2. **Step 2: Provision Fresh Database Host**
   - Target fresh node with identical volume mappings and PostgreSQL version.
3. **Step 3: Trigger PITR Restore**
   ```bash
   pgbackrest --stanza=smsindiahub \
     --type=time \
     "--target=2026-11-25 04:30:00+00" \
     --target-action=promote \
     restore
   ```
4. **Step 4: Execute Integrity Checks**
   ```powershell
   $env:USE_SQLITE_FOR_TESTS="False"; python manage.py check --deploy
   ```
5. **Step 5: Switch Application Ingress**
   - Update `DATABASE_URL` in container orchestration secrets.
   - Restart backend pods.
   - Resume traffic and monitor outbox relay latency.
