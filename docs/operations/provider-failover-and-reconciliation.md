# Production Runbook: Provider Failover, Circuit Breaking & Reconciliation

**Target:** External Telecom Gateways & Carrier DLT Routes  
**System:** Unified OTP Verification SaaS (`validation.smsindiahub.in`)  
**Core Invariant:** Decoupled OTP State vs. Delivery State. External carrier outages must never corrupt OTP verification or generate duplicate billing.

---

## 1. Carrier Outage & Degraded Performance Detection

### 1.1 Health Metrics & Thresholds
- **Critical Circuit Breaker Triggers:**
  - Carrier response error rate > 5.0% over 60 seconds.
  - P95 submission latency > 2,000ms over 60 seconds.
  - Inbound DLR delivery rate < 85.0% over 5-minute rolling window.
- **Circuit Breaker States:**
  - `CLOSED`: Normal operation; all primary SMS traffic routes via primary adapter.
  - `OPEN`: Automated divert; new outbox events held in queue or routed to secondary approved gateway.
  - `HALF-OPEN`: Canary testing with 1% of non-critical OTP dispatches.

---

## 2. In-Flight Attempt Reconciliation Protocol

When a carrier timeout occurs, the system records `DeliveryStatus.UNKNOWN` rather than blind retry or immediate refund.

### 2.1 Automated Reconciliation Pipeline
1. **Scheduled Production Cron (`reconcile_pending_deliveries`):**
   - Runs every 10 minutes in production (`*/10 * * * * python manage.py reconcile_pending_deliveries --stale-minutes 10`; optional Celery beat task `reconcile_in_flight_deliveries` when workers are attached).
   - Selects `DeliveryAttempt` records stuck in `UNKNOWN` status past `--stale-minutes` and resolves or expires orphaned holds safely.
2. **Gateway Query & Multi-Channel Failover:**
   - Calls provider status API when supported or marks stale submissions terminal.
   - On `ACCEPTED`: Captures wallet reservation.
   - On `REJECTED` / timeout expiration: Releases wallet reservation atomically back to tenant balance.
   - Multi-channel failover supports `SMS → WHATSAPP → VOICE → EMAIL` (with `EmailProviderAdapter` dispatching across whichever of the 7 Email gateways is active for the tenant).

### 2.2 Manual Operator Intervention (Mass Provider Outage)
If an upstream telecom provider suffers a total network collapse:
```powershell
# Run operational reconciliation tool
python manage.py shell -c "from apps.delivery.reconciliation import DeliveryReconciliationService; DeliveryReconciliationService.reconcile_pending_attempts(window_seconds=3600)"
```
Verify that all orphaned reservations are released back to customers without duplicate charges.
