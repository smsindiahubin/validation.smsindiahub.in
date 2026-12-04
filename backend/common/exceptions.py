from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied


class ApiException(APIException):
    """
    Base standard API exception adhering to the Validation.SMSIndiaHub Error Catalogue.
    """

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "VALIDATION_ERROR"
    default_detail = "An error occurred."
    retryable = False

    def __init__(self, message=None, code=None, status_code=None, details=None, retryable=False):
        if message:
            self.detail = message
        else:
            self.detail = self.default_detail
        if code:
            self.code = code
        else:
            self.code = self.default_code
        if status_code:
            self.status_code = status_code
        self.details = details or {}
        self.retryable = retryable


class AuthenticationRequiredException(ApiException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "AUTHENTICATION_REQUIRED"
    default_detail = (
        "API credentials are required. Provide an API key via the X-API-Key header or Authorization Bearer token."
    )


class InvalidApiKeyException(ApiException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "INVALID_API_KEY"
    default_detail = "The provided API key is invalid or unrecognized."


class ApiKeyRevokedException(ApiException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "API_KEY_REVOKED"
    default_detail = "The provided API key has been revoked. Please rotate your key."


class ApiKeyExpiredException(ApiException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "API_KEY_EXPIRED"
    default_detail = "The provided API key has expired. Please rotate your key."


class ApiKeyScopeDeniedException(PermissionDenied, ApiException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "API_KEY_SCOPE_DENIED"
    default_detail = "The API key lacks the required permission scope for this operation."


class IpNotAllowlistedException(PermissionDenied, ApiException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "IP_NOT_ALLOWLISTED"
    default_detail = "Request IP address is not allowlisted for this account."


class AccountInactiveException(PermissionDenied, ApiException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "ACCOUNT_INACTIVE"
    default_detail = "Your organization account is deactivated. Please contact SMSIndiaHub support."


class AccountSuspendedException(PermissionDenied, ApiException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "ACCOUNT_SUSPENDED"
    default_detail = "Your organization account is suspended. Please contact SMSIndiaHub billing."


class InsufficientBalanceException(ApiException):
    status_code = status.HTTP_402_PAYMENT_REQUIRED
    default_code = "INSUFFICIENT_BALANCE"
    default_detail = "Insufficient wallet balance to complete this operation. Please recharge your wallet."


class WalletLockedException(ApiException):
    status_code = status.HTTP_423_LOCKED
    default_code = "WALLET_LOCKED"
    default_detail = "Wallet is administratively locked or undergoing reconciliation."


class PriceNotConfiguredException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "PRICE_NOT_CONFIGURED"
    default_detail = "No active price configuration found for the requested channel and route."


class DuplicateTransactionException(ApiException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "DUPLICATE_TRANSACTION"
    default_detail = "A financial transaction with this reference and type has already been processed."


class InvalidTransactionStateException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "INVALID_TRANSACTION_STATE"
    default_detail = "Invalid financial transaction state transition."


class InvalidOtpException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "INVALID_OTP"
    default_detail = "The provided OTP code is incorrect."


class OtpExpiredException(ApiException):
    status_code = status.HTTP_410_GONE
    default_code = "OTP_EXPIRED"
    default_detail = "The OTP has expired. Please request a new code."


class OtpLockedException(ApiException):
    status_code = status.HTTP_423_LOCKED
    default_code = "OTP_LOCKED"
    default_detail = "Maximum verification attempts exceeded. This OTP is now locked."


class OtpAlreadyVerifiedException(ApiException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "OTP_ALREADY_VERIFIED"
    default_detail = "This OTP has already been verified and cannot be reused."


class OtpNotActiveException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "OTP_NOT_ACTIVE"
    default_detail = "This OTP is not currently in an active or verifiable state."


class RecipientCooldownException(ApiException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "RECIPIENT_COOLDOWN"
    default_detail = "Please wait before requesting another OTP to this recipient."


class IdempotencyConflictException(ApiException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "IDEMPOTENCY_CONFLICT"
    default_detail = "A request with this idempotency key has already been submitted."


class OtpRequestNotFoundException(ApiException):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "OTP_REQUEST_NOT_FOUND"
    default_detail = "No OTP request found matching the specified identifier."


class InvalidOtpStatusException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "INVALID_OTP_STATUS"
    default_detail = "The OTP is not in an eligible state for this operation."


class UnsupportedFallbackActionException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "UNSUPPORTED_FALLBACK_ACTION"
    default_detail = "Same-code OTP reuse is unsupported under the zero-plaintext HMAC security policy. Please specify otp_action='REGENERATE'."


class ValidationException(ApiException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "VALIDATION_ERROR"
    default_detail = "Input validation failed."


InsufficientWalletBalanceException = InsufficientBalanceException


def custom_exception_handler(exc, context):
    """
    Standardized DRF Exception Handler enforcing the public Error Catalogue envelope.
    """
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    request = context.get("request")
    request_id = getattr(request, "request_id", None) or "req_err"

    if isinstance(exc, ApiException):
        custom_data = {
            "status": "error",
            "data": None,
            "error": {
                "code": exc.code,
                "message": str(exc.detail),
                "details": exc.details,
                "retryable": exc.retryable,
                "request_id": request_id,
            },
        }
        if response is not None:
            response.data = custom_data
            response.status_code = exc.status_code
        else:
            from rest_framework.response import Response

            response = Response(custom_data, status=exc.status_code)
        return response

    if response is not None:
        # Standard DRF exceptions (validation error, 404, 405, etc.)
        code = "VALIDATION_ERROR"
        if response.status_code == 401:
            code = "AUTHENTICATION_REQUIRED"
        elif response.status_code == 403:
            code = "PERMISSION_DENIED"
        elif response.status_code == 404:
            code = "RESOURCE_NOT_FOUND"
        elif response.status_code == 405:
            code = "METHOD_NOT_ALLOWED"
        elif response.status_code == 429:
            code = "RATE_LIMIT_EXCEEDED"

        response.data = {
            "status": "error",
            "data": None,
            "error": {
                "code": code,
                "message": "Request could not be processed.",
                "details": response.data,
                "retryable": response.status_code in [429, 503],
                "request_id": request_id,
            },
        }

    return response
