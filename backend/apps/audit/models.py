import uuid
from django.db import models


class AuditAction(models.TextChoices):
    API_KEY_CREATED = "API_KEY_CREATED", "API Key Created"
    API_KEY_REVOKED = "API_KEY_REVOKED", "API Key Revoked"
    RECHARGE_REQUESTED = "RECHARGE_REQUESTED", "Recharge Requested"
    RECHARGE_APPROVED = "RECHARGE_APPROVED", "Recharge Approved"
    RECHARGE_REJECTED = "RECHARGE_REJECTED", "Recharge Rejected"
    PRICE_UPDATED = "PRICE_UPDATED", "Price Updated"
    TEMPLATE_CREATED = "TEMPLATE_CREATED", "DLT Template Created"
    TEMPLATE_UPDATED = "TEMPLATE_UPDATED", "DLT Template Updated"
    POLICY_UPDATED = "POLICY_UPDATED", "OTP Policy Updated"
    TENANT_SUSPENDED = "TENANT_SUSPENDED", "Tenant Suspended"
    TENANT_ACTIVATED = "TENANT_ACTIVATED", "Tenant Activated"
    SECURITY_ALERT = "SECURITY_ALERT", "Security Alert Triggered"


class AuditLog(models.Model):
    """
    Immutable security and administrative audit log.
    Captures all sensitive mutations, financial approvals, API key rotations, and access changes.
    Permanent retention --- NEVER purged during operational log expiration.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        db_index=True,
    )
    actor_email = models.CharField(max_length=255, db_index=True)
    actor_role = models.CharField(max_length=50)
    action = models.CharField(max_length=100, choices=AuditAction.choices, db_index=True)
    resource_type = models.CharField(max_length=100, db_index=True)
    resource_id = models.CharField(max_length=100)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.created_at.strftime('%Y-%m-%d %H:%M:%S')}] {self.actor_email} - {self.action} on {self.resource_type}:{self.resource_id}"
