from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api_keys.authentication import get_client_ip
from apps.api_keys.views import resolve_tenant
from apps.audit.models import AuditAction, AuditLog
from apps.templates.models import DltTemplate, TemplateStatus
from apps.templates.serializers import DltTemplateSerializer, TemplatePreviewSerializer
from apps.templates.services import TemplateService, calculate_sms_segments


class TemplateListCreateView(APIView):
    """
    List and create DLT registered SMS and messaging templates for the authenticated tenant.
    Supports all 5 multi-channel services: SMS, WhatsApp, Voice, Email, Missed Call.
    """

    def get(self, request):
        tenant = resolve_tenant(request, allow_superadmin_all=True)
        channel = request.query_params.get("channel")
        qs = DltTemplate.objects.select_related("tenant").all()
        if tenant:
            qs = qs.filter(tenant=tenant)
        elif not (request.user and request.user.is_authenticated and getattr(request.user, "is_super_admin", False)):
            raise PermissionDenied("A tenant identity is required to view DLT templates.")
        if channel:
            qs = qs.filter(channel=channel.upper())
        serializer = DltTemplateSerializer(qs, many=True)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )

    def post(self, request):
        tenant = resolve_tenant(request)
        if not tenant:
            raise PermissionDenied("A tenant identity is required to register DLT templates.")

        serializer = DltTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dlt_template_id = serializer.validated_data.get("dlt_template_id")
        channel = serializer.validated_data.get("channel", "SMS")
        category = serializer.validated_data.get("category", "OTP")

        validated = dict(serializer.validated_data)
        raw_api_key = str(validated.pop("api_key", "") or "").strip()

        existing = DltTemplate.objects.filter(tenant=tenant, dlt_template_id=dlt_template_id).first()
        if not existing and channel != "SMS":
            existing = DltTemplate.objects.filter(tenant=tenant, channel=channel, category=category).first()

        if existing:
            if raw_api_key:
                validated["api_key"] = raw_api_key
            template = serializer.update(existing, validated)
            created_status = status.HTTP_200_OK
        else:
            if raw_api_key:
                validated["api_key"] = raw_api_key
            template = serializer.save(tenant=tenant, **({"api_key": raw_api_key} if raw_api_key else {}))
            created_status = status.HTTP_201_CREATED

        # Sync Email template API key with TenantEmailConfig if provided
        if channel == "EMAIL" and raw_api_key:
            from apps.providers.models import TenantEmailConfig
            email_cfg, _ = TenantEmailConfig.objects.get_or_create(
                tenant=tenant,
                defaults={
                    "provider_name": "SENDGRID",
                    "api_key": raw_api_key,
                    "from_email": tenant.contact_email or "support@cwtipl.com",
                },
            )
            email_cfg.api_key = raw_api_key
            email_cfg.template_id = dlt_template_id or email_cfg.template_id
            email_cfg.save(update_fields=["api_key", "template_id", "updated_at"])

        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TEMPLATE_UPDATED if existing else AuditAction.TEMPLATE_CREATED,
            resource_type="DLT_TEMPLATE",
            resource_id=str(template.id),
            details={
                "summary": f"{'Updated' if existing else 'Created'} {channel} template ({template.template_name or template.dlt_template_id})",
                "channel": channel,
                "dlt_template_id": template.dlt_template_id,
            },
        )

        return Response(
            {
                "status": "success",
                "data": DltTemplateSerializer(template).data,
                "error": None,
            },
            status=created_status,
        )


