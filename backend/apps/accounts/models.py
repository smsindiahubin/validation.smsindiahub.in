from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class UserRole(models.TextChoices):
    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    RESELLER = "RESELLER", "Reseller"
    CUSTOMER = "CUSTOMER", "Customer"


class UserManager(BaseUserManager):
    """
    Custom user manager with email as unique identifier.
    """

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set.")
        email = self.normalize_email(email).lower()
        extra_fields.setdefault("is_active", True)
        user = self.model(email=email, **extra_fields)
        if password:
            if user.role == UserRole.CUSTOMER:
                user.set_admin_managed_password(password)
            else:
                user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", UserRole.SUPER_ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """
    Custom user model supporting email login and Role-Based Access Control.
    """

    email = models.EmailField(unique=True, db_index=True)
    phone = models.CharField(max_length=20, null=True, blank=True, db_index=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.CUSTOMER,
        db_index=True,
    )

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="users",
        null=True,
        blank=True,
        help_text="Tenant organization this user belongs to.",
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_root_admin = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Designates whether this user is one of the two original root platform administrators authorized to provision new admins.",
    )
    encrypted_admin_password = models.BinaryField(
        null=True,
        blank=True,
        help_text="AES-256-GCM encrypted password copy exclusively for Super Admin CRM Account Information.",
    )
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        indexes = [
            models.Index(fields=["role", "is_active"]),
            models.Index(fields=["is_root_admin", "is_active"]),
        ]

    def __str__(self):
        return f"{self.email} ({self.role})"

    @property
    def is_super_admin(self) -> bool:
        return self.role == UserRole.SUPER_ADMIN

    @property
    def is_original_root_admin(self) -> bool:
        if not (self.is_staff and self.is_super_admin):
            return False
        if self.is_root_admin:
            return True
        from django.conf import settings
        root_emails = getattr(settings, "ORIGINAL_ROOT_ADMIN_EMAILS", ["info@smsindiahub.in"])
        return self.email.lower().strip() in [e.lower().strip() for e in root_emails]

    @property
    def is_reseller(self) -> bool:
        return self.role == UserRole.RESELLER

    @property
    def is_customer(self) -> bool:
        return self.role == UserRole.CUSTOMER

    def set_admin_managed_password(self, raw_password: str) -> None:
        """
        Sets Django's authoritative password hash and stores an AES-256-GCM encrypted
        recoverable copy strictly for Super Admin CRM customer account management.
        """
        self.set_password(raw_password)
        if raw_password and self.role == UserRole.CUSTOMER:
            from apps.otp.crypto import encrypt_otp_code

            self.encrypted_admin_password = encrypt_otp_code(
                raw_password, str(self.id), f"admin_pwd:{self.id}"
            )

    def get_admin_managed_password(self):
        """
        Decrypts the customer's admin-managed password strictly for Super Admin view.
        Never exposed to customer endpoints or serializers.
        """
        if self.role != UserRole.CUSTOMER or not self.encrypted_admin_password:
            return None
        try:
            from apps.otp.crypto import decrypt_otp_code

            return decrypt_otp_code(
                bytes(self.encrypted_admin_password), str(self.id), f"admin_pwd:{self.id}"
            )
        except Exception:
            return None


class ImpersonationToken(TimeStampedModel):
    """
    Short-lived, single-use, cryptographically hashed token allowing a verified Super Admin
    to securely sign into a specific customer account dashboard without password exposure.
    """

    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    admin_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="issued_impersonations",
    )
    target_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="received_impersonations",
    )
    target_tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="impersonation_tokens",
    )
    expires_at = models.DateTimeField(db_index=True)
    is_consumed = models.BooleanField(default=False, db_index=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Impersonation Token"
        verbose_name_plural = "Impersonation Tokens"
        ordering = ["-created_at"]


class PasswordResetOtp(TimeStampedModel):
    """
    Stores hashed single-use email OTPs and reset tokens for Forgot Password recovery.
    Zero plaintext OTPs or reset secrets are persisted.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_otps",
    )
    email = models.EmailField(db_index=True)
    otp_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    attempts_count = models.PositiveSmallIntegerField(default=0)
    is_verified = models.BooleanField(default=False, db_index=True)
    is_consumed = models.BooleanField(default=False, db_index=True)
    reset_token_hash = models.CharField(max_length=64, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Password Reset OTP"
        verbose_name_plural = "Password Reset OTPs"
        ordering = ["-created_at"]


class ApiDemoConfiguration(TimeStampedModel):
    """
    Stores the active API key reference linked to the Super Admin-only API Verification Demo page.
    Stores only the foreign key to ApiKey (never plaintext secrets).
    """

    api_key = models.ForeignKey(
        "api_keys.ApiKey",
        on_delete=models.CASCADE,
        related_name="demo_configurations",
    )
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_api_demo_configs",
    )

    class Meta:
        verbose_name = "API Demo Configuration"
        verbose_name_plural = "API Demo Configurations"
        ordering = ["-updated_at"]

    def __str__(self):
        return f"API Demo ({self.api_key.prefix}... -> {self.api_key.tenant.name})"
