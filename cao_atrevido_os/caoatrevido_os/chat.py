"""Terminal chat over the Firebase Realtime Database.

Direct messages between friends and one general channel, all in
the terminal — no Firestore, no polling, no new dependencies.
Messages live under ``chat/dm/{conv}/messages/{pushId}`` (one
conversation per pair of friends, id from
``realtime.conversation_id``) or ``chat/general/messages``.

A message is exactly what the draft RTDB rules validate:
``{"from": uid, "text": "...", "createdAt": iso}`` — text 1–500
characters, createdAt an ISO string. There is deliberately no
email in the message: the sender's display name comes from the
friendship record (direct messages) or from the UID itself
(general channel), so no address is ever written to the shared
database. Push ids sort chronologically, so reading with
``orderBy="$key"`` + ``limitToLast`` returns the newest messages
in order. Messages appear on the next ``chat`` command — the
terminal never polls in the background.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .admin import (
    profile_accent_hex,
    profile_badge,
    profile_display_name,
)
from .realtime import conversation_id
from .themes import ansi_fg_for_hex

# The draft RTDB rules refuse texts outside this range.
MAX_MESSAGE_LENGTH = 500
# How many messages one ``chat`` read shows.
MAX_MESSAGES_SHOWN = 20
# The general channel, as typed on the command line.
GENERAL_CHANNEL = "geral"
GENERAL_PATH = "chat/general/messages"


def dm_path(uid_a: str, uid_b: str) -> str:
    """The messages path of the direct conversation of two users."""
    return "chat/dm/" + conversation_id(uid_a, uid_b) + "/messages"


def general_path() -> str:
    """The messages path of the general channel."""
    return GENERAL_PATH


def read_query(limit: int = MAX_MESSAGES_SHOWN) -> Dict[str, str]:
    """The REST query that reads the newest messages, in order.

    Push ids sort chronologically, so ``orderBy="$key"`` with
    ``limitToLast`` returns the last ``limit`` messages, oldest
    first — exactly what one screen of chat needs.
    """
    return {"orderBy": '"$key"', "limitToLast": str(max(1, limit))}


def clean_message(text: Any) -> str:
    """A message stripped of surrounding space, or ValueError.

    The same 1–500 character range the database rules enforce,
    checked here first so a bad message never leaves the terminal.
    """
    if not isinstance(text, str):
        raise ValueError("a mensagem tem de ser texto")
    cleaned = text.strip()
    if not cleaned or len(cleaned) > MAX_MESSAGE_LENGTH:
        raise ValueError(
            "a mensagem tem de ter 1 a "
            + str(MAX_MESSAGE_LENGTH)
            + " caracteres"
        )
    return cleaned


def message_fields(from_uid: str, text: str) -> Dict[str, str]:
    """The fields of one message, ready to push to the database."""
    return {
        "from": from_uid,
        "text": clean_message(text),
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


def parse_message(push_id: Any, data: Any) -> Optional[Dict[str, str]]:
    """One stored message as plain values, or None when unusable.

    Only the three rule-validated fields are read; anything else
    in the stored value is ignored.
    """
    if not isinstance(push_id, str) or not push_id:
        return None
    if not isinstance(data, dict):
        return None
    sender = data.get("from")
    text = data.get("text")
    created_at = data.get("createdAt")
    if not isinstance(sender, str) or not sender:
        return None
    if not isinstance(text, str) or not text.strip():
        return None
    if len(text) > MAX_MESSAGE_LENGTH:
        return None
    if not isinstance(created_at, str) or not created_at:
        return None
    return {
        "pushId": push_id,
        "from": sender,
        "text": text,
        "createdAt": created_at,
    }


def parse_messages(data: Any) -> List[Dict[str, str]]:
    """A messages subtree as a list, oldest first.

    ``data`` is the ``{pushId: message}`` mapping a read returns
    (or None when the path does not exist yet). Push ids sort
    chronologically, so sorting by id is sorting by time.
    Unusable entries are skipped, never shown.
    """
    if not isinstance(data, dict):
        return []
    parsed = [
        parse_message(push_id, value) for push_id, value in data.items()
    ]
    return sorted(
        (message for message in parsed if message is not None),
        key=lambda message: message["pushId"],
    )


def _short_time(iso_value: str) -> str:
    """An ISO timestamp as HH:MM, or "" when it cannot be read."""
    try:
        moment = datetime.fromisoformat(iso_value)
    except (TypeError, ValueError):
        return ""
    return moment.strftime("%H:%M")


def _short_uid(uid: str) -> str:
    """A UID shortened for display, like the friends list does."""
    if len(uid) > 12:
        return uid[:12] + "…"
    return uid


def format_message(
    message: Dict[str, str],
    own_uid: str,
    sender_names: Optional[Dict[str, str]] = None,
    sender_profiles: Optional[Dict[str, Dict[str, Any]]] = None,
    color_enabled: bool = False,
) -> str:
    """One message as a single terminal line.

    ``[HH:MM] name: text`` — "tu" for my own messages, the
    friend's email when the caller knows it (``sender_names``
    maps uid to display name), otherwise the shortened UID. When
    the caller passes ``sender_profiles`` (uid to profile), the
    profile display name wins over the email, and Premium/Plus
    authors get their badge ("★ Premium") after the name — and
    their accent color around the name when ``color_enabled`` is
    true (ANSI only: the Tk terminal disables colors, so the
    badge is the only color there). Non-premium authors show the
    default color and no badge.
    """
    sender = message.get("from", "")
    profile = None
    if sender_profiles:
        candidate = sender_profiles.get(sender)
        if isinstance(candidate, dict):
            profile = candidate
    if sender == own_uid:
        name = "tu"
    elif profile is not None:
        fallback = None
        if sender_names:
            fallback = sender_names.get(sender)
        name = profile_display_name(
            profile, fallback or _short_uid(sender)
        )
    elif sender_names and sender_names.get(sender):
        name = sender_names[sender]
    else:
        name = _short_uid(sender)
    if profile is not None:
        badge = profile_badge(profile.get("tier"))
        if badge:
            name = name + " " + badge
        if color_enabled:
            accent = profile_accent_hex(profile)
            if accent:
                name = ansi_fg_for_hex(accent) + name + "\033[0m"
    when = _short_time(message.get("createdAt", ""))
    prefix = "[" + when + "] " if when else ""
    return prefix + name + ": " + message.get("text", "")


def format_messages(
    messages: List[Dict[str, str]],
    own_uid: str,
    sender_names: Optional[Dict[str, str]] = None,
    sender_profiles: Optional[Dict[str, Dict[str, Any]]] = None,
    color_enabled: bool = False,
) -> str:
    """Messages oldest first, one per line."""
    return "\n".join(
        format_message(
            message,
            own_uid,
            sender_names,
            sender_profiles,
            color_enabled,
        )
        for message in messages
    )
