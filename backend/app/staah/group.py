"""List the properties one pasted STAAH login can see, so a whole group is connected at once.

Read only. Parsing stays tolerant and reports the response shape (keys only) when it finds
nothing, so the mapping is fixed from one real reply instead of by guessing.

Confirmed from the STAAH Max web bundle (21 Dec 2026):
- The superadmin Properties page calls `admin/search/property-status` (POST, superadmin
  token, base https://max-api.staah.net/api). In the bundle this reply is a list of
  `data.data.items[]`, each `{id, name}`; richer property rows (with PMS/RMS) come from
  `admin/user/properties/overview`. Neither reply carries the per-property **encrypted
  propid** — that header (`oauth.encryptPropertyId`) is established only when a property is
  "opened", so Discover can fill a hotel's name and id but its propid is still pasted per
  hotel (Property tab) or captured from one logged-in request.
- "Open property" (`admin/auth/redirect-max-url`, and `properties/{id}/redirect-url`) returns
  `{data:{redirect_url}}` — a browser URL the app opens in a new tab to start the property
  session. It does not hand back a server-usable token/propid (see open_property below).
"""

from __future__ import annotations

import httpx

from .base import StaahAuthError, StaahError, integer, pick
from .web import skeleton

# admin/search/property-status is confirmed first; the rest are tolerant fallbacks.
LIST_PATHS = ["/admin/search/property-status", "/user/properties", "/properties", "/properties/list"]
MAX_KEYS = ("max_id", "maxId", "id", "property_max_id", "property_id")
NAME_KEYS = ("name", "property_name", "propertyName", "hotel_name")
PROPID_KEYS = ("propid", "propId", "encrypted_property_id", "encryptedPropertyId", "property_id", "propertyId")


def _headers(token: str) -> dict:
    auth = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    return {"Authorization": auth, "Accept": "application/json, text/plain, */*", "Content-Type": "application/json",
            "Origin": "https://v2.staah.net", "Referer": "https://v2.staah.net/", "X-Requested-With": "XMLHttpRequest"}


def list_properties(base: str, token: str, pause: float = 0.6) -> tuple[list[dict], dict]:
    """Returns (properties, shape). Each property: {max_id, name, propid}."""
    headers = _headers(token)
    # admin/search/property-status takes a filter; send a permissive one (all statuses, first page)
    bodies = {"/admin/search/property-status": {"status": "", "search": "", "region": "", "page": 1, "limit": 500}}
    last_shape: dict = {}
    with httpx.Client(timeout=40) as http:
        for path in LIST_PATHS:
            try:
                r = http.post(f"{base.rstrip('/')}{path}", json=bodies.get(path, {}), headers=headers)
                if r.status_code == 405:
                    r = http.get(f"{base.rstrip('/')}{path}", headers=headers)
            except httpx.HTTPError:
                continue
            if r.status_code in (401, 403):
                raise StaahAuthError("STAAH rejected the group token (expired or not allowed to list properties).")
            if r.status_code >= 400:
                continue
            try:
                j = r.json()
            except ValueError:
                continue
            rows = _parse(j)
            if rows:
                return rows, skeleton(j)
            last_shape = skeleton(j)
    raise StaahError(f"Could not find the property list from STAAH. Response shape: {last_shape or 'no endpoint answered'}")


def _parse(j) -> list[dict]:
    data = j
    # Unwrap nested {data:{data:{items:[...]}}} (the confirmed property-status shape) and the common variants.
    for _ in range(3):
        if isinstance(data, dict):
            nxt = data.get("items") or data.get("properties") or data.get("hotels")
            if isinstance(nxt, list):
                data = nxt
                break
            if "data" in data and isinstance(data["data"], (dict, list)):
                data = data["data"]
                continue
            data = list(data.values())
        break
    out = []
    for it in data if isinstance(data, list) else []:
        if not isinstance(it, dict):
            continue
        mx = pick(it, *MAX_KEYS)
        if mx is None:
            continue
        out.append({"max_id": str(integer(mx) or mx), "name": str(pick(it, *NAME_KEYS, default=f"Property {mx}")),
                    "propid": (str(pick(it, *PROPID_KEYS)) if pick(it, *PROPID_KEYS) else None)})
    return out


def open_property(base: str, token: str, property_id: str, pause: float = 0.6) -> tuple[str | None, dict]:
    """POST admin/auth/redirect-max-url for one property and return (redirect_url, shape).

    Confirmed shape: body `{"propertyId": <id>}` (the app also uses
    `properties/{id}/redirect-url` with `{"group_id": ...}`), reply `{data:{redirect_url}}`.

    IMPORTANT — NOT a server token source. The reply is a browser URL that STAAH opens in a
    new tab; opening it in a logged-in browser establishes the property session (it sets
    `oauth.token`, `oauth.propertyKey` and the encrypted `propid` in the web app's state).
    A server never receives those values from this call, so one pasted superadmin session
    CANNOT be turned into a per-property passthrough credential server-side here. The web
    bundle confirms `legacy/passthrough` needs the per-property `token` + `propertyKey` +
    `propid` and refuses a superadmin token. Therefore the working web path stays: paste a
    session captured from a logged-in property (token shared, propid per hotel). This helper
    is kept so a real reply can be inspected; it is deliberately not wired into client_for.

    TODO(before using as a token source): confirm with one real superadmin session whether
    redirect-max-url (or a related endpoint) can ever return a property token/propid as JSON
    rather than only a browser redirect_url. If it cannot, drop this helper. Do not guess."""
    with httpx.Client(timeout=40) as http:
        try:
            r = http.post(f"{base.rstrip('/')}/admin/auth/redirect-max-url", json={"propertyId": property_id}, headers=_headers(token))
        except httpx.HTTPError as e:
            raise StaahError(f"STAAH did not answer the open-property call: {e.__class__.__name__}") from e
    if r.status_code in (401, 403):
        raise StaahAuthError("STAAH rejected the token for open-property (expired or not a superadmin login).")
    if r.status_code >= 400:
        raise StaahError(f"STAAH returned {r.status_code} for redirect-max-url")
    try:
        j = r.json()
    except ValueError as e:
        raise StaahError("STAAH sent a non-JSON answer for redirect-max-url") from e
    data = j.get("data", j) if isinstance(j, dict) else {}
    url = pick(data, "redirect_url", "redirectUrl", "url")
    return (str(url) if url else None), skeleton(j)
