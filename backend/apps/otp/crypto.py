import base64
import logging
import secrets
from typing import Dict, Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from common.exceptions import ValidationException

logger = logging.getLogger(__name__)

KEY_VERSION_1 = 0x01
SALT_V1 = b"SMSIndiaHub-OTP-AES256GCM-Salt-v1"


def get_active_key_version() -> int:
    """Returns the currently active key version for new encryptions."""
    return getattr(settings, "OTP_ACTIVE_KEY_VERSION", KEY_VERSION_1)


def get_key_ring() -> Dict[int, bytes]:
    """
    Returns the key ring mapping key version (int) -> raw key material (bytes).

    Sources:
    1. settings.OTP_ENCRYPTION_KEYS: dict of {version: key_material}
    2. settings.OTP_ENCRYPTION_KEY: single key assigned to KEY_VERSION_1

    Production Enforcement:
    In production (DEBUG=False), missing key configuration raises ImproperlyConfigured.
    Silent fallback to Django SECRET_KEY is strictly prevented.
    """
    key_ring: Dict[int, bytes] = {}

    configured_ring = getattr(settings, "OTP_ENCRYPTION_KEYS", None)
    if configured_ring is not None and isinstance(configured_ring, dict) and len(configured_ring) > 0:
        for ver, k in configured_ring.items():
            ver_int = int(ver)
            if isinstance(k, str):
                raw_bytes = bytes.fromhex(k) if len(k) == 64 else k.encode("utf-8")
            else:
                raw_bytes = bytes(k)
            key_ring[ver_int] = raw_bytes
    else:
        single_key = getattr(settings, "OTP_ENCRYPTION_KEY", None)
        if single_key:
            if isinstance(single_key, str):
                raw_bytes = bytes.fromhex(single_key) if len(single_key) == 64 else single_key.encode("utf-8")
            else:
                raw_bytes = bytes(single_key)
            key_ring[KEY_VERSION_1] = raw_bytes

    if not key_ring:
        if not getattr(settings, "DEBUG", False):
            raise ImproperlyConfigured(
                "CRITICAL SECURITY CONFIGURATION ERROR: OTP_ENCRYPTION_KEY or OTP_ENCRYPTION_KEYS "
                "must be explicitly defined in production (DEBUG=False). "
                "Silent fallback to Django SECRET_KEY is strictly disallowed under Master Engineering Rules."
            )
        # Development / test fallback only when DEBUG=True
        logger.warning(
            "OTP_ENCRYPTION_KEY is undefined; deriving from SECRET_KEY for local development/testing ONLY."
        )
        key_ring[KEY_VERSION_1] = settings.SECRET_KEY.encode("utf-8")

    return key_ring


def get_encryption_key(version: int = KEY_VERSION_1) -> bytes:
    """
    Derives a 256-bit AES-GCM Key Encryption Key (KEK) using HKDF-SHA256 for a given version.
    Supports key rotation: historical versions can be decrypted if present in the key ring.
    Fails closed if the version is not found in the key ring.
    """
    key_ring = get_key_ring()
    if version not in key_ring:
        raise ValidationException(
            f"Unsupported or retired OTP encryption key version {version}. "
            f"Active keys available for versions: {list(key_ring.keys())}."
        )

    raw_bytes = key_ring[version]
    if len(raw_bytes) == 32:
        return raw_bytes

    salt = SALT_V1 if version == KEY_VERSION_1 else f"SMSIndiaHub-OTP-AES256GCM-Salt-v{version}".encode("utf-8")

    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=f"OTP-Transient-Material-Encryption-v{version}".encode("utf-8"),
    )
    return hkdf.derive(raw_bytes)


def build_aad(tenant_id: str, request_id: str) -> bytes:
    """
    Constructs Authenticated Additional Data (AAD) cryptographically binding
    ciphertext to tenant_id, request_id, and designated purpose.
    """
    return f"tenant:{str(tenant_id)}|request:{str(request_id)}|purpose:OTP_REUSE".encode("utf-8")


def encrypt_otp_code(raw_otp: str, tenant_id: str, request_id: str) -> bytes:
    """
    Encrypts a raw OTP string using AES-256-GCM with Authenticated Additional Data (AAD).
    Payload format: [1 byte version] + [12 bytes nonce] + [ciphertext + 16 bytes tag]
    """
    if not raw_otp:
        raise ValueError("Cannot encrypt empty OTP.")

    active_version = get_active_key_version()
    key = get_encryption_key(active_version)
    aesgcm = AESGCM(key)
    nonce = secrets.token_bytes(12)  # 96-bit unique nonce per encryption
    aad = build_aad(tenant_id, request_id)

    plaintext = raw_otp.encode("utf-8")
    ciphertext_and_tag = aesgcm.encrypt(nonce, plaintext, aad)

    return bytes([active_version]) + nonce + ciphertext_and_tag


def decrypt_otp_code(encrypted_material: bytes, tenant_id: str, request_id: str) -> str:
    """
    Decrypts an AES-256-GCM encrypted OTP payload.
    Validates AAD against tenant_id and request_id.
    Fails closed if corrupted, expired, or tampered with.
    """
    if not encrypted_material or len(encrypted_material) < 1 + 12 + 16:
        raise ValidationException("Encrypted OTP material is missing, invalid, or truncated.")

    version = encrypted_material[0]
    nonce = encrypted_material[1:13]
    ciphertext_and_tag = encrypted_material[13:]

    key = get_encryption_key(version)
    aesgcm = AESGCM(key)
    aad = build_aad(tenant_id, request_id)

    try:
        decrypted_bytes = aesgcm.decrypt(nonce, ciphertext_and_tag, aad)
        return decrypted_bytes.decode("utf-8")
    except InvalidTag:
        logger.error(
            "AES-GCM authentication tag mismatch for OTP request %s on tenant %s. "
            "Cross-tenant replay, request tampering, or corrupted ciphertext detected.",
            request_id,
            tenant_id,
        )
        raise ValidationException("Cryptographic verification of recoverable OTP material failed.")
    except ValidationException:
        raise
    except Exception as exc:
        logger.error("Failed to decrypt OTP material for request %s: %s", request_id, str(exc))
        raise ValidationException("Failed to recover OTP code for reuse.")
