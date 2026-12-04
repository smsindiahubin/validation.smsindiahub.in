from typing import Any, Optional

from apps.pricing.models import ChannelType
from apps.providers.adapters.base import BaseProviderAdapter
from apps.providers.adapters.email_provider import EmailProviderAdapter
from apps.providers.adapters.mock_sms import MockSmsProviderAdapter
from apps.providers.adapters.smsindiahub_live import SmsIndiaHubLiveAdapter
from apps.providers.adapters.voice_provider import VoiceProviderAdapter
from apps.providers.adapters.whatsapp_provider import WhatsAppProviderAdapter


class ProviderFactory:
    """
    Decouples core business processes from provider implementations.
    Resolves the appropriate adapter based on channel and routing policy.
    """

    @classmethod
    def get_adapter(
        cls,
        channel: str,
        provider_name: Optional[str] = None,
        use_mock: bool = False,
        tenant: Optional[Any] = None,
    ) -> BaseProviderAdapter:
        channel_upper = channel.upper()

        if channel_upper == ChannelType.SMS:
            if use_mock or provider_name == "MOCK_SMS":
                return MockSmsProviderAdapter()
            return SmsIndiaHubLiveAdapter(tenant=tenant)

        elif channel_upper == ChannelType.EMAIL:
            return EmailProviderAdapter(tenant=tenant)

        elif channel_upper == ChannelType.WHATSAPP:
            return WhatsAppProviderAdapter(tenant=tenant)

        elif channel_upper == ChannelType.VOICE:
            return VoiceProviderAdapter(tenant=tenant)

        # Fallback to Mock SMS if unknown
        return MockSmsProviderAdapter()
