"""Shared slowapi Limiter instance.

Extracted from ``app/main.py`` so individual routers can attach per-endpoint
``@limiter.limit(...)`` decorators without creating an import cycle.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address


# Default global cap is intentionally higher than per-endpoint caps; auth
# endpoints attach their own stricter limits via decorators.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["200/minute"],
    # SlowAPI otherwise auto-loads ".env" through Starlette's Config, which
    # can fail on Windows when comments contain non-ASCII bytes.
    config_filename="",
)
