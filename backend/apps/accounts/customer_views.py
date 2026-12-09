import csv
import datetime
import hashlib
import logging
import secrets
import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from typing import Optional
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import ApiDemoConfiguration, ImpersonationToken, User, UserRole
from apps.api_keys.models import ApiKey, ApiKeyAction, ApiKeyHistory, ApiKeyScope
from apps.api_keys.serializers import ApiKeyHistorySerializer
from apps.audit.models import AuditAction, AuditLog
from apps.pricing.models import BillingUnit, ChannelType, ServicePrice
from apps.pricing.services import PricingService
from apps.tenants.models import Team, Tenant, TenantType
from apps.wallet.models import RechargeRequest, RechargeStatus, TransactionType, Wallet, WalletTransaction
from apps.wallet.serializers import RechargeRequestDetailSerializer, WalletTransactionSerializer
from apps.wallet.services import WalletService

logger = logging.getLogger(__name__)


class AdminBasePermissionMixin:
    """Restricts access strictly to authenticated Super Admin."""

    permission_classes = [permissions.AllowAny]

    def check_admin_permission(self, request):
        user = getattr(request, "user", None)
        api_key = getattr(request, "api_key", None)
        is_admin = False

        if user and user.is_authenticated and getattr(user, "is_super_admin", False):
            is_admin = True
        elif api_key and getattr(api_key, "tenant", None) and api_key.tenant.tenant_type == "SUPER_ADMIN":
            is_admin = True

        if not is_admin:
            raise PermissionDenied("Access Denied: Platform Super Admin credentials required.")


