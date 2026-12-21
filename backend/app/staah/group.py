"""List the properties one STAAH login can see, so a whole group is connected at once.

Best-effort: the exact "list properties" endpoint of the web app is confirmed on the first
real call. Parsing is tolerant and the caller reports the response shape (keys only) when it
finds nothing, so the mapping is fixed without guessing.
"""

from __future__ import annotations

import httpx

from .base import StaahAuthError, StaahError, integer, pick
from .web import skeleton

# The superadmin Properties page lists every property through admin/search/property-status
# (confirmed from the live web app, 21 Dec 2026); the rest are fallbacks.
LIST_PATHS = ["/admin/search/property-status", "/user/properties", "/properties", "/properties/list"]
MAX_KEYS = ("max_id", "maxId", "id", "property_max_id", "property_id")
NAME_KEYS = ("name", "property_name", "propertyName", "hotel_name")
PROPID_KEYS = ("propid", "propId", "encrypted_property_id", "encryptedPropertyId", "property_id", "propertyId")


def list_properties(base: str, token: str, pause: float = 0.6) -> tuple[list[dict], dict]:
    """Returns (properties, shape). Each property: {max_id, name, propid}."""
    auth = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    headers = {"Authorization": auth, "Accept": "application/json, text/plain, */*", "Content-Type": "application/json",
               "Origin": "https://v2.staah.net", "Referer": "https://v2.staah.net/", "X-Requested-With": "XMLHttpRequest"}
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
    data = j.get("data", j) if isinstance(j, dict) else j
    if isinstance(data, dict):
        data = data.get("properties") or data.get("items") or data.get("hotels") or list(data.values())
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
