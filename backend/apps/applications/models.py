from django.core.exceptions import ValidationError
from django.db import models

from common.models import TimeStampedModel


class Application(TimeStampedModel):
    """
    Application represents the developer's integration context under a Tenant.
    In the Commercial MVP, each Customer has exactly one application.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="applications",
        help_text="Tenant that owns this application.",
    )
    name = models.CharField(max_length=150, default="Production Application")
    app_id = models.CharField(
        max_length=64, unique=True, db_index=True, help_text="Public identifier for the application (e.g. app_01hp...)"
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Application"
        verbose_name_plural = "Applications"
        indexes = [
            models.Index(fields=["tenant", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} [{self.app_id}] ({self.tenant.name})"

    def clean(self):
        super().clean()
        # Invariant (Section 3 of Implementation Plan): Exactly one application per customer in MVP.
        if self._state.adding and self.tenant_id:
            existing_count = Application.objects.filter(tenant=self.tenant).count()
            if existing_count >= 1:
                raise ValidationError({"tenant": "In MVP, each customer tenant is limited to exactly one application."})
