import csv
import io
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpRequest, OtpStatus
from apps.wallet.models import TransactionType, WalletTransaction


class ReportingService:
    @staticmethod
    def parse_date_range(start_str: Optional[str] = None, end_str: Optional[str] = None, days: Optional[int] = None):
        """
        Parses ISO date/datetime strings or falls back to a days window (default 30 days).
        """
        now = timezone.now()
        try:
            safe_days = max(1, min(int(days), 365)) if days is not None else 30
        except (TypeError, ValueError):
            safe_days = 30

        if end_str:
            try:
                clean_end = str(end_str).strip()
                if len(clean_end) == 10:
                    end_date = timezone.make_aware(datetime.strptime(clean_end, "%Y-%m-%d")).replace(
                        hour=23, minute=59, second=59
                    )
                else:
                    end_date = datetime.fromisoformat(clean_end.replace("Z", "+00:00"))
            except ValueError:
                end_date = now
        else:
            end_date = now

        if start_str:
            try:
                clean_start = str(start_str).strip()
                if len(clean_start) == 10:
                    start_date = timezone.make_aware(datetime.strptime(clean_start, "%Y-%m-%d")).replace(
                        hour=0, minute=0, second=0
                    )
                else:
                    start_date = datetime.fromisoformat(clean_start.replace("Z", "+00:00"))
            except ValueError:
                start_date = end_date - timedelta(days=safe_days)
        else:
            start_date = end_date - timedelta(days=safe_days)

        return start_date, end_date

    @classmethod
    def get_tenant_usage_summary(
        cls,
        tenant,
        start_date=None,
        end_date=None,
        days: Optional[int] = None,
        channel: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Calculates aggregate OTP + Missed Call volume, verification success rate, and financial spend.
        Supports optional channel filtering ('ALL', 'SMS', 'WHATSAPP', 'VOICE', 'EMAIL', 'MISSED_CALL').
        Strictly tenant-isolated.
        """
        from apps.pricing.services import PricingService
        from apps.telephony.models import MissedCallVerificationRequest, VerificationStatus

        start, end = cls.parse_date_range(start_date, end_date, days=days)
        norm_channel = (channel or "ALL").strip().upper()
        if norm_channel not in ("ALL", "SMS", "WHATSAPP", "VOICE", "EMAIL", "MISSED_CALL"):
            norm_channel = "ALL"

        include_otp = norm_channel in ("ALL", "SMS", "WHATSAPP", "VOICE", "EMAIL")
        include_mc = norm_channel in ("ALL", "MISSED_CALL")

        qs = OtpRequest.objects.filter(
            tenant=tenant,
            created_at__gte=start,
            created_at__lte=end,
        )
        if norm_channel in ("SMS", "WHATSAPP", "VOICE", "EMAIL"):
            qs = qs.filter(channel=norm_channel)
        elif not include_otp:
            qs = qs.none()

        otp_total = qs.count()
        otp_verified = qs.filter(status=OtpStatus.VERIFIED).count()
        otp_expired = qs.filter(status=OtpStatus.EXPIRED).count()
        otp_locked = qs.filter(status=OtpStatus.LOCKED).count()
        otp_rejected = qs.filter(status=OtpStatus.REJECTED).count()

        # Include Missed Call verification traffic for complete 5-channel visibility
        mc_qs = (
            MissedCallVerificationRequest.objects.filter(
                tenant=tenant,
                created_at__gte=start,
                created_at__lte=end,
            )
            if include_mc
            else MissedCallVerificationRequest.objects.none()
        )
        mc_total = mc_qs.count()
        mc_verified = mc_qs.filter(status=VerificationStatus.VERIFIED).count()
        mc_expired = mc_qs.filter(status=VerificationStatus.EXPIRED).count()
        mc_rejected = mc_qs.filter(status__in=[VerificationStatus.FAILED, VerificationStatus.REJECTED]).count()

        total_requests = otp_total + mc_total
        verified_count = otp_verified + mc_verified
        expired_count = otp_expired + mc_expired
        locked_count = otp_locked
        rejected_count = otp_rejected + mc_rejected

        # Success rate
        success_rate = (
            round((verified_count / total_requests) * 100, 2)
            if total_requests > 0
            else 0.0
        )

        # Breakdown by channel
        channel_counts = (
            qs.values("channel")
            .annotate(
                count=Count("id"),
                verified=Count("id", filter=Q(status=OtpStatus.VERIFIED)),
                billed_paise=Sum(
                    "applied_price_snapshot__selling_price_paise",
                    filter=~Q(status=OtpStatus.RECONCILIATION_REQUIRED),
                ),
            )
            .order_by("-count")
        )
        by_channel = {item["channel"]: item["count"] for item in channel_counts}
        channel_rows = []
        channel_billed_total_paise = 0
        for item in channel_counts:
            c_total = item["count"] or 0
            c_ver = item["verified"] or 0
            c_rate = round((c_ver / c_total) * 100, 2) if c_total > 0 else 0.0
            c_paise = item["billed_paise"] or 0
            channel_billed_total_paise += c_paise
            channel_rows.append({
                "channel": item["channel"],
                "total_requests": c_total,
                "verified_count": c_ver,
                "success_rate": c_rate,
                "billed_inr": f"{c_paise / 100.0:.2f}",
            })

        mc_billed_paise = 0
        if mc_total > 0:
            by_channel["MISSED_CALL"] = mc_total
            try:
                mc_unit_paise = PricingService.resolve_price(tenant, channel="MISSED_CALL").selling_price_paise
            except Exception:
                mc_unit_paise = 0
            mc_billed_paise = mc_verified * mc_unit_paise
            channel_rows.append({
                "channel": "MISSED_CALL",
                "total_requests": mc_total,
                "verified_count": mc_verified,
                "success_rate": round((mc_verified / mc_total) * 100, 2),
                "billed_inr": f"{mc_billed_paise / 100.0:.2f}",
            })

        if norm_channel == "ALL":
            spend_agg = WalletTransaction.objects.filter(
                wallet__tenant=tenant,
                transaction_type=TransactionType.CAPTURE,
                created_at__gte=start,
                created_at__lte=end,
            ).aggregate(total_spent=Sum("amount_paise"))
            total_spent_paise = spend_agg["total_spent"] or 0
            if mc_billed_paise > 0 and total_spent_paise == 0:
                total_spent_paise = mc_billed_paise
        else:
            total_spent_paise = channel_billed_total_paise + mc_billed_paise

        total_spent_inr = round(total_spent_paise / 100.0, 2)

        return {
            "period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "total_requests": total_requests,
            "verified_count": verified_count,
            "expired_count": expired_count,
            "locked_count": locked_count,
            "rejected_count": rejected_count,
            "verification_success_rate": success_rate,
            "total_spent_paise": total_spent_paise,
            "total_spent_inr": total_spent_inr,
            "channel_breakdown": by_channel,
            "channel_rows": channel_rows,
        }

    @classmethod
    def get_tenant_delivery_summary(cls, tenant, start_date=None, end_date=None, days: Optional[int] = None) -> Dict[str, Any]:
        """
        Calculates aggregate message delivery attempts and provider success metrics.
        Strictly tenant-isolated.
        """
        start, end = cls.parse_date_range(start_date, end_date, days=days)

        attempts_qs = DeliveryAttempt.objects.filter(
            otp_request__tenant=tenant,
            submitted_at__gte=start,
            submitted_at__lte=end,
        )

        total_attempts = attempts_qs.count()
        delivered_count = attempts_qs.filter(status=DeliveryStatus.DELIVERED).count()
        accepted_count = attempts_qs.filter(status=DeliveryStatus.ACCEPTED).count()
        rejected_count = attempts_qs.filter(status=DeliveryStatus.REJECTED).count()
        failed_count = attempts_qs.filter(status=DeliveryStatus.DELIVERY_FAILED).count()
        unknown_count = attempts_qs.filter(status=DeliveryStatus.UNKNOWN).count()

        # Delivery rate based on provider accepted or handset delivered
        successful_delivery = delivered_count + accepted_count
        delivery_rate = (
            round((successful_delivery / total_attempts) * 100, 2)
            if total_attempts > 0
            else 0.0
        )

        return {
            "period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "total_attempts": total_attempts,
            "delivered_count": delivered_count,
            "accepted_count": accepted_count,
            "rejected_count": rejected_count,
            "delivery_failed_count": failed_count,
            "unknown_reconciling_count": unknown_count,
            "delivery_rate_percent": delivery_rate,
        }

    @staticmethod
    def _mask_recipient(raw_rec: str) -> str:
        raw_rec = raw_rec or ""
        if len(raw_rec) > 8:
            return raw_rec[:5] + "****" + raw_rec[-4:]
        if len(raw_rec) > 4:
            return raw_rec[:2] + "****" + raw_rec[-2:]
        return "***"

    @classmethod
    def get_tenant_transactions(
        cls,
        tenant,
        channel: Optional[str] = None,
        start_date=None,
        end_date=None,
        days: Optional[int] = None,
        limit: int = 100,
    ) -> list[Dict[str, Any]]:
        """
        Returns itemized service transactions across SMS, WHATSAPP, VOICE, EMAIL, and MISSED_CALL
        with the exact deduction amount charged in INR / paise for each request.
        """
        from apps.pricing.services import PricingService
        from apps.telephony.models import MissedCallVerificationRequest, VerificationStatus

        start, end = cls.parse_date_range(start_date, end_date, days=days)
        norm_channel = (channel or "ALL").strip().upper()
        if norm_channel not in ("ALL", "SMS", "WHATSAPP", "VOICE", "EMAIL", "MISSED_CALL"):
            norm_channel = "ALL"

        safe_limit = max(1, min(int(limit or 100), 250))

        otp_rows = []
        if norm_channel in ("ALL", "SMS", "WHATSAPP", "VOICE", "EMAIL"):
            qs = (
                OtpRequest.objects.filter(
                    tenant=tenant,
                    created_at__gte=start,
                    created_at__lte=end,
                )
                .select_related("application", "applied_price_snapshot")
                .order_by("-created_at")
            )
            if norm_channel != "ALL":
                qs = qs.filter(channel=norm_channel)
            otp_rows = list(qs[:safe_limit])

        mc_rows = []
        if norm_channel in ("ALL", "MISSED_CALL"):
            mc_rows = list(
                MissedCallVerificationRequest.objects.filter(
                    tenant=tenant,
                    created_at__gte=start,
                    created_at__lte=end,
                )
                .order_by("-created_at")[:safe_limit]
            )

        ref_ids = [str(r.id) for r in otp_rows] + [str(m.id) for m in mc_rows]
        ref_id_set = set(ref_ids)
        captured_map: Dict[str, int] = {}
        if ref_ids:
            tx_rows = WalletTransaction.objects.filter(
                wallet__tenant=tenant,
                transaction_type=TransactionType.CAPTURE,
                created_at__gte=start,
            ).values("reference_id", "amount_paise")
            for tx in tx_rows:
                raw_rid = str(tx["reference_id"] or "")
                base_rid = raw_rid.split(":fallback:")[0]
                if base_rid in ref_id_set:
                    captured_map[base_rid] = captured_map.get(base_rid, 0) + int(tx["amount_paise"] or 0)

        try:
            mc_unit_paise = PricingService.resolve_price(tenant, channel="MISSED_CALL").selling_price_paise
        except Exception:
            mc_unit_paise = 0

        items = []
        for req in otp_rows:
            rid = str(req.id)
            if rid in captured_map:
                charged_paise = captured_map[rid]
            elif req.status != OtpStatus.RECONCILIATION_REQUIRED and req.applied_price_snapshot:
                charged_paise = int(req.applied_price_snapshot.selling_price_paise or 0)
            else:
                charged_paise = 0

            items.append({
                "request_id": rid,
                "channel": req.channel,
                "recipient_masked": cls._mask_recipient(req.recipient),
                "application_name": req.application.name if req.application else "Default App",
                "status": req.status,
                "charged_paise": charged_paise,
                "charged_inr": f"{charged_paise / 100.0:.2f}",
                "created_at": req.created_at.isoformat() if req.created_at else "",
                "_sort_ts": req.created_at,
            })

        for mc in mc_rows:
            rid = str(mc.id)
            if rid in captured_map:
                charged_paise = captured_map[rid]
            elif mc.status == VerificationStatus.VERIFIED:
                charged_paise = mc_unit_paise
            else:
                charged_paise = 0

            items.append({
                "request_id": rid,
                "channel": "MISSED_CALL",
                "recipient_masked": cls._mask_recipient(mc.recipient_phone),
                "application_name": "Missed Call DID",
                "status": mc.status,
                "charged_paise": charged_paise,
                "charged_inr": f"{charged_paise / 100.0:.2f}",
                "created_at": mc.created_at.isoformat() if mc.created_at else "",
                "_sort_ts": mc.created_at,
            })

        items.sort(key=lambda row: row["_sort_ts"] or start, reverse=True)
        trimmed = items[:safe_limit]
        for row in trimmed:
            row.pop("_sort_ts", None)
        return trimmed

    @classmethod
    def export_activity_csv(
        cls,
        tenant,
        days: int = 90,
        max_rows: Optional[int] = None,
        channel: Optional[str] = None,
    ) -> str:
        """
        Generates a last-N-days (default 90 days / 3 months) CSV export of OTP and Missed Call
        requests for compliance / reconciliation, optionally filtered by service channel.
        Redacts all sensitive HMAC digests, keys, and internal secrets.
        """
        from apps.pricing.services import PricingService
        from apps.telephony.models import MissedCallVerificationRequest, VerificationStatus

        safe_days = max(1, min(int(days or 90), 90))
        since = timezone.now() - timedelta(days=safe_days)
        norm_channel = (channel or "ALL").strip().upper()
        if norm_channel not in ("ALL", "SMS", "WHATSAPP", "VOICE", "EMAIL", "MISSED_CALL"):
            norm_channel = "ALL"

        requests_qs = (
            OtpRequest.objects.filter(tenant=tenant, created_at__gte=since)
            .select_related("application", "applied_price_snapshot")
            .order_by("-created_at")
        )
        if norm_channel in ("SMS", "WHATSAPP", "VOICE", "EMAIL"):
            requests_qs = requests_qs.filter(channel=norm_channel)
        elif norm_channel == "MISSED_CALL":
            requests_qs = requests_qs.none()

        mc_qs = (
            MissedCallVerificationRequest.objects.filter(
                tenant=tenant,
                created_at__gte=since,
            ).order_by("-created_at")
            if norm_channel in ("ALL", "MISSED_CALL")
            else MissedCallVerificationRequest.objects.none()
        )

        if max_rows is not None and max_rows > 0:
            requests_qs = requests_qs[:max_rows]
            mc_qs = mc_qs[:max_rows]

        try:
            mc_unit_paise = PricingService.resolve_price(tenant, channel="MISSED_CALL").selling_price_paise
        except Exception:
            mc_unit_paise = 0

        combined = []
        for req in requests_qs.iterator(chunk_size=1000) if max_rows is None else requests_qs:
            charged_paise = (
                int(req.applied_price_snapshot.selling_price_paise or 0)
                if (req.status != OtpStatus.RECONCILIATION_REQUIRED and req.applied_price_snapshot)
                else 0
            )
            combined.append((
                req.created_at,
                [
                    str(req.id),
                    req.application.name if req.application else "Default App",
                    req.channel,
                    cls._mask_recipient(req.recipient),
                    req.status,
                    f"{charged_paise / 100.0:.2f}",
                    req.attempts_count,
                    req.max_attempts,
                    req.created_at.isoformat() if req.created_at else "",
                    req.activated_at.isoformat() if req.activated_at else "",
                    req.expires_at.isoformat() if req.expires_at else "",
                ],
            ))
        for mc in mc_qs.iterator(chunk_size=1000) if max_rows is None else mc_qs:
            mc_paise = mc_unit_paise if mc.status == VerificationStatus.VERIFIED else 0
            combined.append((
                mc.created_at,
                [
                    str(mc.id),
                    "Missed Call DID",
                    "MISSED_CALL",
                    cls._mask_recipient(mc.recipient_phone),
                    mc.status,
                    f"{mc_paise / 100.0:.2f}",
                    1 if mc.verified_at else 0,
                    1,
                    mc.created_at.isoformat() if mc.created_at else "",
                    mc.verified_at.isoformat() if mc.verified_at else "",
                    mc.expires_at.isoformat() if mc.expires_at else "",
                ],
            ))

        combined.sort(key=lambda item: item[0] or since, reverse=True)
        if max_rows is not None and max_rows > 0:
            combined = combined[:max_rows]

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Request ID",
            "Application",
            "Channel",
            "Recipient Masked",
            "Status",
            "Charged (INR)",
            "Attempts Count",
            "Max Attempts",
            "Created At",
            "Activated At",
            "Expires At",
        ])
        for _, row in combined:
            writer.writerow(row)

        return output.getvalue()
