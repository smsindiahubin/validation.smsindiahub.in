import hashlib
import logging
import uuid
from datetime import timedelta
from typing import Optional

from django.core.paginator import Paginator
from django.db import models, transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.pricing.models import ChannelType
from apps.pricing.services import PricingService

from apps.telephony.models import (
    InboundCallEvent,
    MissedCallNumber,
    MissedCallVerificationRequest,
    VerificationStatus,
)
from apps.telephony.serializers import (
    InboundCallWebhookSerializer,
    MissedCallNumberSerializer,
    MissedCallVerificationRequestCreateSerializer,
    MissedCallVerificationRequestDetailSerializer,
)
from apps.tenants.models import Tenant
from apps.wallet.services import WalletService
from common.exceptions import (
    DuplicateTransactionException,
    InsufficientBalanceException,
    InvalidTransactionStateException,
    PriceNotConfiguredException,
    WalletLockedException,
)

logger = logging.getLogger(__name__)


def normalize_phone(phone: str) -> str:
    """Normalizes phone string by removing whitespace, hyphens, and leading plus."""
    if not phone:
        return ""
    clean = phone.strip().replace(" ", "").replace("-", "")
    if clean.startswith("+"):
        clean = clean[1:]
    return clean


class TelephonyTenantMixin:
    """Helper mixin to resolve the strictly authenticated customer tenant."""

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def resolve_tenant(self, request) -> Tenant:
        user = getattr(request, "user", None)
        api_key = getattr(request, "api_key", None)

        if getattr(request, "tenant", None):
            return request.tenant
        if api_key and getattr(api_key, "tenant", None):
            return api_key.tenant
        if user and user.is_authenticated and getattr(user, "tenant", None):
            return user.tenant

        raise PermissionDenied("Authentication with an active customer account is required.")


class MissedCallAssignedNumberView(TelephonyTenantMixin, APIView):
    """
    Returns the dedicated Missed Call verification phone number assigned to the authenticated customer.
    """

    def get(self, request):
        tenant = self.resolve_tenant(request)
        assigned = MissedCallNumber.objects.filter(assigned_tenant=tenant, is_active=True).first()

        if not assigned:
            # Check if any unassigned number can be auto-allocated or return unassigned status
            return Response(
                {
                    "status": "success",
                    "data": {
                        "has_assigned_number": False,
                        "phone_number": None,
                        "status_label": "No Number Assigned",
                        "instructions": "Please contact platform support to have a dedicated verification number assigned to your account.",
                    },
                    "error": None,
                }
            )

        serializer = MissedCallNumberSerializer(assigned)
        return Response(
            {
                "status": "success",
                "data": {
                    "has_assigned_number": True,
                    "phone_number": assigned.phone_number,
                    "status_label": "Active & Ready",
                    "instructions": f"Instruct your end users to give a missed call to {assigned.phone_number} to verify their phone number.",
                    "details": serializer.data,
                },
                "error": None,
            }
        )


