from datetime import timedelta
import hashlib
import hmac
import logging
import math
import secrets
import time
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.accounts.models import ImpersonationToken, PasswordResetOtp, User, UserRole
from apps.api_keys.models import ApiKey
from apps.audit.models import AuditAction, AuditLog

logger = logging.getLogger(__name__)


def _serialize_user_and_tenant(user: User):
    tenant_data = None
    if user.tenant:
        wallet = getattr(user.tenant, "wallet", None)
        balance_paise = wallet.balance_paise if wallet else 0
        reserved_paise = wallet.reserved_paise if wallet else 0
        first_key = ApiKey.objects.filter(tenant=user.tenant, is_active=True).order_by("-created_at").first()
        mgr_name = user.tenant.assigned_team.name if user.tenant.assigned_team else (user.tenant.manager_name or "")
        manager_details = None
        if user.tenant.assigned_team:
            tm = user.tenant.assigned_team
            manager_details = {
                "id": str(tm.id),
                "name": tm.name,
                "designation": tm.designation or "Account Manager",
                "email": tm.email or "",
                "phone": tm.phone or "",
            }
        elif mgr_name:
            manager_details = {
                "id": None,
                "name": mgr_name,
                "designation": "Account Manager",
                "email": "",
                "phone": "",
            }
        renewal_date_str = (
            user.tenant.account_renewal_date.isoformat()
            if user.tenant.account_renewal_date
            else (user.tenant.created_at.date() + timedelta(days=365)).isoformat()
        )
        tenant_data = {
            "id": str(user.tenant.id),
            "name": user.tenant.name,
            "company_name": user.tenant.company_name or user.tenant.name,
            "contact_email": user.tenant.contact_email or user.email,
            "contact_phone": user.tenant.contact_phone or user.phone or "",
            "gst_number": user.tenant.gst_number or "",
            "billing_address": user.tenant.billing_address or "",
            "manager_name": mgr_name,
            "manager_details": manager_details,
            "team_id": str(user.tenant.assigned_team_id) if user.tenant.assigned_team_id else None,
            "account_renewal_date": renewal_date_str,
            "api_key_renewal_date": renewal_date_str,
            "assigned_missed_call_number": user.tenant.assigned_missed_call_number or "",
            "low_balance_alert_threshold_inr": wallet.low_balance_alert_threshold_inr if wallet else 5000,
            "low_balance_alert_enabled": wallet.low_balance_alert_enabled if wallet else True,
            "wallet_balance_inr": f"{balance_paise / 100:.2f}",
            "wallet_balance_paise": balance_paise,
            "wallet_reserved_inr": f"{reserved_paise / 100:.2f}",
            "active_api_key_id": str(first_key.id) if first_key else None,
            "active_api_key": first_key.get_plaintext_key() if first_key else "",
            "api_key_prefix": first_key.prefix if first_key else "val_live_***",
            "is_active": user.tenant.is_active,
        }

    full_name = f"{user.first_name} {user.last_name}".strip() or (
        "Super Admin" if user.is_super_admin else "Customer User"
    )
    user_data = {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "full_name": full_name,
        "phone": user.phone or (user.tenant.contact_phone if user.tenant else "") or "",
        "role": user.role,
        "is_super_admin": user.is_super_admin,
        "tenant": tenant_data,
    }
    return user_data, tenant_data


def _get_rate_limit_state(cache_key: str, window_seconds: int):
    """Returns (count, remaining_minutes, window_until_ts) from cache without extending active lockouts."""
    now_ts = time.time()
    try:
        raw = cache.get(cache_key)
    except Exception:
        return 0, 0, now_ts + window_seconds

    if isinstance(raw, dict):
        count = int(raw.get("count", 0) or 0)
        window_until = float(raw.get("window_until", now_ts + window_seconds) or (now_ts + window_seconds))
        if now_ts >= window_until:
            return 0, 0, now_ts + window_seconds
        rem_minutes = max(1, math.ceil((window_until - now_ts) / 60))
        return count, rem_minutes, window_until
    if raw is not None:
        try:
            count = int(raw or 0)
            return count, max(1, math.ceil(window_seconds / 60)), now_ts + window_seconds
        except (TypeError, ValueError):
            pass
    return 0, 0, now_ts + window_seconds


