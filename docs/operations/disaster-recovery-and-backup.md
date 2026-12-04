# Production Runbook: Disaster Recovery, Backups & High Availability

**Target:** PostgreSQL 16+ / Redis 7+ Database Infrastructure  
**System:** Unified OTP Verification SaaS (`validation.smsindiahub.in`)  
**Recovery Targets:**
- **Recovery Point Objective (RPO):** < 5 minutes (WAL archiving)
- **Recovery Time Objective (RTO):** < 15 minutes (Automated standby failover)

---

## 1. Backup Strategy Architecture

### 1.1 Continuous WAL Archiving & Physical Snapshots
1. **Daily Full Physical Backup:**
   - Executed at 02:00 UTC using `pg_basebackup` with LZ4 compression.
   - Pushed directly to dual-region encrypted object storage (AES-256-GCM).
2. **Continuous Write-Ahead Log (WAL) Shipping:**
   - PostgreSQL `archive_mode = on` with `archive_command = 'pgbackrest --stanza=smsindiahub archive-push %p'`.
   - WAL segments shipped every 60 seconds or upon segment completion.
3. **Retention & Immutability:**
   - 30 days of continuous point-in-time recovery (PITR) points.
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

## 2. Emergency Point-in-Time Recovery (PITR) Execution Procedure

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