class MissedCallRequestCreateView(TelephonyTenantMixin, APIView):
    """
    Initiates a new Missed Call verification session.
    Requires the tenant to have a dedicated assigned Missed Call number (DID).
    """

    def post(self, request):
        tenant = self.resolve_tenant(request)
        serializer = MissedCallVerificationRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        assigned_number = MissedCallNumber.objects.filter(assigned_tenant=tenant, is_active=True).first()
        if not assigned_number:
            raise ValidationError(
                {
                    "assigned_number": (
                        "No dedicated Missed Call number (DID) is assigned to your account. "
                        "Only your assigned number can be used for missed call verification."
                    )
                }
            )

        recipient_phone = data["recipient_phone"]
        validity_sec = data.get("validity_seconds", 300)
        expires_at = timezone.now() + timedelta(seconds=validity_sec)
        customer_ref = data.get("customer_reference_id", "")
        idempotency_key = data.get("idempotency_key", "")

        # Check idempotency
        if idempotency_key:
            existing = MissedCallVerificationRequest.objects.filter(
                tenant=tenant, idempotency_key=idempotency_key
            ).first()
            if existing:
                return Response(
                    {
                        "status": "success",
                        "data": MissedCallVerificationRequestDetailSerializer(existing).data,
                        "message": "Existing verification request returned by idempotency key.",
                    }
                )

        verification_req = MissedCallVerificationRequest.objects.create(
            tenant=tenant,
            recipient_phone=recipient_phone,
            customer_reference_id=customer_ref,
            assigned_number=assigned_number,
            status=VerificationStatus.WAITING_FOR_CALL,
            validity_seconds=validity_sec,
            expires_at=expires_at,
            idempotency_key=idempotency_key,
        )

        return Response(
            {
                "status": "success",
                "data": MissedCallVerificationRequestDetailSerializer(verification_req).data,
                "message": f"Verification initiated. Please call {assigned_number.phone_number} within {validity_sec} seconds.",
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class MissedCallRequestDetailView(TelephonyTenantMixin, APIView):
    """
    Retrieves the status of a specific Missed Call verification request.
    Automatically transitions expired requests.
    """

    def get(self, request, request_id):
        tenant = self.resolve_tenant(request)
        try:
            req = MissedCallVerificationRequest.objects.get(id=request_id, tenant=tenant)
        except MissedCallVerificationRequest.DoesNotExist:
            return Response(
                {"status": "error", "message": "Verification request not found.", "error": "NOT_FOUND"},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Auto expire check
        if req.is_expired and req.status == VerificationStatus.WAITING_FOR_CALL:
            req.status = VerificationStatus.EXPIRED
            req.save(update_fields=["status", "updated_at"])

        return Response(
            {
                "status": "success",
                "data": MissedCallVerificationRequestDetailSerializer(req).data,
                "error": None,
            }
        )


class MissedCallRecordsListView(TelephonyTenantMixin, APIView):
    """
    Searchable, filterable, paginated list of Missed Call verification records
    and tracked inbound webhook calls strictly belonging to this customer's
    currently assigned Missed Call number(s).
    """

    def get(self, request):
        tenant = self.resolve_tenant(request)
        assigned_nums = list(
            MissedCallNumber.objects.filter(assigned_tenant=tenant, is_active=True).order_by("-assigned_at")
        )
        assigned_phone_list = [n.phone_number for n in assigned_nums]

        if not assigned_nums:
            return Response(
                {
                    "status": "success",
                    "data": {
                        "assigned_numbers": [],
                        "records": [],
                        "inbound_events": [],
                        "total_count": 0,
                        "total_pages": 1,
                        "current_page": 1,
                        "has_next": False,
                        "has_previous": False,
                        "inbound_events_total_count": 0,
                        "inbound_events_total_pages": 1,
                        "inbound_events_current_page": 1,
                        "inbound_events_has_next": False,
                        "inbound_events_has_previous": False,
                    },
                    "error": None,
                }
            )

        queryset = MissedCallVerificationRequest.objects.filter(
            tenant=tenant,
            assigned_number__in=assigned_nums,
        ).order_by("-created_at")

        # 1. Filter by status
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        # 2. Search by phone or customer ref
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                models.Q(recipient_phone__icontains=search)
                | models.Q(caller_number__icontains=search)
                | models.Q(customer_reference_id__icontains=search)
            )

        # 3. Pagination for verification requests (safely handle non-numeric query params)
        try:
            page_num = max(1, int(request.query_params.get("page", 1)))
        except (TypeError, ValueError):
            page_num = 1
        try:
            page_size = max(1, min(int(request.query_params.get("page_size", 20)), 100))
        except (TypeError, ValueError):
            page_size = 20
        paginator = Paginator(queryset, page_size)
        page = paginator.get_page(page_num)

        # 4. Fetch ALL raw InboundCallEvents matching ONLY this tenant's currently assigned DID(s)
        #    and received during the current assignment window (prevents cross-tenant leak on reassignment).
        did_q = models.Q()
        for num_obj in assigned_nums:
            clean_did = normalize_phone(num_obj.phone_number)
            suffix = clean_did[-10:] if len(clean_did) >= 10 else clean_did
            per_num_q = models.Q(called_number=num_obj.phone_number)
            if suffix:
                per_num_q |= models.Q(called_number__endswith=suffix)
            if num_obj.assigned_at:
                per_num_q &= models.Q(created_at__gte=num_obj.assigned_at)
            did_q |= per_num_q

        events_qs = (
            InboundCallEvent.objects.filter(did_q)
            .exclude(call_status="UNASSIGNED_NUMBER")
            .order_by("-created_at")
        )
        if search:
            events_qs = events_qs.filter(
                models.Q(caller_number__icontains=search) | models.Q(called_number__icontains=search)
            )

        try:
            events_page_num = max(1, int(request.query_params.get("events_page", 1)))
        except (TypeError, ValueError):
            events_page_num = 1
        try:
            events_page_size = max(1, min(int(request.query_params.get("events_page_size", 50)), 200))
        except (TypeError, ValueError):
            events_page_size = 50
        events_paginator = Paginator(events_qs, events_page_size)
        events_page = events_paginator.get_page(events_page_num)

        inbound_events = [
            {
                "id": str(ev.id),
                "provider_call_id": ev.provider_call_id,
                "called_number": ev.called_number,
                "caller_number": ev.caller_number,
                "call_status": ev.call_status,
                "call_duration": ev.call_duration,
                "circle": (ev.raw_payload or {}).get("Circle") or (ev.raw_payload or {}).get("circle") or "",
                "operator": (ev.raw_payload or {}).get("Operator") or (ev.raw_payload or {}).get("operator") or "",
                "event_time": (ev.raw_payload or {}).get("DateTime") or (ev.raw_payload or {}).get("datetime") or "",
                "verified": bool(ev.verification_request_id),
                "verification_request_id": str(ev.verification_request_id) if ev.verification_request_id else None,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            for ev in events_page.object_list
        ]

        serializer = MissedCallVerificationRequestDetailSerializer(page.object_list, many=True)
        return Response(
            {
                "status": "success",
                "data": {
                    "assigned_numbers": assigned_phone_list,
                    "records": serializer.data,
                    "inbound_events": inbound_events,
                    "total_count": paginator.count,
                    "total_pages": paginator.num_pages,
                    "current_page": page.number,
                    "has_next": page.has_next(),
                    "has_previous": page.has_previous(),
                    "inbound_events_total_count": events_paginator.count,
                    "inbound_events_total_pages": events_paginator.num_pages,
                    "inbound_events_current_page": events_page.number,
                    "inbound_events_has_next": events_page.has_next(),
                    "inbound_events_has_previous": events_page.has_previous(),
                },
                "error": None,
            }
        )


def _resolve_assigned_did(
    called_raw: str,
    called_clean: str,
    expected_tenant: Optional[Tenant] = None,
) -> Optional[MissedCallNumber]:
    """
    Resolves an active assigned MissedCallNumber deterministically:
    1) Exact match against raw or E.164/clean variants first.
    2) Safe 10-digit suffix fallback only when called_clean has at least 7 digits.
    """
    base_qs = MissedCallNumber.objects.filter(
        is_active=True,
        assigned_tenant__isnull=False,
    ).order_by("-assigned_at", "-created_at")
    if expected_tenant is not None:
        base_qs = base_qs.filter(assigned_tenant=expected_tenant)

    exact_candidates = {v for v in (called_raw, called_clean, f"+{called_clean}" if called_clean else "") if v}
    if exact_candidates:
        exact = base_qs.filter(phone_number__in=exact_candidates).first()
        if exact:
            return exact

    if len(called_clean) < 7:
        return None

    called_suffix = called_clean[-10:] if len(called_clean) >= 10 else called_clean
    return base_qs.filter(phone_number__endswith=called_suffix).first()


def _sanitize_webhook_value(val):
    """Strips NUL bytes and CR/LF control characters that PostgreSQL text/JSONB reject."""
    if isinstance(val, str):
        return val.replace("\x00", "").replace("\r", "").replace("\n", "").strip()
    if isinstance(val, dict):
        return {
            (_sanitize_webhook_value(k) if isinstance(k, str) else k): _sanitize_webhook_value(v)
            for k, v in val.items()
        }
    if isinstance(val, list):
        return [_sanitize_webhook_value(item) for item in val]
    return val


def _charge_verified_missed_call(
    tenant: Tenant,
    verification_req: MissedCallVerificationRequest,
    caller_raw: str,
    assigned_did: str,
) -> int:
    """
    Deducts the tenant's configured MISSED_CALL rate for a newly verified call.
    Runs in a nested savepoint so missing pricing or zero balance never drops the lead.
    """
    try:
        price_obj = PricingService.resolve_price(tenant, channel=ChannelType.MISSED_CALL)
        amount_paise = int(price_obj.selling_price_paise or 0)
    except PriceNotConfiguredException:
        return 0

    if amount_paise <= 0:
        return 0

    ref_id = str(verification_req.id)
    try:
        with transaction.atomic():
            WalletService.reserve_funds(
                tenant=tenant,
                amount_paise=amount_paise,
                reference_id=ref_id,
                reference_type="MISSED_CALL_VERIFICATION",
                description=f"Missed Call verification hold for {caller_raw} on {assigned_did}",
                metadata={"caller_number": caller_raw, "called_number": assigned_did},
            )
            WalletService.capture_reservation(
                tenant=tenant,
                amount_paise=amount_paise,
                reference_id=ref_id,
                reference_type="MISSED_CALL_VERIFICATION",
                description=f"Missed Call verified charge for {caller_raw} on {assigned_did}",
                metadata={"caller_number": caller_raw, "called_number": assigned_did},
            )
        return amount_paise
    except DuplicateTransactionException:
        return amount_paise
    except (InsufficientBalanceException, WalletLockedException, InvalidTransactionStateException) as exc:
        logger.warning(
            "Missed Call %s verified for tenant %s without wallet deduction: %s",
            ref_id,
            tenant.id,
            exc,
        )
        return 0


def _process_inbound_missed_call(
    raw_data: dict,
    expected_tenant: Optional[Tenant] = None,
) -> Response:
    """Shared inbound missed-call processor for carrier webhooks and authenticated simulation."""
    raw_data = _sanitize_webhook_value(raw_data or {})
    has_carrier_params = any(k in raw_data for k in ("who", "ChannelID", "channel_id", "channel", "caller", "did"))
    if not has_carrier_params and "called_number" in raw_data:
        serializer = InboundCallWebhookSerializer(data=raw_data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        called_raw = data["called_number"]
        caller_raw = data["caller_number"]
        call_id = data["provider_call_id"]
        call_status = data.get("call_status", "MISSED")
        duration = data.get("call_duration", 0)
        provider = data.get("provider_name", "SMSINDIAHUB")
    else:
        called_raw = str(
            raw_data.get("called_number")
            or raw_data.get("ChannelID")
            or raw_data.get("channel_id")
            or raw_data.get("channel")
            or raw_data.get("did")
            or ""
        ).strip()
        caller_raw = str(
            raw_data.get("caller_number")
            or raw_data.get("who")
            or raw_data.get("caller")
            or raw_data.get("msisdn")
            or ""
        ).strip()
        if not called_raw or not caller_raw:
            raise ValidationError(
                {
                    "detail": "Both caller ('who' / 'caller_number') and assigned DID ('ChannelID' / 'called_number') are required."
                }
            )
        event_time = str(
            raw_data.get("DateTime") or raw_data.get("datetime") or raw_data.get("time") or ""
        ).strip()
        explicit_id = raw_data.get("provider_call_id") or raw_data.get("call_uuid") or raw_data.get("call_id")
        has_time_precision = bool(event_time) and (
            ":" in event_time or (len(event_time) > 10 and any(ch.isdigit() for ch in event_time[10:]))
        )
        if explicit_id:
            call_id = str(explicit_id).strip()
        elif has_time_precision and expected_tenant is None:
            digest = hashlib.sha256(
                f"{normalize_phone(called_raw)}|{normalize_phone(caller_raw)}|{event_time}".encode("utf-8")
            ).hexdigest()[:24]
            call_id = f"MC_{digest}"
        else:
            call_id = f"MC_{uuid.uuid4().hex[:24]}"
        call_status = str(raw_data.get("call_status") or "MISSED").strip().upper()
        try:
            duration = int(raw_data.get("call_duration") or raw_data.get("ring_duration") or 0)
        except (TypeError, ValueError):
            duration = 0
        provider = str(raw_data.get("provider_name") or raw_data.get("Operator") or "SMSINDIAHUB").strip()[:64]

    if InboundCallEvent.objects.filter(provider_call_id=call_id).exists():
        return Response(
            {"status": "success", "message": "Duplicate call event ignored.", "processed": True},
            status=status.HTTP_200_OK,
        )

    called_clean = normalize_phone(called_raw)
    caller_clean = normalize_phone(caller_raw)

    assigned_number = _resolve_assigned_did(called_raw, called_clean, expected_tenant=expected_tenant)
    if not assigned_number or not assigned_number.assigned_tenant:
        logger.warning("Inbound call to unassigned/inactive number: %s", called_raw)
        if expected_tenant is None:
            InboundCallEvent.objects.create(
                called_number=called_raw,
                caller_number=caller_raw,
                provider_call_id=call_id,
                provider_name=provider,
                call_status="UNASSIGNED_NUMBER",
                call_duration=duration,
                raw_payload=raw_data,
                is_processed=True,
            )
        return Response(
            {"status": "ignored", "verified": False, "reason": "Called number is not assigned to an active tenant."},
            status=status.HTTP_200_OK if expected_tenant is None else status.HTTP_400_BAD_REQUEST,
        )

    tenant = assigned_number.assigned_tenant

    with transaction.atomic():
        now = timezone.now()
        caller_suffix = caller_clean[-10:] if len(caller_clean) >= 10 else caller_clean

        active_request = (
            MissedCallVerificationRequest.objects.select_for_update()
            .filter(
                tenant=tenant,
                assigned_number=assigned_number,
                recipient_phone__endswith=caller_suffix,
                status=VerificationStatus.WAITING_FOR_CALL,
                expires_at__gte=now,
            )
            .order_by("-created_at")
            .first()
        )

        matched_request = None
        if active_request:
            active_request.status = VerificationStatus.VERIFIED
            active_request.verified_at = now
            active_request.caller_number = caller_raw[:32]
            active_request.call_duration = duration
            active_request.provider_call_id = call_id
            active_request.save(
                update_fields=[
                    "status",
                    "verified_at",
                    "caller_number",
                    "call_duration",
                    "provider_call_id",
                    "updated_at",
                ]
            )
            matched_request = active_request
            logger.info(
                "Missed Call Verified successfully: Req %s for %s on assigned DID %s",
                active_request.id,
                caller_raw,
                assigned_number.phone_number,
            )
        else:
            # Auto-verify direct inbound missed calls on the tenant's assigned DID so zero leads are missed
            matched_request = MissedCallVerificationRequest.objects.create(
                tenant=tenant,
                recipient_phone=caller_raw[:32],
                customer_reference_id="AUTO_INBOUND_CALL",
                assigned_number=assigned_number,
                status=VerificationStatus.VERIFIED,
                validity_seconds=0,
                expires_at=now,
                verified_at=now,
                caller_number=caller_raw[:32],
                call_duration=duration,
                provider_call_id=call_id,
            )
            logger.info(
                "Inbound call from %s to assigned DID %s auto-verified (Req %s).",
                caller_raw,
                assigned_number.phone_number,
                matched_request.id,
            )

        InboundCallEvent.objects.create(
            called_number=assigned_number.phone_number,
            caller_number=caller_raw,
            provider_call_id=call_id,
            provider_name=provider,
            call_status=call_status,
            call_duration=duration,
            raw_payload=raw_data,
            is_processed=True,
            processed_at=now,
            verification_request=matched_request,
        )

        charged_paise = _charge_verified_missed_call(
            tenant=tenant,
            verification_req=matched_request,
            caller_raw=caller_raw,
            assigned_did=assigned_number.phone_number,
        )

    return Response(
        {
            "status": "success",
            "verified": bool(matched_request),
            "charged_paise": charged_paise,
            "assigned_number": assigned_number.phone_number,
            "tenant_id": str(tenant.id),
            "verification_request_id": str(matched_request.id) if matched_request else None,
            "message": "Call event processed and verified successfully.",
        },
        status=status.HTTP_200_OK,
    )


class MissedCallSimulateView(TelephonyTenantMixin, APIView):
    """
    Authenticated customer endpoint for simulating an inbound missed-call event
    on the tenant's own assigned DID without exposing carrier webhook secrets.
    """

    def post(self, request):
        tenant = self.resolve_tenant(request)
        payload = request.data.dict() if hasattr(request.data, "dict") else dict(request.data or {})
        return _process_inbound_missed_call(payload, expected_tenant=tenant)


class InboundCallWebhookView(APIView):
    """
    Carrier Inbound Call Webhook Receiver (GET & POST).
    Supports standard JSON webhooks AND carrier query-string callbacks such as:
    /api/v1/telephony/missed-call/webhook/?who=%who&ChannelID=%channel&Circle=%circle&Operator=%operator&DateTime=%time
    Only numbers strictly assigned to an active tenant are tracked and verified.
    """

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        from common.webhook_security import verify_webhook_secret

        verify_webhook_secret(request, specific_setting="MISSED_CALL_WEBHOOK_SECRET")
        return _process_inbound_missed_call(request.query_params.dict())

    def post(self, request):
        from common.webhook_security import verify_webhook_secret

        verify_webhook_secret(request, specific_setting="MISSED_CALL_WEBHOOK_SECRET")
        payload = request.data.dict() if hasattr(request.data, "dict") else dict(request.data or {})
        return _process_inbound_missed_call(payload)
