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
1. **Periodic Celery Beat Task (`reconcile_in_flight_deliveries`):**
   - Runs every 60 seconds.
   - Selects `DeliveryAttempt` records in `UNKNOWN` status aged between 120s and 3,600s.
2. **Gateway Query Adapter:**
   - Calls provider status API with `provider_reference_id`.
   - On `ACCEPTED`: Transitions `DeliveryAttempt` to `ACCEPTED` and triggers wallet capture.
   - On `REJECTED`: Transitions `DeliveryAttempt` to `REJECTED` and triggers wallet reservation release.
   - On `NOT_FOUND` after 15 minutes: Definitively cancels attempt and releases wallet reservation.

### 2.2 Manual Operator Intervention (Mass Provider Outage)
If an upstream telecom provider suffers a total network collapse:
```powershell
# Run operational reconciliation tool
python manage.py shell -c "from apps.delivery.reconciliation import DeliveryReconciliationService; DeliveryReconciliationService.reconcile_pending_attempts(window_seconds=3600)"
```
Verify that all orphaned reservations are released back to customers without duplicate charges.