def _increment_rate_limit(cache_key: str, current_count: int, window_until: float, window_seconds: int):
    """Increments rate-limit counter within the active window without resetting its expiration."""
    now_ts = time.time()
    ttl = max(1, int(math.ceil(window_until - now_ts))) if window_until > now_ts else window_seconds
    try:
        cache.set(
            cache_key,
            {"count": current_count + 1, "window_until": window_until},
            timeout=ttl,
        )
    except Exception:
        pass


class LoginView(APIView):
    """
    POST /api/v1/accounts/login/
    Authenticates both Super Admin and Customer users.
    Enforces 5 failed attempts -> 30-minute lockout per email+IP.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_SECONDS = 1800

    def post(self, request):
        email = request.data.get("email", "").strip().lower()
        password = request.data.get("password", "")

        if not email or not password:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "VALIDATION_ERROR", "message": "Email and password are required."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        from apps.api_keys.authentication import get_client_ip

        client_ip = get_client_ip(request) or "unknown"
        rate_key = f"login_fail:{email}:{client_ip}"
        failed_attempts, rem_minutes, window_until = _get_rate_limit_state(rate_key, self.LOCKOUT_SECONDS)
        if failed_attempts >= self.MAX_FAILED_ATTEMPTS:
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "TOO_MANY_ATTEMPTS",
                        "message": (
                            f"Too many failed login attempts ({self.MAX_FAILED_ATTEMPTS}/{self.MAX_FAILED_ATTEMPTS}). "
                            f"Sign-in is temporarily locked for 30 minutes (~{rem_minutes} minute(s) remaining). "
                            "Please try again later or use Forgot Password."
                        ),
                    },
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        user = User.objects.filter(email=email).first()
        if not user or not user.check_password(password):
            _increment_rate_limit(rate_key, failed_attempts, window_until, self.LOCKOUT_SECONDS)
            new_fail_count = failed_attempts + 1
            from apps.audit.services import AuditService

            AuditService.log_request_action(
                request,
                tenant=getattr(user, "tenant", None) if user else None,
                actor_email=email,
                actor_role=getattr(user, "role", "UNKNOWN") if user else "ANONYMOUS",
                action=AuditAction.SECURITY_ALERT,
                resource_type="AUTH",
                resource_id=str(user.id) if user else email,
                details={
                    "summary": f"Failed login attempt {new_fail_count}/{self.MAX_FAILED_ATTEMPTS} for {email}",
                    "event": "LOGIN_FAILED",
                },
            )
            if new_fail_count >= self.MAX_FAILED_ATTEMPTS:
                return Response(
                    {
                        "status": "error",
                        "error": {
                            "code": "TOO_MANY_ATTEMPTS",
                            "message": (
                                f"Too many failed login attempts ({self.MAX_FAILED_ATTEMPTS}/{self.MAX_FAILED_ATTEMPTS}). "
                                "Sign-in is now locked for 30 minutes. Please try again later or use Forgot Password."
                            ),
                        },
                    },
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            remaining_tries = self.MAX_FAILED_ATTEMPTS - new_fail_count
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "INVALID_CREDENTIALS",
                        "message": f"Invalid email or password. {remaining_tries} attempt(s) remaining before 30-minute lockout.",
                    },
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            cache.delete(rate_key)
        except Exception:
            pass

        if user.role == UserRole.CUSTOMER and not getattr(user, "encrypted_admin_password", None):
            try:
                from apps.otp.crypto import encrypt_otp_code

                user.encrypted_admin_password = encrypt_otp_code(
                    password, str(user.id), f"admin_pwd:{user.id}"
                )
                user.save(update_fields=["encrypted_admin_password"])
            except Exception:
                pass

        if not user.is_active:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "ACCOUNT_INACTIVE", "message": "This account has been deactivated. Please contact SMSIndiaHub support."},
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if user.is_super_admin:
            raw_date_val = str(
                request.data.get("date_validation")
                or request.data.get("security_code")
                or request.data.get("admin_date_sum")
                or ""
            ).strip()
            today_local = timezone.localdate()
            expected_sum = today_local.day + today_local.month
            try:
                parsed_sum = int(raw_date_val) if raw_date_val else None
            except (TypeError, ValueError):
                parsed_sum = None

            if parsed_sum != expected_sum:
                from apps.audit.services import AuditService

                AuditService.log_request_action(
                    request,
                    tenant=None,
                    actor_email=user.email,
                    actor_role=user.role,
                    action=AuditAction.SECURITY_ALERT,
                    resource_type="AUTH_SESSION",
                    resource_id=str(user.id),
                    details={
                        "summary": f"Admin login verification failed for {user.email}",
                        "event": "ADMIN_DATE_VALIDATION_FAILED",
                    },
                )
                return Response(
                    {
                        "status": "error",
                        "error": {
                            "code": "INVALID_DATE_VALIDATION",
                            "message": "Invalid verification code.",
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN if raw_date_val else status.HTTP_400_BAD_REQUEST,
                )

        # Check tenant suspension vs deactivation if customer
        if user.tenant:
            if user.tenant.is_suspended:
                return Response(
                    {
                        "status": "error",
                        "error": {
                            "code": "TENANT_SUSPENDED",
                            "message": "Your organization account is suspended. Please contact SMSIndiaHub billing.",
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            if not user.tenant.is_active:
                return Response(
                    {
                        "status": "error",
                        "error": {
                            "code": "TENANT_DEACTIVATED",
                            "message": "Your organization account is deactivated. Please contact SMSIndiaHub support.",
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        try:
            login(request, user)
        except Exception:
            pass
        if not user.last_login:
            user.last_login = timezone.now()
            user.save(update_fields=["last_login"])

        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=user.tenant,
            actor_email=user.email,
            actor_role=user.role,
            action=AuditAction.SECURITY_ALERT,
            resource_type="AUTH_SESSION",
            resource_id=str(user.id),
            details={
                "summary": f"{user.role} signed in: {user.email}",
                "event": "USER_LOGIN_SUCCESS",
            },
        )

        user_data, tenant_data = _serialize_user_and_tenant(user)

        return Response(
            {
                "status": "success",
                "message": f"Welcome back, {user.first_name or user.email}!",
                "data": {
                    "user": user_data,
                    "tenant": tenant_data,
                    "token": f"sess_{user.role.lower()}_{user.id}",
                },
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """
    POST /api/v1/accounts/logout/
    Logs out the current user session.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            logout(request)
        except Exception:
            pass
        return Response(
            {
                "status": "success",
                "message": "Signed out successfully.",
                "data": None,
                "error": None,
            }
        )


