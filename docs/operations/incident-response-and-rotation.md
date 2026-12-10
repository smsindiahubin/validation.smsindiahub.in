# Production Runbook: Incident Response, Secret Leakage & API Key Rotation

**Target:** Security Incidents, Credential Exposure & High-Availability Rotation  
**System:** Unified OTP Verification SaaS (`validation.smsindiahub.in`)  
**Standard:** Zero Customer Downtime Key Rotation  

---

## 1. Zero-Downtime API Key Rotation Procedure

When a customer or reseller needs to rotate their production API key:

### 1.1 Overlapping Key Grace Period
1. Customer initiates rotation via Customer Dashboard or API:
   - System generates new key pair: `val_live_<new_prefix>_<new_secret>`.
   - New key is stored as SHA-256 digest with status `ACTIVE`.
   - Old key is flagged `EXPIRING` with a grace period of 72 hours (configurable).
2. Customer updates server environment variables with the new API key.
3. During grace period, requests signed with either key are accepted.
4. Once traffic on old key drops to zero or grace period expires, old key is permanently marked `REVOKED`.

---

## 2. Emergency Compromised Secret Response (Severity 1)

If an active API key or provider secret is leaked publicly (e.g. GitHub commit or logs):

### 2.1 Immediate Containment Steps (Within 10 Minutes)
1. **Revoke Exposed API Key:**
   ```python
   from apps.api_keys.models import ApiKey
   key = ApiKey.objects.get(prefix="val_live_exposed_prefix")
   key.is_active = False
   key.revoked_at = timezone.now()
   key.save(update_fields=["is_active", "revoked_at"])
   ```
2. **Record Security Audit Log:**
   ```python
   from apps.audit.services import AuditService
   from apps.audit.models import AuditAction
   AuditService.log_action(
       actor_email="security-ops@smsindiahub.in",
       actor_role="SUPER_ADMIN",
       action=AuditAction.SECURITY_ALERT,
       resource_type="ApiKey",
       resource_id=str(key.id),
       details={"reason": "Public leak detected; immediate revocation enforced"}
   )
   ```
3. **Notify Customer Security Contact:**
   - Automated notification dispatched with new key generation link.
   - Review recent IP addresses and OTP dispatches for unauthorized access during leak window.

---

## 3. Envelope Encryption Key (`OTP_ENCRYPTION_KEY`) Rotation

If `OTP_ENCRYPTION_KEY` must be rotated (e.g., scheduled rotation or suspected VPS `.env` exposure):
1. Generate a new 64-char hex key:
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Run the atomic re-encryption command **before** updating `.env` with the new key (re-encrypts `ApiKey`, customer credentials, active OTP materials, and provider secrets):
   ```bash
   docker compose -f docker-compose.prod.yml exec backend python manage.py rotate_encryption_key --old-key <OLD_HEX_KEY> --new-key <NEW_HEX_KEY>
   ```
3. Update `OTP_ENCRYPTION_KEY` in `backend/.env` and restart backend containers (`docker compose -f docker-compose.prod.yml up -d backend`).
