"""Self-service address change: the example application governed by INT-0001.

The code is deliberately small. It exists so that the steering loop has real work to
judge: real tests, real evidence and a real outcome to read.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

POSTCODE = re.compile(r"^([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})$")
REQUIRED_FIELDS = ("line1", "town", "postcode")


@dataclass(frozen=True)
class Session:
    customer_id: str
    verified: bool


def normalise_postcode(raw: str) -> str:
    """Return a UK postcode in its standard form, or raise ValueError."""
    match = POSTCODE.match(raw.strip().upper())
    if not match:
        raise ValueError("not a valid UK postcode")
    return f"{match.group(1)} {match.group(2)}"


def _pseudonym(customer_id: str) -> str:
    return hashlib.sha256(customer_id.encode()).hexdigest()[:12]


def change_address(profile: dict, session: Session, new_address: dict, audit: list) -> dict:
    """Change a customer's address and record the event without recording the data.

    The audit entry names the fields that changed and a pseudonym for the customer.
    It never holds an address value or the customer's identifier.
    """
    if not session.verified:
        raise PermissionError("the session is not verified")
    for field in REQUIRED_FIELDS:
        if not str(new_address.get(field, "")).strip():
            raise ValueError(f"{field} is required")

    updated_address = dict(new_address)
    updated_address["postcode"] = normalise_postcode(new_address["postcode"])

    old_address = profile.get("address", {})
    changed = sorted(k for k in updated_address if updated_address[k] != old_address.get(k))
    audit.append({"event": "address_changed", "customer": _pseudonym(session.customer_id), "fields": changed})
    return {**profile, "address": updated_address}


def offer_route(session: Session, requests: list) -> dict:
    """Say how this person can finish the change, and never leave them at a dead end.

    A verified session continues online. One that fails the checks is offered an
    assisted route and a callback request is queued, so the checks protect the account
    without locking the customer out.
    """
    if session.verified:
        return {"route": "self_service"}
    requests.append({"customer": _pseudonym(session.customer_id), "reason": "verification_failed", "callback_within_hours": 4})
    return {"route": "assisted", "callback_within_hours": 4}


def redirect_pending(pending: list[dict], address: dict) -> list[dict]:
    """Send anything already due for dispatch to the new address, so post stops going to the old one."""
    return [{**item, "address": dict(address)} if item.get("status") == "due" else dict(item) for item in pending]