class AdminCustomerListView(AdminBasePermissionMixin, APIView):
    """
    Super Admin Customer Management.
    GET  /api/v1/admin/customers/ - List all customers with balances and status
    POST /api/v1/admin/customers/ - Create a new customer tenant and user account
    """

    def get(self, request):
        self.check_admin_permission(request)
        customers = (
            Tenant.objects.filter(tenant_type=TenantType.CUSTOMER)
            .select_related("wallet", "assigned_team")
            .prefetch_related(
                Prefetch(
                    "users",
                    queryset=User.objects.filter(role=UserRole.CUSTOMER).order_by("created_at"),
                    to_attr="prefetched_customer_users",
                ),
                Prefetch(
                    "api_keys",
                    queryset=ApiKey.objects.filter(is_active=True).order_by("-created_at"),
                    to_attr="prefetched_active_keys",
                ),
            )
            .annotate(
                custom_pricing_count_val=Count(
                    "custom_prices",
                    filter=Q(custom_prices__is_active=True),
                    distinct=True,
                )
            )
            .order_by("-created_at")
        )

        today = timezone.localdate()
        results = []
        for c in customers:
            customer_users = getattr(c, "prefetched_customer_users", [])
            primary_user = customer_users[0] if customer_users else None
            try:
                wallet = c.wallet
            except Wallet.DoesNotExist:
                wallet = None
            balance_paise = wallet.balance_paise if wallet else 0

            custom_prices_count = c.custom_pricing_count_val or 0
            active_keys = getattr(c, "prefetched_active_keys", [])
            active_key = active_keys[0] if active_keys else None
            mgr_details = None
            if c.assigned_team:
                mgr_details = {
                    "name": c.assigned_team.name,
                    "designation": c.assigned_team.designation,
                    "email": c.assigned_team.email,
                    "phone": c.assigned_team.phone,
                }
            elif c.manager_name:
                mgr_details = {"name": c.manager_name, "designation": "Account Manager", "email": "", "phone": ""}

            renewal_dt = c.account_renewal_date or (c.created_at.date() + timedelta(days=365))
            days_until_renewal = (renewal_dt - today).days

            results.append(
                {
                    "id": str(c.id),
                    "name": c.name,
                    "company_name": c.company_name or c.name,
                    "contact_person": f"{primary_user.first_name} {primary_user.last_name}".strip() if primary_user else "N/A",
                    "email": primary_user.email if primary_user else c.contact_email,
                    "phone": primary_user.phone or c.contact_phone,
                    "wallet_balance_inr": f"{balance_paise / 100:.2f}",
                    "wallet_balance_paise": balance_paise,
                    "team_id": str(c.assigned_team_id) if c.assigned_team_id else None,
                    "manager_name": c.assigned_team.name if c.assigned_team else (c.manager_name or ""),
                    "manager_details": mgr_details,
                    "account_renewal_date": renewal_dt.isoformat(),
                    "api_key_renewal_date": renewal_dt.isoformat(),
                    "days_until_renewal": days_until_renewal,
                    "assigned_missed_call_number": c.assigned_missed_call_number or "",
                    "api_key_prefix": active_key.prefix if active_key else "None",
                    "is_active": c.is_active,
                    "is_suspended": c.is_suspended,
                    "custom_pricing_count": custom_prices_count,
                    "created_at": c.created_at.isoformat(),
                }
            )

        return Response(
            {
                "status": "success",
                "data": results,
                "total_count": len(results),
                "error": None,
            }
        )

    @transaction.atomic
    def post(self, request):
        self.check_admin_permission(request)
        company_name = request.data.get("company_name", "").strip()
        contact_person = request.data.get("contact_person", "").strip()
        email = request.data.get("email", "").strip().lower()
        phone = request.data.get("phone", "").strip()
        password = request.data.get("password") or ""
        if not password.strip():
            password = f"{secrets.token_urlsafe(12)}A1!"
        else:
            try:
                validate_password(password)
            except DjangoValidationError as pwd_err:
                raise ValidationError({"password": " ".join(pwd_err.messages)})
        initial_balance_inr = request.data.get("initial_balance_inr", 0)
        gst_number = request.data.get("gst_number", "").strip()
        billing_address = request.data.get("billing_address", "").strip()
        team_id = request.data.get("team_id")
        manager_name = str(request.data.get("manager_name", "") or "").strip()
        assigned_missed_call_number = str(request.data.get("assigned_missed_call_number", "") or "").strip()
        raw_renewal_date = str(request.data.get("account_renewal_date", "") or request.data.get("renewal_date", "") or "").strip()
        parsed_renewal_date = None
        if raw_renewal_date:
            try:
                parsed_renewal_date = datetime.date.fromisoformat(raw_renewal_date)
            except ValueError:
                raise ValidationError({"account_renewal_date": "Invalid date format. Use YYYY-MM-DD."})
        else:
            parsed_renewal_date = (timezone.now() + timedelta(days=365)).date()

        assigned_team = None
        if team_id:
            assigned_team = Team.objects.filter(pk=team_id).first()
            if assigned_team and not manager_name:
                manager_name = assigned_team.name

        if not company_name:
            raise ValidationError({"company_name": "Company name is required."})
        if not email:
            raise ValidationError({"email": "Customer email is required."})

        if User.objects.filter(email=email).exists():
            raise ValidationError({"email": f"A user with email '{email}' already exists."})

        # 1. Create Tenant
        tenant = Tenant.objects.create(
            name=company_name,
            company_name=company_name,
            contact_email=email,
            contact_phone=phone,
            gst_number=gst_number,
            billing_address=billing_address,
            assigned_team=assigned_team,
            manager_name=manager_name,
            account_renewal_date=parsed_renewal_date,
            assigned_missed_call_number=assigned_missed_call_number,
            tenant_type=TenantType.CUSTOMER,
            is_active=True,
            is_suspended=False,
        )
        if assigned_missed_call_number:
            tenant.sync_missed_call_number()

        # 2. Split names
        name_parts = contact_person.split(" ", 1)
        first_name = name_parts[0] if len(name_parts) > 0 else company_name
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        # 3. Create Primary Customer User
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            role=UserRole.CUSTOMER,
            tenant=tenant,
            is_active=True,
        )

        # 4. Initialize Wallet & Optional Initial Balance (atomic - never silently swallow errors)
        wallet = WalletService.get_or_create_wallet(tenant)
        if initial_balance_inr not in (None, "", 0, "0", "0.0", "0.00"):
            try:
                init_inr = Decimal(str(initial_balance_inr))
                init_paise = int(init_inr * 100)
            except (InvalidOperation, ValueError, TypeError):
                raise ValidationError({"initial_balance_inr": "Initial balance must be a valid numeric INR amount."})
            if init_paise < 0:
                raise ValidationError({"initial_balance_inr": "Initial balance cannot be negative."})
            if init_paise > 0:
                WalletService.credit_wallet(
                    tenant=tenant,
                    amount_paise=init_paise,
                    reference_id=f"INIT_{tenant.id.hex[:8]}",
                    reference_type="CREDIT",
                    description=f"Initial onboarding credit of Rs {init_inr} by Super Admin",
                )
                wallet.refresh_from_db()

        # 5. Generate Default Live API Key (atomic - never silently swallow errors)
        from apps.applications.models import Application

        app = Application.objects.filter(tenant=tenant).first()
        if not app:
            app = Application.objects.create(
                tenant=tenant,
                name="Default Production Application",
                app_id=f"app_{uuid.uuid4().hex[:16]}",
                is_active=True,
            )
        if not ApiKey.objects.filter(tenant=tenant).exists():
            ApiKey.generate(
                tenant=tenant,
                application=app,
                name="API KEY",
            )

        # 6. Save Custom Service Pricing if provided
        custom_rates = request.data.get("custom_rates", [])
        if custom_rates and isinstance(custom_rates, list):
            for item in custom_rates:
                ch = item.get("channel")
                sp_inr = item.get("selling_price_inr")
                sp_paise = item.get("selling_price_paise")
                if sp_paise is None and sp_inr is not None:
                    try:
                        sp_paise = int(Decimal(str(sp_inr)) * 100)
                    except (InvalidOperation, ValueError, TypeError):
                        sp_paise = None
                elif sp_paise is not None:
                    try:
                        sp_paise = int(sp_paise)
                    except (ValueError, TypeError):
                        sp_paise = None
                if ch in ChannelType.values and sp_paise is not None and sp_paise >= 0:
                    ServicePrice.objects.update_or_create(
                        tenant=tenant,
                        channel=ch,
                        route="DEFAULT",
                        defaults={
                            "purchase_price_paise": max(1, int(sp_paise * 0.7)),
                            "selling_price_paise": sp_paise,
                            "currency": "INR",
                            "unit": BillingUnit.PER_SUBMISSION,
                            "is_active": True,
                            "effective_from": timezone.now(),
                        },
                    )

        from common.notifications import send_account_created_email
        from apps.audit.services import AuditService

        transaction.on_commit(
            lambda: send_account_created_email(user=user, tenant=tenant, raw_password=password)
        )
        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TENANT_ACTIVATED,
            resource_type="CUSTOMER_TENANT",
            resource_id=str(tenant.id),
            details={
                "summary": f"Provisioned customer '{company_name}' ({user.email})",
                "event": "CUSTOMER_CREATED",
                "company_name": company_name,
                "customer_email": user.email,
                "assigned_missed_call_number": tenant.assigned_missed_call_number or "",
            },
        )

        return Response(
            {
                "status": "success",
                "message": f"Customer account '{company_name}' provisioned successfully.",
                "data": {
                    "id": str(tenant.id),
                    "name": tenant.name,
                    "company_name": tenant.company_name,
                    "email": user.email,
                    "contact_person": f"{user.first_name} {user.last_name}".strip(),
                    "phone": user.phone,
                    "wallet_balance_inr": f"{wallet.balance_paise / 100:.2f}",
                    "team_id": str(tenant.assigned_team_id) if tenant.assigned_team_id else None,
                    "manager_name": tenant.assigned_team.name if tenant.assigned_team else (tenant.manager_name or ""),
                    "is_active": tenant.is_active,
                    "account_renewal_date": tenant.account_renewal_date.isoformat() if tenant.account_renewal_date else None,
                    "api_key_renewal_date": tenant.account_renewal_date.isoformat() if tenant.account_renewal_date else None,
                    "assigned_missed_call_number": tenant.assigned_missed_call_number or "",
                    "created_at": tenant.created_at.isoformat(),
                },
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminCustomerDetailView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/<uuid:pk>/
    Returns full details for a selected customer when clicked in the admin user list.
    """

    def get(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        primary_user = tenant.users.filter(role=UserRole.CUSTOMER).order_by("created_at").first()
        wallet = getattr(tenant, "wallet", None)
        balance_paise = wallet.balance_paise if wallet else 0
        reserved_paise = wallet.reserved_paise if wallet else 0

        # Rate card for this customer across all 5 channels
        rates = []
        for ch, ch_label in ChannelType.choices:
            price = PricingService.resolve_price(tenant, channel=ch)
            rates.append(
                {
                    "channel": ch,
                    "channel_name": ch_label,
                    "selling_price_paise": price.selling_price_paise,
                    "selling_price_inr": f"{price.selling_price_paise / 100:.2f}",
                    "is_custom": price.tenant_id == tenant.id,
                }
            )

        api_keys = [
            {
                "id": str(k.id),
                "name": k.name,
                "prefix": k.prefix,
                "raw_key": k.get_plaintext_key(),
                "secret_key": k.get_plaintext_key(),
                "is_active": k.is_active,
                "renewal_date": k.expires_at.date().isoformat() if k.expires_at else None,
                "expires_at": k.expires_at.isoformat() if k.expires_at else None,
                "revoked_at": k.revoked_at.isoformat() if k.revoked_at else None,
                "created_at": k.created_at.isoformat(),
            }
            for k in tenant.api_keys.order_by("-created_at")[:10]
        ]
        key_history = ApiKeyHistorySerializer(
            ApiKeyHistory.objects.filter(tenant=tenant).order_by("-created_at")[:25],
            many=True,
        ).data

        mgr_details = None
        if tenant.assigned_team:
            mgr_details = {
                "name": tenant.assigned_team.name,
                "designation": tenant.assigned_team.designation,
                "email": tenant.assigned_team.email,
                "phone": tenant.assigned_team.phone,
            }
        elif tenant.manager_name:
            mgr_details = {"name": tenant.manager_name, "designation": "Account Manager", "email": "", "phone": ""}

        return Response(
            {
                "status": "success",
                "data": {
                    "id": str(tenant.id),
                    "company_name": tenant.company_name or tenant.name,
                    "name": tenant.name,
                    "contact_person": f"{primary_user.first_name} {primary_user.last_name}".strip() if primary_user else "N/A",
                    "email": primary_user.email if primary_user else tenant.contact_email,
                    "phone": primary_user.phone or tenant.contact_phone,
                    "gst_number": tenant.gst_number or "N/A",
                    "billing_address": tenant.billing_address or "N/A",
                    "team_id": str(tenant.assigned_team_id) if tenant.assigned_team_id else None,
                    "manager_name": tenant.assigned_team.name if tenant.assigned_team else (tenant.manager_name or ""),
                    "manager_details": mgr_details,
                    "account_renewal_date": (
                        tenant.account_renewal_date.isoformat()
                        if tenant.account_renewal_date
                        else (tenant.created_at.date() + timedelta(days=365)).isoformat()
                    ),
                    "api_key_renewal_date": (
                        tenant.account_renewal_date.isoformat()
                        if tenant.account_renewal_date
                        else (tenant.created_at.date() + timedelta(days=365)).isoformat()
                    ),
                    "assigned_missed_call_number": tenant.assigned_missed_call_number or "",
                    "account_password": primary_user.get_admin_managed_password() if primary_user else None,
                    "is_active": tenant.is_active,
                    "is_suspended": tenant.is_suspended,
                    "wallet": {
                        "balance_inr": f"{balance_paise / 100:.2f}",
                        "balance_paise": balance_paise,
                        "reserved_inr": f"{reserved_paise / 100:.2f}",
                    },
                    "service_rates": rates,
                    "api_keys": api_keys,
                    "api_key_history": key_history,
                    "created_at": tenant.created_at.isoformat(),
                },
                "error": None,
            },
            headers={"Cache-Control": "no-store"},
        )

    def patch(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        if "company_name" in request.data:
            cname = str(request.data["company_name"]).strip()
            if cname:
                tenant.company_name = cname
                tenant.name = cname
        if "phone" in request.data:
            tenant.contact_phone = str(request.data["phone"]).strip()
        if "gst_number" in request.data:
            tenant.gst_number = str(request.data["gst_number"]).strip()
        if "billing_address" in request.data:
            tenant.billing_address = str(request.data["billing_address"]).strip()
        if "team_id" in request.data:
            tid = request.data.get("team_id")
            if tid:
                team_obj = Team.objects.filter(pk=tid).first()
                tenant.assigned_team = team_obj
                if team_obj:
                    tenant.manager_name = team_obj.name
            else:
                tenant.assigned_team = None
                if "manager_name" not in request.data:
                    tenant.manager_name = ""
        if "manager_name" in request.data:
            mname = str(request.data.get("manager_name") or "").strip()
            if mname or "team_id" not in request.data:
                tenant.manager_name = mname
        if "assigned_missed_call_number" in request.data:
            num = str(request.data["assigned_missed_call_number"] or "").strip()
            tenant.assigned_missed_call_number = num
            tenant.sync_missed_call_number()

        # Synchronized Renewal Date: changing renewal updates both account and active API key
        raw_renewal = (
            request.data.get("account_renewal_date")
            or request.data.get("api_key_renewal_date")
            or request.data.get("renewal_date")
        )
        if raw_renewal is not None:
            raw_renewal_str = str(raw_renewal).strip()
            if raw_renewal_str:
                try:
                    parsed_date = datetime.date.fromisoformat(raw_renewal_str)
                    tenant.account_renewal_date = parsed_date
                    krd_dt = timezone.make_aware(datetime.datetime.combine(parsed_date, datetime.time(23, 59, 59)))
                    active_k = tenant.api_keys.filter(is_active=True).order_by("-created_at").first()
                    if active_k:
                        active_k.expires_at = krd_dt
                        active_k.save(update_fields=["expires_at", "updated_at"])
                    from apps.api_keys.models import ApiKeyHistory
                    ApiKeyHistory.objects.filter(tenant=tenant).update(renewal_date=krd_dt)
                except ValueError:
                    raise ValidationError({"renewal_date": "Invalid date format. Use YYYY-MM-DD."})
        tenant.save()

        raw_new_password = (
            request.data.get("new_password")
            if "new_password" in request.data
            else request.data.get("password")
        )
        password_updated = False
        primary_user = tenant.users.filter(role=UserRole.CUSTOMER).order_by("created_at").first()
        if primary_user:
            if "contact_person" in request.data:
                parts = str(request.data["contact_person"]).strip().split(" ", 1)
                primary_user.first_name = parts[0] if len(parts) > 0 else ""
                primary_user.last_name = parts[1] if len(parts) > 1 else ""
            if "phone" in request.data:
                primary_user.phone = str(request.data["phone"]).strip()
            if raw_new_password is not None and str(raw_new_password) != "":
                new_pwd = str(raw_new_password)
                if len(new_pwd) < 8:
                    raise ValidationError({"new_password": "Password must be at least 8 characters long."})
                from django.contrib.auth.password_validation import validate_password
                from django.core.exceptions import ValidationError as DjangoValidationError

                try:
                    validate_password(new_pwd, user=primary_user)
                except DjangoValidationError as pwd_err:
                    raise ValidationError({"new_password": " ".join(pwd_err.messages)})

                primary_user.set_admin_managed_password(new_pwd)
                password_updated = True
            primary_user.save()
        elif raw_new_password is not None and str(raw_new_password) != "":
            raise ValidationError({"new_password": "Primary customer user account was not found."})

        from apps.audit.services import AuditService

        safe_changed_fields = [
            "password" if k in ("password", "new_password") else k
            for k in request.data.keys()
        ]
        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.SECURITY_ALERT if password_updated else AuditAction.TENANT_ACTIVATED,
            resource_type="CUSTOMER_TENANT",
            resource_id=str(tenant.id),
            details={
                "summary": (
                    f"Admin directly updated login password & account details for '{tenant.company_name}'"
                    if password_updated
                    else f"Updated customer CRM details for '{tenant.company_name}'"
                ),
                "event": "CUSTOMER_PASSWORD_UPDATED_BY_ADMIN" if password_updated else "CUSTOMER_UPDATED",
                "password_updated_by_admin": password_updated,
                "changed_fields": safe_changed_fields,
                "assigned_missed_call_number": tenant.assigned_missed_call_number or "",
            },
        )

        return self.get(request, pk)

    def put(self, request, pk):
        return self.patch(request, pk)


class AdminCustomerStatusView(AdminBasePermissionMixin, APIView):
    """
    POST /api/v1/admin/customers/<uuid:pk>/status/
    Updates customer account status (activate, deactivate, suspend).
    """

    def post(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        action = request.data.get("action", "").lower()
        if action == "activate":
            tenant.is_active = True
            tenant.is_suspended = False
        elif action == "deactivate":
            tenant.is_active = False
        elif action == "suspend":
            tenant.is_suspended = True
        else:
            raise ValidationError({"action": "Invalid action. Use 'activate', 'deactivate', or 'suspend'."})

        tenant.save()
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TENANT_SUSPENDED if action in ("suspend", "deactivate") else AuditAction.TENANT_ACTIVATED,
            resource_type="CUSTOMER_TENANT",
            resource_id=str(tenant.id),
            details={
                "summary": f"Set customer '{tenant.company_name}' status to {action.upper()}",
                "status_action": action.upper(),
                "is_active": tenant.is_active,
                "is_suspended": tenant.is_suspended,
            },
        )
        from common.notifications import send_account_status_changed_email

        send_account_status_changed_email(
            tenant=tenant,
            action=action,
            actor_email=getattr(request.user, "email", "") or "",
        )
        return Response(
            {
                "status": "success",
                "message": f"Customer '{tenant.name}' status updated to {action.upper()}.",
                "data": {
                    "is_active": tenant.is_active,
                    "is_suspended": tenant.is_suspended,
                },
                "error": None,
            }
        )


class AdminCustomerPricingView(AdminBasePermissionMixin, APIView):
    """
    GET  /api/v1/admin/customers/<uuid:pk>/pricing/ - Get current custom vs default pricing for customer
    POST /api/v1/admin/customers/<uuid:pk>/pricing/ - Set custom rates per service for this customer
    """

    def get(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        rates = []
        for ch, ch_label in ChannelType.choices:
            price = PricingService.resolve_price(tenant, channel=ch)
            rates.append(
                {
                    "channel": ch,
                    "channel_name": ch_label,
                    "selling_price_paise": price.selling_price_paise,
                    "selling_price_inr": f"{price.selling_price_paise / 100:.2f}",
                    "is_custom": price.tenant_id == tenant.id,
                }
            )

        return Response(
            {
                "status": "success",
                "data": {
                    "tenant_id": str(tenant.id),
                    "company_name": tenant.company_name or tenant.name,
                    "rates": rates,
                },
                "error": None,
            }
        )

    @transaction.atomic
    def post(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        rates = request.data.get("rates", [])
        if not rates or not isinstance(rates, list):
            raise ValidationError({"rates": "A list of rates is required."})

        updated = []
        for item in rates:
            channel = item.get("channel")
            if channel not in ChannelType.values:
                continue

            selling_price_inr = item.get("selling_price_inr")
            selling_price_paise = item.get("selling_price_paise")

            if selling_price_paise is None and selling_price_inr is not None:
                try:
                    selling_price_paise = int(Decimal(str(selling_price_inr)) * 100)
                except (InvalidOperation, ValueError, TypeError):
                    raise ValidationError({"rates": f"Invalid selling_price_inr '{selling_price_inr}' for channel {channel}."})
            elif selling_price_paise is not None:
                try:
                    selling_price_paise = int(selling_price_paise)
                except (ValueError, TypeError):
                    raise ValidationError({"rates": f"Invalid selling_price_paise '{selling_price_paise}' for channel {channel}."})

            if selling_price_paise is None or selling_price_paise < 0:
                continue

            # Update or create customer override
            price_obj, created = ServicePrice.objects.update_or_create(
                tenant=tenant,
                channel=channel,
                route="DEFAULT",
                defaults={
                    "purchase_price_paise": max(1, int(selling_price_paise * 0.7)),
                    "selling_price_paise": selling_price_paise,
                    "currency": "INR",
                    "unit": BillingUnit.PER_SUBMISSION,
                    "is_active": True,
                    "effective_from": timezone.now(),
                },
            )
            updated.append(
                {
                    "channel": channel,
                    "selling_price_paise": price_obj.selling_price_paise,
                    "selling_price_inr": f"{price_obj.selling_price_paise / 100:.2f}",
                    "is_custom": True,
                }
            )

        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.PRICE_UPDATED,
            resource_type="SERVICE_PRICING",
            resource_id=str(tenant.id),
            details={
                "summary": f"Updated custom pricing rates for '{tenant.company_name}' ({len(updated)} channels)",
                "updated_channels": updated,
            },
        )

        return Response(
            {
                "status": "success",
                "message": f"Custom service rates saved for '{tenant.name}'. They will reflect immediately in the customer's dashboard.",
                "data": updated,
                "error": None,
            }
        )


class AdminCustomerWalletAdjustmentView(AdminBasePermissionMixin, APIView):
    """
    POST /api/v1/admin/customers/<uuid:pk>/wallet-adjustment/
    Allows Super Admin to add or deduct balance with required audit reason.
    """

    @transaction.atomic
    def post(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        amount_inr = request.data.get("amount_inr")
        action = str(request.data.get("action", "CREDIT") or "CREDIT").upper()  # CREDIT or DEBIT
        reason = str(request.data.get("reason", "") or "").strip()

        try:
            amount_dec = Decimal(str(amount_inr))
        except (InvalidOperation, ValueError, TypeError):
            raise ValidationError({"amount_inr": "A valid positive amount in INR is required."})

        if amount_inr is None or amount_dec <= 0:
            raise ValidationError({"amount_inr": "A positive amount in INR is required."})
        if not reason:
            raise ValidationError({"reason": "A transaction reason is required for administrative audit logs."})

        amount_paise = int(amount_dec * 100)
        if amount_paise <= 0:
            raise ValidationError({"amount_inr": "Amount must be at least Rs 0.01 (1 paisa)."})
        WalletService.get_or_create_wallet(tenant)
        wallet = Wallet.objects.select_for_update().get(tenant=tenant)

        ref_id = f"ADMIN_ADJ_{uuid.uuid4().hex[:8]}"

        if action == "CREDIT":
            tx = WalletService.credit_wallet(
                tenant=tenant,
                amount_paise=amount_paise,
                reference_id=ref_id,
                reference_type="CREDIT",
                description=f"Admin credit: {reason}",
            )
        elif action == "DEBIT":
            if wallet.balance_paise < amount_paise:
                raise ValidationError({"amount_inr": "Insufficient customer wallet balance for debit."})
            balance_before_paise = wallet.balance_paise
            wallet.balance_paise -= amount_paise
            wallet.save(update_fields=["balance_paise", "updated_at"])
            # Create transaction record
            from apps.wallet.models import TransactionType, WalletTransaction
            tx = WalletTransaction.objects.create(
                wallet=wallet,
                tenant=tenant,
                transaction_type=TransactionType.DEBIT,
                amount_paise=amount_paise,
                balance_after_paise=wallet.balance_paise,
                reserved_after_paise=wallet.reserved_paise,
                reference_id=ref_id,
                description=f"Admin debit: {reason}",
            )
            from common.notifications import send_low_balance_alert_email, send_wallet_transaction_email

            bal_after = wallet.balance_paise
            wallet_id = wallet.id
            crossed_threshold = balance_before_paise > wallet.low_balance_alert_threshold_paise
            transaction.on_commit(
                lambda: send_wallet_transaction_email(
                    tenant=tenant,
                    tx_type="DEBIT",
                    amount_paise=amount_paise,
                    balance_after_paise=bal_after,
                    reference_id=ref_id,
                    description=f"Admin debit: {reason}",
                )
            )
            if wallet.low_balance_alert_enabled and wallet.is_low_balance:
                transaction.on_commit(
                    lambda: send_low_balance_alert_email(
                        wallet=Wallet.objects.select_related("tenant").get(id=wallet_id),
                        force=crossed_threshold,
                    )
                )
        else:
            raise ValidationError({"action": "Action must be CREDIT or DEBIT."})

        wallet.refresh_from_db()
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.RECHARGE_APPROVED if action == "CREDIT" else AuditAction.PRICE_UPDATED,
            resource_type="WALLET_LEDGER",
            resource_id=str(tx.id),
            details={
                "summary": f"Admin wallet {action} Rs {amount_inr} for '{tenant.company_name}' ({reason})",
                "event": f"ADMIN_WALLET_{action}",
                "action": action,
                "amount_inr": str(amount_inr),
                "balance_after_inr": f"{wallet.balance_paise / 100:.2f}",
                "reference_id": ref_id,
            },
        )
        return Response(
            {
                "status": "success",
                "message": f"Wallet adjusted successfully ({action} Rs {amount_inr}).",
                "data": {
                    "balance_inr": f"{wallet.balance_paise / 100:.2f}",
                    "balance_paise": wallet.balance_paise,
                    "transaction_id": str(tx.id),
                },
                "error": None,
            }
        )


def _build_admin_traffic_report(request, forced_tenant_id: str = None):
    """
    Shared query builder for Admin Traffic & Reports.
    Supports user_id (ALL or tenant UUID), channel (ALL or channel name),
    custom calendar start_date/end_date (YYYY-MM-DD), or days preset (7/30/60/90/120).
    """
    user_id_param = str(forced_tenant_id or request.query_params.get("user_id", "ALL") or "ALL").strip()
    channel_param = str(request.query_params.get("channel", "ALL") or "ALL").strip().upper()
    start_date_str = str(request.query_params.get("start_date", "") or "").strip()
    end_date_str = str(request.query_params.get("end_date", "") or "").strip()

    try:
        days_count = int(request.query_params.get("days", 30))
        if days_count not in (7, 30, 60, 90, 120):
            days_count = 30
    except Exception:
        days_count = 30

    now = timezone.now()
    tz = timezone.get_current_timezone()

    if start_date_str or end_date_str:
        try:
            start_d = (
                datetime.date.fromisoformat(start_date_str)
                if start_date_str
                else (now - datetime.timedelta(days=days_count)).date()
            )
            end_d = datetime.date.fromisoformat(end_date_str) if end_date_str else now.date()
        except ValueError:
            raise ValidationError({"date": "Invalid date format. Use YYYY-MM-DD."})
        if end_d < start_d:
            raise ValidationError({"end_date": "End date cannot be earlier than start date."})
        start_dt = timezone.make_aware(datetime.datetime.combine(start_d, datetime.time.min), tz)
        end_dt = timezone.make_aware(datetime.datetime.combine(end_d, datetime.time.max), tz)
    else:
        start_d = (now - datetime.timedelta(days=days_count)).date()
        end_d = now.date()
        start_dt = now - datetime.timedelta(days=days_count)
        end_dt = now

    target_tenant = None
    if user_id_param.upper() != "ALL":
        target_tenant = Tenant.objects.filter(pk=user_id_param, tenant_type=TenantType.CUSTOMER).first()
        if not target_tenant:
            raise NotFound(f"Customer with ID '{user_id_param}' was not found.")

    if channel_param != "ALL" and channel_param not in ChannelType.values:
        raise ValidationError({"channel": f"Invalid channel '{channel_param}'."})

    from apps.otp.models import OtpRequest, OtpStatus
    from apps.telephony.models import MissedCallVerificationRequest, VerificationStatus

    # Pre-cache tenant metadata, primary emails, and unit prices to avoid N+1 lookups
    customer_tenants = {
        t.id: t
        for t in Tenant.objects.filter(tenant_type=TenantType.CUSTOMER).prefetch_related(
            Prefetch(
                "users",
                queryset=User.objects.filter(role=UserRole.CUSTOMER).order_by("created_at"),
                to_attr="prefetched_customer_users",
            )
        )
    }
    tenant_emails = {}
    for tid, t in customer_tenants.items():
        cust_users = getattr(t, "prefetched_customer_users", [])
        prim = cust_users[0] if cust_users else None
        tenant_emails[tid] = (prim.email if prim else t.contact_email) or ""

    unit_price_paise_cache = {}

    def _get_unit_cost_paise(t_obj, ch_name: str) -> int:
        ck = (t_obj.id, ch_name)
        if ck not in unit_price_paise_cache:
            price = PricingService.resolve_price(t_obj, channel=ch_name)
            unit_price_paise_cache[ck] = price.selling_price_paise
        return unit_price_paise_cache[ck]

    grouped = {}

    # 1. Aggregate OtpRequest traffic directly in PostgreSQL (counts ONLY VERIFIED as delivered)
    if channel_param in ("ALL", ChannelType.SMS, ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL):
        otp_qs = OtpRequest.objects.filter(
            created_at__gte=start_dt,
            created_at__lte=end_dt,
        )
        if target_tenant:
            otp_qs = otp_qs.filter(tenant=target_tenant)
        if channel_param != "ALL":
            otp_qs = otp_qs.filter(channel=channel_param)

        otp_rows = (
            otp_qs.annotate(day=TruncDate("created_at", tzinfo=tz))
            .values("day", "tenant_id", "channel")
            .annotate(
                total_sent=Count("id"),
                delivered=Count("id", filter=Q(status=OtpStatus.VERIFIED)),
                failed=Count(
                    "id",
                    filter=Q(
                        status__in=[
                            OtpStatus.REJECTED,
                            OtpStatus.EXPIRED,
                            OtpStatus.LOCKED,
                            OtpStatus.RECONCILIATION_REQUIRED,
                        ]
                    ),
                ),
                snap_cost_paise=Coalesce(Sum("applied_price_snapshot__selling_price_paise"), 0),
                snap_count=Count("applied_price_snapshot"),
            )
        )

        for row in otp_rows:
            tid = row["tenant_id"]
            t_obj = customer_tenants.get(tid) or Tenant.objects.filter(pk=tid).first()
            if not t_obj:
                continue
            day_str = row["day"].isoformat() if row["day"] else ""
            ch = row["channel"]
            gkey = (day_str, str(tid), ch)
            total_sent = row["total_sent"] or 0
            snap_count = row["snap_count"] or 0
            missing_snap = max(0, total_sent - snap_count)
            cost_paise = (row["snap_cost_paise"] or 0) + (missing_snap * _get_unit_cost_paise(t_obj, ch))
            grouped[gkey] = {
                "date": day_str,
                "tenant_id": str(tid),
                "company_name": t_obj.company_name or t_obj.name,
                "user_email": tenant_emails.get(tid, t_obj.contact_email or ""),
                "channel": ch,
                "total_sent": total_sent,
                "delivered": row["delivered"] or 0,
                "failed": row["failed"] or 0,
                "cost_paise": cost_paise,
            }

    # 2. Aggregate MissedCallVerificationRequest traffic directly in PostgreSQL
    if channel_param in ("ALL", ChannelType.MISSED_CALL):
        mc_qs = MissedCallVerificationRequest.objects.filter(
            created_at__gte=start_dt,
            created_at__lte=end_dt,
        )
        if target_tenant:
            mc_qs = mc_qs.filter(tenant=target_tenant)

        mc_rows = (
            mc_qs.annotate(day=TruncDate("created_at", tzinfo=tz))
            .values("day", "tenant_id")
            .annotate(
                total_sent=Count("id"),
                delivered=Count("id", filter=Q(status=VerificationStatus.VERIFIED)),
                failed=Count(
                    "id",
                    filter=Q(
                        status__in=[
                            VerificationStatus.EXPIRED,
                            VerificationStatus.FAILED,
                            VerificationStatus.REJECTED,
                            VerificationStatus.RECONCILIATION_REQUIRED,
                        ]
                    ),
                ),
            )
        )

        for row in mc_rows:
            tid = row["tenant_id"]
            t_obj = customer_tenants.get(tid) or Tenant.objects.filter(pk=tid).first()
            if not t_obj:
                continue
            day_str = row["day"].isoformat() if row["day"] else ""
            ch = ChannelType.MISSED_CALL
            gkey = (day_str, str(tid), ch)
            total_sent = row["total_sent"] or 0
            grouped[gkey] = {
                "date": day_str,
                "tenant_id": str(tid),
                "company_name": t_obj.company_name or t_obj.name,
                "user_email": tenant_emails.get(tid, t_obj.contact_email or ""),
                "channel": ch,
                "total_sent": total_sent,
                "delivered": row["delivered"] or 0,
                "failed": row["failed"] or 0,
                "cost_paise": total_sent * _get_unit_cost_paise(t_obj, ch),
            }

    records = []
    for item in sorted(grouped.values(), key=lambda r: (r["date"], r["company_name"], r["channel"]), reverse=True):
        records.append(
            {
                "date": item["date"],
                "tenant_id": item["tenant_id"],
                "company_name": item["company_name"],
                "user_email": item["user_email"],
                "channel": item["channel"],
                "total_sent": item["total_sent"],
                "delivered": item["delivered"],
                "failed": item["failed"],
                "cost_inr": f"{item['cost_paise'] / 100:.2f}",
            }
        )

    if request.query_params.get("export") == "csv" or request.headers.get("Accept") == "text/csv":
        response = HttpResponse(content_type="text/csv")
        scope_label = (target_tenant.slug or "customer") if target_tenant else "all_users"
        response["Content-Disposition"] = (
            f'attachment; filename="traffic_{scope_label}_{channel_param.lower()}_{start_d.isoformat()}_to_{end_d.isoformat()}.csv"'
        )
        writer = csv.writer(response)
        writer.writerow(["Date", "Company Name", "User Email", "Channel", "Total Sent", "Delivered / Verified", "Failed", "Cost (INR)"])
        for r in records:
            writer.writerow([r["date"], r["company_name"], r["user_email"], r["channel"], r["total_sent"], r["delivered"], r["failed"], r["cost_inr"]])
        return response

    total_sent = sum(r["total_sent"] for r in records)
    total_delivered = sum(r["delivered"] for r in records)
    total_failed = sum(r["failed"] for r in records)
    total_cost_inr = sum(Decimal(r["cost_inr"]) for r in records)

    return Response(
        {
            "status": "success",
            "data": {
                "tenant_id": str(target_tenant.id) if target_tenant else "ALL",
                "company_name": (target_tenant.company_name or target_tenant.name) if target_tenant else "All Customer Accounts",
                "channel": channel_param,
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "days": days_count,
                "total_sent": total_sent,
                "total_delivered": total_delivered,
                "total_failed": total_failed,
                "total_cost_inr": f"{total_cost_inr:.2f}",
                "records": records,
            },
            "error": None,
        }
    )


class AdminTrafficReportView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/traffic/
    Unified Admin Message Traffic & Reports endpoint supporting:
      - user_id: ALL or customer tenant UUID
      - channel: ALL or SMS/WHATSAPP/VOICE/EMAIL/MISSED_CALL
      - start_date & end_date (calendar YYYY-MM-DD) or days preset
      - export=csv
    """

    def get(self, request):
        self.check_admin_permission(request)
        return _build_admin_traffic_report(request)


class AdminCustomerMessageStatsView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/<uuid:pk>/message-stats/
    Customer-scoped traffic view (delegates to shared _build_admin_traffic_report).
    """

    def get(self, request, pk):
        self.check_admin_permission(request)
        return _build_admin_traffic_report(request, forced_tenant_id=str(pk))


class AdminTeamListCreateView(AdminBasePermissionMixin, APIView):
    """
    GET  /api/v1/admin/customers/teams/ - List all account teams / managers
    POST /api/v1/admin/customers/teams/ - Add a new team / manager name
    """

    def get(self, request):
        self.check_admin_permission(request)
        teams = Team.objects.all().order_by("name")
        data = [
            {
                "id": str(t.id),
                "name": t.name,
                "designation": t.designation,
                "email": t.email,
                "phone": t.phone,
                "is_active": t.is_active,
                "customer_count": t.customers.filter(tenant_type=TenantType.CUSTOMER).count(),
                "created_at": t.created_at.isoformat(),
            }
            for t in teams
        ]
        return Response({"status": "success", "data": data, "error": None})

    def post(self, request):
        self.check_admin_permission(request)
        name = str(request.data.get("name", "") or "").strip()
        designation = str(request.data.get("designation", "Account Manager") or "Account Manager").strip()
        email = str(request.data.get("email", "") or "").strip()
        phone = str(request.data.get("phone", "") or "").strip()

        if not name:
            raise ValidationError({"name": "Team or Manager name is required."})
        if Team.objects.filter(name__iexact=name).exists():
            raise ValidationError({"name": f"Team '{name}' already exists."})

        team = Team.objects.create(
            name=name,
            designation=designation,
            email=email,
            phone=phone,
            is_active=True,
        )
        return Response(
            {
                "status": "success",
                "message": f"Team / Manager '{team.name}' added successfully.",
                "data": {
                    "id": str(team.id),
                    "name": team.name,
                    "designation": team.designation,
                    "email": team.email,
                    "phone": team.phone,
                    "is_active": team.is_active,
                    "customer_count": 0,
                    "created_at": team.created_at.isoformat(),
                },
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminTeamDetailView(AdminBasePermissionMixin, APIView):
    """
    PATCH  /api/v1/admin/customers/teams/<uuid:pk>/
    DELETE /api/v1/admin/customers/teams/<uuid:pk>/
    """

    def patch(self, request, pk):
        self.check_admin_permission(request)
        team = Team.objects.filter(pk=pk).first()
        if not team:
            raise NotFound(f"Team '{pk}' not found.")

        if "name" in request.data and str(request.data["name"]).strip():
            new_name = str(request.data["name"]).strip()
            if Team.objects.filter(name__iexact=new_name).exclude(pk=team.pk).exists():
                raise ValidationError({"name": f"Team '{new_name}' already exists."})
            team.name = new_name
            team.customers.update(manager_name=new_name)
        if "designation" in request.data:
            team.designation = str(request.data["designation"] or "").strip()
        if "email" in request.data:
            team.email = str(request.data["email"] or "").strip()
        if "phone" in request.data:
            team.phone = str(request.data["phone"] or "").strip()
        if "is_active" in request.data:
            team.is_active = bool(request.data["is_active"])
        team.save()
        return Response(
            {
                "status": "success",
                "message": "Team updated.",
                "data": {
                    "id": str(team.id),
                    "name": team.name,
                    "designation": team.designation,
                    "email": team.email,
                    "phone": team.phone,
                    "is_active": team.is_active,
                },
            }
        )

    def put(self, request, pk):
        return self.patch(request, pk)

    def delete(self, request, pk):
        self.check_admin_permission(request)
        team = Team.objects.filter(pk=pk).first()
        if not team:
            raise NotFound(f"Team '{pk}' not found.")
        team.delete()
        return Response({"status": "success", "message": "Team removed."})


class AdminCustomerWalletHistoryView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/<uuid:pk>/wallet-history/
    Returns the immutable wallet transaction history strictly for the selected customer.
    """

    def get(self, request, pk):
        self.check_admin_permission(request)
        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")

        wallet = WalletService.get_or_create_wallet(tenant)
        tx_qs = WalletTransaction.objects.filter(tenant=tenant).order_by("-created_at")[:100]
        serializer = WalletTransactionSerializer(tx_qs, many=True)
        return Response(
            {
                "status": "success",
                "data": {
                    "tenant_id": str(tenant.id),
                    "company_name": tenant.company_name or tenant.name,
                    "balance_inr": f"{wallet.balance_paise / 100:.2f}",
                    "reserved_inr": f"{wallet.reserved_paise / 100:.2f}",
                    "count": len(serializer.data),
                    "transactions": serializer.data,
                },
                "error": None,
            }
        )


class AdminCustomerImpersonateView(AdminBasePermissionMixin, APIView):
    """
    POST /api/v1/admin/customers/<uuid:pk>/impersonate/
    Mints a single-use, 60-second signed cryptographic token enabling an authenticated
    Super Admin to securely open that specific customer's dashboard.
    Strictly requires an authenticated SUPER_ADMIN session (or SUPER_ADMIN API key).
    """

    @transaction.atomic
    def post(self, request, pk):
        user = getattr(request, "user", None)
        api_key = getattr(request, "api_key", None)
        has_verified_admin = bool(
            (user and user.is_authenticated and getattr(user, "is_super_admin", False))
            or (api_key and getattr(api_key, "tenant", None) and api_key.tenant.tenant_type == "SUPER_ADMIN")
        )
        if not has_verified_admin:
            raise PermissionDenied("Strict Security Check Failed: Authenticated Super Admin session required for Login as User.")

        tenant = Tenant.objects.filter(pk=pk, tenant_type=TenantType.CUSTOMER).first()
        if not tenant:
            raise NotFound(f"Customer with ID '{pk}' was not found.")
        if not tenant.is_active or tenant.is_suspended:
            raise ValidationError({"account": "Cannot impersonate an inactive or suspended customer account."})

        primary_user = tenant.users.filter(role=UserRole.CUSTOMER, is_active=True).first()
        if not primary_user:
            raise NotFound("No active customer login user found for this tenant.")

        admin_actor = user if (user and user.is_authenticated) else User.objects.filter(role=UserRole.SUPER_ADMIN, is_active=True).first()

        raw_secret = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
        signed_token = TimestampSigner(salt="admin-customer-impersonate").sign(raw_secret)

        from apps.api_keys.authentication import get_client_ip

        ImpersonationToken.objects.create(
            token_hash=token_hash,
            admin_user=admin_actor,
            target_user=primary_user,
            target_tenant=tenant,
            expires_at=timezone.now() + timedelta(seconds=60),
            ip_address=get_client_ip(request),
        )

        AuditLog.objects.create(
            tenant=tenant,
            actor_email=admin_actor.email if admin_actor else "superadmin",
            actor_role="SUPER_ADMIN",
            action=AuditAction.SECURITY_ALERT,
            resource_type="CUSTOMER_IMPERSONATION",
            resource_id=str(tenant.id),
            ip_address=get_client_ip(request),
            details={
                "event": "ADMIN_LOGIN_AS_USER_ISSUED",
                "target_user_email": primary_user.email,
                "target_company": tenant.company_name or tenant.name,
            },
        )

        return Response(
            {
                "status": "success",
                "data": {
                    "impersonation_token": signed_token,
                    "expires_in": 60,
                    "target_email": primary_user.email,
                },
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class AdminApiKeyHistoryListView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/api-keys/
    Returns complete platform-wide API Key history (CREATED, REGENERATED, REVOKED, RENEWED)
    and active API keys across all customers for the Admin 'API Key Lists' tab.
    """

    def get(self, request):
        self.check_admin_permission(request)
        tenant_id = request.query_params.get("tenant_id")
        search = str(request.query_params.get("search", "") or "").strip().lower()

        hist_qs = ApiKeyHistory.objects.select_related("tenant", "api_key").order_by("-created_at")
        keys_qs = (
            ApiKey.objects.select_related("tenant")
            .prefetch_related(
                Prefetch(
                    "tenant__users",
                    queryset=User.objects.order_by("created_at"),
                    to_attr="prefetched_tenant_users",
                )
            )
            .order_by("-created_at")
        )

        if tenant_id:
            hist_qs = hist_qs.filter(tenant_id=tenant_id)
            keys_qs = keys_qs.filter(tenant_id=tenant_id)

        history_data = []
        for h in hist_qs[:200]:
            comp = h.tenant.company_name or h.tenant.name if h.tenant else ""
            if search:
                haystack = f"{h.user_name} {h.user_email} {comp} {h.key_prefix} {h.action}".lower()
                if search not in haystack:
                    continue
            history_data.append(
                {
                    "id": str(h.id),
                    "tenant_id": str(h.tenant_id),
                    "company_name": comp,
                    "user_name": h.user_name or comp,
                    "user_email": h.user_email,
                    "action": h.action,
                    "key_name": h.key_name,
                    "key_prefix": h.key_prefix,
                    "masked_key": h.masked_key,
                    "renewal_date": h.renewal_date.date().isoformat() if h.renewal_date else None,
                    "notes": h.notes,
                    "created_at": h.created_at.isoformat(),
                }
            )

        active_keys_data = []
        for k in keys_qs[:200]:
            t_users = getattr(k.tenant, "prefetched_tenant_users", []) if k.tenant else []
            primary_user = t_users[0] if t_users else None
            u_name = (
                f"{primary_user.first_name} {primary_user.last_name}".strip()
                if primary_user
                else (k.tenant.company_name or k.tenant.name if k.tenant else "")
            )
            u_email = primary_user.email if primary_user else (k.tenant.contact_email if k.tenant else "")
            comp = k.tenant.company_name or k.tenant.name if k.tenant else ""
            if search:
                haystack = f"{u_name} {u_email} {comp} {k.prefix}".lower()
                if search not in haystack:
                    continue
            active_keys_data.append(
                {
                    "id": str(k.id),
                    "tenant_id": str(k.tenant_id),
                    "company_name": comp,
                    "user_name": u_name or comp,
                    "user_email": u_email,
                    "key_name": k.name,
                    "prefix": k.prefix,
                    "raw_key": k.get_plaintext_key(),
                    "secret_key": k.get_plaintext_key(),
                    "masked_key": f"{k.prefix}_••••••••",
                    "environment": k.environment,
                    "is_active": k.is_active,
                    "renewal_date": (
                        k.tenant.account_renewal_date.isoformat()
                        if (k.tenant and k.tenant.account_renewal_date)
                        else (k.expires_at.date().isoformat() if k.expires_at else None)
                    ),
                    "account_renewal_date": (
                        k.tenant.account_renewal_date.isoformat()
                        if (k.tenant and k.tenant.account_renewal_date)
                        else (k.expires_at.date().isoformat() if k.expires_at else None)
                    ),
                    "created_at": k.created_at.isoformat(),
                    "revoked_at": k.revoked_at.isoformat() if k.revoked_at else None,
                }
            )

        return Response(
            {
                "status": "success",
                "data": {
                    "history": history_data,
                    "keys": active_keys_data,
                    "total_history": len(history_data),
                    "total_keys": len(active_keys_data),
                },
                "error": None,
            }
        )


class AdminGlobalCreditListView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/credit-list/
    Returns global admin wallet credit/debit adjustment ledger across ALL customer users
    (TransactionType.CREDIT and TransactionType.DEBIT only, excluding per-message OTP charges),
    showing username, email, company, date, transaction direction (ADDED/REDUCED),
    amount updated, balance after, and description.
    """

    def get(self, request):
        self.check_admin_permission(request)
        tx_filter = str(request.query_params.get("type", "ALL") or "ALL").upper()
        search = str(request.query_params.get("search", "") or "").strip()

        qs = (
            WalletTransaction.objects.select_related("tenant")
            .prefetch_related(
                Prefetch(
                    "tenant__users",
                    queryset=User.objects.filter(role=UserRole.CUSTOMER).order_by("created_at"),
                    to_attr="prefetched_customer_users",
                )
            )
            .filter(
                tenant__tenant_type=TenantType.CUSTOMER,
                transaction_type__in=[TransactionType.CREDIT, TransactionType.DEBIT],
            )
            .order_by("-created_at")
        )

        if tx_filter == "ADDED":
            qs = qs.filter(transaction_type=TransactionType.CREDIT)
        elif tx_filter == "REDUCED":
            qs = qs.filter(transaction_type=TransactionType.DEBIT)

        if search:
            matching_user_tenant_ids = User.objects.filter(
                role=UserRole.CUSTOMER,
                tenant__tenant_type=TenantType.CUSTOMER,
            ).filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            ).values_list("tenant_id", flat=True)
            qs = qs.filter(
                Q(description__icontains=search)
                | Q(reference_id__icontains=search)
                | Q(transaction_type__icontains=search)
                | Q(tenant__company_name__icontains=search)
                | Q(tenant__name__icontains=search)
                | Q(tenant__contact_email__icontains=search)
                | Q(tenant_id__in=matching_user_tenant_ids)
            )

        # Compute summary aggregates across the full filtered queryset (no M2M join duplication)
        agg = qs.aggregate(
            total_count=Count("id"),
            total_added_paise=Coalesce(
                Sum("amount_paise", filter=Q(transaction_type=TransactionType.CREDIT)),
                0,
            ),
            total_reduced_paise=Coalesce(
                Sum("amount_paise", filter=Q(transaction_type=TransactionType.DEBIT)),
                0,
            ),
        )

        records = []
        for tx in qs[:300]:
            tenant = tx.tenant
            cust_users = getattr(tenant, "prefetched_customer_users", []) if tenant else []
            primary_user = cust_users[0] if cust_users else None
            u_name = (
                f"{primary_user.first_name} {primary_user.last_name}".strip()
                if primary_user
                else (tenant.company_name or tenant.name if tenant else "Customer")
            )
            u_email = primary_user.email if primary_user else (tenant.contact_email if tenant else "")
            comp = tenant.company_name or tenant.name if tenant else ""
            is_added = tx.transaction_type == TransactionType.CREDIT
            direction = "ADDED" if is_added else "REDUCED"

            records.append(
                {
                    "id": str(tx.id),
                    "tenant_id": str(tx.tenant_id),
                    "user_name": u_name or comp,
                    "email": u_email,
                    "company_name": comp,
                    "transaction_type": tx.transaction_type,
                    "direction": direction,
                    "amount_paise": tx.amount_paise,
                    "amount_inr": f"{tx.amount_paise / 100:.2f}",
                    "balance_after_inr": f"{tx.balance_after_paise / 100:.2f}",
                    "reference_id": tx.reference_id,
                    "description": tx.description or "",
                    "created_at": tx.created_at.isoformat(),
                }
            )

        return Response(
            {
                "status": "success",
                "data": {
                    "records": records,
                    "total_count": agg["total_count"] or 0,
                    "total_added_inr": f"{(agg['total_added_paise'] or 0) / 100:.2f}",
                    "total_reduced_inr": f"{(agg['total_reduced_paise'] or 0) / 100:.2f}",
                },
                "error": None,
            }
        )


class AdminRechargeRequestListView(AdminBasePermissionMixin, APIView):
    """
    GET /api/v1/admin/customers/recharge-requests/
    Lists customer manual bank UTR recharge requests for Admin review.
    """

    def get(self, request):
        self.check_admin_permission(request)
        status_filter = str(request.query_params.get("status", "ALL") or "ALL").upper()
        qs = RechargeRequest.objects.select_related("tenant", "requested_by", "reviewed_by").order_by("-created_at")
        if status_filter in RechargeStatus.values:
            qs = qs.filter(status=status_filter)

        pending_count = RechargeRequest.objects.filter(status=RechargeStatus.PENDING).count()
        items = []
        for rr in qs[:200]:
            u_name = (
                f"{rr.requested_by.first_name} {rr.requested_by.last_name}".strip()
                if rr.requested_by
                else ""
            )
            items.append(
                {
                    "id": str(rr.id),
                    "tenant_id": str(rr.tenant_id),
                    "company_name": rr.tenant.company_name or rr.tenant.name,
                    "requested_by_email": rr.requested_by.email if rr.requested_by else rr.tenant.contact_email,
                    "requested_by_name": u_name or (rr.tenant.company_name or rr.tenant.name),
                    "amount_paise": rr.amount_paise,
                    "amount_inr": f"{rr.amount_paise / 100:.2f}",
                    "payment_reference_utr": rr.payment_reference_utr,
                    "payment_mode": rr.payment_mode,
                    "status": rr.status,
                    "review_notes": rr.review_notes,
                    "reviewed_by_email": rr.reviewed_by.email if rr.reviewed_by else None,
                    "reviewed_at": rr.reviewed_at.isoformat() if rr.reviewed_at else None,
                    "created_at": rr.created_at.isoformat(),
                }
            )

        return Response(
            {
                "status": "success",
                "data": {
                    "requests": items,
                    "pending_count": pending_count,
                    "total_count": len(items),
                },
                "error": None,
            }
        )


class AdminRechargeRequestActionView(AdminBasePermissionMixin, APIView):
    """
    POST /api/v1/admin/customers/recharge-requests/<uuid:pk>/action/
    Approves (atomically credits tenant wallet) or rejects a pending UTR recharge request.
    """

    @transaction.atomic
    def post(self, request, pk):
        self.check_admin_permission(request)
        rr = RechargeRequest.objects.select_related("tenant").filter(pk=pk).first()
        if not rr:
            raise NotFound(f"Recharge request '{pk}' not found.")

        action = str(request.data.get("action", "") or "").strip().lower()
        review_notes = str(request.data.get("review_notes", "") or "").strip()
        admin_user = (
            request.user
            if (getattr(request, "user", None) and request.user.is_authenticated and hasattr(request.user, "email"))
            else None
        )

        if action == "approve":
            updated = WalletService.approve_recharge(rr.id, admin_user=admin_user, review_notes=review_notes)
            from apps.api_keys.authentication import get_client_ip

            AuditLog.objects.create(
                tenant=updated.tenant,
                actor_email=admin_user.email if admin_user else "superadmin",
                actor_role="SUPER_ADMIN",
                action=AuditAction.SECURITY_ALERT,
                resource_type="RECHARGE_REQUEST",
                resource_id=str(updated.id),
                ip_address=get_client_ip(request),
                details={
                    "summary": f"Approved UTR {updated.payment_reference_utr} (+Rs {updated.amount_paise / 100:.2f})",
                    "utr": updated.payment_reference_utr,
                    "amount_paise": updated.amount_paise,
                },
            )
            msg = f"Recharge UTR '{updated.payment_reference_utr}' approved and ₹{updated.amount_paise / 100:.2f} credited."
        elif action == "reject":
            updated = WalletService.reject_recharge(rr.id, admin_user=admin_user, review_notes=review_notes)
            from apps.api_keys.authentication import get_client_ip

            AuditLog.objects.create(
                tenant=updated.tenant,
                actor_email=admin_user.email if admin_user else "superadmin",
                actor_role="SUPER_ADMIN",
                action=AuditAction.SECURITY_ALERT,
                resource_type="RECHARGE_REQUEST",
                resource_id=str(updated.id),
                ip_address=get_client_ip(request),
                details={
                    "summary": f"Rejected UTR {updated.payment_reference_utr}: {review_notes or 'No reason'}",
                    "utr": updated.payment_reference_utr,
                },
            )
            msg = f"Recharge UTR '{updated.payment_reference_utr}' marked as REJECTED."
        else:
            raise ValidationError({"action": "Action must be 'approve' or 'reject'."})

        return Response(
            {
                "status": "success",
                "message": msg,
                "data": RechargeRequestDetailSerializer(updated).data,
                "error": None,
            }
        )


class AdminAlertsSweepView(AdminBasePermissionMixin, APIView):
    """
    GET  /api/v1/admin/customers/run-alerts/ - Returns due renewal & low-balance alert counts.
    POST /api/v1/admin/customers/run-alerts/ - Runs 1-week renewal & low-balance alert sweep.
    """

    def get(self, request):
        self.check_admin_permission(request)
        today = timezone.localdate()
        seven_days_out = today + timedelta(days=7)
        fifteen_days_out = today + timedelta(days=15)

        active_tenants = Tenant.objects.filter(
            tenant_type=TenantType.CUSTOMER,
            is_active=True,
            is_suspended=False,
            account_renewal_date__isnull=False,
        )
        due_15d_count = active_tenants.filter(
            account_renewal_date__gt=seven_days_out,
            account_renewal_date__lte=fifteen_days_out,
        ).count()
        due_soon_count = active_tenants.filter(
            account_renewal_date__gte=today,
            account_renewal_date__lte=seven_days_out,
        ).count()
        due_today_count = active_tenants.filter(
            account_renewal_date=today,
        ).count()
        expired_count = Tenant.objects.filter(
            tenant_type=TenantType.CUSTOMER,
            is_active=True,
            account_renewal_date__isnull=False,
            account_renewal_date__lt=today,
        ).count()
        low_balance_count = sum(
            1
            for w in Wallet.objects.select_related("tenant").filter(
                tenant__tenant_type=TenantType.CUSTOMER,
                tenant__is_active=True,
                tenant__is_suspended=False,
                low_balance_alert_enabled=True,
            )
            if w.is_low_balance
        )
        return Response(
            {
                "status": "success",
                "data": {
                    "renewals_due_15d": due_15d_count,
                    "renewals_due_7d": due_soon_count,
                    "renewals_due_today": due_today_count,
                    "renewals_expired": expired_count,
                    "low_balance_accounts": low_balance_count,
                },
                "error": None,
            }
        )

    def post(self, request):
        self.check_admin_permission(request)
        from apps.api_keys.authentication import get_client_ip
        from common.notifications import run_1week_renewal_and_low_balance_notifications

        raw_force = request.data.get("force", True) if isinstance(request.data, dict) else True
        force_sweep = str(raw_force).strip().lower() not in {"0", "false", "no"}
        summary = run_1week_renewal_and_low_balance_notifications(force_low_balance=force_sweep)
        AuditLog.objects.create(
            tenant=None,
            actor_email=getattr(request.user, "email", "") or "superadmin",
            actor_role="SUPER_ADMIN",
            action=AuditAction.SECURITY_ALERT,
            resource_type="NOTIFICATION_SWEEP",
            resource_id="RENEWAL_AND_LOW_BALANCE",
            ip_address=get_client_ip(request),
            details={
                "summary": (
                    f"Triggered alert sweep: renewals={summary['renewal_reminders_sent']} "
                    f"(15D={summary['renewals_15d_sent']}, 7D={summary['renewals_7d_sent']}, "
                    f"0D={summary['renewals_0d_sent']}, EXPIRED={summary.get('renewals_expired_sent', 0)}), "
                    f"low_balance={summary['low_balance_alerts_sent']}"
                ),
                "force_low_balance": force_sweep,
                **summary,
            },
        )
        return Response(
            {
                "status": "success",
                "message": (
                    f"Alert sweep completed: {summary['renewal_reminders_sent']} renewal reminder(s) "
                    f"(15d: {summary['renewals_15d_sent']}, 7d: {summary['renewals_7d_sent']}, "
                    f"today: {summary['renewals_0d_sent']}, expired: {summary.get('renewals_expired_sent', 0)}) "
                    f"and {summary['low_balance_alerts_sent']} low-balance alert(s) dispatched."
                ),
                "data": summary,
                "error": None,
            }
        )


def _evaluate_demo_key_state(api_key: ApiKey):
    """Validates active, expiry, and tenant lifecycle state for an ApiKey used by API Demo."""
    if not api_key.is_active or api_key.revoked_at is not None:
        return False, "The configured API key has been revoked or deactivated. Please save an active key."
    if api_key.is_expired:
        return False, "The configured API key has expired. Please save a renewed active key."
    tenant = api_key.tenant
    if not tenant.is_active:
        return False, "The customer account for this API key is inactive."
    if tenant.is_suspended:
        return False, "The customer account for this API key is suspended."
    if tenant.account_renewal_date and timezone.localdate() > tenant.account_renewal_date:
        return False, "The customer account renewal date has expired."
    return True, None


def _serialize_demo_profile(cfg: Optional[ApiDemoConfiguration]) -> dict:
    """Returns safe non-secret demo account metadata + live wallet balance."""
    if not cfg or not cfg.api_key:
        return {
            "configured": False,
            "key_valid": False,
            "key_error": None,
            "masked_api_key": "",
            "key_name": "",
            "tenant_id": None,
            "user_name": "",
            "email": "",
            "company_name": "",
            "wallet_balance_inr": "0.00",
            "wallet_balance_paise": 0,
            "wallet_reserved_inr": "0.00",
            "updated_at": None,
        }

    api_key = cfg.api_key
    tenant = api_key.tenant
    key_valid, key_error = _evaluate_demo_key_state(api_key)
    primary_user = User.objects.filter(tenant=tenant).order_by("created_at").first()
    wallet = WalletService.get_or_create_wallet(tenant)
    user_name = ""
    if primary_user:
        user_name = f"{primary_user.first_name} {primary_user.last_name}".strip()
    user_name = user_name or tenant.name or tenant.company_name or ""
    email = (primary_user.email if primary_user else "") or tenant.contact_email or ""

    return {
        "configured": True,
        "key_valid": key_valid,
        "key_error": key_error,
        "masked_api_key": f"{api_key.prefix}_••••••••",
        "key_name": api_key.name,
        "tenant_id": str(tenant.id),
        "user_name": user_name,
        "email": email,
        "company_name": tenant.company_name or tenant.name,
        "wallet_balance_inr": f"{wallet.balance_paise / 100:.2f}",
        "wallet_balance_paise": wallet.balance_paise,
        "wallet_reserved_inr": f"{wallet.reserved_paise / 100:.2f}",
        "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
    }


def _get_active_demo_config(required_scope: Optional[str] = None) -> ApiDemoConfiguration:
    cfg = (
        ApiDemoConfiguration.objects.select_related("api_key__tenant", "api_key__application")
        .order_by("-updated_at")
        .first()
    )
    if not cfg or not cfg.api_key:
        raise ValidationError({"api_key": "No demo API key is configured yet. Paste a valid API key and click Save."})
    key_valid, key_error = _evaluate_demo_key_state(cfg.api_key)
    if not key_valid:
        raise ValidationError({"api_key": key_error})
    if required_scope and not cfg.api_key.has_scope(required_scope):
        raise PermissionDenied(f"Configured API key lacks required '{required_scope}' scope.")
    return cfg


class AdminApiDemoConfigView(AdminBasePermissionMixin, APIView):
    """
    Super Admin-only endpoint to inspect or bind a customer API key for /api_verification_demo.
    Never exposes the raw API key secret in responses or frontend storage.
    """

    def get(self, request):
        self.check_admin_permission(request)
        cfg = (
            ApiDemoConfiguration.objects.select_related("api_key__tenant", "api_key__application")
            .order_by("-updated_at")
            .first()
        )
        return Response({"status": "success", "data": _serialize_demo_profile(cfg), "error": None})

    def post(self, request):
        self.check_admin_permission(request)
        from apps.api_keys.authentication import get_client_ip

        raw_key = str((request.data or {}).get("api_key", "")).strip()
        if not raw_key or "_" not in raw_key:
            raise ValidationError({"api_key": "Please enter a valid API key."})

        prefix = raw_key.rsplit("_", 1)[0]
        api_key = ApiKey.objects.select_related("tenant", "application").filter(prefix=prefix).first()
        if not api_key or not api_key.verify_secret(raw_key):
            raise ValidationError({"api_key": "The provided API key is invalid or unrecognized."})

        key_valid, key_error = _evaluate_demo_key_state(api_key)
        if not key_valid:
            raise ValidationError({"api_key": key_error})

        with transaction.atomic():
            ApiDemoConfiguration.objects.all().delete()
            cfg = ApiDemoConfiguration.objects.create(api_key=api_key, updated_by=request.user)
            AuditLog.objects.create(
                tenant=api_key.tenant,
                actor_email=getattr(request.user, "email", "") or "superadmin",
                actor_role="SUPER_ADMIN",
                action=AuditAction.POLICY_UPDATED,
                resource_type="API_DEMO_CONFIG",
                resource_id=str(api_key.id),
                ip_address=get_client_ip(request),
                details={
                    "summary": f"Configured API Demo key '{api_key.prefix}...' for {api_key.tenant.company_name or api_key.tenant.name}",
                    "prefix": api_key.prefix,
                },
            )

        return Response(
            {
                "status": "success",
                "message": "Demo API key verified and saved securely.",
                "data": _serialize_demo_profile(cfg),
                "error": None,
            }
        )


class AdminApiDemoOtpSendView(AdminBasePermissionMixin, APIView):
    """
    Super Admin-only endpoint to dispatch SMS, WhatsApp, Voice, or Email OTP
    strictly on the selected channel for the configured demo API key account.
    """

    DEMO_CHANNELS = (ChannelType.SMS, ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL)

    def post(self, request):
        self.check_admin_permission(request)
        from apps.otp.serializers import OtpSendRequestSerializer, OtpSendResponseSerializer
        from apps.otp.services import OtpService

        cfg = _get_active_demo_config(required_scope=ApiKeyScope.OTP_SEND)
        tenant = cfg.api_key.tenant
        application = cfg.api_key.application or tenant.applications.first()
        if not application:
            raise ValidationError({"application": "No application is linked to this customer account."})

        serializer = OtpSendRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        chosen_channel = (data.get("channel") or "").strip().upper()
        if chosen_channel not in self.DEMO_CHANNELS:
            raise ValidationError({"channel": "Channel must be one of SMS, WHATSAPP, VOICE, or EMAIL."})

        otp_request, _raw_otp, _is_dup = OtpService.create_and_dispatch_otp(
            tenant=tenant,
            application=application,
            recipient=data["recipient"],
            channel=chosen_channel,
            auto_fallback=False,
        )

        latest_attempt = otp_request.delivery_attempts.order_by("-attempt_number").first()
        resp_data = dict(OtpSendResponseSerializer(otp_request).data)
        resp_data["delivery_status"] = latest_attempt.status if latest_attempt else otp_request.status
        resp_data["delivery_error"] = (
            (latest_attempt.error_message or latest_attempt.error_code)
            if latest_attempt and (latest_attempt.error_message or latest_attempt.error_code)
            else ""
        )
        resp_data["account"] = _serialize_demo_profile(cfg)

        return Response(
            {
                "status": "success",
                "data": resp_data,
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminApiDemoOtpVerifyView(AdminBasePermissionMixin, APIView):
    """
    Super Admin-only endpoint to verify a submitted OTP code for a specific channel card.
    """

    def post(self, request):
        self.check_admin_permission(request)
        from apps.otp.models import OtpRequest
        from apps.otp.serializers import OtpVerifyRequestSerializer
        from apps.otp.services import OtpService
        from common.exceptions import OtpRequestNotFoundException

        cfg = _get_active_demo_config(required_scope=ApiKeyScope.OTP_VERIFY)
        tenant = cfg.api_key.tenant

        serializer = OtpVerifyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        expected_channel = str((request.data or {}).get("channel", "")).strip().upper()
        if expected_channel:
            otp_obj = OtpRequest.objects.filter(id=data["request_id"], tenant=tenant).first()
            if not otp_obj:
                raise OtpRequestNotFoundException(f"No active OTP request found for ID '{data['request_id']}'.")
            if otp_obj.channel != expected_channel:
                raise ValidationError(
                    {"channel": f"This request belongs to {otp_obj.channel}, not {expected_channel}."}
                )

        result = OtpService.verify_otp(
            tenant=tenant,
            request_id=str(data["request_id"]),
            candidate_code=data["code"],
        )
        result_payload = dict(result)
        result_payload["verified"] = result.get("status") == "VERIFIED"
        if expected_channel:
            result_payload["channel"] = expected_channel
        result_payload["account"] = _serialize_demo_profile(cfg)

        return Response(
            {
                "status": "success",
                "data": result_payload,
                "error": None,
            },
            status=status.HTTP_200_OK,
        )
