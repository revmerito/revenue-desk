"""STAAH Max web login, driven from Revenue Desk's own Connect form.

The team types their STAAH property id, username and password into Revenue Desk; we
forward them to STAAH's own login endpoints and keep only the session token that comes
back (the password is never stored). This only obtains a token — read only.

The exact field names of auth/login / auth/verify/otp are confirmed against the first
real login: parsing is deliberately tolerant, and when the token cannot be found the
caller reports STAAH's response shape (keys only, never values) so the mapping is fixed
in one pass instead of by repeated login attempts.

Note: STAAH's login screen loads Google reCAPTCHA. If the API enforces a captcha token,
a login from outside STAAH's own site is rejected; that is a wall we do not work around,
and the Partner API (no OTP, no captcha) is the path for it.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone

import httpx

from .base import StaahAuthError, StaahError, pick

# keys we look for in a login / OTP response
TOKEN_KEYS = ("token", "access_token", "accessToken", "authToken", "jwt")
OTP_TOKEN_KEYS = ("otp_token", "otpToken", "otp-token")
PROPID_KEYS = ("propid", "propId", "property_id", "propertyId", "encrypted_property_id")
PAK_KEYS = ("propertyAuthKey", "property_auth_key", "propertyauthkey")


class StaahWebAuth:
    def __init__(self, base: str, pause: float = 0.6, http: httpx.Client | None = None):
        self.base = base.rstrip("/")
        self.http = http or httpx.Client(timeout=40)
        self.headers = {"Accept": "application/json, text/plain, */*", "Content-Type": "application/json",
                        "Origin": "https://v2.staah.net", "Referer": "https://v2.staah.net/", "X-Requested-With": "XMLHttpRequest"}

    def close(self):
        self.http.close()

    def _post(self, path: str, body: dict, otp_token: str | None, captcha: str | None) -> httpx.Response:
        h = dict(self.headers)
        if otp_token:
            h["otp-token"] = otp_token
        if captcha:
            body = {**body, "recaptcha": captcha, "g-recaptcha-response": captcha, "captcha": captcha}
        try:
            return self.http.post(f"{self.base}{path}", json=body, headers=h)
        except httpx.HTTPError as e:
            raise StaahError(f"STAAH did not answer: {e.__class__.__name__}") from e

    # ------------------------------------------------------------------ step 1: username + password
    def login(self, property_id: str, username: str, password: str, captcha: str | None = None, admin: bool = True) -> dict:
        # A group / superadmin login (sees every property) uses the admin/* endpoints, confirmed from
        # the superadmin Properties page. A single-property login would use auth/* instead.
        base = "/admin/auth" if admin else "/auth"
        body = {"username": username, "email": username, "password": password}
        if not admin:
            body |= {"property_id": property_id, "propertyId": property_id, "propid": property_id}
        r = self._post(f"{base}/login", body, None, captcha)
        return self._read(r, step="login")

    # ------------------------------------------------------------------ step 2: OTP
    def verify_otp(self, otp: str, otp_token: str, admin: bool = True) -> dict:
        base = "/admin/auth" if admin else "/auth"
        r = self._post(f"{base}/verify/otp", {"otp": otp, "otp_code": otp, "code": otp}, otp_token, None)
        return self._read(r, step="otp")

    def resend_otp(self, otp_token: str, admin: bool = True) -> None:
        base = "/admin/auth" if admin else "/auth"
        self._post(f"{base}/resend/otp", {}, otp_token, None)

    # ------------------------------------------------------------------ response reading
    def _read(self, r: httpx.Response, step: str) -> dict:
        if r.status_code in (401, 403):
            raise StaahAuthError("STAAH rejected the login (wrong property id, username or password).")
        if r.status_code == 422 and _looks_like_captcha(r):
            raise StaahAuthError("STAAH asked for its reCAPTCHA. A login from outside STAAH's own site cannot pass it; "
                                 "use the Partner API instead.")
        try:
            j = r.json()
        except ValueError:
            raise StaahError(f"STAAH sent a non-JSON answer to {step} ({r.status_code}).")
        data = j.get("data", j) if isinstance(j, dict) else {}
        token = pick(data, *TOKEN_KEYS) or pick(j, *TOKEN_KEYS)
        otp_tok = pick(data, *OTP_TOKEN_KEYS) or pick(j, *OTP_TOKEN_KEYS) or (r.headers.get("otp-token"))
        out = {"token": token, "otp_token": otp_tok,
               "propid": pick(data, *PROPID_KEYS) or pick(j, *PROPID_KEYS),
               "property_auth_key": pick(data, *PAK_KEYS) or pick(j, *PAK_KEYS),
               # whether STAAH is now asking for an OTP
               "otp_required": bool(otp_tok) and not token,
               "status": r.status_code,
               # keys only, no values — so a wrong mapping is fixed without another login
               "shape": _shape(j)}
        if step == "login" and not token and not otp_tok:
            raise StaahError("STAAH accepted the request but Revenue Desk could not find a token or an OTP step in the "
                             f"answer. Response keys: {out['shape']}")
        if step == "otp" and not token:
            raise StaahError(f"STAAH did not return a session token after the OTP. Response keys: {out['shape']}")
        return out


def _looks_like_captcha(r: httpx.Response) -> bool:
    return "captcha" in r.text.lower()


def _shape(v, depth: int = 0):
    if depth > 3:
        return "…"
    if isinstance(v, dict):
        return {k: _shape(val, depth + 1) for k, val in list(v.items())[:30]}
    if isinstance(v, list):
        return [_shape(v[0], depth + 1)] if v else []
    return type(v).__name__


def token_expiry(token: str | None) -> datetime | None:
    """Expiry written inside the STAAH session token (a JWT), read without verifying it."""
    try:
        part = str(token).split()[-1].split(".")[1]
        exp = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["exp"]
        return datetime.fromtimestamp(float(exp), timezone.utc).replace(tzinfo=None)
    except Exception:
        return None
