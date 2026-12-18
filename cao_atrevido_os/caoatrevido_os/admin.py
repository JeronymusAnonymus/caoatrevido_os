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

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

from .app_store import STORE_APP_BY_ID, is_valid_app_id
from .themes import (
    DEFAULT_ACCENT_KEY,
    ansi_fg_for_hex,
    is_valid_accent_key,
    palette_hex,
)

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

# Every premium tier, including free. The order is the rank: a higher
# tier includes everything below it. The site (site/premium.js) has
# the same order — a test fails if the two ever disagree.
TIERS = ("free", "starter", "premium", "plus")
TIER_RANK = {"free": 0, "starter": 1, "premium": 2, "plus": 3}
# Tiers that unlock the accent colors and the exclusive game.
PREMIUM_TIERS = ("premium", "plus")


def compute_premium_tier(
    *,
    is_admin: bool = False,
    grant: Optional[Dict[str, Any]] = None,
    verified_links: int = 0,
) -> str:
    """The premium tier for a signed-in user, from the same rules the
    site uses (``site/premium.js``: ``computeTier``) and the Firestore
    rules enforce for the profile (``computedTier()``).

    Plus: the admin UID, or an active grant of type "plus". Premium:
    an active grant of type "premium", or 2 verified linked accounts
    (USC + Pixlet). Starter: an active grant of type "starter", or 1
    verified linked account. Anything else is free.

    An active Pixlet premium (``premiumUntil``) does NOT count: it is
    a Pixlet perk, not a C_A one, and the OS cannot read it — the tier
    must be computable the same way everywhere.
    """
    if is_admin:
        return "plus"
    if isinstance(grant, dict) and grant.get("active"):
        level = grant.get("level")
        if level == "plus":
            return "plus"
        if level == "premium":
            return "premium"
    try:
        verified = int(verified_links)
    except (TypeError, ValueError):
        verified = 0
    if verified >= 2:
        return "premium"
    if isinstance(grant, dict) and grant.get("active"):
        if grant.get("level") == "starter":
            return "starter"
    if verified == 1:
        return "starter"
    return "free"


# A user profile (users/{uid}/profile/main): the display name, bio
# and accent color shown to other users, the tier the writer had
# when they wrote it — the rules check it matches the real tier, so
# nobody can write themselves a fake premium tier — and the @nick
# ("" until claimed). The document lives at profile/main: the old
# users/{uid}/profile path has an odd number of segments, never
# named a document, and profile saves always failed.
PROFILE_DISPLAY_NAME_MIN = 1
PROFILE_DISPLAY_NAME_MAX = 30
PROFILE_BIO_MAX = 200
PROFILE_FIELDS = (
    "displayName",
    "bio",
    "accentColor",
    "tier",
    "nick",
    "minecraftName",
    "listed",
)
MINECRAFT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,16}$")

# The @nick people search by instead of UID (friend requests, the
# admin terminal, chat). The registry document id IS the nick
# (nicks/{nick}), so the format is a document-id format: lowercase
# letters, digits and underscores, 3-20 characters. The same
# pattern is enforced by site/firestore.rules (validProfile and
# the nicks match) and mirrored in site/premium.js — a test fails
# if they ever disagree.
NICK_MIN = 3
NICK_MAX = 20
NICK_PATTERN = re.compile(r"^[a-z0-9_]{3,20}$")


def is_valid_nick(nick: Any) -> bool:
    """True for a nick the registry accepts (without the @)."""
    return isinstance(nick, str) and NICK_PATTERN.match(nick) is not None


def sanitize_nick_base(text: str) -> str:
    """A nick-shaped base generated from a display name or email.

    The site assigns the @nick ("dado pelo site"), so every
    surface generates it the same way: lowercase, accents
    stripped, anything outside [a-z0-9_] becomes an underscore,
    repeated/edge underscores collapsed, capped at NICK_MAX and
    padded with underscores when shorter than NICK_MIN. An empty
    or unusable input falls back to "utilizador".
    """
    decomposed = unicodedata.normalize("NFKD", text or "")
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-z0-9_]+", "_", ascii_text.lower())
    base = re.sub(r"_+", "_", base).strip("_")
    base = base[:NICK_MAX].strip("_")
    if not base:
        base = "utilizador"
    while len(base) < NICK_MIN:
        base += "_"
    return base


def nick_candidates(base: str) -> Iterator[str]:
    """Nick candidates to try claiming, uniquified with a suffix.

    The base first, then base2, base3, ... — the suffix replaces
    trailing characters when needed so every candidate stays
    within NICK_MAX and matches the nick format.
    """
    yield base
    number = 2
    while True:
        suffix = str(number)
        yield base[: NICK_MAX - len(suffix)].rstrip("_") + suffix
        number += 1


