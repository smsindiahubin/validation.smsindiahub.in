from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test import override_settings

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.otp.crypto import decrypt_otp_code, encrypt_otp_code
from apps.otp.models import OtpRequest


class Command(BaseCommand):
    help = "Re-encrypts stored API keys, customer admin passwords, and active OTP materials from --old-key to --new-key."

    def add_arguments(self, parser):
        parser.add_argument("--old-key", required=True, help="Previous OTP_ENCRYPTION_KEY (hex or string).")
        parser.add_argument("--new-key", required=True, help="New production OTP_ENCRYPTION_KEY (64-char hex recommended).")
        parser.add_argument(
            "--skip-unmatched",
            action="store_true",
            help="Skip rows whose ciphertext does not decrypt under either --old-key or --new-key.",
        )

    @staticmethod
    def _rotate_blob(blob: bytes, tenant_id: str, context_id: str, old_key: str, new_key: str, skip_unmatched: bool):
        try:
            with override_settings(OTP_ACTIVE_KEY_VERSION=1, OTP_ENCRYPTION_KEY=old_key, OTP_ENCRYPTION_KEYS={}):
                raw_val = decrypt_otp_code(blob, tenant_id, context_id)
            with override_settings(OTP_ACTIVE_KEY_VERSION=1, OTP_ENCRYPTION_KEY=new_key, OTP_ENCRYPTION_KEYS={}):
                return encrypt_otp_code(raw_val, tenant_id, context_id), "rotated"
        except Exception as old_exc:
            # Idempotent re-run safety: check whether already encrypted with --new-key
            try:
                with override_settings(OTP_ACTIVE_KEY_VERSION=1, OTP_ENCRYPTION_KEY=new_key, OTP_ENCRYPTION_KEYS={}):
                    decrypt_otp_code(blob, tenant_id, context_id)
                return None, "already_rotated"
            except Exception:
                if skip_unmatched:
                    return None, "skipped"
                raise CommandError(
                    f"Failed decrypting {context_id} (tenant {tenant_id}) under --old-key or --new-key: {old_exc}"
                ) from old_exc

    def handle(self, *args, **options):
        old_key = options["old_key"].strip()
        new_key = options["new_key"].strip()
        skip_unmatched = bool(options.get("skip_unmatched"))
        if not old_key or not new_key:
            raise CommandError("Both --old-key and --new-key are required.")
        if old_key == new_key:
            raise CommandError("--new-key must differ from --old-key.")

        rotated_keys = 0
        rotated_pwds = 0
        rotated_otps = 0
        already_rotated = 0
        skipped = 0

        with transaction.atomic():
            for api_key in ApiKey.objects.exclude(encrypted_raw_key__isnull=True):
                new_blob, state = self._rotate_blob(
                    bytes(api_key.encrypted_raw_key),
                    str(api_key.tenant_id),
                    f"apikey:{api_key.prefix}",
                    old_key,
                    new_key,
                    skip_unmatched,
                )
                if state == "rotated":
                    api_key.encrypted_raw_key = new_blob
                    api_key.save(update_fields=["encrypted_raw_key", "updated_at"])
                    rotated_keys += 1
                elif state == "already_rotated":
                    already_rotated += 1
                else:
                    skipped += 1

            for user in User.objects.filter(role=UserRole.CUSTOMER).exclude(encrypted_admin_password__isnull=True):
                new_blob, state = self._rotate_blob(
                    bytes(user.encrypted_admin_password),
                    str(user.id),
                    f"admin_pwd:{user.id}",
                    old_key,
                    new_key,
                    skip_unmatched,
                )
                if state == "rotated":
                    user.encrypted_admin_password = new_blob
                    user.save(update_fields=["encrypted_admin_password", "updated_at"])
                    rotated_pwds += 1
                elif state == "already_rotated":
                    already_rotated += 1
                else:
                    skipped += 1

            for otp_req in OtpRequest.objects.exclude(encrypted_otp_material__isnull=True):
                new_blob, state = self._rotate_blob(
                    bytes(otp_req.encrypted_otp_material),
                    str(otp_req.tenant_id),
                    str(otp_req.id),
                    old_key,
                    new_key,
                    skip_unmatched,
                )
                if state == "rotated":
                    otp_req.encrypted_otp_material = new_blob
                    otp_req.save(update_fields=["encrypted_otp_material", "updated_at"])
                    rotated_otps += 1
                elif state == "already_rotated":
                    already_rotated += 1
                else:
                    skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Encryption key rotation succeeded: api_keys={rotated_keys}, "
                f"customer_passwords={rotated_pwds}, otp_materials={rotated_otps}, "
                f"already_rotated={already_rotated}, skipped={skipped}"
            )
        )
