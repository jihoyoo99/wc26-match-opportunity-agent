"""Digest composer.

One LLM call writes a one-line reason per item from already-computed numbers
(which it must echo, not recompute). Deterministic template fallback so the
digest always sends.
"""

from app.digest.compose import (
    AnthropicDigestNarrator,
    DigestNarrator,
    compose_reasons,
)

__all__ = ["AnthropicDigestNarrator", "DigestNarrator", "compose_reasons"]
