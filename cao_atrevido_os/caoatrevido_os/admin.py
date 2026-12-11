"""Admin-only terminal support for C_A OS.

The admin is Miguel's C_A Firebase account, identified by UID only
(an email can change; a UID cannot). The UID below is an identifier,
not a secret — the same value is named openly in
``site/firestore.rules`` (``adminUid()``) and in ``site/app.js``
(``ADMIN_UID``), because the Firestore rules must name it to enforce
admin-only premium writes.

The check in this module is client-side convenience only: it decides
whether the terminal shows admin commands. The real enforcement is
the Firestore rules, which refuse premium writes and reports reads
from anyone but the admin, even when the API is called directly.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# Miguel's C_A Firebase UID (the admin). Keep in sync with
# site/firestore.rules adminUid() and site/app.js ADMIN_UID — the
# security audit fails if the three disagree.
ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2"

PREMIUM_LEVELS = ("starter", "premium", "plus")
PREMIUM_LEVEL_LABELS = {
    "starter": "Premium Starter",
    "premium": "Premium",
    "plus": "Premium Plus",
}

# Reports shown by the admin terminals, newest first.
MAX_REPORTS = 20
MAX_REPORT_MESSAGE_SHOWN = 200


def is_admin_uid(uid: Optional[str]) -> bool:
    """True only for Miguel's C_A Firebase UID."""
    return isinstance(uid, str) and uid == ADMIN_UID


def is_valid_premium_uid(uid: Any) -> bool:
    """True for a UID that may name a premium document.

    A Firestore document id: 1–128 characters, letters, digits,
    hyphen or underscore only. Anything else is rejected before any
    read or write, so a UID can never smuggle a path or a command
    into a request.
    """
    if not isinstance(uid, str) or not 1 <= len(uid) <= 128:
        return False
    return all(char.isalnum() or char in "-_" for char in uid)


def premium_grant_fields(level: str, granted_by: str) -> Dict[str, Any]:
    """The Firestore REST fields for a premium grant.

    Exactly the four fields the draft rules validate
    (``validPremiumGrant``): level, active, grantedBy and grantedAt.
    """
    return {
        "level": {"stringValue": level},
        "active": {"booleanValue": True},
        "grantedBy": {"stringValue": granted_by},
        "grantedAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def _firestore_string(fields: Dict[str, Any], name: str) -> str:
    value = fields.get(name, {})
    if not isinstance(value, dict):
        return ""
    return (
        value.get("stringValue")
        or value.get("timestampValue")
        or ""
    )


def parse_premium_document(document: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Parse a premium/{uid} document into plain values, or None."""
    if not isinstance(document, dict):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    level = _firestore_string(fields, "level")
    if level not in PREMIUM_LEVELS:
        return None
    active = fields.get("active", {})
    granted_at = _firestore_string(fields, "grantedAt")
    return {
        "level": level,
        "active": bool(active.get("booleanValue", False))
        if isinstance(active, dict)
        else False,
        "grantedAt": granted_at,
    }


def parse_report_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse one runQuery report document into plain values.

    The document name is
    ``.../documents/users/{uid}/reports/{reportId}``; the reporting
    user's UID comes from that path, never from a field. Returns None
    for entries without a usable document.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/reports/" not in name:
        return None
    parts = name.split("/")
    try:
        users_index = parts.index("users")
        uid = parts[users_index + 1]
        report_id = parts[-1]
    except (ValueError, IndexError):
        return None
    if not uid or not report_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    created_at = _firestore_string(fields, "createdAt")
    return {
        "uid": uid,
        "reportId": report_id,
        "pageId": _firestore_string(fields, "pageId"),
        "email": _firestore_string(fields, "email"),
        "message": _firestore_string(fields, "message"),
        "createdAt": created_at,
    }


def _short_date(value: str) -> str:
    """Show an ISO timestamp as ``YYYY-MM-DD HH:MM`` when possible."""
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return value[:16]


def format_report(report: Dict[str, Any]) -> str:
    """One report as two terminal lines (message truncated)."""
    message = report.get("message", "")
    if len(message) > MAX_REPORT_MESSAGE_SHOWN:
        message = message[:MAX_REPORT_MESSAGE_SHOWN] + "…"
    header = (
        (report.get("pageId") or "—")
        + " · "
        + (report.get("email") or "—")
        + " · "
        + _short_date(report.get("createdAt", ""))
    )
    return header + "\n  " + message


def format_reports(reports: List[Dict[str, Any]]) -> str:
    """Reports newest first, one blank line between entries."""
    return "\n\n".join(format_report(report) for report in reports)
