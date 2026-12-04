from datetime import timedelta
from typing import Any, Dict, Optional

from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditAction, AuditLog
from apps.delivery.models import DeliveryAttempt, OutboxEvent, OutboxStatus
from apps.otp.models import OtpRequest, OtpStatus
from apps.wallet.models import WalletTransaction


class AuditService:
    @staticmethod
    def log_action(
        actor_email: str,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: str,
        tenant=None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLog:
        """
        Records an authoritative audit entry for security, financial, and admin mutations.
        """
        return AuditLog.objects.create(
            tenant=tenant,
            actor_email=actor_email,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id),
            ip_address=ip_address,
            details=details or {},
        )

    @classmethod
    def log_request_action(
        cls,
        request,
        *,
        action: str,
        resource_type: str,
        resource_id: str,
        tenant=None,
        actor_email: Optional[str] = None,
        actor_role: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> Optional[AuditLog]:
        """
        Safely records an AuditLog entry derived from an authenticated/unauthenticated DRF request.
        Never raises so primary business transactions remain unaffected if logging hits transient I/O.
        """
        try:
            from apps.api_keys.authentication import get_client_ip

            user = getattr(request, "user", None)
            resolved_tenant = tenant
            if resolved_tenant is None:
                resolved_tenant = getattr(request, "tenant", None) or (
                    getattr(user, "tenant", None) if (user and getattr(user, "is_authenticated", False)) else None
                )
            resolved_email = (
                (actor_email or "").strip()
                or (getattr(user, "email", "") if (user and getattr(user, "is_authenticated", False)) else "")
                or (getattr(resolved_tenant, "contact_email", "") if resolved_tenant else "")
                or "system@smsindiahub.in"
            )
            resolved_role = (
                (actor_role or "").strip()
                or (getattr(user, "role", "") if (user and getattr(user, "is_authenticated", False)) else "")
                or "SYSTEM"
            )
            return cls.log_action(
                actor_email=resolved_email[:255],
                actor_role=resolved_role[:50],
                action=action,
                resource_type=resource_type[:100],
                resource_id=str(resource_id)[:100],
                tenant=resolved_tenant,
                ip_address=get_client_ip(request),
                details=details or {},
            )
        except Exception:
            return None


class RetentionPolicyService:
    """
    Enforces the platform's 90-day operational log lifecycle.
    
    INVARIANTS:
    1. Operational logs (terminal OtpRequest, processed OutboxEvent) older than 90 days are purged.
    2. Financial ledgers (WalletTransaction) are strictly IMMUTABLE and have PERMANENT retention.
    3. Audit logs (AuditLog) have PERMANENT retention.
    """

    @classmethod
    def purge_expired_operational_logs(cls, retention_days: int = 90) -> Dict[str, Any]:
        cutoff_date = timezone.now() - timedelta(days=retention_days)

        financial_records_before = WalletTransaction.objects.count()
        audit_logs_before = AuditLog.objects.count()

        with transaction.atomic():
            # 1. Prune terminal delivery outbox events older than cutoff
            outbox_deleted, _ = OutboxEvent.objects.filter(
                status__in=[OutboxStatus.COMPLETED, OutboxStatus.FAILED, OutboxStatus.DEAD_LETTER],
                created_at__lt=cutoff_date,
            ).delete()

            # 2. Prune terminal OTP requests older than cutoff
            # (Note: Cascade deletes DeliveryAttempt objects linked to these requests)
            terminal_otp_statuses = [
                OtpStatus.VERIFIED,
                OtpStatus.EXPIRED,
                OtpStatus.LOCKED,
                OtpStatus.REJECTED,
            ]
            otp_deleted, _ = OtpRequest.objects.filter(
                status__in=terminal_otp_statuses,
                created_at__lt=cutoff_date,
            ).delete()

            # Verify financial ledger and audit logs were untouched
            financial_records_after = WalletTransaction.objects.count()
            audit_logs_after = AuditLog.objects.count()

            assert (
                financial_records_before == financial_records_after
            ), "CRITICAL SAFETY VIOLATION: Financial ledger records were modified during retention purge!"

            assert (
                audit_logs_before == audit_logs_after
            ), "CRITICAL SAFETY VIOLATION: Audit logs were modified during operational log purge!"

        return {
            "retention_days": retention_days,
            "cutoff_date": cutoff_date.isoformat(),
            "outbox_events_purged": outbox_deleted,
            "otp_requests_purged": otp_deleted,
            "financial_records_preserved": financial_records_after,
            "audit_logs_preserved": audit_logs_after,
        }


class SupportTraceabilityService:
    """
    Provides support traceability without exposing OTPs, digests, or provider credentials.
    """

    @staticmethod
    def trace_request(request_id: str, tenant=None) -> Dict[str, Any]:
        qs = OtpRequest.objects.select_related("tenant", "application").prefetch_related("delivery_attempts")
        if tenant:
            qs = qs.filter(tenant=tenant)

        try:
            req = qs.get(id=request_id)
        except OtpRequest.DoesNotExist:
            return {"found": False, "error": "Request not found or inaccessible."}

        # Partially mask recipient: +919876543210 -> +9198****3210
        raw_rec = req.recipient
        if len(raw_rec) > 6:
            masked_recipient = raw_rec[:4] + "****" + raw_rec[-4:]
        else:
            masked_recipient = "***"

        attempts_data = []
        for att in req.delivery_attempts.all().order_by("attempt_number"):
            attempts_data.append({
                "attempt_number": att.attempt_number,
                "channel": att.channel,
                "provider_name": att.provider_name,
                "provider_reference_id": att.provider_reference_id,
                "status": att.status,
                "submitted_at": att.submitted_at.isoformat() if att.submitted_at else None,
                "accepted_at": att.accepted_at.isoformat() if att.accepted_at else None,
                "delivered_at": att.delivered_at.isoformat() if att.delivered_at else None,
                "error_code": att.error_code,
                "diagnostics": att.raw_response_redacted,
            })

        return {
            "found": True,
            "request_id": str(req.id),
            "tenant_name": req.tenant.name,
            "application_name": req.application.name if req.application else "Default",
            "channel": req.channel,
            "recipient_masked": masked_recipient,
            "status": req.status,
            "attempts_count": req.attempts_count,
            "max_attempts": req.max_attempts,
            "ttl_seconds": req.ttl_seconds,
            "created_at": req.created_at.isoformat(),
            "activated_at": req.activated_at.isoformat() if req.activated_at else None,
            "expires_at": req.expires_at.isoformat() if req.expires_at else None,
            "delivery_attempts": attempts_data,
        }
