from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class ProviderOutcome(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ProviderSubmissionResult:
    outcome: ProviderOutcome
    provider_reference_id: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    raw_response_redacted: Dict[str, Any] = field(default_factory=dict)


class BaseProviderAdapter(ABC):
    """
    Provider-neutral delivery adapter interface.
    Decouples platform core from individual telecom gateway specifications.
    """

    @abstractmethod
    def submit_message(
        self,
        recipient: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProviderSubmissionResult:
        """
        Submits message to provider and returns normalized submission result.
        """
        raise NotImplementedError