class MeView(APIView):
    """
    GET /api/v1/accounts/me/ - Returns profile & tenant information for the authenticated user session.
    PATCH / PUT /api/v1/accounts/me/ - Updates the customer's own profile & organization details.
    """

    authentication_classes = [CsrfExemptSessionAuthentication]
    permission_classes = [permissions.AllowAny]

    def _resolve_user(self, request):
        user = getattr(request, "user", None)
        if user and getattr(user, "is_authenticated", False):
            # If authenticated via API key principal, resolve underlying tenant user if available
            if hasattr(user, "email") and user.email:
                return user
        return None

    def _check_user_and_tenant_lifecycle(self, user):
        if not user.is_active:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "ACCOUNT_INACTIVE", "message": "This account has been deactivated. Please contact SMSIndiaHub support."},
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        if user.tenant:
            if user.tenant.is_suspended:
                return Response(
                    {
                        "status": "error",
                        "error": {
                            "code": "TENANT_SUSPENDED",
                            "message": "Your organization account is suspended. Please contact SMSIndiaHub billing.",
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            if not user.tenant.is_active:
                return Response(
                    {
                        "status": "error",
                        "error": {
                            "code": "TENANT_DEACTIVATED",
                            "message": "Your organization account is deactivated. Please contact SMSIndiaHub support.",
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
        return None

    def get(self, request):
        user = self._resolve_user(request)
        if not user:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "UNAUTHENTICATED", "message": "Authentication required."},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        err_resp = self._check_user_and_tenant_lifecycle(user)
        if err_resp:
            return err_resp

        user_data, tenant_data = _serialize_user_and_tenant(user)
        return Response(
            {
                "status": "success",
                "data": {
                    "user": user_data,
                    "tenant": tenant_data,
                },
                "error": None,
            }
        )

    def patch(self, request):
        user = self._resolve_user(request)
        if not user:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "UNAUTHENTICATED", "message": "Authentication required."},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        err_resp = self._check_user_and_tenant_lifecycle(user)
        if err_resp:
            return err_resp

        full_name = request.data.get("full_name")
        if full_name is not None:
            parts = str(full_name).strip().split(" ", 1)
            user.first_name = parts[0] if len(parts) > 0 else ""
            user.last_name = parts[1] if len(parts) > 1 else ""
        if "first_name" in request.data:
            user.first_name = str(request.data["first_name"]).strip()[:150]
        if "last_name" in request.data:
            user.last_name = str(request.data["last_name"]).strip()[:150]
        if "phone" in request.data:
            user.phone = str(request.data["phone"]).strip()[:20]
        user.save()

        if user.tenant:
            if "company_name" in request.data:
                cname = str(request.data["company_name"]).strip()[:150]
                if cname:
                    user.tenant.company_name = cname
                    user.tenant.name = cname
            if "phone" in request.data:
                user.tenant.contact_phone = str(request.data["phone"]).strip()[:20]
            if "gst_number" in request.data:
                user.tenant.gst_number = str(request.data["gst_number"]).strip()[:30]
            if "billing_address" in request.data:
                user.tenant.billing_address = str(request.data["billing_address"]).strip()[:500]
            user.tenant.save()

        user_data, tenant_data = _serialize_user_and_tenant(user)
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=user.tenant,
            actor_email=user.email,
            actor_role=user.role,
            action=AuditAction.TENANT_ACTIVATED,
            resource_type="PROFILE",
            resource_id=str(user.tenant.id if user.tenant else user.id),
            details={
                "summary": f"Updated profile settings for {user.email}",
                "event": "PROFILE_UPDATED",
                "changed_fields": list(request.data.keys()),
            },
        )
        return Response(
            {
                "status": "success",
                "message": "Profile and organization details updated successfully.",
                "data": {
                    "user": user_data,
                    "tenant": tenant_data,
                },
                "error": None,
            },
            status=status.HTTP_200_OK,
        )

    def put(self, request):
        return self.patch(request)


class ImpersonateConsumeView(APIView):
    """
    POST /api/v1/accounts/impersonate-consume/
    Atomically validates and consumes a single-use 60-second signed Super Admin
    impersonation token, establishing a real Django customer session cleanly.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        signed_token = str(request.data.get("token", "") or "").strip()
        if not signed_token:
            return Response(
                {"status": "error", "error": {"code": "INVALID_TOKEN", "message": "Authorization token is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            raw_secret = TimestampSigner(salt="admin-customer-impersonate").unsign(signed_token, max_age=60)
        except (BadSignature, SignatureExpired):
            return Response(
                {"status": "error", "error": {"code": "EXPIRED_OR_INVALID_TOKEN", "message": "Access token is invalid or has expired."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token_hash = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
        record = (
            ImpersonationToken.objects.select_for_update()
            .filter(
                token_hash=token_hash,
                is_consumed=False,
                expires_at__gt=timezone.now(),
            )
            .select_related("target_user", "target_tenant")
            .first()
        )
        if not record:
            return Response(
                {"status": "error", "error": {"code": "TOKEN_USED_OR_EXPIRED", "message": "Access token was already used or expired."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        target_user = record.target_user
        if not target_user or not target_user.is_active or target_user.is_super_admin:
            return Response(
                {"status": "error", "error": {"code": "INVALID_TARGET", "message": "Target customer user is unavailable."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        record.is_consumed = True
        record.consumed_at = timezone.now()
        record.save(update_fields=["is_consumed", "consumed_at", "updated_at"])

        try:
            login(request, target_user)
        except Exception:
            pass

        user_data, tenant_data = _serialize_user_and_tenant(target_user)
        return Response(
            {
                "status": "success",
                "message": f"Signed in as {target_user.email}.",
                "data": {
                    "user": user_data,
                    "tenant": tenant_data,
                    "token": f"sess_customer_{target_user.id}",
                },
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


def _hash_reset_otp(email: str, raw_otp: str) -> str:
    pepper = getattr(settings, "OTP_SECRET_PEPPER", "smsindiahub-reset-pepper").encode("utf-8")
    msg = f"pwd-reset:{email.strip().lower()}:{raw_otp.strip()}".encode("utf-8")
    return hmac.new(pepper, msg, hashlib.sha256).hexdigest()


class ForgotPasswordSendOtpView(APIView):
    """
    POST /api/v1/accounts/forgot-password/send-otp/
    Checks whether email exists in User records; enforces max 5 requests per 30 min per email
    and max 10 requests per 30 min per IP (plus 60s resend cooldown) before emailing a 6-digit OTP.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    MAX_EMAIL_REQUESTS = 5
    MAX_IP_REQUESTS = 10
    WINDOW_SECONDS = 1800

    def post(self, request):
        from apps.api_keys.authentication import get_client_ip

        ip_addr = get_client_ip(request)
        ip_rate_key = f"pwd_reset_ip:{ip_addr or 'unknown'}"
        ip_attempts, ip_rem_min, ip_window_until = _get_rate_limit_state(ip_rate_key, self.WINDOW_SECONDS)
        if ip_attempts >= self.MAX_IP_REQUESTS:
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "TOO_MANY_REQUESTS",
                        "message": (
                            f"Too many password reset requests from this IP (limit: {self.MAX_IP_REQUESTS} per 30 minutes). "
                            f"Please try again in ~{ip_rem_min} minute(s)."
                        ),
                    },
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        email = str(request.data.get("email", "") or "").strip().lower()
        if not email or "@" not in email:
            _increment_rate_limit(ip_rate_key, ip_attempts, ip_window_until, self.WINDOW_SECONDS)
            return Response(
                {
                    "status": "error",
                    "error": {"code": "INVALID_EMAIL", "message": "Please enter a valid email address."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        email_rate_key = f"pwd_reset_email:{email}"
        email_attempts, email_rem_min, email_window_until = _get_rate_limit_state(email_rate_key, self.WINDOW_SECONDS)
        if email_attempts >= self.MAX_EMAIL_REQUESTS:
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "TOO_MANY_REQUESTS",
                        "message": (
                            f"Password reset request limit reached for {email} (maximum {self.MAX_EMAIL_REQUESTS} per 30 minutes). "
                            f"Please try again in ~{email_rem_min} minute(s)."
                        ),
                    },
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        _increment_rate_limit(ip_rate_key, ip_attempts, ip_window_until, self.WINDOW_SECONDS)
        _increment_rate_limit(email_rate_key, email_attempts, email_window_until, self.WINDOW_SECONDS)

        user = User.objects.filter(email=email).first()
        if not user:
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "EMAIL_NOT_REGISTERED",
                        "message": "Email is not registered.",
                    },
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if not user.is_active:
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "ACCOUNT_INACTIVE",
                        "message": "This account has been deactivated. Please contact SMSIndiaHub support.",
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        now = timezone.now()
        # 60-second resend cooldown per email
        recent = (
            PasswordResetOtp.objects.filter(
                user=user,
                created_at__gte=now - timedelta(seconds=60),
                is_consumed=False,
            )
            .order_by("-created_at")
            .first()
        )
        if recent:
            wait_sec = max(1, int(60 - (now - recent.created_at).total_seconds()))
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "COOLDOWN_ACTIVE",
                        "message": f"Please wait {wait_sec} second(s) before requesting another OTP.",
                    },
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        otp_hash = _hash_reset_otp(email, otp_code)

        with transaction.atomic():
            # Invalidate prior unconsumed OTPs for this user
            PasswordResetOtp.objects.filter(user=user, is_consumed=False).update(is_consumed=True)
            reset_otp_record = PasswordResetOtp.objects.create(
                user=user,
                email=email,
                otp_hash=otp_hash,
                expires_at=now + timedelta(minutes=10),
                ip_address=ip_addr,
            )

        from common.notifications import send_password_reset_otp_email

        email_sent = send_password_reset_otp_email(user=user, otp_code=otp_code, expires_minutes=10)
        if not email_sent:
            # Do not lock the user behind a 60s cooldown if SMTP failed to dispatch
            reset_otp_record.is_consumed = True
            reset_otp_record.save(update_fields=["is_consumed", "updated_at"])
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "EMAIL_DELIVERY_UNAVAILABLE",
                        "message": "Unable to dispatch verification email at this moment. Please verify SMTP settings or contact support.",
                    },
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "status": "success",
                "message": f"A 6-digit verification OTP has been sent to {email}.",
                "data": {"email": email, "expires_in_seconds": 600},
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class ForgotPasswordVerifyOtpView(APIView):
    """
    POST /api/v1/accounts/forgot-password/verify-otp/
    Verifies the 6-digit password reset OTP (max 5 attempts) and returns a single-use signed reset_token.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        email = str(request.data.get("email", "") or "").strip().lower()
        otp_code = str(request.data.get("otp", "") or "").strip()

        if not email or not otp_code:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "VALIDATION_ERROR", "message": "Email and OTP are required."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        record = (
            PasswordResetOtp.objects.select_for_update()
            .filter(email=email, is_consumed=False)
            .order_by("-created_at")
            .first()
        )
        if not record:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "OTP_NOT_FOUND", "message": "No active OTP request found. Please request a new OTP."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        if now >= record.expires_at:
            record.is_consumed = True
            record.save(update_fields=["is_consumed", "updated_at"])
            return Response(
                {
                    "status": "error",
                    "error": {"code": "OTP_EXPIRED", "message": "This OTP has expired. Please request a new OTP."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if record.attempts_count >= 5:
            record.is_consumed = True
            record.save(update_fields=["is_consumed", "updated_at"])
            return Response(
                {
                    "status": "error",
                    "error": {"code": "OTP_LOCKED", "message": "Maximum wrong OTP attempts reached. Please request a new OTP."},
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        candidate_hash = _hash_reset_otp(email, otp_code)
        if not hmac.compare_digest(candidate_hash, record.otp_hash):
            record.attempts_count += 1
            if record.attempts_count >= 5:
                record.is_consumed = True
            record.save(update_fields=["attempts_count", "is_consumed", "updated_at"])
            remaining = max(0, 5 - record.attempts_count)
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "INVALID_OTP",
                        "message": f"Invalid OTP. {remaining} attempt(s) remaining." if remaining > 0 else "Too many wrong attempts. Please request a new OTP.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_reset_secret = secrets.token_urlsafe(32)
        reset_token_hash = hashlib.sha256(raw_reset_secret.encode("utf-8")).hexdigest()
        signed_reset_token = TimestampSigner(salt="pwd-reset-v1").sign(raw_reset_secret)

        record.is_verified = True
        record.reset_token_hash = reset_token_hash
        record.save(update_fields=["is_verified", "reset_token_hash", "updated_at"])

        return Response(
            {
                "status": "success",
                "message": "OTP verified successfully. You may now set your new password.",
                "data": {"reset_token": signed_reset_token, "email": email},
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class ForgotPasswordResetView(APIView):
    """
    POST /api/v1/accounts/forgot-password/reset/
    Sets a new password using a verified single-use signed reset_token.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        email = str(request.data.get("email", "") or "").strip().lower()
        reset_token = str(request.data.get("reset_token", "") or "").strip()
        new_password = str(request.data.get("new_password", "") or "")
        confirm_password = str(request.data.get("confirm_password", "") or new_password)

        if not email or not reset_token or not new_password:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "VALIDATION_ERROR", "message": "Email, reset token, and new password are required."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(new_password) < 8:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "WEAK_PASSWORD", "message": "Password must be at least 8 characters long."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_password != confirm_password:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "PASSWORD_MISMATCH", "message": "Passwords do not match."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            raw_reset_secret = TimestampSigner(salt="pwd-reset-v1").unsign(reset_token, max_age=600)
        except (BadSignature, SignatureExpired):
            return Response(
                {
                    "status": "error",
                    "error": {"code": "INVALID_RESET_TOKEN", "message": "Reset session expired or invalid. Please verify OTP again."},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token_hash = hashlib.sha256(raw_reset_secret.encode("utf-8")).hexdigest()
        record = (
            PasswordResetOtp.objects.select_for_update()
            .select_related("user")
            .filter(
                email=email,
                reset_token_hash=token_hash,
                is_verified=True,
                is_consumed=False,
            )
            .first()
        )
        if not record:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "TOKEN_USED_OR_EXPIRED", "message": "Reset token already used or expired."},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        user = record.user
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as pwd_err:
            return Response(
                {
                    "status": "error",
                    "error": {"code": "WEAK_PASSWORD", "message": " ".join(pwd_err.messages)},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_admin_managed_password(new_password)
        user.save(update_fields=["password", "encrypted_admin_password", "updated_at"])

        record.is_consumed = True
        record.save(update_fields=["is_consumed", "updated_at"])

        AuditLog.objects.create(
            tenant=user.tenant,
            actor_email=user.email,
            actor_role=user.role,
            action=AuditAction.SECURITY_ALERT,
            resource_type="USER",
            resource_id=str(user.id),
            details={
                "event": "PASSWORD_RESET",
                "summary": f"Password reset completed via verified email OTP for {user.email}",
            },
            ip_address=request.META.get("REMOTE_ADDR"),
        )

        from common.notifications import send_password_changed_email

        transaction.on_commit(lambda: send_password_changed_email(user=user))

        return Response(
            {
                "status": "success",
                "message": "Your password has been reset successfully. You can now sign in with your new password.",
                "data": None,
                "error": None,
            },
            status=status.HTTP_200_OK,
        )