def nick_fields(uid: str) -> Dict[str, Any]:
    """The Firestore REST fields for one nick claim.

    Exactly the two fields the rules validate
    (``validNickClaim``): the claimer's UID and the claim time.
    The nick itself is the document id, never a field.
    """
    return {
        "uid": {"stringValue": uid},
        "createdAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def parse_nick_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse a nicks/{nick} document into plain values, or None.

    The nick comes from the document name (``.../nicks/{nick}``),
    never from a field. Returns None for documents without a
    usable owner UID.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/nicks/" not in name:
        return None
    nick = name.rsplit("/nicks/", 1)[-1].strip()
    if not is_valid_nick(nick):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    uid = _firestore_string(fields, "uid")
    if not is_valid_premium_uid(uid):
        return None
    return {"nick": nick, "uid": uid}

# Reports shown by the admin terminals, newest first.
MAX_REPORTS = 20
MAX_REPORT_MESSAGE_SHOWN = 200

# Access-log entries shown by the admin terminals, newest first.
MAX_ACCESS_LOG = 20
# Sign-in methods recorded in the access log. "password+approval"
# is used when login-approval 2FA (feature 4) was required.
ACCESS_LOG_METHODS = ("password", "password+approval")

# Why a Firebase sign-in failed, as recorded in the local
# failed-login log (storage.failed_logins). The password itself is
# never recorded — only the reason category.
FAILED_LOGIN_REASONS = {
    "wrong_password": "palavra-passe errada",
    "locked_out": "bloqueado após demasiadas tentativas",
    "network": "falha de ligação",
    # Login approval (feature 4): the password was right, so these
    # never count towards the 5-failed-login lockout.
    "approval_denied": "aprovação recusada",
    "approval_expired": "aprovação expirou",
}


def access_log_fields(device_id: str, method: str) -> Dict[str, Any]:
    """The Firestore REST fields for one access-log entry.

    Exactly the four fields the draft rules validate
    (``validAccessLog``): createdAt, deviceId, method and result.
    No passwords, tokens or codes are ever written here.
    """
    return {
        "createdAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
        "deviceId": {"stringValue": device_id},
        "method": {"stringValue": method},
        "result": {"stringValue": "ok"},
    }


def parse_access_log_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse one access-log document into plain values.

    The document name is
    ``.../documents/users/{uid}/accessLog/{entryId}``; the user UID
    comes from that path, never from a field. Returns None for
    entries without a usable document.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/accessLog/" not in name:
        return None
    parts = name.split("/")
    try:
        users_index = parts.index("users")
        uid = parts[users_index + 1]
        entry_id = parts[-1]
    except (ValueError, IndexError):
        return None
    if not uid or not entry_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    method = _firestore_string(fields, "method")
    if method not in ACCESS_LOG_METHODS:
        return None
    return {
        "uid": uid,
        "entryId": entry_id,
        "deviceId": _firestore_string(fields, "deviceId"),
        "method": method,
        "result": _firestore_string(fields, "result"),
        "createdAt": _firestore_string(fields, "createdAt"),
    }


def format_access_log_entry(entry: Dict[str, Any]) -> str:
    """One access-log entry as a single terminal line."""
    device = entry.get("deviceId") or "—"
    if len(device) > 12:
        device = device[:12] + "…"
    return (
        _short_date(entry.get("createdAt", ""))
        + " · "
        + device
        + " · "
        + (entry.get("method") or "—")
        + " · "
        + (entry.get("result") or "—")
    )


def format_access_log(entries: List[Dict[str, Any]]) -> str:
    """Access-log entries newest first, one per line."""
    return "\n".join(format_access_log_entry(entry) for entry in entries)


# Login approval (feature 4): the OS creates one pending request
# per sign-in when the user turned login approval on, and the site
# approves or denies it. The request id is Firestore's random
# auto-id, so it is unguessable.
APPROVAL_STATUSES = ("pending", "approved", "denied")
APPROVAL_SOURCES = ("os", "site", "unlock")

# Sign-in modes in users/{uid}/settings/security. Firebase
# email/password still mints every fresh session: approval alone
# cannot create one without a trusted token server. In
# "approval-only" mode a trusted device resumes/unlocks by
# approval; a new or untrusted device proves the password once
# and is approved before it becomes trusted. The legacy
# loginApproval bool stays in the document (false only for
# password mode) so older clients keep enforcing approval.
AUTH_MODES = ("password", "password-approval", "approval-only")


def normalize_auth_mode(setting: Any) -> str:
    """A supported sign-in mode from a setting dict or raw value."""
    if isinstance(setting, str):
        return setting if setting in AUTH_MODES else "password"
    data = setting if isinstance(setting, dict) else {}
    mode = data.get("authMode")
    if mode in AUTH_MODES:
        return str(mode)
    return "password-approval" if data.get("loginApproval") is True else "password"


def auth_mode_login_approval(mode: Any) -> bool:
    """The legacy loginApproval bool for a sign-in mode."""
    return normalize_auth_mode(mode) != "password"


def auth_mode_needs_approval(mode: Any, trusted: bool) -> bool:
    """Whether this device must wait for approval at sign-in."""
    normalized = normalize_auth_mode(mode)
    if normalized == "password":
        return False
    return not (normalized == "approval-only" and trusted)


def login_approval_fields(
    device_id: str, device_name: str, source: str = "os"
) -> Dict[str, Any]:
    """The Firestore REST fields for a pending approval request.

    Exactly the fields the rules validate
    (``validLoginApproval``): deviceId, deviceName, createdAt,
    status ("pending") and source ("os", "site" for an untrusted
    browser, or "unlock" for a trusted device resuming a locked
    session). No passwords, tokens or codes are ever written here.
    """
    return {
        "deviceId": {"stringValue": device_id},
        "deviceName": {"stringValue": device_name},
        "source": {
            "stringValue": source if source in APPROVAL_SOURCES else "os"
        },
        "createdAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
        "status": {"stringValue": "pending"},
    }


def parse_login_approval_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse one login-approval document into plain values.

    The document name is
    ``.../documents/users/{uid}/loginApprovals/{requestId}``; the
    user UID and the request id come from that path, never from a
    field. Returns None for entries without a usable document.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/loginApprovals/" not in name:
        return None
    parts = name.split("/")
    try:
        users_index = parts.index("users")
        uid = parts[users_index + 1]
        request_id = parts[-1]
    except (ValueError, IndexError):
        return None
    if not uid or not request_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    status = _firestore_string(fields, "status")
    if status not in APPROVAL_STATUSES:
        return None
    return {
        "uid": uid,
        "requestId": request_id,
        "deviceId": _firestore_string(fields, "deviceId"),
        "deviceName": _firestore_string(fields, "deviceName"),
        # Requests from an older OS carry no source; they are OS.
        "source": (
            _firestore_string(fields, "source")
            if _firestore_string(fields, "source") in APPROVAL_SOURCES
            else "os"
        ),
        "status": status,
        "createdAt": _firestore_string(fields, "createdAt"),
        "decidedAt": _firestore_string(fields, "decidedAt"),
    }


# Security alerts: when a revoked device tries to sign in (or a
# running session is ended by a revocation), the OS records one
# alert in the owner's own area and pushes it to their phone.
# Exactly what happened and which device — never an IP address,
# never a credential. The owner reads and dismisses (deletes)
# their own alerts in the app/site Shield tab; nobody else, not
# even the admin, may read them.
SECURITY_ALERT_TYPES = (
    "revoked_device_login",
    "revoked_device_session_ended",
    # Written by the site (web devices): a new browser signed
    # in, or a revoked browser tried to.
    "site_login_new_device",
    "revoked_web_device_login",
)


def security_alert_fields(
    alert_type: str, device_id: str, device_name: str
) -> Dict[str, Any]:
    """The Firestore REST fields for one security alert.

    Exactly the four fields the rules validate
    (``validSecurityAlert``): type, deviceId, deviceName and
    createdAt.
    """
    if alert_type not in SECURITY_ALERT_TYPES:
        raise ValueError("Tipo de alerta de segurança desconhecido.")
    return {
        "type": {"stringValue": alert_type},
        "deviceId": {"stringValue": device_id},
        "deviceName": {"stringValue": device_name},
        "createdAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def parse_security_alert_document(
    document: Any,
) -> Optional[Dict[str, Any]]:
    """Parse one securityAlerts/{id} document, or None.

    The OS poller reads these to push entry warnings the site
    recorded (browser push-send can be refused by CORS, so the
    alert document is the reliable record and the running OS
    is the fallback sender). Malformed entries are skipped.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/securityAlerts/" not in name:
        return None
    parts = name.split("/")
    try:
        users_index = parts.index("users")
        uid = parts[users_index + 1]
        alert_id = parts[-1]
    except (ValueError, IndexError):
        return None
    fields = document.get("fields", {})
    if not uid or not alert_id or not isinstance(fields, dict):
        return None
    alert_type = _firestore_string(fields, "type")
    if alert_type not in SECURITY_ALERT_TYPES:
        return None
    return {
        "uid": uid,
        "alertId": alert_id,
        "type": alert_type,
        "deviceId": _firestore_string(fields, "deviceId"),
        "deviceName": _firestore_string(fields, "deviceName"),
        "createdAt": _firestore_string(fields, "createdAt"),
    }


# Friend/message notifications: a sender cannot push straight
# to a recipient (the push subscription and per-user VAPID
# private key live in the recipient's owner-only settings/push
# document), so the sender leaves one entry in the recipient's
# inbox (users/{uid}/notifications/{type_fromUid}) and the
# recipient's own app/OS delivers it. The deterministic id
# keeps one pending entry per sender and type; a repeat
# overwrites it. The owner may add notifiedAt once their
# app/OS has rung the phone, so the two never ring twice.
NOTIFICATION_TYPES = ("friend_request", "message", "group_message", "autobuild")
MAX_NOTIFICATION_PREVIEW = 80
MAX_NOTIFICATIONS = 50
MAX_GROUP_NAME = 40
GROUP_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def notification_id(
    notification_type: str,
    from_uid: str,
    group_id: str = "",
) -> str:
    """The deterministic inbox id for one sender/type or group."""
    if notification_type not in NOTIFICATION_TYPES:
        raise ValueError("Tipo de notificação desconhecido.")
    if not is_valid_premium_uid(from_uid):
        raise ValueError("notification sender must be a valid Firebase UID")
    if notification_type == "group_message":
        if not GROUP_ID_PATTERN.match(group_id or ""):
            raise ValueError("group notification needs a valid group id")
        return "group_message_" + group_id
    return notification_type + "_" + from_uid


def notification_fields(
    notification_type: str,
    from_uid: str,
    from_nick: str = "",
    preview: str = "",
    group_id: str = "",
    group_name: str = "",
) -> Dict[str, Any]:
    """The Firestore REST fields for one inbox notification.

    Friend requests and DMs keep the old five fields;
    group_message adds groupId and groupName (Batch A), the
    exact shapes ``validNotification`` validates. Writing the
    base fields over an existing entry clears notifiedAt, so a
    repeat rings anew.
    """
    notification_id(notification_type, from_uid, group_id)
    nick = from_nick if is_valid_nick(from_nick) else ""
    text = preview if isinstance(preview, str) else ""
    if notification_type == "friend_request":
        text = ""
    else:
        text = text.strip()[:MAX_NOTIFICATION_PREVIEW]
        if not text:
            raise ValueError("a message notification needs a preview")
    fields: Dict[str, Any] = {
        "type": {"stringValue": notification_type},
        "fromUid": {"stringValue": from_uid},
        "fromNick": {"stringValue": nick},
        "preview": {"stringValue": text},
        "createdAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }
    if notification_type == "group_message":
        name = group_name.strip() if isinstance(group_name, str) else ""
        if not name or len(name) > MAX_GROUP_NAME:
            raise ValueError("group notification needs a group name")
        fields["groupId"] = {"stringValue": group_id}
        fields["groupName"] = {"stringValue": name}
    return fields


def parse_notification_document(
    document: Any,
) -> Optional[Dict[str, Any]]:
    """Parse one notifications/{id} document, or None.

    The id must match the type/fromUid fields — or, for
    group_message, the groupId field — exactly as the rules
    enforce, so a malformed entry is skipped, never shown or
    rung. notifiedAt is present only once the owner's app/OS
    has rung the phone for this entry.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/notifications/" not in name:
        return None
    parts = name.split("/")
    try:
        users_index = parts.index("users")
        uid = parts[users_index + 1]
        entry_id = parts[-1]
    except (ValueError, IndexError):
        return None
    if not uid or not entry_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    if set(fields) - {
        "type",
        "fromUid",
        "fromNick",
        "preview",
        "createdAt",
        "groupId",
        "groupName",
        "notifiedAt",
    }:
        return None
    notification_type = _firestore_string(fields, "type")
    from_uid = _firestore_string(fields, "fromUid")
    from_nick = _firestore_string(fields, "fromNick")
    preview = _firestore_string(fields, "preview")
    group_id = _firestore_string(fields, "groupId")
    group_name = _firestore_string(fields, "groupName")
    created_at = fields.get("createdAt")
    notified_at = fields.get("notifiedAt")
    if notification_type not in NOTIFICATION_TYPES:
        return None
    if not is_valid_premium_uid(from_uid):
        return None
    try:
        expected_id = notification_id(
            notification_type, from_uid, group_id
        )
    except ValueError:
        return None
    if entry_id != expected_id:
        return None
    base_fields = {"type", "fromUid", "fromNick", "preview", "createdAt"}
    if notification_type == "group_message":
        if not base_fields | {"groupId", "groupName"} <= set(fields):
            return None
        if not group_name or len(group_name) > MAX_GROUP_NAME:
            return None
    elif {"groupId", "groupName"} & set(fields):
        return None
    if from_nick and not is_valid_nick(from_nick):
        return None
    if len(preview) > MAX_NOTIFICATION_PREVIEW:
        return None
    if notification_type == "friend_request" and preview:
        return None
    if notification_type != "friend_request" and not preview:
        return None
    if not isinstance(created_at, dict) or "timestampValue" not in created_at:
        return None
    if notified_at is not None and (
        not isinstance(notified_at, dict)
        or "timestampValue" not in notified_at
    ):
        return None
    return {
        "uid": uid,
        "notificationId": entry_id,
        "type": notification_type,
        "fromUid": from_uid,
        "fromNick": from_nick,
        "preview": preview,
        "groupId": group_id,
        "groupName": group_name,
        "createdAt": created_at["timestampValue"],
        "notifiedAt": (
            notified_at["timestampValue"] if notified_at else None
        ),
    }


def parse_login_approval_setting(document: Any) -> Optional[bool]:
    """Parse the users/{uid}/settings/security document.

    Returns True when login approval is on, False when it is off,
    and None when the document has no usable setting (never
    enabled, or unreadable shape).
    """
    if not isinstance(document, dict):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    value = fields.get("loginApproval", {})
    if not isinstance(value, dict) or "booleanValue" not in value:
        return None
    return bool(value.get("booleanValue"))


def parse_security_setting(document: Any) -> Optional[Dict[str, Any]]:
    """Parse settings/security into {loginApproval, authMode}.

    Returns None when the document has no usable legacy bool.
    Documents written before authMode existed derive the mode
    from loginApproval, exactly like site/premium.js.
    """
    if not isinstance(document, dict):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    value = fields.get("loginApproval", {})
    if not isinstance(value, dict) or "booleanValue" not in value:
        return None
    setting = {
        "loginApproval": bool(value.get("booleanValue")),
        "authMode": _firestore_string(fields, "authMode"),
    }
    setting["authMode"] = normalize_auth_mode(setting)
    setting["loginApproval"] = auth_mode_login_approval(
        setting["authMode"]
    )
    return setting


def parse_auth_mode_setting(document: Any) -> Optional[str]:
    """The sign-in mode in settings/security, or None if unusable."""
    setting = parse_security_setting(document)
    return setting["authMode"] if setting else None


# Per-account language/theme (see languages.py): the setting
# lives in users/{uid}/settings/preferences, next to the
# security setting above. It follows the account — the site,
# the terminal and the desktop all read the same document —
# and defaults to Portuguese / auto theme when never written.
THEMES = ("dark", "light", "auto")
DEFAULT_THEME = "auto"


def normalize_theme(theme: Any) -> str:
    """A supported theme ('dark', 'light' or 'auto')."""
    return theme if theme in THEMES else DEFAULT_THEME


def language_fields(
    language: str, theme: str = DEFAULT_THEME
) -> Dict[str, Any]:
    """The Firestore REST fields for language/theme preferences.

    Language ('pt' or 'en'), theme ('dark', 'light' or 'auto';
    Batch C) and updatedAt — the fields ``validPreferences``
    validates. Theme is optional in the rules for older
    writers; current writers always send it, preserving the
    stored value when only the language changes.
    """
    from .languages import normalize_language

    return {
        "language": {"stringValue": normalize_language(language)},
        "theme": {"stringValue": normalize_theme(theme)},
        "updatedAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def parse_language_setting(document: Any) -> Optional[str]:
    """Parse the users/{uid}/settings/preferences document.

    Returns the normalized language code ('pt' or 'en'), or None
    when the document has no usable setting (never written, or an
    unreadable shape). An unsupported code is never returned: it
    becomes None, and the caller falls back to Portuguese.
    """
    from .languages import normalize_language

    if not isinstance(document, dict):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    value = fields.get("language", {})
    if not isinstance(value, dict) or "stringValue" not in value:
        return None
    code = value.get("stringValue")
    if not isinstance(code, str):
        return None
    if code not in ("pt", "en"):
        return None
    return normalize_language(code)


def parse_preferences_setting(
    document: Any,
) -> Optional[Dict[str, str]]:
    """Parse preferences into {'language', 'theme'}, or None.

    A missing/invalid theme reads as the default ('auto'), so a
    document written before Batch C still parses; an invalid
    language makes the whole setting unusable, as before.
    """
    language = parse_language_setting(document)
    if language is None:
        return None
    fields = document.get("fields", {}) if isinstance(document, dict) else {}
    theme = fields.get("theme", {}) if isinstance(fields, dict) else {}
    value = theme.get("stringValue") if isinstance(theme, dict) else None
    return {"language": language, "theme": normalize_theme(value)}


# Punishments (phase 5): one record per punished user in the
# top-level punishments/{uid} collection. The punished user always
# sees the reason; a punishment is never secret from them.
PUNISHMENT_TYPES = ("warn", "suspend", "ban")
PUNISHMENT_LABELS = {
    "warn": "aviso",
    "suspend": "suspensão",
    "ban": "banimento",
}
MAX_WARNINGS = 20
MAX_PUNISHMENTS = 20
MAX_WARNING_MESSAGE_SHOWN = 200


def is_valid_punishment_reason(reason: Any) -> bool:
    """True for a punishment reason: 3–500 characters of text."""
    return isinstance(reason, str) and 3 <= len(reason.strip()) <= 500


def punishment_fields(
    punishment_type: str, reason: str, issued_by: str
) -> Dict[str, Any]:
    """The Firestore REST fields for a punishment record.

    Exactly the five fields the draft rules validate
    (``validPunishment``): type, reason, issuedBy, issuedAt and
    active. No expiry: a punishment lasts until the admin lifts
    it with `admin unpunish`.
    """
    return {
        "type": {"stringValue": punishment_type},
        "reason": {"stringValue": reason.strip()},
        "issuedBy": {"stringValue": issued_by},
        "issuedAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
        "active": {"booleanValue": True},
    }


def parse_punishment_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse a punishments/{uid} document into plain values.

    The document name is ``.../documents/punishments/{uid}``; the
    punished UID comes from that path, never from a field. Returns
    None for documents without a usable record.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/punishments/" not in name:
        return None
    parts = name.split("/")
    try:
        punishments_index = parts.index("punishments")
        uid = parts[punishments_index + 1]
    except (ValueError, IndexError):
        return None
    if not uid:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    # The record has exactly the five fields the draft rules
    # validate (validPunishment): anything else is not a
    # punishment record.
    if set(fields) != {"type", "reason", "issuedBy", "issuedAt", "active"}:
        return None
    punishment_type = _firestore_string(fields, "type")
    if punishment_type not in PUNISHMENT_TYPES:
        return None
    active = fields.get("active", {})
    return {
        "uid": uid,
        "type": punishment_type,
        "reason": _firestore_string(fields, "reason"),
        "issuedBy": _firestore_string(fields, "issuedBy"),
        "issuedAt": _firestore_string(fields, "issuedAt"),
        "active": bool(active.get("booleanValue", False))
        if isinstance(active, dict)
        else False,
    }


def format_punishment(punishment: Dict[str, Any]) -> str:
    """One punishment as two terminal lines (reason truncated)."""
    reason = punishment.get("reason", "")
    if len(reason) > MAX_WARNING_MESSAGE_SHOWN:
        reason = reason[:MAX_WARNING_MESSAGE_SHOWN] + "…"
    label = PUNISHMENT_LABELS.get(punishment.get("type", ""), punishment.get("type", "—"))
    state = "ativa" if punishment.get("active") else "inativa"
    header = (
        (punishment.get("uid") or "—")
        + " · " + label + " (" + state + ") · "
        + _short_date(punishment.get("issuedAt", ""))
    )
    return header + "\n  " + reason


def format_punishments(punishments: List[Dict[str, Any]]) -> str:
    """Punishments newest first, one blank line between entries."""
    return "\n\n".join(format_punishment(item) for item in punishments)


def parse_hack_warning_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse one hack-warning document into plain values.

    The document name is
    ``.../documents/users/{uid}/hackWarnings/{warningId}``; the
    reporting user's UID comes from that path, never from a field.
    Returns None for entries without a usable document.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/hackWarnings/" not in name:
        return None
    parts = name.split("/")
    try:
        users_index = parts.index("users")
        uid = parts[users_index + 1]
        warning_id = parts[-1]
    except (ValueError, IndexError):
        return None
    if not uid or not warning_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    return {
        "reporterUid": uid,
        "warningId": warning_id,
        "targetUid": _firestore_string(fields, "targetUid"),
        "email": _firestore_string(fields, "email"),
        "message": _firestore_string(fields, "message"),
        "createdAt": _firestore_string(fields, "createdAt"),
    }


def parse_rtdb_hack_warning(push_id: Any, data: Any) -> Optional[Dict[str, Any]]:
    """Parse one Realtime Database hack warning into plain values.

    The warning lives at ``hackWarnings/{pushId}`` with the
    fields the RTDB rules validate: the reporter's UID, the
    optional target UID, the message (10–1000 characters), the
    reporter's email and the ISO creation time. Returns None for
    entries without a usable record.
    """
    if not isinstance(push_id, str) or not push_id:
        return None
    if not isinstance(data, dict):
        return None
    uid = data.get("uid")
    target_uid = data.get("targetUid", "")
    message = data.get("message")
    email = data.get("email")
    created_at = data.get("createdAt")
    if not isinstance(uid, str) or not uid:
        return None
    if not isinstance(target_uid, str):
        return None
    if not isinstance(message, str) or not 10 <= len(message) <= 1000:
        return None
    if not isinstance(email, str):
        return None
    if not isinstance(created_at, str) or not created_at:
        return None
    return {
        "reporterUid": uid,
        "warningId": push_id,
        "targetUid": target_uid,
        "email": email,
        "message": message,
        "createdAt": created_at,
    }


def format_hack_warning(warning: Dict[str, Any]) -> str:
    """One hack warning as two terminal lines (message truncated)."""
    message = warning.get("message", "")
    if len(message) > MAX_WARNING_MESSAGE_SHOWN:
        message = message[:MAX_WARNING_MESSAGE_SHOWN] + "…"
    target = warning.get("targetUid") or "a minha conta"
    header = (
        target
        + " · "
        + (warning.get("email") or "—")
        + " · "
        + _short_date(warning.get("createdAt", ""))
    )
    return header + "\n  " + message


def format_hack_warnings(warnings: List[Dict[str, Any]]) -> str:
    """Hack warnings newest first, one blank line between entries."""
    return "\n\n".join(format_hack_warning(item) for item in warnings)


# Friendships (social features): one document per friendship in
# the top-level friendships/{userA_userB} collection. userA is the
# requester, userB the target; status is "pending" until the
# target accepts it, then "accepted". The document id is always
# userA + "_" + userB, so a request can never be duplicated, and
# both sides read the same record — no handshake, no polling.
FRIENDSHIP_STATUSES = ("pending", "accepted")
MAX_FRIENDS = 20


def friendship_fields(
    user_a: str, user_b: str, email_a: str, email_b: str = ""
) -> Dict[str, Any]:
    """The Firestore REST fields for a new friend request.

    Exactly the fields the draft rules validate
    (``validFriendship``): the two UIDs, the requester's email,
    an empty emailB (the target fills it in when accepting),
    status "pending" and createdAt. decidedAt only exists after
    the target accepts. Raises ValueError for a bad shape
    instead of writing it.
    """
    if not is_valid_premium_uid(user_a) or not is_valid_premium_uid(user_b):
        raise ValueError("friendship user ids must be valid Firebase UIDs")
    if user_a == user_b:
        raise ValueError("cannot send a friend request to yourself")
    if not isinstance(email_a, str) or len(email_a) > 254:
        raise ValueError("friendship email must be a string up to 254 chars")
    if not isinstance(email_b, str) or len(email_b) > 254:
        raise ValueError("friendship email must be a string up to 254 chars")
    return {
        "userA": {"stringValue": user_a},
        "userB": {"stringValue": user_b},
        "emailA": {"stringValue": email_a},
        "emailB": {"stringValue": email_b},
        "status": {"stringValue": "pending"},
        "createdAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def friendship_accept_fields(email_b: str) -> Dict[str, Any]:
    """The fields changed when the target accepts a request.

    Only the status, the target's email and the decision time
    change — userA, userB, emailA and createdAt must stay the
    same, and the draft rules enforce that (validFriendshipAccept).
    Raises ValueError for a bad email instead of writing it.
    """
    if not isinstance(email_b, str) or len(email_b) > 254:
        raise ValueError("friendship email must be a string up to 254 chars")
    return {
        "status": {"stringValue": "accepted"},
        "emailB": {"stringValue": email_b},
        "decidedAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def parse_friendship_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse a friendships/{userA_userB} document into plain values.

    The document name is ``.../documents/friendships/{id}``; the
    friendship id comes from that path, never from a field.
    Returns None for documents without a usable record.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/friendships/" not in name:
        return None
    parts = name.split("/")
    try:
        friendships_index = parts.index("friendships")
        friendship_id = parts[friendships_index + 1]
    except (ValueError, IndexError):
        return None
    if not friendship_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    if set(fields) - {
        "userA",
        "userB",
        "emailA",
        "emailB",
        "status",
        "createdAt",
        "decidedAt",
    }:
        return None
    status = _firestore_string(fields, "status")
    if status not in FRIENDSHIP_STATUSES:
        return None
    user_a = _firestore_string(fields, "userA")
    user_b = _firestore_string(fields, "userB")
    if not is_valid_premium_uid(user_a) or not is_valid_premium_uid(user_b):
        return None
    if user_a == user_b:
        return None
    email_a = _firestore_string(fields, "emailA")
    email_b = _firestore_string(fields, "emailB")
    if len(email_a) > 254 or len(email_b) > 254:
        return None
    created_at = fields.get("createdAt")
    if not isinstance(created_at, dict) or "timestampValue" not in created_at:
        return None
    decided_at = fields.get("decidedAt")
    if decided_at is not None and (
        not isinstance(decided_at, dict) or "timestampValue" not in decided_at
    ):
        return None
    return {
        "friendshipId": friendship_id,
        "userA": user_a,
        "userB": user_b,
        "emailA": email_a,
        "emailB": email_b,
        "status": status,
        "createdAt": created_at["timestampValue"],
        "decidedAt": (
            decided_at["timestampValue"] if decided_at is not None else None
        ),
    }


def friendship_other_side(friendship: Dict[str, Any], own_uid: str) -> str:
    """The other user's UID in a friendship, or "" when unknown."""
    if own_uid == friendship.get("userA"):
        return friendship.get("userB") or ""
    if own_uid == friendship.get("userB"):
        return friendship.get("userA") or ""
    return ""


def friendship_other_email(friendship: Dict[str, Any], own_uid: str) -> str:
    """The other user's email in a friendship, or "" when unknown."""
    if own_uid == friendship.get("userA"):
        return friendship.get("emailB") or ""
    if own_uid == friendship.get("userB"):
        return friendship.get("emailA") or ""
    return ""


# Online presence (Batch B): presence/{uid} in the Realtime
# Database, exactly {online, lastSeen (epoch ms), where}. Only
# the owner writes; any signed-in user who knows the UID can read
# that one node (no root read rule, so it cannot be enumerated) —
# showing it only for friends is client presentation, not a
# rules guarantee. Mirrors site/premium.js (parsePresence /
# presenceLabel); a heartbeat older than PRESENCE_STALE_MS reads
# as offline even when the last write said online.
PRESENCE_WHERE = ("app", "os", "site")
PRESENCE_STALE_MS = 120000


def presence_record(
    online: bool, last_seen_ms: int, where: str = "os"
) -> Dict[str, Any]:
    """The exact presence/{uid} value the RTDB rules validate."""
    if where not in PRESENCE_WHERE:
        raise ValueError("where must be one of " + ", ".join(PRESENCE_WHERE))
    return {
        "online": bool(online),
        "lastSeen": int(last_seen_ms),
        "where": where,
    }


def parse_presence(
    value: Any, now_ms: Optional[int] = None
) -> Optional[Dict[str, Any]]:
    """One presence/{uid} value as plain values, or None.

    Accepts the current shape and the legacy {lastSeen: ISO
    string} the rules still allow. Online with a stale heartbeat
    reads as offline.
    """
    if not isinstance(value, dict):
        return None
    if now_ms is None:
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    last_seen = value.get("lastSeen")
    if isinstance(last_seen, str) and "online" not in value:
        try:
            parsed = datetime.fromisoformat(
                last_seen.replace("Z", "+00:00")
            )
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return {
            "online": False,
            "lastSeen": int(parsed.timestamp() * 1000),
            "where": "",
        }
    online = value.get("online")
    where = value.get("where")
    if not isinstance(online, bool):
        return None
    if not isinstance(last_seen, (int, float)) or isinstance(
        last_seen, bool
    ) or last_seen <= 0:
        return None
    if where not in PRESENCE_WHERE:
        return None
    fresh = now_ms - int(last_seen) <= PRESENCE_STALE_MS
    return {
        "online": bool(online and fresh),
        "lastSeen": int(last_seen),
        "where": where,
    }


def format_presence(
    presence: Optional[Dict[str, Any]], now_ms: Optional[int] = None
) -> str:
    """'online agora' / 'visto há 2 horas' / '' — as premium.js."""
    if not presence:
        return ""
    if presence.get("online"):
        return "online agora"
    if now_ms is None:
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    seconds = max(0, (now_ms - int(presence.get("lastSeen", 0))) // 1000)
    if seconds < 60:
        return "visto agora mesmo"
    minutes = seconds // 60
    if minutes < 60:
        return (
            "visto há 1 minuto"
            if minutes == 1
            else "visto há " + str(minutes) + " minutos"
        )
    hours = minutes // 60
    if hours < 24:
        return (
            "visto há 1 hora"
            if hours == 1
            else "visto há " + str(hours) + " horas"
        )
    days = hours // 24
    return (
        "visto há 1 dia"
        if days == 1
        else "visto há " + str(days) + " dias"
    )


# The opt-in public directory (Batch B): directory/{uid} mirrors
# the profile while profile.listed is on. The rules require the
# nick claimed by the same UID and tier == computedTier(); the
# client keeps the two in sync and deletes the entry to leave.
DIRECTORY_FIELDS = (
    "nick",
    "displayName",
    "tier",
    "minecraftName",
    "updatedAt",
)


def directory_fields(
    nick: str,
    display_name: str,
    tier: str,
    minecraft_name: str = "",
    updated_at: Optional[str] = None,
) -> Dict[str, Any]:
    """The Firestore REST fields of one directory/{uid} entry."""
    if updated_at is None:
        updated_at = (
            datetime.now(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
    return {
        "nick": {"stringValue": nick},
        "displayName": {"stringValue": display_name},
        "tier": {"stringValue": tier},
        "minecraftName": {
            "stringValue": minecraft_name
            if is_valid_minecraft_name(minecraft_name)
            else ""
        },
        "updatedAt": {"timestampValue": updated_at},
    }


def format_friendship(
    friendship: Dict[str, Any],
    own_uid: str,
    other_profile: Optional[Dict[str, Any]] = None,
    color_enabled: bool = False,
    other_presence: Optional[Dict[str, Any]] = None,
) -> str:
    """One friendship as a single terminal line.

    ``name · email · state · date`` — the name is the other side's
    profile display name when the caller passes it (with the
    Premium badge, and the accent color around the name when
    ``color_enabled`` is true), otherwise the shortened UID, as
    before. The email always stays, so the line is identifiable
    even without a profile.
    """
    other = friendship_other_side(friendship, own_uid)
    email = friendship_other_email(friendship, own_uid) or "—"
    if isinstance(other_profile, dict):
        name = profile_display_name(other_profile, other)
        nick = other_profile.get("nick")
        if is_valid_nick(nick):
            name = name + " (@" + nick + ")"
        badge = profile_badge(other_profile.get("tier"))
        if badge:
            name = name + " " + badge
        if color_enabled:
            accent = profile_accent_hex(other_profile)
            if accent:
                name = ansi_fg_for_hex(accent) + name + "\033[0m"
    else:
        name = other
        if len(name) > 12:
            name = name[:12] + "…"
    state = (
        "amigo"
        if friendship.get("status") == "accepted"
        else "pedido pendente"
    )
    line = (
        name
        + " · "
        + email
        + " · "
        + state
        + " · "
        + _short_date(friendship.get("createdAt", ""))
    )
    # Batch B: the Minecraft name (the skin-head photo elsewhere;
    # text here) and presence, when known.
    if isinstance(other_profile, dict):
        minecraft_name = other_profile.get("minecraftName")
        if minecraft_name and is_valid_minecraft_name(minecraft_name):
            line += " · Minecraft: " + minecraft_name
    presence_text = format_presence(other_presence)
    if presence_text:
        line += " · " + presence_text
    return line


def format_friendships(
    friendships: List[Dict[str, Any]],
    own_uid: str,
    other_profiles: Optional[Dict[str, Dict[str, Any]]] = None,
    color_enabled: bool = False,
    other_presences: Optional[Dict[str, Dict[str, Any]]] = None,
) -> str:
    """Friendships newest first, one per line.

    ``other_profiles`` maps the other side's UID to their profile;
    friends without a profile are shown exactly as before.
    """
    lines = []
    for item in friendships:
        profile = None
        if other_profiles:
            candidate = other_profiles.get(
                friendship_other_side(item, own_uid)
            )
            if isinstance(candidate, dict):
                profile = candidate
        presence = None
        if other_presences:
            candidate_presence = other_presences.get(
                friendship_other_side(item, own_uid)
            )
            if isinstance(candidate_presence, dict):
                presence = candidate_presence
        lines.append(
            format_friendship(
                item, own_uid, profile, color_enabled, presence
            )
        )
    return "\n".join(lines)


def installed_app_record_id(app_id: str, device_id: str) -> str:
    """The document id of one installed-app record.

    One record per (app, device): ``{appId}_{deviceId}``, so the
    same app installed on two devices is two records and the
    site can show which devices have it. Mirrors the
    friendships/{userA_userB} shape.
    """
    return app_id + "_" + device_id


def installed_app_fields(
    app_id: str, device_id: str, device_name: str
) -> Dict[str, Dict[str, Any]]:
    """The Firestore REST fields of one installed-app record.

    Exactly the fields the draft rules validate
    (``validInstalledApp``): the app id, the device id and name
    (so the site can show which devices have the app without a
    second read), and the install time. Raises ValueError for a
    bad shape instead of writing it.
    """
    if app_id not in STORE_APP_BY_ID:
        raise ValueError("installed app id must be a published store app")
    if not is_valid_premium_uid(device_id):
        raise ValueError("installed app device id must be a valid id")
    if not isinstance(device_name, str) or len(device_name) > 100:
        raise ValueError("device name must be a string up to 100 chars")
    return {
        "appId": {"stringValue": app_id},
        "deviceId": {"stringValue": device_id},
        "deviceName": {"stringValue": device_name},
        "installedAt": {
            "timestampValue": datetime.now(timezone.utc).isoformat()
        },
    }


def parse_installed_app_document(document: Any) -> Optional[Dict[str, Any]]:
    """Parse an installedApps/{appId_deviceId} document, or None.

    The document name is
    ``.../documents/users/{uid}/installedApps/{id}``; the record
    id comes from that path, never from a field.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/installedApps/" not in name:
        return None
    parts = name.split("/")
    try:
        apps_index = parts.index("installedApps")
        record_id = parts[apps_index + 1]
    except (ValueError, IndexError):
        return None
    if not record_id:
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    if set(fields) - {"appId", "deviceId", "deviceName", "installedAt"}:
        return None
    app_id = _firestore_string(fields, "appId")
    device_id = _firestore_string(fields, "deviceId")
    device_name = _firestore_string(fields, "deviceName")
    if app_id not in STORE_APP_BY_ID:
        return None
    if not is_valid_premium_uid(device_id):
        return None
    if len(device_name) > 100:
        return None
    if record_id != installed_app_record_id(app_id, device_id):
        return None
    installed_at = fields.get("installedAt")
    if not isinstance(installed_at, dict) or "timestampValue" not in installed_at:
        return None
    return {
        "recordId": record_id,
        "appId": app_id,
        "deviceId": device_id,
        "deviceName": device_name,
        "installedAt": installed_at["timestampValue"],
    }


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


def parse_linked_account_document(
    document: Any,
) -> Optional[Dict[str, Any]]:
    """Parse one users/{uid}/linkedAccounts/{provider} document.

    The provider comes from the document name (``.../linkedAccounts/usc``),
    never from a field. Returns None for unknown providers or documents
    without a usable ``verified`` flag.
    """
    if not isinstance(document, dict):
        return None
    name = document.get("name", "")
    if not isinstance(name, str) or "/linkedAccounts/" not in name:
        return None
    provider = name.rsplit("/linkedAccounts/", 1)[-1].strip()
    if provider not in ("usc", "pixlet"):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    verified = fields.get("verified", {})
    if not isinstance(verified, dict) or "booleanValue" not in verified:
        return None
    return {
        "provider": provider,
        "verified": bool(verified.get("booleanValue", False)),
        "uid": _firestore_string(fields, "uid"),
        "email": _firestore_string(fields, "email"),
    }


def is_valid_minecraft_name(name: Any) -> bool:
    """True for '' (unset) or a Minecraft name (3-16 chars)."""
    return name == "" or (
        isinstance(name, str)
        and MINECRAFT_NAME_PATTERN.match(name) is not None
    )


def profile_fields(
    display_name: str,
    bio: str,
    accent_key: str,
    tier: str,
    nick: str = "",
    minecraft_name: str = "",
    listed: bool = False,
) -> Dict[str, Any]:
    """The Firestore REST fields for one profile document.

    The five original fields plus Batch B's minecraftName
    ('' or a Minecraft name, for the skin-head avatar) and
    listed (directory opt-in). Both are optional in the rules
    so older writers still validate; current writers always
    send them, preserving stored values. Callers must pass the
    tier from ``compute_premium_tier``; the rules refuse
    anything else. The nick is "" until claimed.
    """
    return {
        "displayName": {"stringValue": display_name},
        "bio": {"stringValue": bio},
        "accentColor": {"stringValue": accent_key},
        "tier": {"stringValue": tier},
        "nick": {"stringValue": nick},
        "minecraftName": {
            "stringValue": minecraft_name
            if is_valid_minecraft_name(minecraft_name)
            else ""
        },
        "listed": {"booleanValue": bool(listed)},
    }


def parse_profile_document(
    document: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Parse a users/{uid}/profile/main document into plain values.

    Returns None for a missing document or one that fails validation
    (wrong fields, display name out of 1–30 characters, bio over 200
    characters, accent color outside the fixed palette, an unknown
    tier, or a nick that is neither "" nor a valid @nick). A profile
    written before the nick existed has no nick field and parses
    with nick "" — the next save writes it. A profile that fails
    here is shown as no profile at all — never a half-valid one.
    """
    if not isinstance(document, dict):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None
    if set(fields) - set(PROFILE_FIELDS):
        return None
    if not {
        "displayName",
        "bio",
        "accentColor",
        "tier",
    } <= set(fields):
        return None
    display_name = _firestore_string(fields, "displayName")
    bio = _firestore_string(fields, "bio")
    accent_key = _firestore_string(fields, "accentColor")
    tier = _firestore_string(fields, "tier")
    nick = _firestore_string(fields, "nick")
    minecraft_name = _firestore_string(fields, "minecraftName")
    listed_field = fields.get("listed", {})
    listed = (
        listed_field.get("booleanValue", False)
        if isinstance(listed_field, dict)
        else None
    )
    if not (
        PROFILE_DISPLAY_NAME_MIN <= len(display_name)
        <= PROFILE_DISPLAY_NAME_MAX
    ):
        return None
    if len(bio) > PROFILE_BIO_MAX:
        return None
    if not is_valid_accent_key(accent_key):
        return None
    if tier not in TIERS:
        return None
    if nick != "" and not is_valid_nick(nick):
        return None
    if not is_valid_minecraft_name(minecraft_name):
        return None
    if not isinstance(listed, bool):
        return None
    return {
        "displayName": display_name,
        "bio": bio,
        "accentColor": accent_key,
        "tier": tier,
        "nick": nick,
        "minecraftName": minecraft_name,
        "listed": listed,
    }


def profile_display_name(
    profile: Optional[Dict[str, Any]], fallback: str
) -> str:
    """The name to show for a user: their profile display name when
    they have a valid one, otherwise the given fallback (email or a
    shortened UID)."""
    if isinstance(profile, dict):
        name = profile.get("displayName")
        if isinstance(name, str) and name.strip():
            return name
    return fallback


def profile_badge(tier: object) -> str:
    """The badge shown next to a premium user's name, or "" below
    Premium. Starter gets the profile (name + bio) but no badge —
    the badge is a Premium/Plus perk."""
    if tier == "plus":
        return "★ Premium Plus"
    if tier == "premium":
        return "★ Premium"
    return ""


def profile_accent_hex(
    profile: Optional[Dict[str, Any]],
) -> Optional[str]:
    """The accent hex for a profile, or None when the profile has no
    color perk. Only Premium and Plus profiles carry a color: a
    Starter profile may name a palette key in its document, but the
    color is not applied until the tier qualifies."""
    if not isinstance(profile, dict):
        return None
    if profile.get("tier") not in PREMIUM_TIERS:
        return None
    return palette_hex(profile.get("accentColor"))


def profile_accent_key(profile: Optional[Dict[str, Any]]) -> str:
    """The accent key a profile carries, or the default when it has
    none — used when writing the profile back (a color change must
    keep the name and bio)."""
    if isinstance(profile, dict):
        key = profile.get("accentColor")
        if is_valid_accent_key(key):
            return key  # type: ignore[return-value]
    return DEFAULT_ACCENT_KEY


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


def parse_rtdb_report(push_id: Any, data: Any) -> Optional[Dict[str, Any]]:
    """Parse one Realtime Database report into plain values.

    The report lives at ``reports/{pushId}`` with exactly the
    five fields the RTDB rules validate: the reporting user's
    UID, the wiki page id, the message (10–1000 characters),
    the reporter's email and the ISO creation time. Returns None
    for entries without a usable record.
    """
    if not isinstance(push_id, str) or not push_id:
        return None
    if not isinstance(data, dict):
        return None
    uid = data.get("uid")
    page_id = data.get("pageId")
    message = data.get("message")
    email = data.get("email")
    created_at = data.get("createdAt")
    if not isinstance(uid, str) or not uid:
        return None
    if not isinstance(page_id, str) or not page_id:
        return None
    if not isinstance(message, str) or not 10 <= len(message) <= 1000:
        return None
    if not isinstance(email, str):
        return None
    if not isinstance(created_at, str) or not created_at:
        return None
    return {
        "uid": uid,
        "reportId": push_id,
        "pageId": page_id,
        "email": email,
        "message": message,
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
