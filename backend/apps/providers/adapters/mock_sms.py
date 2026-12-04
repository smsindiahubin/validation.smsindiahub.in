import uuid
from typing import Any, Dict, Optional

from apps.providers.adapters.base import (
    BaseProviderAdapter,
    ProviderOutcome,
    ProviderSubmissionResult,
)


class MockSmsProviderAdapter(BaseProviderAdapter):
    """
    Mock SMS Gateway adapter for testing, staging, and vertical slice execution.
    Features deterministic testing hooks:
    - Recipient ending with '0000' -> Definitive REJECTED (e.g. carrier routing failure)
    - Recipient ending with '9999' -> Gateway UNKNOWN (timeout/unreachable)
    - Normal recipients -> Definitive ACCEPTED
    """

    def submit_message(
        self,
        recipient: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProviderSubmissionResult:
        # 1. Simulate definitive provider rejection
        if recipient.endswith("0000"):
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                provider_reference_id=None,
                error_code="PROVIDER_CARRIER_REJECTED",
                error_message="Recipient mobile number rejected by operator DND filter.",
                raw_response_redacted={"status": "REJECTED", "mock_reason": "DND_FAIL"},
            )

        # 2. Simulate timeout / ambiguous state
        if recipient.endswith("9999"):
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                provider_reference_id=None,
                error_code="GATEWAY_HTTP_TIMEOUT",
                error_message="HTTP socket timeout while awaiting provider submission acknowledgment.",
                raw_response_redacted={"status": "TIMEOUT", "mock_reason": "SOCKET_TIMEOUT"},
            )

        # 3. Simulate normal successful acceptance
        mock_msg_id = f"mock_sms_{uuid.uuid4().hex[:12]}"
        return ProviderSubmissionResult(
            outcome=ProviderOutcome.ACCEPTED,
            provider_reference_id=mock_msg_id,
            raw_response_redacted={
                "status": "ACCEPTED",
                "message_id": mock_msg_id,
                "correlation_id": correlation_id,
                "segments": 1,
            },
        )
