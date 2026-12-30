"""External STT adapters. No network call is made unless explicitly requested."""
from .stt import (
    CLOUD_PROVIDERS, STTError, configured_provider, default_provider,
    other_provider, transcribe_external,
)
