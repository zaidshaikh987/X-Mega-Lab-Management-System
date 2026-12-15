"""Pluggable SMS transport adapter supporting sandbox and webhook backends."""

import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

logger = logging.getLogger(__name__)


def send_sms(mobile: str, message: str) -> bool:
    """Deliver an SMS using configured backend, raising OSError on gateway failure."""
    backend = getattr(settings, "SMS_BACKEND", "sandbox")
    webhook_url = getattr(settings, "SMS_WEBHOOK_URL", "")
    if backend == "sandbox" or not webhook_url:
        logger.info("Sandbox SMS queued mobile_tail=%s", mobile[-4:] if mobile else "none")
        return True

    payload = json.dumps({"to": mobile, "message": message}).encode("utf-8")
    req = Request(
        webhook_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=5) as resp:  # noqa: S310
            return 200 <= resp.status < 300
    except (HTTPError, URLError, TimeoutError) as exc:
        raise OSError("SMS gateway request failed.") from exc