class TemplateDetailView(APIView):
    """
    Retrieve or deactivate a specific DLT template. Enforces strict tenant isolation.
    """

    def get(self, request, template_id):
        tenant = resolve_tenant(request, allow_superadmin_all=True)
        is_admin = bool(request.user and request.user.is_authenticated and getattr(request.user, "is_super_admin", False))
        try:
            if tenant:
                template = DltTemplate.objects.get(id=template_id, tenant=tenant)
            elif is_admin:
                template = DltTemplate.objects.get(id=template_id)
            else:
                raise PermissionDenied("Tenant context required.")
        except DltTemplate.DoesNotExist:
            raise NotFound(detail="Template not found or does not belong to your account.")

        return Response(
            {
                "status": "success",
                "data": DltTemplateSerializer(template).data,
                "error": None,
            }
        )

    def delete(self, request, template_id):
        tenant = resolve_tenant(request, allow_superadmin_all=True)
        is_admin = bool(request.user and request.user.is_authenticated and getattr(request.user, "is_super_admin", False))
        try:
            if tenant:
                template = DltTemplate.objects.get(id=template_id, tenant=tenant)
            elif is_admin:
                template = DltTemplate.objects.get(id=template_id)
            else:
                raise PermissionDenied("Tenant context required.")
        except DltTemplate.DoesNotExist:
            raise NotFound(detail="Template not found or does not belong to your account.")

        template.is_active = False
        template.save(update_fields=["is_active", "updated_at"])

        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=template.tenant,
            action=AuditAction.TEMPLATE_UPDATED,
            resource_type="DLT_TEMPLATE",
            resource_id=str(template.id),
            details={
                "summary": f"Deactivated {template.channel} template ({template.template_name or template.dlt_template_id})",
                "event": "TEMPLATE_DEACTIVATED",
                "channel": template.channel,
            },
        )

        return Response(
            {
                "status": "success",
                "data": {"message": "Template marked inactive successfully."},
                "error": None,
            }
        )

    def patch(self, request, template_id):
        """Super Admin moderation endpoint to approve/reject or toggle template activation."""
        is_admin = bool(request.user and request.user.is_authenticated and getattr(request.user, "is_super_admin", False))
        if not is_admin:
            raise PermissionDenied("Only Super Admins can update template approval status.")

        template = DltTemplate.objects.select_related("tenant").filter(id=template_id).first()
        if not template:
            raise NotFound(detail="Template not found.")

        updated_fields = []
        if "status" in request.data:
            new_status = str(request.data["status"] or "").strip().upper()
            if new_status not in TemplateStatus.values:
                raise ValidationError({"status": f"Invalid status. Must be one of: {', '.join(TemplateStatus.values)}."})
            template.status = new_status
            updated_fields.append("status")

        if "is_active" in request.data:
            template.is_active = bool(request.data["is_active"])
            updated_fields.append("is_active")

        if not updated_fields:
            raise ValidationError({"detail": "Provide 'status' and/or 'is_active' to update."})

        updated_fields.append("updated_at")
        template.save(update_fields=updated_fields)

        AuditLog.objects.create(
            tenant=template.tenant,
            actor_email=getattr(request.user, "email", "") or "superadmin",
            actor_role="SUPER_ADMIN",
            action=AuditAction.SECURITY_ALERT,
            resource_type="TEMPLATE",
            resource_id=str(template.id),
            ip_address=get_client_ip(request),
            details={
                "summary": f"Admin updated template '{template.template_name}' status={template.status} active={template.is_active}",
                "status": template.status,
                "is_active": template.is_active,
            },
        )

        return Response(
            {
                "status": "success",
                "data": DltTemplateSerializer(template).data,
                "error": None,
            }
        )


class TemplatePreviewView(APIView):
    """
    Interactive preview tool for rendering templates with dynamic variable inputs and calculating SMS segments.
    """

    def post(self, request):
        tenant = resolve_tenant(request)
        serializer = TemplatePreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        template_id = serializer.validated_data.get("template_id")
        template_body = serializer.validated_data.get("template_body")
        variables = serializer.validated_data.get("variables", [])

        if template_id:
            try:
                if tenant:
                    template = DltTemplate.objects.get(id=template_id, tenant=tenant)
                else:
                    template = DltTemplate.objects.get(id=template_id)
                preview = TemplateService.render_template(template, variables)
            except DltTemplate.DoesNotExist:
                raise NotFound(detail="Template not found.")
        elif template_body:
            # Ephemeral preview
            dummy_template = DltTemplate(
                template_body=template_body,
                sender_header="SMSHUB",
                dlt_template_id="1107161234567890123",
            )
            preview = TemplateService.render_template(dummy_template, variables)
        else:
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "INVALID_PREVIEW_PAYLOAD",
                        "message": "Either template_id or template_body must be provided.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "status": "success",
                "data": preview,
                "error": None,
            }
        )
