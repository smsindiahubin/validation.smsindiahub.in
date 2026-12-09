from django.db import migrations


def _norm(phone: str) -> str:
    return (phone or "").strip().replace(" ", "").replace("-", "").lstrip("+")


def backfill_inbound_calls_as_verified(apps, schema_editor):
    InboundCallEvent = apps.get_model("telephony", "InboundCallEvent")
    MissedCallNumber = apps.get_model("telephony", "MissedCallNumber")
    MissedCallVerificationRequest = apps.get_model("telephony", "MissedCallVerificationRequest")

    assigned_numbers = list(
        MissedCallNumber.objects.filter(
            assigned_tenant__isnull=False,
            is_active=True,
        ).order_by("-assigned_at", "-created_at")
    )
    if not assigned_numbers:
        return

    exact_map = {}
    suffix_map = {}
    for num_obj in assigned_numbers:
        clean = _norm(num_obj.phone_number)
        exact_map.setdefault(num_obj.phone_number, num_obj)
        if clean:
            exact_map.setdefault(clean, num_obj)
            suffix = clean[-10:] if len(clean) >= 10 else clean
            if suffix:
                suffix_map.setdefault(suffix, num_obj)

    unlinked_events = (
        InboundCallEvent.objects.filter(verification_request__isnull=True)
        .exclude(call_status="UNASSIGNED_NUMBER")
        .order_by("created_at")
    )

    for ev in unlinked_events:
        raw_called = ev.called_number or ""
        clean_called = _norm(raw_called)
        suffix = clean_called[-10:] if len(clean_called) >= 10 else clean_called
        num_obj = exact_map.get(raw_called) or exact_map.get(clean_called) or suffix_map.get(suffix)
        if not num_obj or not num_obj.assigned_tenant_id:
            continue
        if num_obj.assigned_at and ev.created_at and ev.created_at < num_obj.assigned_at:
            continue

        verified_ts = ev.processed_at or ev.created_at
        caller_val = (ev.caller_number or "")[:32]
        mc_req = MissedCallVerificationRequest.objects.create(
            tenant_id=num_obj.assigned_tenant_id,
            recipient_phone=caller_val,
            customer_reference_id="BACKFILL_INBOUND_CALL",
            assigned_number_id=num_obj.id,
            status="VERIFIED",
            validity_seconds=0,
            expires_at=verified_ts,
            verified_at=verified_ts,
            caller_number=caller_val,
            call_duration=ev.call_duration,
            provider_call_id=ev.provider_call_id,
        )
        if ev.created_at:
            MissedCallVerificationRequest.objects.filter(pk=mc_req.pk).update(created_at=ev.created_at)

        ev.verification_request_id = mc_req.pk
        ev.save(update_fields=["verification_request", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("telephony", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(backfill_inbound_calls_as_verified, migrations.RunPython.noop),
    ]
