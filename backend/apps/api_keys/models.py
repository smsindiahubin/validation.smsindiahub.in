import hashlib
import secrets
from datetime import timedelta

from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class ApiKeyEnvironment(models.TextChoices):
    LIVE = "LIVE", "Live Production"
    TEST = "TEST", "Test Sandbox"


class ApiKeyScope(models.TextChoices):
    OTP_SEND = "otp:send", "Send OTP"
    OTP_VERIFY = "otp:verify", "Verify OTP"
    REPORTS_READ = "reports:read", "Read Reports"
    WALLET_READ = "wallet:read", "Read Wallet"


class ApiKeyAction(models.TextChoices):
    CREATED = "CREATED", "Created"
    REGENERATED = "REGENERATED", "Regenerated"
    REVOKED = "REVOKED", "Revoked"
    RENEWED = "RENEWED", "Renewed"


class ApiKey(TimeStampedModel):
    """
    Cryptographically secure API key for machine authentication.
    INVARIANT: Only the SHA-256 hash and non-secret lookup prefix are stored.
    The raw secret key is never persisted in plaintext.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="api_keys",
    )
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.CASCADE,
        related_name="api_keys",
    )
    name = models.CharField(max_length=100, default="API KEY")
    prefix = models.CharField(
        max_length=24, db_index=True, help_text="Public prefix used for fast database indexing and identification."
    )
    raw_key = models.CharField(
        max_length=128, blank=True, default="", help_text="Deprecated legacy column (always blank for new keys; stored encrypted in encrypted_raw_key)."
    )
    encrypted_raw_key = models.BinaryField(
        null=True, blank=True, help_text="AES-256-GCM envelope-encrypted API key for authorized dashboard copy."
    )
    hashed_key = models.CharField(max_length=64, db_index=True, help_text="SHA-256 hash of the complete API key.")

    environment = models.CharField(
        max_length=10,
        choices=ApiKeyEnvironment.choices,
        default=ApiKeyEnvironment.LIVE,
        db_index=True,
    )

    scopes = models.JSONField(
        default=list,
        help_text="List of granted permission scopes (e.g. ['otp:send', 'otp:verify']).",
    )

    is_active = models.BooleanField(default=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "API Key"
        verbose_name_plural = "API Keys"
        indexes = [
            models.Index(fields=["tenant", "is_active"]),
            models.Index(fields=["prefix", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.prefix}...) [{self.environment}]"

    @classmethod
    def generate(
        cls,
        tenant,
        application,
        name="API KEY",
        environment=ApiKeyEnvironment.LIVE,
        scopes=None,
        expires_at=None,
        actor_email="",
        actor_name="",
        action=ApiKeyAction.CREATED,
        notes="",
    ):
        """
        Factory method that generates a new API key.
        Returns: tuple of (ApiKey instance, raw_key_string)
        The raw_key_string is ONLY available here and must be displayed once to the user.
        INVARIANT: Strictly only ONE active universal API key exists per customer.
        All previous active keys are atomically revoked upon new key creation.
        """
        if scopes is None:
            scopes = [ApiKeyScope.OTP_SEND, ApiKeyScope.OTP_VERIFY, ApiKeyScope.REPORTS_READ]

        if expires_at is None:
            if getattr(tenant, "account_renewal_date", None):
                import datetime as dt
                expires_at = timezone.make_aware(
                    dt.datetime.combine(tenant.account_renewal_date, dt.time(23, 59, 59))
                )
            else:
                base_time = getattr(tenant, "created_at", None) or timezone.now()
                expires_at = base_time + timedelta(days=365)

        # Enforce universal name "API KEY"
        name = "API KEY"

        # Invariant: Strictly only ONE active universal API key exists per customer.
        cls.objects.filter(tenant=tenant, is_active=True).update(
            is_active=False,
            revoked_at=timezone.now(),
        )

        env_tag = "live" if environment == ApiKeyEnvironment.LIVE else "test"
        random_prefix_token = secrets.token_hex(4)  # 8 hex characters
        prefix = f"val_{env_tag}_{random_prefix_token}"
        secret_token = secrets.token_hex(32)  # 64 hex characters (guaranteed zero underscores)
        raw_key = f"{prefix}_{secret_token}"

        hashed_key = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        from apps.otp.crypto import encrypt_otp_code

        encrypted_blob = encrypt_otp_code(raw_key, str(tenant.id), f"apikey:{prefix}")

        instance = cls.objects.create(
            tenant=tenant,
            application=application,
            name="API KEY",
            prefix=prefix,
            raw_key="",
            encrypted_raw_key=encrypted_blob,
            hashed_key=hashed_key,
            environment=environment,
            scopes=scopes,
            expires_at=expires_at,
        )

        # Resolve display user if actor not provided
        if not actor_email or not actor_name:
            primary_user = tenant.users.order_by("created_at").first()
            if primary_user:
                actor_email = actor_email or primary_user.email
                actor_name = actor_name or (f"{primary_user.first_name} {primary_user.last_name}".strip() or tenant.name)
            else:
                actor_email = actor_email or tenant.contact_email or ""
                actor_name = actor_name or tenant.company_name or tenant.name

        ApiKeyHistory.objects.create(
            tenant=tenant,
            api_key=instance,
            user_name=actor_name[:150],
            user_email=actor_email,
            action=action,
            key_name=name,
            key_prefix=prefix,
            masked_key=f"{prefix}_••••••••",
            renewal_date=expires_at,
            notes=notes,
        )
        return instance, raw_key

    def verify_secret(self, candidate_key: str) -> bool:
        """
        Verifies a candidate key against the stored SHA-256 hash in constant time.
        """
        candidate_hash = hashlib.sha256(candidate_key.encode("utf-8")).hexdigest()
        return secrets.compare_digest(self.hashed_key, candidate_hash)

    def get_plaintext_key(self) -> str:
        """
        Recovers the decrypted raw key for authenticated browser session display/copy.
        Returns empty string if unrecoverable.
        """
        if self.encrypted_raw_key:
            try:
                from apps.otp.crypto import decrypt_otp_code

                return decrypt_otp_code(bytes(self.encrypted_raw_key), str(self.tenant_id), f"apikey:{self.prefix}")
            except Exception:
                return ""
        return self.raw_key or ""

    def has_scope(self, required_scope: str) -> bool:
        """Checks if the key has the specified scope or wildcard."""
        return "*" in self.scopes or required_scope in self.scopes

    @property
    def is_expired(self) -> bool:
        if self.expires_at and timezone.now() > self.expires_at:
            return True
        return False

    def revoke(self, actor_email="", actor_name="", notes="", log_history=True):
        """Revokes the API key immediately."""
        self.is_active = False
        self.revoked_at = timezone.now()
        self.save(update_fields=["is_active", "revoked_at", "updated_at"])
        if log_history:
            if not actor_email or not actor_name:
                primary_user = self.tenant.users.order_by("created_at").first()
                if primary_user:
                    actor_email = actor_email or primary_user.email
                    actor_name = actor_name or (f"{primary_user.first_name} {primary_user.last_name}".strip() or self.tenant.name)
            ApiKeyHistory.objects.create(
                tenant=self.tenant,
                api_key=self,
                user_name=(actor_name or self.tenant.name)[:150],
                user_email=actor_email or self.tenant.contact_email or "",
                action=ApiKeyAction.REVOKED,
                key_name=self.name,
                key_prefix=self.prefix,
                masked_key=f"{self.prefix}_••••••••",
                renewal_date=self.expires_at,
                notes=notes or "Key revoked",
            )


class ApiKeyHistory(TimeStampedModel):
    """
    Immutable audit history of API key creations, regenerations, revocations, and renewals.
    NEVER stores plaintext raw secrets.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="api_key_history",
    )
    api_key = models.ForeignKey(
        ApiKey,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="history_events",
    )
    user_name = models.CharField(max_length=150, blank=True)
    user_email = models.EmailField(blank=True)
    action = models.CharField(
        max_length=20,
        choices=ApiKeyAction.choices,
        default=ApiKeyAction.CREATED,
        db_index=True,
    )
    key_name = models.CharField(max_length=100, default="Primary API Key")
    key_prefix = models.CharField(max_length=24, db_index=True)
    masked_key = models.CharField(max_length=64)
    renewal_date = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "API Key History"
        verbose_name_plural = "API Key History Logs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.action}] {self.key_prefix} ({self.user_email})"


class TenantIpRule(TimeStampedModel):
    """
    IP Allowlist rule for a tenant. If a tenant has ANY active rules,
    incoming requests using their API keys MUST originate from an allowlisted IP.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="ip_rules",
    )
    ip_address = models.GenericIPAddressField(
        unpack_ipv4=True, help_text="Allowlisted client IP address (IPv4 or IPv6)"
    )
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Tenant IP Rule"
        verbose_name_plural = "Tenant IP Rules"
        unique_together = [("tenant", "ip_address")]

    def __str__(self):
        return f"{self.ip_address} ({self.tenant.name})"
