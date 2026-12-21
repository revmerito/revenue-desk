"""Reading the expiry out of a pasted STAAH session token.

There is deliberately no login code here. STAAH Max's web login (admin/auth/login and
auth/login) requires a Google reCAPTCHA token bound to STAAH's own domain, so a login
driven from Revenue Desk's server is always rejected — the in-app email/password login
cannot work and is not attempted. The web path runs on a session a person pastes after
logging in on STAAH's own site (see app/staah/web.py); the Partner API (no OTP, no
captcha) is the production path. All we keep from a pasted token is its expiry.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone


def token_expiry(token: str | None) -> datetime | None:
    """Expiry written inside the STAAH session token (a JWT), read without verifying it."""
    try:
        part = str(token).split()[-1].split(".")[1]
        exp = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["exp"]
        return datetime.fromtimestamp(float(exp), timezone.utc).replace(tzinfo=None)
    except Exception:
        return None
