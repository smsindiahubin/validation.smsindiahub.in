from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel


class Team(TimeStampedModel):
    """
    Represents an Account Management Team or Manager name created by Super Admin
    that can be assigned to customer tenants during onboarding or management.
    """

    name = models.CharField(max_length=150, unique=True, db_index=True)
    designation = models.CharField(max_length=150, blank=True, default="Account Manager")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=25, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Team"
        verbose_name_plural = "Teams"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.designation})"


class TenantType(models.TextChoices):
    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin Platform Tenant"
    RESELLER = "RESELLER", "Reseller Tenant"
    CUSTOMER = "CUSTOMER", "Customer Tenant"


class Tenant(TimeStampedModel):
    """
    Tenant represents the primary organizational boundary in the multi-tenant architecture.
    Every Customer, Reseller, and Platform entity is isolated under a Tenant.
    """

    name = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=220, unique=True, db_index=True)

    tenant_type = models.CharField(
        max_length=20,
        choices=TenantType.choices,
        default=TenantType.CUSTOMER,
        db_index=True,
    )

    # Ownership: Customer tenants can belong to a Reseller.
    # INVARIANT: Resellers CANNOT have a parent_reseller (No nested resellers permitted).
    parent_reseller = models.ForeignKey(
        "self",
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="managed_customers",
        help_text="If this customer was acquired by a reseller, reference to the reseller tenant.",
    )

    company_name = models.CharField(max_length=255, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=25, blank=True)
    gst_number = models.CharField(max_length=50, blank=True)
    billing_address = models.TextField(blank=True)

    assigned_team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
        help_text="Assigned team or manager handling this customer account.",
    )
    manager_name = models.CharField(max_length=150, blank=True, db_index=True)
    account_renewal_date = models.DateField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Customer account renewal date.",
    )
    assigned_missed_call_number = models.CharField(
        max_length=32,
        blank=True,
        default="",
        db_index=True,
        help_text="Assigned dedicated missed call verification phone number (e.g. +918012345678)",
    )

    is_active = models.BooleanField(default=True, db_index=True)
    is_suspended = models.BooleanField(default=False, db_index=True)

    class Meta:
        verbose_name = "Tenant"
        verbose_name_plural = "Tenants"
        indexes = [
            models.Index(fields=["tenant_type", "is_active"]),
            models.Index(fields=["parent_reseller", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} [{self.tenant_type}]"

    def clean(self):
        super().clean()
        # Invariant 1: Reseller cannot be managed by another reseller (no nested resellers)
        if self.tenant_type == TenantType.RESELLER and self.parent_reseller is not None:
            raise ValidationError(
                {"parent_reseller": "Nested resellers are prohibited. A Reseller tenant cannot have a parent reseller."}
            )

        # Invariant 2: Parent reseller must itself be a RESELLER type
        if self.parent_reseller and self.parent_reseller.tenant_type != TenantType.RESELLER:
            raise ValidationError({"parent_reseller": "Parent reseller must have tenant_type = RESELLER."})

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            from django.utils.text import slugify
            base_slug = slugify(self.name) or "tenant"
            slug = base_slug
            counter = 1
            while Tenant.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        if not self.account_renewal_date and self.tenant_type == TenantType.CUSTOMER:
            self.account_renewal_date = (timezone.now() + timedelta(days=365)).date()
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_reseller(self) -> bool:
        return self.tenant_type == TenantType.RESELLER

    @property
    def is_customer(self) -> bool:
        return self.tenant_type == TenantType.CUSTOMER

    def sync_missed_call_number(self):
        """
        Synchronizes assigned_missed_call_number with the MissedCallNumber inventory table.
        Ensures 1:1 dedicated assignment and clears any stale mirror on a prior tenant.
        """
        from apps.telephony.models import MissedCallNumber
        num = (self.assigned_missed_call_number or "").strip().replace(" ", "").replace("-", "")
        if num:
            MissedCallNumber.objects.filter(assigned_tenant=self).exclude(phone_number=num).update(
                assigned_tenant=None,
                assigned_at=None,
            )
            m_obj, _ = MissedCallNumber.objects.get_or_create(
                phone_number=num,
                defaults={"provider_name": "SMSINDIAHUB", "is_active": True},
            )
            old_tenant = m_obj.assigned_tenant
            if old_tenant and old_tenant.id != self.id and old_tenant.assigned_missed_call_number == num:
                old_tenant.assigned_missed_call_number = ""
                old_tenant.save(update_fields=["assigned_missed_call_number", "updated_at"])
            was_reassigned = m_obj.assigned_tenant_id != self.id
            m_obj.assigned_tenant = self
            m_obj.is_active = True
            update_fields = ["assigned_tenant", "is_active", "updated_at"]
            if was_reassigned or m_obj.assigned_at is None:
                m_obj.assigned_at = timezone.now()
                update_fields.append("assigned_at")
            m_obj.save(update_fields=update_fields)
        else:
            MissedCallNumber.objects.filter(assigned_tenant=self).update(
                assigned_tenant=None,
                assigned_at=None,
            )
