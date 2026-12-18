"""Interactive terminal application built only with the Python standard library."""

import functools
import getpass
import html
import json
import os
import platform
import subprocess
import sys
import threading
import time
import webbrowser
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from pathlib import PurePosixPath
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple, cast

try:
    import readline
except ImportError:
    readline = None

from .admin import (
    ADMIN_UID,
    FAILED_LOGIN_REASONS,
    PREMIUM_LEVEL_LABELS,
    PREMIUM_LEVELS,
    PREMIUM_TIERS,
    PUNISHMENT_LABELS,
    auth_mode_needs_approval,
    normalize_auth_mode,
    PUNISHMENT_TYPES,
    compute_premium_tier,
    format_access_log,
    format_friendships,
    format_hack_warnings,
    format_punishments,
    format_reports,
    friendship_other_email,
    friendship_other_side,
    is_admin_uid,
    is_valid_nick,
    is_valid_premium_uid,
    is_valid_punishment_reason,
    nick_candidates,
    profile_accent_hex,
    profile_accent_key,
    profile_display_name,
    sanitize_nick_base,
)
from .chat import (
    dm_path,
    format_messages,
    general_path,
    message_fields,
    parse_messages,
    read_query,
)
from .app_store import (
    STORE_APP_BY_ID,
    STORE_CATALOG,
    AppStoreError,
    AppStoreManager,
    is_valid_app_id,
)
from .commands import CommandEngine, CommandResult
from .firebase_client import FirebaseClient, FirebaseError
from .games import (
    GAME_CATALOG,
    PPT_LABELS,
    ppt_computer_choice,
    ppt_result,
    start_game,
    submit_game_answer,
)
from .themes import DEFAULT_ACCENT_KEY, is_valid_accent_key
from .multiplayer import (
    apply_move,
    describe_session,
    mark_for,
    new_session_code,
    new_session_fields,
    open_sessions_path,
    parse_session,
    session_path,
    session_summary,
    winner,
)
from .realtime import RTDBError, RealtimeDatabase
from .languages import (
    DEFAULT_LANGUAGE,
    LANGUAGE_NAMES,
    normalize_language,
    translate,
)
from .pixlet_go import PixletGoError, PixletGoUpdater
from .storage import LocalStore
from .updater import GitHubUpdater, UpdateError
from .uscinfo import USCInfoClient, USCInfoError, USCInfoStatus
from .wiki_sync import STARTUP_TIMEOUT_SECONDS, WikiSync

PAIXEL_URL = (
    "https://pixlet.netlify.app/pixelapps/aplica%C3%A7%C3%B5espremium/"
    "paixel/html-ai-project/"
)

# Security: Firebase accounts are created with a stronger password than the
# local account minimum (LocalStore requires 8). Five failed Firebase logins
# in one app session lock the login prompt until the user tries again later.
MIN_FIREBASE_PASSWORD_LENGTH = 12
MAX_FAILED_FIREBASE_LOGINS = 5
# Version reported to C_A Shield for this device (see _register_device).
OS_VERSION = "0.1"
# How often a running session re-checks its own device record for a
# revocation (see maybe_check_revocation): every 5 minutes of activity
# and on every cloud sync. Only an explicit revoked=true from the
# server ends a session.
REVOCATION_CHECK_INTERVAL_SECONDS = 300
# Auto-lock (see note_activity / auto_lock_due): the session locks
# after this many minutes without terminal input. 0 disables it.
# The user changes it with `lock timeout <minutos>`; it is stored in
# app_state as lock_timeout_minutes.
LOCK_TIMEOUT_DEFAULT_MINUTES = 15
LOCK_TIMEOUT_MAX_MINUTES = 480
# Login approval (feature 4): when the user turned it on, the OS
# waits this long for the site to approve or deny the sign-in,
# asking again every few seconds. Ctrl+C cancels the wait.
LOGIN_APPROVAL_TIMEOUT_SECONDS = 300
LOGIN_APPROVAL_POLL_SECONDS = 5
# Friend/message notifications (see maybe_check_notifications):
# while signed in, the OS polls its own notification inbox this
# often and pushes new entries to the owner's phone itself. A
# sender cannot push to a recipient (the subscription and VAPID
# private key are owner-only), so the recipient's running OS is
# the sender — with the OS off, entries wait in the inbox.
NOTIFICATION_CHECK_INTERVAL_SECONDS = 45


def _marks_busy(method):
    """Run a long operation with the auto-lock timer paused.

    Decorates TerminalApp methods the user starts that can take a
    while (installs, updates, cloud sync): while one runs, the
    session cannot lock mid-operation. Nested calls count, so a
    sync that picks up installs stays busy throughout.
    """

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._busy():
            return method(self, *args, **kwargs)

    return wrapper


class TerminalApp:
    def __init__(
        self,
        project_root: Optional[Path] = None,
        store: Optional[LocalStore] = None,
        input_fn: Optional[Callable[[str], str]] = None,
        password_fn: Optional[Callable[[str], str]] = None,
        output_fn: Optional[Callable[[str], None]] = None,
        browser_open: Optional[Callable[..., bool]] = None,
        firebase_client: Optional[FirebaseClient] = None,
        ui_action_fn: Optional[Callable[[str], None]] = None,
        desktop_on_login: bool = False,
        wiki_auto_refresh: bool = False,
        admin_mode: bool = False,
    ) -> None:
        self.project_root = (
            Path(project_root).resolve()
            if project_root is not None
            else Path(__file__).resolve().parents[1]
        )
        self.data_path: Path = self.project_root / "data"
        self.workspace_path: Path = self.data_path / "workspace"
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        self.pixlet_go_updater = PixletGoUpdater(
            self.data_path / "apps" / "pixlet_go"
        )
        self.app_store = AppStoreManager(
            self.data_path / "apps" / "store"
        )
        self.store = store or LocalStore(self.data_path / "caoatrevido.db")
        # Shared wiki: the OS shows the site wiki when it is cached,
        # the bundled pages otherwise. The engine renders whatever
        # pages the sync client currently holds.
        self.wiki_sync = WikiSync(self.data_path)
        self.wiki_auto_refresh = wiki_auto_refresh
        # Per-account language (see languages.py): Portuguese until
        # the signed-in account's setting is read at sign-in
        # (_load_language_setting). The engine reads it through
        # language_fn so its own messages switch with the session.
        self.language = DEFAULT_LANGUAGE
        # Premium tier and profile of the signed-in account (see
        # admin.compute_premium_tier): "free" until sign-in reads the
        # grant and the verified linked accounts
        # (_load_premium_profile). The profile holds the display name,
        # bio and accent color the user chose; the desktop and the
        # terminal read it from here.
        self.premium_tier = "free"
        self.profile = None
        # Pedra-papel-tesoura: the session score, reset at sign-in.
        self._ppt_score = {"wins": 0, "losses": 0, "draws": 0}
        self.engine = CommandEngine(
            wiki_pages=self.wiki_sync.pages,
            wiki_refresh=self.wiki_sync.refresh,
            is_admin=self._is_admin_uid,
            language_fn=lambda: self.language,
            is_premium=lambda: self.premium_tier in PREMIUM_TIERS,
        )
        self.uscinfo_client = USCInfoClient()
        self.updater = GitHubUpdater(self.project_root)
        self.input_fn = input_fn or input
        self._use_readline = input_fn is None and readline is not None
        self._completion_matches: List[str] = []
        self._pixlet_go_processes: List[subprocess.Popen[bytes]] = []
        self.update_supervisor_process: Optional[subprocess.Popen[bytes]] = None
        self.password_fn = password_fn or getpass.getpass
        self.output_fn = output_fn or print
        self.browser_open = browser_open or webbrowser.open_new_tab
        self.ui_action_fn = ui_action_fn
        # Window-first startup: when True (Tkinter mode), the desktop is
        # opened automatically after a successful login. In --terminal mode
        # this stays False and the session stays in the terminal.
        self.desktop_on_login = desktop_on_login
        # Admin mode (python main.py --admin): the OS starts in the
        # terminal and only the admin UID gets a session — see the
        # gate in _login. Admin mode never bypasses safety mode:
        # it starts with safety mode off, like every start, and if
        # safety mode is turned on during the session the admin
        # commands are blocked exactly as in a normal session.
        self.admin_mode = admin_mode
        self._failed_firebase_logins = 0
        self.firebase_client = firebase_client
        self.firebase_error: Optional[str] = None
        self.current_user_email = ""
        self.current_user_id = ""
        if self.firebase_client is None:
            try:
                self.firebase_client = FirebaseClient(
                    self.project_root / "firebase_config.json"
                )
            except FirebaseError as error:
                self.firebase_error = str(error)
        self.safe_mode = False
        self.color_enabled = True
        # Immediate revocation (see maybe_check_revocation): a running
        # session re-checks its device record every 5 minutes and on
        # every sync. _session_revoked is set only when the server
        # explicitly says revoked=true; it is cleared on logout and
        # on the next successful sign-in.
        self._monotonic = time.monotonic
        self._last_revocation_check: float = 0.0
        self._revocation_lock = threading.Lock()
        self._session_revoked = False
        # Punishments (phase 5): a punishment applied mid-session
        # ends it at the next periodic check, on the same cadence
        # as the revocation check (5 minutes / every sync) and
        # with the same fail-open rule — only an explicit active
        # punishment from the server ends a session.
        self._last_punishment_check: float = 0.0
        self._punishment_lock = threading.Lock()
        self._session_punishment: Optional[Dict[str, Any]] = None
        self._last_warn_shown: Optional[str] = None
        self._login_warning: Optional[str] = None
        # Friend/message inbox polling (maybe_check_notifications):
        # the last poll time and the lock that keeps the session
        # loop and the Tk UI poll from ringing the same entry.
        self._last_notification_check: float = 0.0
        self._notification_lock = threading.Lock()
        # Entry warnings / site approval requests already rung
        # by this session (see _ring_entry_warnings). Alerts
        # seed on the first poll so old ones never re-ring.
        self._seen_alert_ids: Optional[set] = None
        self._seen_site_approval_ids: set = set()
        # Auto-lock (see _lock_session): the inactivity clock, the
        # busy counter that pauses it while a long operation the
        # user started is running, and the unlock handshake with
        # the window UI. _last_activity starts at construction so
        # the lock never fires in tests or headless runs that never
        # reach a session; _session resets it on entry.
        self._last_activity: float = self._monotonic()
        self._busy_count = 0
        self._busy_lock = threading.Lock()
        self._locked = False
        self._in_session = False
        self._local_username = ""
        self._unlock_event = threading.Event()
        self._unlock_prompt_active = False
        # Login approval (see _require_login_approval): how long to
        # wait for the site, and how often to ask again. Tests set
        # these small; the defaults are 5 minutes / 5 seconds.
        self._approval_timeout_seconds = LOGIN_APPROVAL_TIMEOUT_SECONDS
        self._approval_poll_seconds = LOGIN_APPROVAL_POLL_SECONDS
        # Sign-in mode (settings/security) and whether this OS
        # device is trusted for approval-only resume/unlock.
        # Trust is read from the server device record and lost
        # immediately on revocation; it is never set locally.
        self._auth_mode = "password"
        self._device_trusted = False
        self._approval_unlock_active = False
        self.os_update_check_completed = False
        self.os_update_available = False
        self.os_update_commit: Optional[str] = None
        self.os_update_error = ""

    def _refresh_wiki_best_effort(self) -> None:
        """Refresh the shared wiki from the site, never blocking startup.

        Silent either way: on failure the cached (or bundled) pages
        stay in use and the user can retry with `wiki update`.
        """
        try:
            self.wiki_sync.refresh(timeout=STARTUP_TIMEOUT_SECONDS)
        except Exception:
            pass

    def t(self, key: str, **values) -> str:
        """One translated string for this session, in its language."""
        return translate(key, self.language, **values)

    def _load_language_setting(self, user_id: str) -> None:
        """Read the account's language and apply it, best effort.

        The setting lives in Firestore at
        users/{uid}/settings/preferences (see firebase_client).
        A missing setting, an unreadable one, or no network leaves
        the session in Portuguese — a language failure never blocks
        a sign-in that already succeeded.
        """
        client = self.firebase_client
        if client is None:
            return
        get_setting = getattr(client, "get_language_setting", None)
        if not callable(get_setting):
            return
        try:
            code = get_setting(user_id)
        except Exception:
            return
        if code is not None:
            self.language = normalize_language(code)

    def _load_premium_profile(self, user_id: str) -> None:
        """Read the account's premium tier and profile, best effort.

        The tier comes from the same rules the site and the Firestore
        rules use (see admin.compute_premium_tier): the admin grant,
        plus the verified linked accounts. The profile is the user's
        own document (display name, bio, accent color, tier). A
        missing grant, missing links, a missing profile, an unreadable
        one, or no network leaves the session free with no profile —
        a premium failure never blocks a sign-in that already
        succeeded.
        """
        self.premium_tier = "free"
        self.profile = None
        client = self.firebase_client
        if client is None:
            return
        grant = None
        get_premium = getattr(client, "get_premium", None)
        if callable(get_premium):
            try:
                grant = get_premium(user_id)
            except Exception:
                grant = None
        verified_links = 0
        get_links = getattr(client, "get_linked_accounts", None)
        if callable(get_links):
            try:
                linked = get_links(user_id)
                verified_links = sum(
                    1 for item in linked if item.get("verified")
                )
            except Exception:
                verified_links = 0
        self.premium_tier = compute_premium_tier(
            is_admin=self._is_admin_uid(),
            grant=grant,
            verified_links=verified_links,
        )
        get_profile = getattr(client, "get_profile", None)
        if callable(get_profile):
            try:
                self.profile = get_profile(user_id)
            except Exception:
                self.profile = None

    def set_language(self, code: str) -> bool:
        """Write the account's language and apply it at once.

        Returns True when the write succeeded. The caller must
        already know the code is supported. A Firebase session is
        required: the setting follows the account, so there is
        nothing to write for an offline session. On failure the
        session language is left unchanged.
        """
        code = normalize_language(code)
        if not self.firebase_session_active():
            return False
        client = self.firebase_client
        if client is None:
            return False
        set_setting = getattr(client, "set_language_setting", None)
        if not callable(set_setting):
            return False
        try:
            set_setting(self.current_user_id, code)
        except Exception:
            return False
        self.language = code
        return True

    def _show_language(self) -> None:
        """Show the current language, re-reading it first.

        A change made on the site is picked up here without
        signing in again; a failed re-read shows the session
        language instead of erroring.
        """
        if self.firebase_session_active():
            self._load_language_setting(self.current_user_id)
        label = LANGUAGE_NAMES.get(self.language, self.language)
        self.output_fn(self.t("language_current", language=label))

    def _set_language_action(self, code: str) -> None:
        """Run the `language <pt|en>` action from the terminal."""
        if not self.firebase_session_active():
            self.output_fn(self.t("language_needs_signin"))
            return
        if self.set_language(code):
            label = LANGUAGE_NAMES.get(self.language, self.language)
            self.output_fn(self.t("language_changed", language=label))
        else:
            self.output_fn(self.t("language_not_saved"))

    # --- Profile (users/{uid}/profile/main) and @nick ---

    def _default_profile_name(self) -> str:
        """The display name a new profile starts with: the email
        local part (before @), up to 30 characters. The user changes
        it with `perfil nome <nome>` or on the site."""
        email = self.current_user_email or ""
        name = email.split("@")[0].strip()
        if not name:
            name = "Utilizador"
        return name[:30]

    def premium_accent_hex(self) -> Optional[str]:
        """The session's accent color as a hex value, or None.

        Only Premium and Plus profiles carry a color (see
        admin.profile_accent_hex); free and Starter users get None
        and keep the default accent. The desktop reads this to
        paint itself.
        """
        return profile_accent_hex(self.profile)

    def set_profile_accent(self, key: str) -> bool:
        """Write the profile accent color (Premium/Plus only).

        Returns True when the write succeeded. The caller must
        already know the key is in the fixed palette. A profile
        that does not exist yet is created with the default display
        name; the user changes the name with `perfil nome <nome>`.
        """
        if not self.firebase_session_active():
            return False
        if self.premium_tier not in PREMIUM_TIERS:
            return False
        if not is_valid_accent_key(key):
            return False
        profile = self.profile or {}
        name = profile.get("displayName") or self._default_profile_name()
        bio = profile.get("bio", "") if isinstance(profile, dict) else ""
        nick = profile.get("nick", "") if isinstance(profile, dict) else ""
        minecraft_name = (
            profile.get("minecraftName", "")
            if isinstance(profile, dict)
            else ""
        )
        listed = (
            bool(profile.get("listed")) if isinstance(profile, dict) else False
        )
        client = self.firebase_client
        if client is None:
            return False
        set_profile = getattr(client, "set_profile", None)
        if not callable(set_profile):
            return False
        try:
            set_profile(
                self.current_user_id,
                name,
                bio,
                key,
                self.premium_tier,
                nick,
                minecraft_name,
                listed,
            )
        except Exception:
            return False
        self.profile = {
            "displayName": name,
            "bio": bio,
            "accentColor": key,
            "tier": self.premium_tier,
            "nick": nick,
            "minecraftName": minecraft_name,
            "listed": listed,
        }
        self._sync_directory()
        return True

    def _resolve_uid_arg(self, client, value: str) -> Optional[str]:
        """A command's <uid|@nick> argument as a UID, or None.

        A raw UID passes through unchanged (it always worked). An
        @nick is resolved through the nicks registry; when nobody
        has that nick, the honest not-found message is shown and
        None comes back, so the caller simply stops. Resolution
        needs the network, which is why it lives here and not in
        the command engine.
        """
        if not value.startswith("@"):
            return value
        nick = value[1:].lower()
        resolve = getattr(client, "resolve_nick", None)
        uid = resolve(nick) if callable(resolve) else None
        if not uid:
            self.output_fn(self.t("nick_not_found", nick="@" + nick))
            return None
        return uid

    def _claim_nick(self, client, nick: str) -> bool:
        """Claim one exact @nick for the signed-in user.

        True when the claim landed (or the nick is already ours);
        False when somebody else has it. Network errors raise.
        """
        resolve = getattr(client, "resolve_nick", None)
        if callable(resolve) and resolve(nick) == self.current_user_id:
            return True
        claim = getattr(client, "claim_nick", None)
        if not callable(claim):
            return False
        return bool(claim(nick))

    def _ensure_own_nick(self) -> None:
        """Give the signed-in user an @nick if they have none.

        The site assigns the nick ("dado pelo site"); the OS does
        the same best-effort when the profile is shown, so a
        terminal-only user is findable too. The nick is generated
        from the display name (or the email) and uniquified with
        a numeric suffix; a claim race just moves to the next
        candidate. Any failure (no network, rules not republished
        yet) leaves the profile as it was — the next visit tries
        again, and nothing else breaks.
        """
        profile = self.profile if isinstance(self.profile, dict) else {}
        if is_valid_nick(profile.get("nick")):
            return
        client = self.firebase_client
        if client is None or not self.current_user_id:
            return
        name = profile.get("displayName") or self._default_profile_name()
        bio = profile.get("bio", "")
        color = profile_accent_key(profile)
        base = sanitize_nick_base(name)
        try:
            # Capped: if every claim is refused (the rules are not
            # republished yet), this must give up, not loop forever.
            for attempt, candidate in enumerate(nick_candidates(base)):
                if attempt >= 20:
                    return
                if not self._claim_nick(client, candidate):
                    continue
                client.set_profile(
                    self.current_user_id,
                    name,
                    bio,
                    color,
                    self.premium_tier,
                    candidate,
                    profile.get("minecraftName", ""),
                    bool(profile.get("listed")),
                )
                self.profile = {
                    "displayName": name,
                    "bio": bio,
                    "accentColor": color,
                    "tier": self.premium_tier,
                    "nick": candidate,
                    "minecraftName": profile.get("minecraftName", ""),
                    "listed": bool(profile.get("listed")),
                }
                self._sync_directory()
                return
        except Exception:
            return

    def _show_profile(self) -> None:
        """Show the signed-in user's profile, re-reading it first.

        A change made on the site is picked up here without
        signing in again; a failed re-read shows the session
        profile instead of erroring.
        """
        if not self.firebase_session_active():
            self.output_fn(self.t("perfil_no_session"))
            return
        self._load_premium_profile(self.current_user_id)
        self._ensure_own_nick()
        profile = self.profile
        if profile is None:
            self.output_fn(self.t("perfil_no_profile"))
            return
        self.output_fn(
            self.t("perfil_name", name=profile.get("displayName", ""))
        )
        nick = profile.get("nick", "")
        if is_valid_nick(nick):
            self.output_fn(self.t("perfil_nick", nick=nick))
        else:
            self.output_fn(self.t("perfil_nick_none"))
        bio = profile.get("bio", "")
        if bio:
            self.output_fn(self.t("perfil_bio", bio=bio))
        else:
            self.output_fn(self.t("perfil_bio_empty"))
        minecraft_name = profile.get("minecraftName", "")
        if minecraft_name:
            self.output_fn(
                self.t("perfil_minecraft", name=minecraft_name)
            )
        else:
            self.output_fn(self.t("perfil_minecraft_none"))
        self.output_fn(
            self.t(
                "perfil_listed_on"
                if profile.get("listed")
                else "perfil_listed_off"
            )
        )
        tier = profile.get("tier", "free")
        if tier in PREMIUM_LEVEL_LABELS:
            label = PREMIUM_LEVEL_LABELS[tier]
        elif tier == "free":
            label = self.t("perfil_tier_free")
        else:
            label = tier
        self.output_fn(self.t("perfil_tier", tier=label))
        if tier in PREMIUM_TIERS:
            self.output_fn(
                self.t(
                    "perfil_color",
                    color=profile_accent_key(profile),
                )
            )
        else:
            self.output_fn(self.t("perfil_color_default"))

    def _set_profile_field(self, field: str, value: str) -> None:
        """Run one `perfil set:<field>:<value>` action from the
        terminal. The engine already validated the shape; this
        method gates the color on the Premium tier and writes the
        profile with the session tier, so the rules accept it. A
        profile that does not exist yet is created with the default
        display name (the email local part).
        """
        if not self.firebase_session_active():
            self.output_fn(self.t("perfil_no_session"))
            return
        if field == "color" and self.premium_tier not in PREMIUM_TIERS:
            self.output_fn(self.t("perfil_color_needs_premium"))
            return
        profile = self.profile or {}
        name = profile.get("displayName") or self._default_profile_name()
        bio = profile.get("bio", "") if isinstance(profile, dict) else ""
        color = profile_accent_key(profile)
        nick = profile.get("nick", "") if isinstance(profile, dict) else ""
        minecraft_name = (
            profile.get("minecraftName", "")
            if isinstance(profile, dict)
            else ""
        )
        listed = (
            bool(profile.get("listed")) if isinstance(profile, dict) else False
        )
        old_nick = nick
        if field == "name":
            name = value
        elif field == "bio":
            bio = value
        elif field == "color":
            color = value
        elif field == "nick":
            nick = value
        elif field == "minecraft":
            minecraft_name = value
        else:
            self.output_fn(self.t("perfil_usage"))
            return
        client = self.firebase_client
        if client is None:
            self.output_fn(self.t("perfil_save_failed"))
            return
        set_profile = getattr(client, "set_profile", None)
        if not callable(set_profile):
            self.output_fn(self.t("perfil_save_failed"))
            return
        if field == "nick" and nick != old_nick:
            # Claim the new nick first (create-only in the
            # registry, so a taken nick is refused), then save
            # the profile, then free the old nick. If the profile
            # save fails after the claim, the user briefly owns
            # both nicks and the next save fixes it.
            try:
                claimed = self._claim_nick(client, nick)
            except Exception:
                self.output_fn(self.t("perfil_save_failed"))
                return
            if not claimed:
                self.output_fn(
                    self.t("perfil_nick_taken", nick="@" + nick)
                )
                return
        try:
            set_profile(
                self.current_user_id,
                name,
                bio,
                color,
                self.premium_tier,
                nick,
                minecraft_name,
                listed,
            )
        except Exception:
            self.output_fn(self.t("perfil_save_failed"))
            return
        if field == "nick" and old_nick and old_nick != nick:
            delete_nick = getattr(client, "delete_nick", None)
            if callable(delete_nick):
                try:
                    delete_nick(old_nick)
                except Exception:
                    pass
        self.profile = {
            "displayName": name,
            "bio": bio,
            "accentColor": color,
            "tier": self.premium_tier,
            "nick": nick,
            "minecraftName": minecraft_name,
            "listed": listed,
        }
        if field == "name":
            self.output_fn(self.t("perfil_name_saved", name=name))
        elif field == "bio":
            self.output_fn(self.t("perfil_bio_saved"))
        elif field == "color":
            self.output_fn(self.t("perfil_color_saved", color=color))
        elif field == "nick":
            self.output_fn(self.t("perfil_nick_saved", nick=nick))
        elif field == "minecraft":
            if minecraft_name:
                self.output_fn(
                    self.t("perfil_minecraft_saved", name=minecraft_name)
                )
            else:
                self.output_fn(self.t("perfil_minecraft_cleared"))
        # Name/nick/minecraft/tier changes mirror into the
        # public directory while listed.
        self._sync_directory()

    def _load_profiles(self, uids) -> Dict[str, Dict[str, Any]]:
        """Read the profiles of the given users, best effort.

        Any signed-in user may read a profile (the rules allow it),
        so friends' names, colors and badges resolve here. A
        missing profile, an unreadable one, or no network is
        skipped silently — the caller falls back to the email or
        the shortened UID.
        """
        profiles: Dict[str, Dict[str, Any]] = {}
        client = self.firebase_client
        if client is None or not self.firebase_session_active():
            return profiles
        get_profile = getattr(client, "get_profile", None)
        if not callable(get_profile):
            return profiles
        for uid in dict.fromkeys(uids):
            if not uid:
                continue
            try:
                profile = get_profile(uid)
            except Exception:
                continue
            if profile is not None:
                profiles[uid] = profile
        return profiles

    # --- Presença online + lista pública (Batch B) ---

    def _write_presence(self, online: bool) -> None:
        """Publish presence/{uid} (where: 'os'), best effort.

        Written at sign-in, on the 45 s notification poll while
        signed in (the heartbeat), and offline at logout. One
        node per account shared with the app/site: last writer
        wins, heartbeats re-assert. A local opt-out
        (app_state presence_opt_out = '1') stops the OS writing;
        the app/site toggles are per-surface. Never raises:
        presence must not block a session.
        """
        client = self.firebase_client
        uid = self.current_user_id
        if client is None or not uid or uid in {"offline", "offline-exit"}:
            return
        if not getattr(client, "is_authenticated", False):
            return
        try:
            if self.store._app_state_value("presence_opt_out") == "1":
                return
        except Exception:
            pass
        set_presence = getattr(client, "set_presence", None)
        if not callable(set_presence):
            return
        try:
            set_presence(uid, online)
        except Exception:
            pass

    def _sync_directory(self) -> None:
        """Mirror the profile into directory/{uid} while listed.

        The opt-in public list: listed + a claimed @nick writes
        the entry (tier = the session's computed tier, as the
        rules require); anything else deletes it, so leaving
        the list is immediate. Best effort, never raises.
        """
        client = self.firebase_client
        uid = self.current_user_id
        profile = self.profile if isinstance(self.profile, dict) else None
        if client is None or not uid or profile is None:
            return
        if not getattr(client, "is_authenticated", False):
            return
        try:
            if profile.get("listed") and is_valid_nick(profile.get("nick")):
                set_entry = getattr(client, "set_directory_entry", None)
                if callable(set_entry):
                    set_entry(
                        uid,
                        profile["nick"],
                        profile.get("displayName")
                        or self._default_profile_name(),
                        self.premium_tier,
                        profile.get("minecraftName", ""),
                    )
            else:
                delete_entry = getattr(
                    client, "delete_directory_entry", None
                )
                if callable(delete_entry):
                    delete_entry(uid)
        except Exception:
            pass

    def _load_presences(self, uids) -> Dict[str, Dict[str, Any]]:
        """Read presence for the given users, best effort."""
        presences: Dict[str, Dict[str, Any]] = {}
        client = self.firebase_client
        if client is None or not self.firebase_session_active():
            return presences
        get_presence = getattr(client, "get_presence", None)
        if not callable(get_presence):
            return presences
        for uid in dict.fromkeys(uids):
            if not uid:
                continue
            try:
                presence = get_presence(uid)
            except Exception:
                continue
            if isinstance(presence, dict):
                presences[uid] = presence
        return presences

    # --- Pedra-papel-tesoura (Premium/Plus only) ---

    def _show_ppt_score(self) -> None:
        """Show the session score (``ppt`` with no choice)."""
        score = self._ppt_score
        if score["wins"] + score["losses"] + score["draws"] == 0:
            self.output_fn(self.t("ppt_score_empty"))
            return
        self.output_fn(
            self.t(
                "ppt_score",
                wins=score["wins"],
                losses=score["losses"],
                draws=score["draws"],
            )
        )

    def _play_ppt(self, choice: str, rng=None) -> None:
        """Play one round against the computer and update the
        session score. The engine already gated the command on the
        Premium tier and validated the choice; ``rng`` is only for
        tests (a seeded random generator)."""
        computer = ppt_computer_choice(rng)
        result = ppt_result(choice, computer)
        if result == "win":
            self._ppt_score["wins"] += 1
            result_text = self.t("ppt_win")
        elif result == "lose":
            self._ppt_score["losses"] += 1
            result_text = self.t("ppt_lose")
        else:
            self._ppt_score["draws"] += 1
            result_text = self.t("ppt_draw")
        self.output_fn(
            self.t(
                "ppt_round",
                player=PPT_LABELS.get(choice, choice),
                computer=PPT_LABELS.get(computer, computer),
                result=result_text,
                wins=self._ppt_score["wins"],
                losses=self._ppt_score["losses"],
                draws=self._ppt_score["draws"],
            )
        )

    def run(self) -> None:
        self.output_fn(self.t("banner"))
        if self.wiki_auto_refresh:
            self._refresh_wiki_best_effort()
        self._show_update_summary()
        try:
            while True:
                username = self._login()
                if username is None:
                    return
                if self.admin_mode:
                    # The admin sees at once that this is an admin
                    # session (account, device, premium).
                    self._show_admin_status()
                if self.desktop_on_login:
                    self.open_desktop()
                if not self._session(username):
                    return
                self.current_user_id = ""
        except (EOFError, KeyboardInterrupt):
            self.output_fn(self.t("session_ended"))

    def open_desktop(self) -> bool:
        """Signal the window UI to show the desktop (boot splash first).

        This is an internal UI action, not a terminal command: there is no
        `start os` command any more. Returns False in --terminal mode, where
        there is no window UI to signal.
        """
        if self.ui_action_fn is None:
            return False
        self.ui_action_fn("open_desktop")
        return True

    def _setup_first_local_account(self) -> None:
        """Guide a brand-new install through creating its first local user.

        Only runs when LocalStore has no local accounts at all; otherwise it
        returns immediately. The local account is stored only on this
        computer (PBKDF2-hashed in the local SQLite database, never
        uploaded) and is created before the Firebase login step. Passwords
        are read masked and never printed.
        """
        if self.store.has_accounts():
            return
        self.output_fn(
            "Bem-vindo ao C_A OS. Esta parece ser uma instalação nova, por isso "
            "vamos primeiro criar um utilizador local neste computador."
        )
        self.output_fn(
            "O utilizador local fica guardado apenas aqui; a palavra-passe "
            "nunca é mostrada nem enviada para lado nenhum."
        )
        password = ""
        confirmation = ""
        try:
            while True:
                username = self.input_fn(
                    "Nome de utilizador local "
                    "(3 a 32 caracteres, letras, números, hífen ou sublinhado): "
                ).strip()
                password = self.password_fn(
                    "Palavra-passe local (mínimo 8 caracteres): "
                )
                confirmation = self.password_fn(
                    "Confirma a palavra-passe local: "
                )
                if password != confirmation:
                    self.output_fn("As palavras-passe não coincidem. Tenta novamente.")
                    continue
                try:
                    self.store.create_account(username, password)
                except ValueError as error:
                    self.output_fn(str(error) + " Tenta novamente.")
                    continue
                try:
                    self.store.set_local_username(username)
                except Exception:
                    pass
                self.output_fn(
                    "Utilizador local '" + username + "' criado neste computador."
                )
                return
        finally:
            # Clear the secrets from local variables as soon as they are
            # no longer needed (strings are immutable, so this drops the
            # references rather than wiping memory byte by byte).
            password = ""
            confirmation = ""

    def _login(self) -> Optional[str]:
        self._setup_first_local_account()
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            # A device revoked on the C_A Shield site refuses even offline:
            # the revoked flag seen on the server is cached locally.
            if self.store.is_device_revoked_cached():
                self.output_fn(self.t("device_revoked"))
                return None
            while True:
                choice = self.input_fn(self.t("offline_prompt")).strip()
                if choice.lower() == "wiki" or choice.lower().startswith("wiki "):
                    self.output_fn(self.engine.execute(choice).output)
                    continue
                if choice.lower() in {"s", "sim", "y", "yes"}:
                    self.current_user_email = "offline"
                    self.current_user_id = "offline"
                    self.output_fn(self.t("offline_started"))
                    return "offline"
                if not choice or choice.lower() in {"n", "não", "nao", "off"}:
                    self.current_user_id = "offline-exit"
                    return None
                self.output_fn(self.t("offline_answer"))
        while True:
            # A lockout from this session also applies to a fresh _login()
            # call: after 5 failures the prompt is not offered again.
            if self._failed_firebase_logins >= MAX_FAILED_FIREBASE_LOGINS:
                self.output_fn(
                    self.t(
                        "too_many_attempts",
                        max=MAX_FAILED_FIREBASE_LOGINS,
                    )
                )
                return None
            mode_input = self.input_fn(self.t("login_prompt")).strip()
            if mode_input.lower() == "wiki" or mode_input.lower().startswith("wiki "):
                self.output_fn(self.engine.execute(mode_input).output)
                continue
            mode = mode_input or "1"
            if mode not in {"1", "2"}:
                self.output_fn(self.t("choose_1_or_2"))
                continue
            email = self.input_fn(self.t("email_prompt")).strip()
            password = self.password_fn(self.t("password_prompt"))
            confirmation = ""
            if mode == "2":
                confirmation = self.password_fn(
                    self.t("confirm_password_prompt")
                )
                if password != confirmation:
                    self.output_fn(self.t("passwords_do_not_match"))
                    password = ""
                    confirmation = ""
                    continue
                if len(password) < MIN_FIREBASE_PASSWORD_LENGTH:
                    self.output_fn(
                        self.t(
                            "password_too_short",
                            min=MIN_FIREBASE_PASSWORD_LENGTH,
                        )
                    )
                    password = ""
                    confirmation = ""
                    continue
            try:
                user_id = self.authenticate_firebase(
                    email, password, register=mode == "2"
                )
            except FirebaseError as error:
                self._failed_firebase_logins += 1
                # Failed sign-ins have no session yet, so they cannot
                # go to Firestore: they are recorded locally, with
                # the reason only — never the password.
                if self._failed_firebase_logins >= MAX_FAILED_FIREBASE_LOGINS:
                    reason = "locked_out"
                elif "ligação" in str(error) or "ligacao" in str(error):
                    reason = "network"
                else:
                    reason = "wrong_password"
                try:
                    self.store.record_failed_login(email, reason)
                except Exception:
                    pass
                self.firebase_logout()
                self.output_fn("Firebase: " + str(error))
                if self._failed_firebase_logins >= MAX_FAILED_FIREBASE_LOGINS:
                    self.output_fn(
                        self.t(
                            "too_many_attempts",
                            max=MAX_FAILED_FIREBASE_LOGINS,
                        )
                    )
                    return None
                continue
            finally:
                password = ""
                confirmation = ""
            self._failed_firebase_logins = 0
            self._session_revoked = False
            if not self._check_device_not_revoked(user_id):
                # Tell the owner (alert record + phone push) before
                # signing out; best-effort, refusal unchanged.
                self._report_revoked_device(
                    user_id, "revoked_device_login"
                )
                self.firebase_logout()
                self.output_fn(self.t("device_revoked"))
                return None
            # Punishment (phase 5): a suspended or banned account
            # cannot sign in — the reason is always shown. A warning
            # never blocks login; it is shown after login instead.
            punishment = self._check_punishment_at_login(user_id)
            if punishment is not None and punishment.get("active"):
                ptype = punishment.get("type")
                reason = (punishment.get("reason") or "").strip()
                if ptype in {"suspend", "ban"}:
                    self.firebase_logout()
                    word = (
                        self.t("word_suspended")
                        if ptype == "suspend"
                        else self.t("word_banned")
                    )
                    suffix = ": " + reason if reason else "."
                    self.output_fn(
                        self.t("account_blocked", word=word, suffix=suffix)
                    )
                    return None
                if ptype == "warn":
                    self._session_punishment = punishment
                    self._login_warning = reason
            # Admin mode (python main.py --admin): after the device
            # and punishment checks — a revoked device or a suspended
            # account is refused first, even for the admin — only the
            # admin UID gets in. Anyone else is signed out at once
            # and refused, and never reaches the terminal, the
            # desktop or any admin command. The check is the same
            # UID check the admin commands use (never the email).
            if self.admin_mode and not self._is_admin_uid():
                self.firebase_logout()
                self.output_fn(self.t("admin_only_entry"))
                return None
            try:
                self._activate_if_needed(user_id)
            except (FirebaseError, ValueError) as error:
                self.firebase_logout()
                self.output_fn("Ativação: " + str(error))
                continue
            self._register_device(user_id)
            # Per-account language: read the account's setting now,
            # before the approval wait, so the approval messages
            # below are already in the account's language. A missing
            # or unreadable setting leaves the session in Portuguese.
            self._load_language_setting(user_id)
            # Premium tier and profile: read the grant, the verified
            # linked accounts and the profile now, so the terminal
            # and the desktop know the tier from the start. A
            # failure here leaves the session free — it never blocks
            # a sign-in that already succeeded.
            self._load_premium_profile(user_id)
            # Login approval 2FA: when the user turned it on, the
            # sign-in waits for the site to approve it. A refusal
            # here returns None (already signed out).
            method = self._require_login_approval(user_id)
            if method is None:
                return None
            self.current_user_id = user_id
            # Batch B: publish presence (where: 'os') and keep the
            # opt-in public directory in sync with the profile
            # and the tier just computed. Best effort.
            self._write_presence(True)
            self._sync_directory()
            # The 5-minute revocation clock starts at sign-in.
            self._last_revocation_check = self._monotonic()
            self._last_punishment_check = self._monotonic()
            # The notification inbox is checked right away, so
            # entries that arrived while the OS was off ring at
            # sign-in instead of waiting out the poll interval.
            self._last_notification_check = 0.0
            self._seen_alert_ids = None
            self._seen_site_approval_ids = set()
            # A successful sign-in is written to the user's Firestore
            # access log (when, from which device, with which method).
            # Best-effort: a log failure never refuses a sign-in that
            # already succeeded.
            try:
                if self.firebase_client is not None:
                    self.firebase_client.log_access(
                        user_id, self.store.ensure_device_id(), method
                    )
            except Exception:
                pass
            self.output_fn(
                self.t("session_started", email=self.current_user_email)
            )
            if self._login_warning:
                self.output_fn(
                    self.t("admin_warning", warning=self._login_warning)
                )
                self._last_warn_shown = (
                    self._session_punishment or {}
                ).get("issuedAt")
                self._login_warning = None
            # Remote installs queued on the site are picked up here,
            # before the desktop opens, so a newly installed app is
            # already in the Start menu. Best-effort: failures never
            # block the login.
            self.process_pending_installs()
            return user_id

    @property
    def session_revoked(self) -> bool:
        """True once the server has said this device is revoked."""
        return self._session_revoked

    def firebase_session_active(self) -> bool:
        """True when a Firebase session is signed in for this terminal."""
        client = self.firebase_client
        return bool(
            client is not None
            and client.is_authenticated
            and self.current_user_id not in {"", "offline", "offline-exit"}
        )

    def revocation_check_due(self) -> bool:
        """True when 5 minutes passed since the last revocation check."""
        return (
            self._monotonic() - self._last_revocation_check
            >= REVOCATION_CHECK_INTERVAL_SECONDS
        )

    def maybe_check_revocation(self, force: bool = False) -> bool:
        """Re-check whether this device was revoked, mid-session.

        Returns True only when the server explicitly says the device
        record has revoked=true. Any failure to reach the server is
        fail-open: the session continues, and only an explicit revoked
        flag ends it. Never raises. Thread-safe: the window UI polls
        this from a worker thread while the session loop may call it
        too, so the check itself is guarded by a lock.
        """
        if self._session_revoked:
            return True
        client = self.firebase_client
        if client is None or not client.is_authenticated:
            return False
        uid = self.current_user_id or client.local_id
        if not uid or uid in {"", "offline", "offline-exit"}:
            return False
        get_device = getattr(client, "get_device", None)
        if not callable(get_device):
            return False
        with self._revocation_lock:
            if not force and not self.revocation_check_due():
                return False
            self._last_revocation_check = self._monotonic()
            try:
                record = get_device(uid, self.store.ensure_device_id())
            except Exception:
                return False
        if record is None:
            return False
        revoked = bool(record.get("revoked"))
        self._device_trusted = bool(record.get("trusted")) and not revoked
        try:
            self.store.set_device_revoked_cached(revoked)
        except Exception:
            pass
        if revoked and not self._session_revoked:
            self._session_revoked = True
            # First time the server says revoked mid-session:
            # record + push the alert once (the flag above stops
            # repeats). Best-effort; the session still ends.
            self._report_revoked_device(
                uid, "revoked_device_session_ended"
            )
        return revoked

    def punishment_check_due(self) -> bool:
        """True when 5 minutes passed since the last punishment check."""
        return (
            self._monotonic() - self._last_punishment_check
            >= REVOCATION_CHECK_INTERVAL_SECONDS
        )

    def maybe_check_punishment(
        self, force: bool = False
    ) -> Optional[Dict[str, Any]]:
        """Re-check whether this account was punished, mid-session.

        Returns the active punishment record when one exists, else
        None. A lifted punishment clears the stored record at the
        next check. Any failure to reach the server is fail-open:
        the last known record stands, and only an explicit active
        punishment from the server ends a session. Never raises.
        Thread-safe.
        """
        client = self.firebase_client
        if client is None or not client.is_authenticated:
            return self._session_punishment
        uid = self.current_user_id or client.local_id
        if not uid or uid in {"", "offline", "offline-exit"}:
            return self._session_punishment
        get_punishment = getattr(client, "get_punishment", None)
        if not callable(get_punishment):
            return self._session_punishment
        with self._punishment_lock:
            if not force and not self.punishment_check_due():
                return self._session_punishment
            self._last_punishment_check = self._monotonic()
            try:
                record = get_punishment(uid)
            except Exception:
                return self._session_punishment
        if record is None or not record.get("active"):
            self._session_punishment = None
            return None
        self._session_punishment = record
        return record

    def _check_punishment_at_login(
        self, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """Read this account's punishment record at login.

        Returns the record (active or not) or None when there is
        none or it cannot be read. An unreadable record fails
        open — the same bootstrapping reason as login approval:
        the record can only exist if the rules allowed writing it,
        so an unreadable record means none was ever written (for
        example the new rules are not published yet). The periodic
        check applies it as soon as the server answers.
        """
        client = self.firebase_client
        if client is None:
            return None
        get_punishment = getattr(client, "get_punishment", None)
        if not callable(get_punishment):
            return None
        try:
            return get_punishment(user_id)
        except Exception:
            return None

    @property
    def lock_timeout_minutes(self) -> int:
        """Auto-lock timeout in minutes (0 disables it)."""
        try:
            raw = self.store._app_state_value("lock_timeout_minutes")
        except Exception:
            return LOCK_TIMEOUT_DEFAULT_MINUTES
        if raw is None:
            return LOCK_TIMEOUT_DEFAULT_MINUTES
        try:
            value = int(raw)
        except ValueError:
            return LOCK_TIMEOUT_DEFAULT_MINUTES
        return max(0, min(LOCK_TIMEOUT_MAX_MINUTES, value))

    def set_lock_timeout_minutes(self, minutes: int) -> bool:
        """Store a new auto-lock timeout (0–480 minutes)."""
        if not 0 <= minutes <= LOCK_TIMEOUT_MAX_MINUTES:
            return False
        try:
            self.store._set_app_state_value(
                "lock_timeout_minutes", str(minutes)
            )
        except Exception:
            return False
        return True

    def note_activity(self) -> None:
        """Restart the inactivity clock (a command was typed or run)."""
        self._last_activity = self._monotonic()

    @contextmanager
    def _busy(self) -> Iterator[None]:
        """Mark a long operation the user started as running.

        While busy the auto-lock timer is paused, so an install,
        update or sync the user started is never interrupted by
        the lock. The clock restarts when the operation finishes
        (see the note_activity call in _session).
        """
        with self._busy_lock:
            self._busy_count += 1
        try:
            yield
        finally:
            with self._busy_lock:
                self._busy_count = max(0, self._busy_count - 1)

    @property
    def current_local_username(self) -> str:
        """The local account this computer's session unlocks with.

        Recorded at first-run setup; older installs fall back to
        the first local account in the database. Empty when this
        computer has no local account yet (before first setup).
        """
        try:
            stored = self.store.get_local_username()
        except Exception:
            stored = None
        if stored:
            return stored
        try:
            names = self.store.list_usernames()
        except Exception:
            return ""
        return names[0] if names else ""

    def auto_lock_due(self) -> bool:
        """True when the session has been idle past the timeout.

        Never true while locked already, while a long operation
        is running, when the timeout is 0 (disabled), before a
        session has a local account to unlock with, or outside a
        running session (never at the login prompt).
        """
        if not self._in_session:
            return False
        if self._locked or not self._local_username:
            return False
        timeout = self.lock_timeout_minutes
        if timeout <= 0:
            return False
        with self._busy_lock:
            if self._busy_count > 0:
                return False
        return (
            self._monotonic() - self._last_activity >= timeout * 60
        )

    def request_lock(self) -> None:
        """Lock the session now (manual `lock` or the UI poll).

        In window mode this also asks the UI to show the lock
        overlay; in terminal mode the next loop iteration prompts
        for the local password. Signalling twice is harmless: an
        overlay that is already up is not shown again.
        """
        self._locked = True
        if self.ui_action_fn is not None and not self._unlock_prompt_active:
            try:
                self._unlock_prompt_active = True
                self._unlock_event.clear()
                self.ui_action_fn("lock_screen")
            except Exception:
                self._unlock_prompt_active = False

    def unlock_from_ui(self) -> None:
        """Release a lock the window UI verified (overlay success)."""
        self._unlock_event.set()
        self._unlock_prompt_active = False
        self.note_activity()

    def _approval_only_unlock_available(self) -> bool:
        """True when this locked session may unlock by approval.

        Only in approval-only mode, with a live Firebase session
        on a server-trusted, unrevoked OS device. The approving
        session is another authenticated session (app/site); a
        denial, timeout or cancel never unlocks by approval.
        """
        return (
            self._auth_mode == "approval-only"
            and self._device_trusted
            and not self._session_revoked
            and self.firebase_session_active()
        )

    def _try_approval_unlock(self) -> bool:
        """Ask another session to approve unlocking; True if approved."""
        uid = self.current_user_id
        if not uid or not self._approval_only_unlock_available():
            return False
        self._approval_unlock_active = True
        try:
            return self._wait_for_approval(uid, "unlock")
        finally:
            self._approval_unlock_active = False

    def _lock_session(self) -> None:
        """Block the session until approval or the local password.

        In approval-only mode on a trusted device, another
        authenticated session can approve the unlock first
        (source "unlock"); denial, expiry or cancel does not
        unlock, and the local password remains the recovery
        fallback. Other modes keep the original behaviour:
        unlock verifies the LOCAL account password through
        LocalStore — never the Firebase password. In window mode
        the overlay asks for the password while approval is
        pending; an approval closes it through the UI action.
        """
        if not self._local_username:
            self._locked = False
            self.output_fn(self.t("lock_no_local_user"))
            return
        self._locked = True
        if self.ui_action_fn is not None:
            if not self._unlock_event.is_set() and not self._unlock_prompt_active:
                self._unlock_event.clear()
                self._unlock_prompt_active = True
                try:
                    self.ui_action_fn("lock_screen")
                except Exception:
                    self._unlock_prompt_active = False
            if self._approval_only_unlock_available():
                # Run approval beside the overlay: whichever
                # succeeds first unlocks. The overlay password
                # stays available as recovery if approval is
                # denied, expires or cannot be requested.
                def approve_unlock() -> None:
                    if self._try_approval_unlock():
                        self._unlock_event.set()
                        try:
                            self.ui_action_fn("unlock_screen")
                        except Exception:
                            pass

                threading.Thread(
                    target=approve_unlock, daemon=True
                ).start()
            self._unlock_event.wait()
        else:
            if self._approval_only_unlock_available():
                self.output_fn(self.t("lock_approval_waiting"))
                if self._try_approval_unlock():
                    self._locked = False
                    self._unlock_prompt_active = False
                    self.note_activity()
                    self.output_fn(self.t("lock_unlocked_approval"))
                    return
                self.output_fn(self.t("lock_approval_fallback"))
            self.output_fn(self.t("lock_locked"))
            while True:
                password = self.password_fn(self.t("lock_password_prompt"))
                if self.store.verify_account(self._local_username, password):
                    break
                self.output_fn(self.t("lock_wrong_password"))
        self._locked = False
        self._unlock_prompt_active = False
        self.note_activity()
        self.output_fn(self.t("lock_unlocked"))

    def lock_now(self) -> None:
        """Lock immediately (the `lock` command)."""
        if not self._local_username:
            self.output_fn(self.t("lock_no_local_user"))
            return
        self.output_fn(self.t("lock_starting"))
        self.request_lock()
        self._lock_session()

    def _check_device_not_revoked(self, user_id: str) -> bool:
        """Return True when this device may sign in, False when revoked.

        Reads the device record from Firestore when online. A revoked flag
        seen on the server is cached locally, so a device that was revoked
        once also refuses offline. When the record cannot be read (offline
        or no record yet), the cached flag is the fallback: a device never
        seen revoked is allowed, which is a known offline gap — see
        SECURITY.md.
        """
        if self.firebase_client is None:
            return not self.store.is_device_revoked_cached()
        get_device = getattr(self.firebase_client, "get_device", None)
        record = None
        if callable(get_device):
            try:
                record = get_device(user_id, self.store.ensure_device_id())
            except FirebaseError:
                record = None
        if record is not None:
            revoked = bool(record.get("revoked"))
            self._device_trusted = (
                bool(record.get("trusted")) and not revoked
            )
            self.store.set_device_revoked_cached(revoked)
            return not revoked
        return not self.store.is_device_revoked_cached()

    def _device_name(self) -> str:
        """This computer's name, as shown on the site and in approvals."""
        name = platform.node() or "dispositivo"
        system_name = platform.system()
        if system_name:
            name = name + " (" + system_name + ")"
        return name

    def _send_push_notification(
        self, user_id: str, payload: Dict[str, Any]
    ) -> bool:
        """Best-effort Web Push to the owner's phone. Never raises.

        The PWA stores the subscription and a per-user VAPID
        keypair in users/{uid}/settings/push when the user
        enables notifications; the OS sends the push itself
        (see webpush.py) — no push server, no Blaze, no
        Functions. Reading another user's settings/push only
        works for an accepted friend with friendPush on (direct
        friend push); the rules refuse everyone else. A missing/disabled subscription, a gone
        subscription (404/410) or any network failure is simply
        dropped: notifications must never block a login, an
        approval wait or a revocation refusal. Returns True
        only when the push service accepted the message, so
        inbox polling can mark an entry rung (notifiedAt) only
        after a real ring and retry on a later poll otherwise.
        """
        client = self.firebase_client
        if client is None or not user_id:
            return False
        get_settings = getattr(client, "get_push_settings", None)
        if not callable(get_settings):
            return False
        try:
            settings = get_settings(user_id)
            if not settings:
                return False
            from .webpush import send_web_push

            status = send_web_push(settings, payload)
            return status in (200, 201, 202)
        except Exception:
            return False

    def _notify_login_approval(
        self,
        user_id: str,
        request_id: str,
        device_name: str,
        source: str = "os",
    ) -> None:
        """Push the pending approval to the phone's notification centre."""
        unlock = source == "unlock"
        self._send_push_notification(
            user_id,
            {
                "title": (
                    "Pedido de desbloqueio — C_A Shield"
                    if unlock
                    else "Pedido de login — C_A Shield"
                ),
                "body": (
                    device_name
                    + (
                        " quer desbloquear a sessão. "
                        if unlock
                        else " quer entrar no C_A OS. "
                    )
                    + "Toca para aprovar ou recusar."
                ),
                "tag": "login-approval-" + request_id,
                "url": "./#shield",
            },
        )

    def _report_revoked_device(self, user_id: str, alert_type: str) -> None:
        """Record + push a revoked-device alert. Never raises.

        Writes users/{uid}/securityAlerts/{id} (type, deviceId,
        deviceName, createdAt — never an IP or a credential) in
        the owner's own area and pushes it to their phone, so a
        revoked device trying to get in is visible in the app
        Shield tab and in the phone's notification centre. The
        refusal itself is unchanged and never waits on this.
        """
        client = self.firebase_client
        if client is None or not user_id:
            return
        device_id = ""
        try:
            device_id = self.store.ensure_device_id()
        except Exception:
            device_id = ""
        device_name = self._device_name()
        create_alert = getattr(client, "create_security_alert", None)
        if callable(create_alert):
            try:
                create_alert(user_id, alert_type, device_id, device_name)
            except Exception:
                pass
        if alert_type == "revoked_device_session_ended":
            title = "Sessão terminada — dispositivo revogado"
            body = (
                device_name
                + " foi revogado e a sessão foi encerrada."
            )
        else:
            title = "Tentativa de entrada em dispositivo revogado"
            body = (
                device_name
                + " tentou entrar no C_A OS e foi recusado."
            )
        self._send_push_notification(
            user_id,
            {
                "title": title,
                "body": body,
                # One notification per device: repeated attempts
                # replace it instead of stacking in the centre.
                "tag": "revoked-device-" + (device_id or "unknown"),
                "url": "./#shield",
            },
        )

    def _own_nick(self) -> str:
        """My @nick from the loaded profile, or "" when unknown."""
        profile = self.profile if isinstance(self.profile, dict) else {}
        nick = profile.get("nick")
        return nick if is_valid_nick(nick) else ""

    def _leave_notification(
        self,
        client,
        target_uid: str,
        notification_type: str,
        preview: str = "",
    ) -> None:
        """Leave a friend/message entry in the target's inbox.

        Best-effort and never raises: the friend request or
        message has already happened, so a refused or failed
        inbox write (rules not republished yet, offline) must
        not turn a success into an error.

        Direct friend push: for a message, after the inbox
        entry, try to ring the recipient's phone straight away
        — an accepted friend may read the recipient's
        settings/push unless they turned friendPush off, so the
        push lands even with the recipient's OS off. Same
        payload the recipient's OS poller uses; on acceptance
        the entry is marked notifiedAt so the poller does not
        ring it again. Any failure falls back silently to the
        inbox + poller. Friend requests never push directly:
        the requester is not an accepted friend yet, so the
        rules refuse the settings/push read by design.
        """
        write = getattr(client, "write_notification", None)
        if not callable(write) or not target_uid:
            return
        if target_uid == self.current_user_id:
            return
        try:
            entry_id = write(
                target_uid,
                notification_type,
                self._own_nick(),
                preview,
            )
        except Exception:
            return
        if notification_type != "message":
            return
        nick = self._own_nick()
        who = "@" + nick if nick else "Alguém"
        entry_id = str(entry_id or ("message_" + str(self.current_user_id)))
        payload = {
            "title": "Mensagem de " + who,
            "body": str(preview or "")[:80],
            "tag": "notification-" + entry_id,
            "url": "./#mensagens",
        }
        if not self._send_push_notification(target_uid, payload):
            return
        mark = getattr(client, "mark_notification_notified", None)
        if callable(mark):
            try:
                mark(target_uid, {"notificationId": entry_id})
            except Exception:
                # The phone already rang; a failed mark can
                # only mean one repeat from the poller later.
                pass

    def notification_check_due(self) -> bool:
        """True when the inbox poll interval has elapsed."""
        return (
            self._monotonic() - self._last_notification_check
            >= NOTIFICATION_CHECK_INTERVAL_SECONDS
        )

    def notify_autobuild(self, text, kind="resumo", proposal_id=""):
        """AutoBuild sends: conversation + inbox + push to phone.

        Runs in Miguel's signed-in OS session (admin only in
        rules). Push is direct Web Push from the OS (no CORS);
        the app global listener also banners/badges live, and
        notifiedAt stops double ringing.
        """
        client=self.firebase_client
        uid=self.current_user_id or getattr(client,"local_id",None)
        if client is None or not uid: return False
        try:
            write_msg=getattr(client,"write_autobuild_message",None)
            if callable(write_msg): write_msg(uid,text,kind,proposal_id)
            entry_id=None
            write_notif=getattr(client,"write_notification",None)
            if callable(write_notif):
                entry_id=write_notif(uid,"autobuild","",str(text)[:80])
            payload={"title":"AutoBuild"+(" pede autorização" if kind=="autorizacao" else ""),
                     "body":str(text)[:120],"tag":"notification-"+str(entry_id or "autobuild_"+uid),
                     "url":"./#mensagens"}
            if self._send_push_notification(uid,payload) and entry_id:
                mark=getattr(client,"mark_notification_notified",None)
                if callable(mark):
                    try: mark(uid,{"notificationId":entry_id})
                    except Exception: pass
            return True
        except Exception:
            return False

    def maybe_check_notifications(self, force: bool = False) -> int:
        """Ring the phone for new friend/message inbox entries.

        Polls users/{uid}/notifications while signed in (every
        NOTIFICATION_CHECK_INTERVAL_SECONDS from the session
        loop and the Tk UI poll; paused in safety mode and
        while the session is locked, like the other periodic
        checks' spirit). Entries without notifiedAt are new:
        each is pushed to the owner's phone and then marked
        notifiedAt, so the app and the OS never ring twice for
        the same entry — and an entry the app already rang
        locally is skipped here. A failed push leaves the
        entry unmarked for the next poll. Returns how many
        entries rang. Never raises.
        """
        if self.safe_mode or self._locked or self._session_revoked:
            return 0
        client = self.firebase_client
        if client is None or not client.is_authenticated:
            return 0
        uid = self.current_user_id or client.local_id
        if not uid or uid in {"", "offline", "offline-exit"}:
            return 0
        # Presence heartbeat: this poll already runs every 45 s
        # while signed in (session loop + Tk UI poll).
        self._write_presence(True)
        self.process_remote_commands()
        list_notifications = getattr(client, "list_notifications", None)
        if not callable(list_notifications):
            return 0
        with self._notification_lock:
            if not force and not self.notification_check_due():
                return 0
            self._last_notification_check = self._monotonic()
            try:
                entries = list_notifications(uid)
            except Exception:
                entries = []
            rung = 0
            # Oldest first, so a backlog rings in arrival order.
            for entry in reversed(entries):
                if not isinstance(entry, dict):
                    continue
                if entry.get("notifiedAt"):
                    continue
                if entry.get("fromUid") == uid and entry.get("type") != "autobuild":
                    continue
                nick = entry.get("fromNick")
                who = (
                    "@" + nick
                    if is_valid_nick(nick)
                    else "Alguém"
                )
                if entry.get("type") == "friend_request":
                    payload = {
                        "title": "Pedido de amizade — " + who,
                        "body": (
                            who
                            + " enviou-te um pedido de amizade. "
                            "Toca para responderes."
                        ),
                        "tag": "notification-"
                        + str(entry.get("notificationId") or ""),
                        "url": "./#amigos",
                    }
                elif entry.get("type") == "message":
                    payload = {
                        "title": "Mensagem de " + who,
                        "body": str(entry.get("preview") or ""),
                        "tag": "notification-"
                        + str(entry.get("notificationId") or ""),
                        "url": "./#mensagens",
                    }
                elif entry.get("type") == "autobuild":
                    payload = {
                        "title": "AutoBuild",
                        "body": str(entry.get("preview") or ""),
                        "tag": "notification-" + str(entry.get("notificationId") or ""),
                        "url": "./#mensagens",
                    }
                elif entry.get("type") == "group_message":
                    group_name = str(entry.get("groupName") or "grupo")
                    payload = {
                        "title": "Mensagem em " + group_name,
                        "body": who
                        + ": "
                        + str(entry.get("preview") or ""),
                        "tag": "notification-"
                        + str(entry.get("notificationId") or ""),
                        "url": "./#mensagens",
                    }
                else:
                    continue
                if not self._send_push_notification(uid, payload):
                    continue
                rung += 1
                mark = getattr(
                    client, "mark_notification_notified", None
                )
                if callable(mark):
                    try:
                        mark(uid, entry)
                    except Exception:
                        # The phone already rang; a failed mark
                        # can only mean one repeat next poll.
                        pass
            rung += self._ring_entry_warnings(client, uid)
            return rung

    def process_remote_commands(self) -> int:
        """Execute safe allowlisted commands queued by the app.

        The Linux OS polls every notification cycle (45 s) while
        signed in and connected. Only ping/check-updates/lock/
        sync/install-pending exist; arbitrary shell text is
        never accepted. Results are written back for the app.
        """
        client=self.firebase_client
        if client is None or not getattr(client,"is_authenticated",False): return 0
        uid=self.current_user_id or getattr(client,"local_id",None)
        list_cmds=getattr(client,"list_remote_commands",None)
        complete=getattr(client,"complete_remote_command",None)
        if not uid or not callable(list_cmds) or not callable(complete): return 0
        try: commands=list_cmds(uid)
        except Exception: return 0
        try: own=self.store.ensure_device_id()
        except Exception: own=""
        done=0
        for cmd in commands if isinstance(commands,list) else []:
            if not isinstance(cmd,dict) or cmd.get("status")!="pending": continue
            if cmd.get("targetDeviceId") and own and cmd.get("targetDeviceId")!=own: continue
            kind=str(cmd.get("type") or ""); cid=str(cmd.get("id") or "")
            if not cid: continue
            try:
                if kind=="ping": result="OS ligado: "+self._device_name()
                elif kind=="check-updates":
                    update=self.updater.check(); result=("Update disponível: "+update.commit[:7]) if update.available else ("Atualizado: "+update.commit[:7])
                elif kind=="install-pending": self.process_pending_installs(); result="Fila de instalações processada."
                elif kind=="sync":
                    self._write_presence(True); self._sync_directory(); self.process_pending_installs()
                    result="Presença, perfil e fila sincronizados."
                elif kind=="lock": result="Sessão bloqueada remotamente."
                else: raise ValueError("comando desconhecido")
                complete(uid,cid,"done",result); done+=1
                if kind=="lock": self._lock_session()
            except Exception as error:
                try: complete(uid,cid,"failed",str(error)[:500])
                except Exception: pass
        return done

    # Titles for the security alerts the site records (web
    # devices). The OS's own revoked-device alerts are pushed
    # at creation time and seeded here, never re-rung.
    _ALERT_PUSH_TITLES = {
        "site_login_new_device": "Novo dispositivo web — C_A Shield",
        "revoked_web_device_login": (
            "Navegador revogado tentou entrar — C_A Shield"
        ),
    }

    def _ring_entry_warnings(self, client: Any, uid: str) -> int:
        """Push site entry warnings + site approval requests.

        The site tries to push these itself from the browser,
        but push services may refuse the cross-origin POST
        (CORS), so the alert/request document is the reliable
        record and this running OS is the fallback sender —
        same tag as the browser attempt, so the phone shows
        one notification either way. Alerts already present
        at the first poll only seed (they were announced when
        they happened); a pending site approval always rings
        once, because somebody is waiting on it. Never raises.
        """
        rung = 0
        list_alerts = getattr(client, "list_security_alerts", None)
        if callable(list_alerts):
            try:
                alerts = list_alerts(uid)
            except Exception:
                alerts = []
            if self._seen_alert_ids is None:
                self._seen_alert_ids = {
                    str(alert.get("alertId"))
                    for alert in alerts
                    if isinstance(alert, dict)
                }
            else:
                for alert in reversed(alerts):
                    if not isinstance(alert, dict):
                        continue
                    alert_id = str(alert.get("alertId") or "")
                    if not alert_id or alert_id in self._seen_alert_ids:
                        continue
                    title = self._ALERT_PUSH_TITLES.get(
                        str(alert.get("type") or "")
                    )
                    if title is None:
                        self._seen_alert_ids.add(alert_id)
                        continue
                    payload = {
                        "title": title,
                        "body": str(alert.get("deviceName") or "Navegador"),
                        "tag": "alert-" + alert_id,
                        "url": "./#shield",
                    }
                    if self._send_push_notification(uid, payload):
                        rung += 1
                        self._seen_alert_ids.add(alert_id)
        list_approvals = getattr(client, "list_login_approvals", None)
        if callable(list_approvals):
            try:
                approvals = list_approvals(uid)
            except Exception:
                approvals = []
            for entry in reversed(approvals):
                if not isinstance(entry, dict):
                    continue
                if entry.get("status") != "pending":
                    continue
                if entry.get("source") != "site":
                    continue
                request_id = str(entry.get("requestId") or "")
                if (
                    not request_id
                    or request_id in self._seen_site_approval_ids
                ):
                    continue
                payload = {
                    "title": "Pedido de login — C_A Shield",
                    "body": (
                        str(entry.get("deviceName") or "Navegador")
                        + " quer entrar no site. Aprova na app."
                    ),
                    "tag": "approval-" + request_id,
                    "url": "./#shield",
                }
                if self._send_push_notification(uid, payload):
                    rung += 1
                    self._seen_site_approval_ids.add(request_id)
        return rung

    def _read_auth_mode(self, user_id: str) -> Optional[str]:
        """Read the sign-in mode, with legacy-client fallback.

        Returns None only when the setting cannot be read at
        all; a missing setting is password mode. Older clients
        that only expose loginApproval map true to
        password-approval, preserving their behaviour.
        """
        client = self.firebase_client
        if client is None:
            return "password"
        get_mode = getattr(client, "get_auth_mode_setting", None)
        if callable(get_mode):
            try:
                return normalize_auth_mode(get_mode(user_id) or "password")
            except FirebaseError:
                return None
        get_setting = getattr(client, "get_login_approval_setting", None)
        if not callable(get_setting):
            return "password"
        try:
            setting = get_setting(user_id)
        except FirebaseError:
            return None
        return "password-approval" if setting is True else "password"

    def _wait_for_approval(self, user_id: str, source: str) -> bool:
        """Create an approval request and wait for the decision.

        The decision must name this device. Denial, expiry and
        cancel return False; callers decide whether that refuses
        a sign-in or merely leaves a locked session locked.
        """
        client = self.firebase_client
        if client is None:
            return False
        device_id = self.store.ensure_device_id()
        try:
            if source == "os":
                request_id = client.create_login_approval(
                    user_id, device_id, self._device_name()
                )
            else:
                request_id = client.create_login_approval(
                    user_id, device_id, self._device_name(), source
                )
        except FirebaseError as error:
            self.output_fn(
                self.t("approval_request_failed", error=str(error))
            )
            return False
        self._notify_login_approval(
            user_id, request_id, self._device_name(), source
        )
        if source != "unlock":
            self.output_fn(self.t("approval_waiting"))
        started = self._monotonic()
        try:
            while True:
                if (
                    self._monotonic() - started
                    >= self._approval_timeout_seconds
                ):
                    try:
                        client.delete_login_approval(user_id, request_id)
                    except Exception:
                        pass
                    if source != "unlock":
                        try:
                            self.store.record_failed_login(
                                self.current_user_email or user_id,
                                "approval_expired",
                            )
                        except Exception:
                            pass
                        self.output_fn(self.t("approval_expired"))
                    return False
                try:
                    decision = client.get_login_approval(
                        user_id, request_id
                    )
                except FirebaseError:
                    decision = None
                if decision is not None:
                    status = decision.get("status")
                    if status == "approved":
                        if decision.get("deviceId") == device_id:
                            return True
                    elif status == "denied":
                        if source != "unlock":
                            try:
                                self.store.record_failed_login(
                                    self.current_user_email or user_id,
                                    "approval_denied",
                                )
                            except Exception:
                                pass
                            self.output_fn(self.t("approval_denied"))
                        return False
                time.sleep(self._approval_poll_seconds)
        except KeyboardInterrupt:
            try:
                client.delete_login_approval(user_id, request_id)
            except Exception:
                pass
            if source != "unlock":
                self.output_fn(self.t("approval_cancelled"))
            return False

    def _require_login_approval(self, user_id: str) -> Optional[str]:
        """Enforce the chosen sign-in mode after password auth.

        Firebase email/password mints the fresh session in every
        mode — approval alone cannot do that without a trusted
        token server. Password mode proceeds; password-approval
        always waits; approval-only waits only until this OS
        device is trusted (approving marks it trusted in the
        Shield), then trusted sign-ins proceed and locked
        sessions unlock by approval. An unreadable setting
        proceeds with a warning, as before, because it can only
        be on if the rules allowed writing it. Once approval is
        required, request failure, denial, expiry or cancel
        refuses and signs out.
        """
        if self.firebase_client is None:
            self._auth_mode = "password"
            return "password"
        mode = self._read_auth_mode(user_id)
        if mode is None:
            self.output_fn(self.t("approval_unreadable"))
            self._auth_mode = "password"
            return "password"
        self._auth_mode = mode
        if not auth_mode_needs_approval(mode, self._device_trusted):
            return "password"
        if not self._wait_for_approval(user_id, "os"):
            self.firebase_logout()
            return None
        return "password+approval"

    def _register_device(self, user_id: str) -> None:
        """Register or update this device in Firestore, best effort.

        Never blocks login: any failure is reported in one short line and
        the session continues. The device record is written under
        users/{uid}/devices/{deviceId} so the C_A Shield website can list
        it, rename it, revoke it or remove it.
        """
        if self.firebase_client is None:
            return
        upsert_device = getattr(self.firebase_client, "upsert_device", None)
        if not callable(upsert_device):
            return
        try:
            name = self._device_name()
            upsert_device(
                user_id,
                self.store.ensure_device_id(),
                name,
                datetime.now(timezone.utc).isoformat(),
                self.store.is_activated(),
                OS_VERSION,
            )
        except Exception:
            self.output_fn(
                "Não foi possível registar este dispositivo no C_A Shield; "
                "a sessão continua."
            )

    def _activate_if_needed(self, user_id: Optional[str] = None) -> None:
        """Activate this device through its C_A Shield device record.

        There is no activation-token system any more: a device is
        activated when its record in Firestore
        (users/{uid}/devices/{deviceId}) says so, and a first sign-in
        activates a new device automatically. Activation is decided by
        the server, not by the local ``activated`` flag in SQLite —
        editing the local database to set activated=1 does not bypass
        anything:

        - a server record that says revoked raises, before anything else;
        - a server record that says activated marks the device activated
          locally and returns;
        - no server record, or a record that says not activated, means
          this is a new (or not yet activated) device: it is activated
          here, and ``_register_device`` then writes activated=true to
          the server record;
        - when the server cannot be read at all, activation fails
          closed with a Firebase error — the local flag alone is never
          trusted.

        Any Firebase account activates its own devices; there is no
        admin bypass any more. ``_is_admin_account`` still exists, but
        only the desktop uses it, to decide whether to show the App
        Store publisher button.
        """
        uid = user_id or self.current_user_id or (
            self.firebase_client.local_id
            if self.firebase_client is not None
            and self.firebase_client.is_authenticated
            else None
        )
        if self.firebase_client is None or not uid:
            raise FirebaseError(
                self.firebase_error or "Configuração Firebase indisponível."
            )
        get_device = getattr(self.firebase_client, "get_device", None)
        if not callable(get_device):
            raise FirebaseError(
                "Não foi possível verificar a ativação deste dispositivo."
            )
        try:
            device_record = get_device(uid, self.store.ensure_device_id())
        except FirebaseError as error:
            raise FirebaseError(
                "Não foi possível verificar a ativação deste dispositivo "
                "no C_A Shield: " + str(error)
            ) from error
        if device_record is not None and device_record.get("revoked"):
            raise FirebaseError(
                "Este dispositivo foi revogado no site C_A Shield. "
                "Desfaz a revogação no site para voltares a entrar."
            )
        if device_record is not None and not device_record.get("activated"):
            self.output_fn("A ativar este dispositivo no C_A Shield...")
        self.store.activate()
        if device_record is None:
            self.output_fn("Dispositivo novo registado e ativado no C_A Shield.")

    def _is_admin_account(self) -> bool:
        client = self.firebase_client
        if client is None or not client.is_authenticated or not client.email:
            return False
        admin_email_path = self.project_root / "admin_email.txt"
        try:
            configured_emails = [
                line.strip()
                for line in admin_email_path.read_text(
                    encoding="utf-8-sig"
                ).splitlines()
                if line.strip()
            ]
        except FileNotFoundError:
            return False
        except (OSError, UnicodeError) as error:
            self.output_fn("Não foi possível ler admin_email.txt: " + str(error))
            return False
        return (
            len(configured_emails) == 1
            and "@" in configured_emails[0]
            and configured_emails[0].casefold() == client.email.casefold()
        )

    def _is_admin_uid(self) -> bool:
        """True only when the signed-in Firebase user is Miguel.

        The admin is identified by UID, not by email: an email can
        change, a UID cannot. This check only decides whether the
        terminal shows and runs admin commands — the real
        enforcement is the Firestore rules, which refuse premium
        writes and reports reads from anyone else.
        """
        client = self.firebase_client
        return is_admin_uid(
            client.local_id
            if client is not None and client.is_authenticated
            else None
        )

    def authenticate_firebase(self, email: str, password: str, register: bool = False) -> str:
        if self.firebase_client is None:
            raise FirebaseError(self.firebase_error or "Configuração Firebase indisponível.")
        try:
            if register:
                self.firebase_client.register(email, password)
            else:
                self.firebase_client.login(email, password)
        finally:
            # Drop the caller's password reference once it has been sent.
            password = ""
        if not self.firebase_client.local_id:
            self.firebase_client.logout()
            raise FirebaseError("Firebase Authentication não devolveu o UID da conta.")
        self.current_user_email = self.firebase_client.email or email
        return self.firebase_client.local_id

    def _session(self, username: str) -> bool:
        # The session username is the Firebase UID (or "offline");
        # the lock unlocks with the LOCAL account instead, so it is
        # resolved here. The inactivity clock starts here too.
        self._local_username = self.current_local_username
        self._in_session = True
        self.note_activity()
        self.output_fn("Digite help para ver os comandos disponíveis.")
        if self._use_readline:
            self._prepare_readline(username)
            if sys.stdin.isatty():
                self.output_fn(
                    "Dica: ↑/↓ percorre o histórico, Tab completa comandos e Ctrl+R pesquisa o histórico."
                )
        while True:
            # Immediate revocation: a device revoked on the site ends
            # its running session at the next check (5 minutes of
            # activity, or a sync), not just at the next sign-in.
            if self._session_revoked or self.maybe_check_revocation():
                self.firebase_logout()
                self._signal_return_to_terminal()
                self.output_fn(
                    "Este dispositivo foi revogado no site C_A Shield. "
                    "A sessão foi encerrada."
                )
                self._in_session = False
                return False
            # Punishment (phase 5): a suspension or ban applied
            # mid-session ends it at the next check, like a
            # revocation. A warning is shown once, as a notice.
            punishment = self.maybe_check_punishment()
            if punishment is not None and punishment.get("type") in {
                "suspend",
                "ban",
            }:
                self.firebase_logout()
                self._signal_return_to_terminal()
                word = (
                    "suspensa"
                    if punishment.get("type") == "suspend"
                    else "banida"
                )
                reason = (punishment.get("reason") or "").strip()
                self.output_fn(
                    "A tua conta foi " + word
                    + (": " + reason if reason else ".")
                    + " A sessão foi encerrada."
                )
                self._in_session = False
                return False
            if punishment is not None and punishment.get("type") == "warn":
                issued_at = punishment.get("issuedAt")
                if self._last_warn_shown != issued_at:
                    self._last_warn_shown = issued_at
                    reason = (punishment.get("reason") or "").strip()
                    if reason:
                        self.output_fn(
                            "Aviso do administrador: " + reason
                        )
            # Friend/message notifications: ring the phone for
            # inbox entries that arrived since the last poll.
            # Paused in safety mode / while locked (inside the
            # check); the Tk UI poll covers idle desktop time.
            self.maybe_check_notifications()
            # Auto-lock: after the timeout without input (or when
            # the user locked manually) the session asks for the
            # local password before any command runs.
            if self._locked or self.auto_lock_due():
                self._lock_session()
            command = (
                self._read_command_line(self._prompt(username))
                if self._use_readline
                else self.input_fn(self._prompt(username))
            )
            if not command.strip():
                continue
            # Typing a command is activity; the clock restarts
            # again after the command finishes (below), so a long
            # command never locks mid-run.
            self.note_activity()
            result = self.engine.execute(command, safe_mode=self.safe_mode)
            if result.output:
                self.output_fn(result.output)
            if result.safe_mode is not None:
                self.safe_mode = result.safe_mode

            history_command = (
                "winaccess [comando Windows]"
                if (result.action or "").startswith("windows_command:")
                else command
            )
            self.store.add_history(username, history_command, result.output)
            if not self.perform_action(result, username):
                self.firebase_logout()
                self._in_session = False
                return False
            # The command finished: restart the inactivity clock,
            # so a long operation never ends with an instant lock.
            self.note_activity()
            if result.action == "logout":
                self.firebase_logout()
                self.output_fn("")
                self._in_session = False
                return True

    def _prepare_readline(self, username: str) -> None:
        if readline is None:
            return
        readline.set_completer(self._readline_completer)
        readline.set_completer_delims(" \t\n")
        readline.parse_and_bind("tab: complete")
        readline.set_history_length(100)
        readline.clear_history()
        for command, _output in self.store.get_history(username, limit=100):
            readline.add_history(command)

    def _readline_completer(self, text: str, state: int) -> Optional[str]:
        if readline is None:
            return None
        if state == 0:
            self._completion_matches = self._completion_candidates(
                readline.get_line_buffer()
            )
        try:
            return self._completion_matches[state]
        except IndexError:
            return None

    def _completion_candidates(self, line: str) -> List[str]:
        command_names = {
            part.strip().split()[0]
            for syntax in self.engine.COMMAND_DESCRIPTIONS
            for part in syntax.split("|")
            if part.strip()
        }
        # Admin commands complete only for the admin; a non-admin
        # never sees "admin" as a completion.
        if self._is_admin_uid():
            command_names.add("admin")
        # The premium game completes only for Premium and Plus; a
        # free or Starter user never sees "ppt" as a completion.
        if self.premium_tier in PREMIUM_TIERS:
            command_names.add("ppt")
        before_cursor = line
        if " " not in before_cursor:
            candidates = sorted(command_names, key=str.casefold)
        else:
            command, _separator, remaining = before_cursor.partition(" ")
            command = command.casefold()
            if command == "admin":
                if not self._is_admin_uid():
                    return []
                words = remaining.split()
                if not words:
                    candidates = ["help", "status", "premium", "reports"]
                elif len(words) == 1 and words[0].casefold() == "premium":
                    candidates = ["grant", "revoke", "show"]
                else:
                    return []
            elif command == "appstore":
                words = remaining.split()
                if not words:
                    candidates = ["list", "installed", "install"]
                elif len(words) == 1:
                    candidates = (
                        sorted(STORE_APP_BY_ID)
                        if words[0].casefold() == "install"
                        and remaining.rstrip().endswith(" ")
                        else ["list", "installed", "install"]
                    )
                elif len(words) == 2 and words[0].casefold() == "install":
                    candidates = sorted(STORE_APP_BY_ID)
                else:
                    return []
            elif " " in remaining.strip():
                return []
            else:
                # The premium game completes its throws only for
                # Premium and Plus, like the command name above.
                if (
                    command == "ppt"
                    and self.premium_tier not in PREMIUM_TIERS
                ):
                    return []
                candidates = {
                    "help": sorted(command_names, key=str.casefold),
                    "load": ["guess", "math"],
                    "ppt": ["pedra", "papel", "tesoura"],
                    "osaccess": ["normal", "safety-mode"],
                    "uscinfo": ["estado", "jogadores", "motd"],
                    "pixlet-go": ["update"],
                    "implode": ["true", "false"],
                    "wiki": [
                        "inicio",
                        "terminal",
                        "modo-seguro",
                        "pixlet-go",
                        "sincronizacao",
                    ],
                }.get(command, [])
        current_word = before_cursor.rsplit(" ", 1)[-1]
        return [
            item
            for item in candidates
            if item.casefold().startswith(current_word.casefold())
        ]

    def _read_command_line(self, prompt: str) -> str:
        command = self.input_fn(prompt)
        if (
            readline is not None
            and sys.stdin.isatty()
            and command.lstrip().casefold().startswith("winaccess ")
        ):
            history_length = readline.get_current_history_length()
            if history_length and readline.get_history_item(history_length) == command:
                readline.remove_history_item(history_length - 1)
                readline.add_history("winaccess [comando Windows]")
        return command

    def _ansi_enabled(self) -> bool:
        """True when ANSI colors may be emitted: colors on, a real
        terminal (not the Tk terminal, which sets color_enabled
        False), NO_COLOR unset and TERM not dumb. The prompt uses
        the same condition, so colored names appear exactly where
        colored prompts do."""
        return (
            self.color_enabled
            and "NO_COLOR" not in os.environ
            and sys.stdin.isatty()
            and os.environ.get("TERM") != "dumb"
        )

    def _prompt(self, username: str) -> str:
        prompt = "C_A:" + (self.current_user_email or username) + "> "
        if self._ansi_enabled():
            if self._use_readline:
                return "\001\033[32m\002" + prompt + "\001\033[0m\002"
            return "\033[32m" + prompt + "\033[0m"
        return prompt

    def perform_action(self, result: CommandResult, username: str) -> bool:
        action = result.action or ""
        if action == "shutdown":
            return False
        if action.startswith("admin:"):
            self._handle_admin_action(action)
        if action.startswith("cloud_login:") or action.startswith("cloud_register:"):
            self._cloud_authenticate(action)
        elif action == "cloud_logout":
            self.firebase_logout()
            self.output_fn(self.t("firebase_session_ended"))
        elif action == "language":
            self._show_language()
        elif action.startswith("language:set:"):
            self._set_language_action(action.rsplit(":", 1)[1])
        elif action == "perfil:show":
            self._show_profile()
        elif action.startswith("perfil:set:"):
            # Split with maxsplit, so colons inside a name or bio
            # survive: perfil:set:name:<name>, perfil:set:bio:<bio>,
            # perfil:set:color:<key>, perfil:set:nick:<nick>.
            parts = action.split(":", 3)
            field = parts[2] if len(parts) > 2 else ""
            value = parts[3] if len(parts) > 3 else ""
            self._set_profile_field(field, value)
        elif action == "ppt:score":
            self._show_ppt_score()
        elif action.startswith("ppt:play:"):
            self._play_ppt(action.rsplit(":", 1)[1])
        elif action == "cloud_backup":
            self._cloud_backup(username)
        elif action == "cloud_restore":
            self._cloud_restore(username)
        if action == "update_check":
            if self._update_from_github():
                return False
            self._update_pixlet_go(only_if_installed=True)
        elif action == "pixlet_go:update":
            self._update_pixlet_go()
        elif action == "pixlet_go:launch":
            try:
                self.open_pixlet_go()
            except PixletGoError as error:
                self.output_fn("Falha ao abrir Pixlet-Go: " + str(error))
        elif action.startswith("history:"):
            self._show_history(username, int(action.split(":", 1)[1]))
        elif action == "appstore:list":
            self._show_app_store()
        elif action == "appstore:installed":
            self._show_installed_apps()
        elif action.startswith("appstore:install:"):
            self._install_store_app(action.rsplit(":", 1)[1])
        elif action.startswith("appstore:uninstall:"):
            self._uninstall_store_app(action.rsplit(":", 1)[1])
        elif action == "clear_terminal":
            if self.ui_action_fn is not None:
                self.ui_action_fn("clear_terminal")
            else:
                self.output_fn("\033[2J\033[H")
        elif action.startswith("windows_command:"):
            self._run_windows_command(action[len("windows_command:"):])
        elif action.startswith("browse:"):
            try:
                opened = self.browser_open(action[len("browse:"):])
            except (webbrowser.Error, OSError):
                opened = False
            if not opened:
                self.output_fn("Não foi possível abrir o navegador padrão.")
        elif action.startswith("paixel:"):
            self.open_paixel(action[len("paixel:"):])
        elif action.startswith("uscinfo:"):
            self.open_uscinfo(action[len("uscinfo:"):])
        elif action in {"files", "open:files"}:
            self._list_files(self.workspace_path)
        elif action.startswith("search:"):
            self._search_workspace(action[len("search:"):])
        elif action in {"editor", "open:editor"}:
            self._edit_note(username)
        elif action == "open:browser":
            self.output_fn("Use browse https://endereco.example para abrir um endereço.")
        elif action.startswith("list:"):
            self._list_app_files(action.split(":", 1)[1])
        elif action == "backup":
            self._create_backup()
        elif action == "game_menu":
            self.output_fn("Jogos locais:")
            for game in GAME_CATALOG:
                self.output_fn("  " + game.slug + "  " + game.title + " - " + game.description)
            self.output_fn("Use load <nome> para iniciar um jogo.")
        elif action.startswith("load_game:"):
            self._play_text_game(action.split(":", 1)[1])
        elif action.startswith("multiplayer:"):
            self._handle_multiplayer_action(action)
        elif action.startswith("friends:"):
            self._handle_friends_action(action)
        elif action.startswith("chat:"):
            self._handle_chat_action(action)
        elif action == "toggle_ui":
            self.color_enabled = not self.color_enabled
            state = "ativadas" if self.color_enabled else "desativadas"
            self.output_fn("Cores ANSI " + state + ".")
        elif action == "accesslog":
            self._show_local_failed_logins()
        elif action == "lock":
            self.lock_now()
        elif action == "lock:timeout":
            timeout = self.lock_timeout_minutes
            if timeout <= 0:
                self.output_fn("Bloqueio automático desativado.")
            else:
                self.output_fn(
                    "Bloqueio automático após "
                    + str(timeout)
                    + " minutos sem atividade."
                )
        elif action.startswith("lock:timeout:"):
            try:
                minutes = int(action.rsplit(":", 1)[1])
            except ValueError:
                minutes = -1
            if minutes < 0 or minutes > LOCK_TIMEOUT_MAX_MINUTES:
                self.output_fn(
                    "Uso: lock timeout <minutos> (0 a 480; 0 desativa)."
                )
            elif self.set_lock_timeout_minutes(minutes):
                if minutes == 0:
                    self.output_fn("Bloqueio automático desativado.")
                else:
                    self.output_fn(
                        "Bloqueio automático após "
                        + str(minutes)
                        + " minutos sem atividade."
                    )
            else:
                self.output_fn("Não foi possível guardar o tempo de bloqueio.")
        return True

    def _handle_admin_action(self, action: str) -> None:
        """Run one admin-terminal action, re-checking the UID first.

        The engine already refused non-admins, but the check runs
        again here: an action string must never be enough on its own
        to run an admin command. A failed Firestore call is reported
        and never crashes the session.
        """
        if not self._is_admin_uid():
            self.output_fn("Este comando é só para o administrador do C_A OS.")
            return
        client = self.firebase_client
        if client is None or not client.is_authenticated:
            self.output_fn("É preciso sessão Firebase para os comandos de admin.")
            return
        parts = action.split(":")
        if parts == ["admin", "status"]:
            self._show_admin_status()
            return
        if parts == ["admin", "reports"]:
            self._show_admin_reports()
            return
        if parts == ["admin", "warnings"]:
            self._show_admin_warnings()
            return
        if action.startswith("admin:punish:"):
            rest = action[len("admin:punish:"):]
            fields = rest.split(":", 2)
            if len(fields) != 3:
                self.output_fn(
                    "Uso: admin punish <uid|@nick> <warn|suspend|ban> <motivo>"
                )
                return
            uid = self._resolve_uid_arg(client, fields[0])
            if uid is None:
                return
            self._admin_punish(uid, fields[1], fields[2])
            return
        if len(parts) == 3 and parts[1] == "unpunish":
            uid = self._resolve_uid_arg(client, parts[2])
            if uid is None:
                return
            if not is_valid_premium_uid(uid):
                self.output_fn("Uso: admin unpunish <uid|@nick>")
                return
            self._admin_unpunish(uid)
            return
        if parts == ["admin", "punishments"]:
            self._show_admin_punishments(None)
            return
        if len(parts) == 3 and parts[1] == "punishments":
            uid = self._resolve_uid_arg(client, parts[2])
            if uid is None:
                return
            if not is_valid_premium_uid(uid):
                self.output_fn("Uso: admin punishments [uid|@nick]")
                return
            self._show_admin_punishments(uid)
            return
        if len(parts) == 3 and parts[1] == "accesslog":
            uid = self._resolve_uid_arg(client, parts[2])
            if uid is None:
                return
            if not is_valid_premium_uid(uid):
                self.output_fn("Uso: admin accesslog <uid|@nick>")
                return
            self._show_admin_access_log(uid)
            return
        if (
            len(parts) == 5
            and parts[1] == "premium"
            and parts[2] == "grant"
        ):
            uid = self._resolve_uid_arg(client, parts[3])
            if uid is None:
                return
            level = parts[4]
            if not is_valid_premium_uid(uid) or level not in PREMIUM_LEVELS:
                self.output_fn(
                    "Uso: admin premium grant <uid|@nick> <starter|premium|plus>"
                )
                return
            try:
                client.set_premium(uid, level, client.local_id or "")
            except FirebaseError as error:
                self.output_fn("Não foi possível atribuir premium: " + str(error))
                return
            self.output_fn(
                "Premium " + PREMIUM_LEVEL_LABELS[level] + " atribuído a " + uid + "."
            )
            return
        if (
            len(parts) == 4
            and parts[1] == "premium"
            and parts[2] in {"revoke", "show"}
        ):
            uid = self._resolve_uid_arg(client, parts[3])
            if uid is None:
                return
            if not is_valid_premium_uid(uid):
                self.output_fn(
                    "Uso: admin premium " + parts[2] + " <uid|@nick>"
                )
                return
            if parts[2] == "revoke":
                try:
                    removed = client.delete_premium(uid)
                except FirebaseError as error:
                    self.output_fn(
                        "Não foi possível remover o premium: " + str(error)
                    )
                    return
                if removed:
                    self.output_fn("Premium removido de " + uid + ".")
                else:
                    self.output_fn("Não havia registo premium para " + uid + ".")
                return
            try:
                grant = client.get_premium(uid)
            except FirebaseError as error:
                self.output_fn("Não foi possível consultar o premium: " + str(error))
                return
            if grant is None:
                self.output_fn("Sem registo premium para " + uid + ".")
                return
            state = "ativo" if grant.get("active") else "inativo"
            granted_at = (grant.get("grantedAt") or "")[:10]
            line = (
                "Premium de " + uid + ": "
                + PREMIUM_LEVEL_LABELS[grant["level"]]
                + ", " + state
            )
            if granted_at:
                line += ", concedido em " + granted_at
            self.output_fn(line + ".")
            return
        self.output_fn("Comando de administração inválido. Escreve admin help.")

    def _show_admin_status(self) -> None:
        """Account, device and premium for the admin's own session."""
        client = self.firebase_client
        lines = ["Terminal de administração — C_A OS"]
        lines.append("Conta: " + (self.current_user_email or "—"))
        lines.append("Admin: sim (UID verificado)")
        try:
            device_id = self.store.ensure_device_id()
        except Exception:
            device_id = "—"
        lines.append("Dispositivo: " + device_id)
        if client is not None and self.current_user_id:
            try:
                grant = client.get_premium(self.current_user_id)
            except FirebaseError:
                grant = None
                lines.append("Premium: por confirmar (sem ligação ao Firestore)")
            if grant is not None:
                state = "ativo" if grant.get("active") else "inativo"
                lines.append(
                    "Premium: "
                    + PREMIUM_LEVEL_LABELS[grant["level"]]
                    + " (" + state + ")"
                )
            elif not any(line.startswith("Premium:") for line in lines):
                lines.append("Premium: sem registo")
        self.output_fn("\n".join(lines))

    def _show_admin_access_log(self, uid: str) -> None:
        """One user's Firestore access log, newest first (admin only)."""
        client = self.firebase_client
        if client is None:
            self.output_fn("É preciso sessão Firebase para ver o registo de acessos.")
            return
        try:
            entries = client.list_access_log(uid)
        except FirebaseError as error:
            self.output_fn(
                "Não foi possível carregar o registo de acessos: " + str(error) + " "
                "Só o dono da conta e o admin o podem ler — se as regras "
                "Firestore ainda não foram publicadas, a leitura de outra "
                "conta falha."
            )
            return
        if not entries:
            self.output_fn("Ainda não há inícios de sessão registados para " + uid + ".")
            return
        self.output_fn(
            "Registo de acessos de " + uid + " (" + str(len(entries)) + "):\n"
            + format_access_log(entries)
        )

    def _show_local_failed_logins(self) -> None:
        """Failed Firebase sign-ins on this computer (admin only).

        The local log can name other users' accounts on a shared
        computer, so only the admin sees it.
        """
        if not self._is_admin_uid():
            self.output_fn("Este comando é só para o administrador do C_A OS.")
            return
        try:
            failures = self.store.list_failed_logins()
        except Exception as error:
            self.output_fn("Não foi possível ler o registo local: " + str(error))
            return
        if not failures:
            self.output_fn("Ainda não há inícios de sessão falhados neste computador.")
            return
        lines = ["Inícios de sessão falhados neste computador:"]
        for email, reason, created_at in failures:
            label = FAILED_LOGIN_REASONS.get(reason, reason)
            lines.append(
                (created_at or "—")[:16] + " · " + email + " · " + label
            )
        self.output_fn("\n".join(lines))

    def _show_admin_warnings(self) -> None:
        """Hack warnings across all users, newest first (admin only)."""
        client = self.firebase_client
        if client is None:
            self.output_fn("É preciso sessão Firebase para ver os avisos.")
            return
        try:
            warnings = client.list_hack_warnings()
        except (FirebaseError, RTDBError) as error:
            self.output_fn(
                "Não foi possível carregar os avisos de hack: " + str(error) + " "
                "Verifica as regras da Realtime Database no Console do Firebase."
            )
            return
        if not warnings:
            self.output_fn("Ainda não há avisos de hack.")
            return
        self.output_fn(
            "Avisos de hack (" + str(len(warnings)) + "):\n"
            + format_hack_warnings(warnings)
        )

    def _admin_punish(self, uid: str, punishment_type: str, reason: str) -> None:
        """Punish an account: warn, suspend or ban (admin only).

        The punishment record is written first, so enforcement is
        in place even if the ban cleanup below fails. A ban then
        revokes every device of the account and removes its
        premium grant.
        """
        client = self.firebase_client
        if client is None:
            self.output_fn("É preciso sessão Firebase para punir uma conta.")
            return
        if (
            not is_valid_premium_uid(uid)
            or punishment_type not in PUNISHMENT_TYPES
            or not is_valid_punishment_reason(reason)
        ):
            self.output_fn(
                "Uso: admin punish <uid|@nick> <warn|suspend|ban> <motivo (3 a 500 caracteres)>"
            )
            return
        try:
            client.set_punishment(
                uid, punishment_type, reason, client.local_id or ""
            )
        except FirebaseError as error:
            self.output_fn("Não foi possível registar a punição: " + str(error))
            return
        if punishment_type == "warn":
            self.output_fn("Aviso registado para " + uid + ".")
            return
        if punishment_type == "suspend":
            self.output_fn("Conta " + uid + " suspensa.")
            return
        revoked = 0
        try:
            devices = client.list_devices(uid)
        except FirebaseError as error:
            devices = []
            self.output_fn(
                "Não foi possível listar os dispositivos: " + str(error)
            )
        for device in devices:
            try:
                client.revoke_device(uid, device["deviceId"])
                revoked += 1
            except FirebaseError:
                pass
        try:
            premium_removed = client.delete_premium(uid)
        except FirebaseError as error:
            premium_removed = False
            self.output_fn("Não foi possível remover o premium: " + str(error))
        self.output_fn(
            "Conta " + uid + " banida. Dispositivos revogados: "
            + str(revoked)
            + ". Premium: "
            + ("removido." if premium_removed else "não havia registo.")
        )

    def _admin_unpunish(self, uid: str) -> None:
        """Lift a punishment by deleting its record (admin only)."""
        client = self.firebase_client
        if client is None:
            self.output_fn("É preciso sessão Firebase para levantar uma punição.")
            return
        try:
            removed = client.delete_punishment(uid)
        except FirebaseError as error:
            self.output_fn("Não foi possível levantar a punição: " + str(error))
            return
        if removed:
            self.output_fn("Punição de " + uid + " levantada.")
        else:
            self.output_fn("Não havia punição para " + uid + ".")

    def _show_admin_punishments(self, uid: Optional[str]) -> None:
        """Punishments, newest first: all, or one account (admin only)."""
        client = self.firebase_client
        if client is None:
            self.output_fn("É preciso sessão Firebase para ver as punições.")
            return
        try:
            if uid is None:
                punishments = client.list_punishments()
            else:
                record = client.get_punishment(uid)
                punishments = [record] if record is not None else []
        except FirebaseError as error:
            self.output_fn(
                "Não foi possível carregar as punições: " + str(error)
            )
            return
        if not punishments:
            self.output_fn(
                "Ainda não há punições."
                if uid is None
                else "Não há punição para " + uid + "."
            )
            return
        self.output_fn(
            "Punições (" + str(len(punishments)) + "):\n"
            + format_punishments(punishments)
        )

    def _show_admin_reports(self) -> None:
        """Wiki reports across all users, newest first (admin only)."""
        client = self.firebase_client
        if client is None:
            self.output_fn("É preciso sessão Firebase para ver os reports.")
            return
        try:
            reports = client.list_reports()
        except (FirebaseError, RTDBError) as error:
            self.output_fn(
                "Não foi possível carregar os reports: " + str(error) + " "
                "Verifica as regras da Realtime Database no Console do Firebase."
            )
            return
        if not reports:
            self.output_fn("Ainda não há reports.")
            return
        self.output_fn(
            "Reports da wiki (" + str(len(reports)) + "):\n"
            + format_reports(reports)
        )

    def open_paixel(self, question: str = "") -> None:
        # PAixel via Pollinations: free, anonymous, no sign-in.
        if not question:
            self.output_fn("Uso: PAixel <pergunta> (sem conta, via Pollinations)")
            return
        import json as _json
        import urllib.request as _urlreq
        payload = _json.dumps({
            "model": "openai-fast",
            "messages": [
                {"role": "system", "content":
                 "És a PAixel AI do C_A OS. Responde em português "
                 "europeu, de forma amigável, clara e breve."},
                {"role": "user", "content": question},
            ],
        }).encode()
        req = _urlreq.Request(
            "https://text.pollinations.ai/openai", data=payload,
            headers={"Content-Type": "application/json"})
        try:
            with _urlreq.urlopen(req, timeout=90) as resp:
                data = _json.loads(resp.read().decode())
            answer = data["choices"][0]["message"]["content"].strip()
        except Exception:
            self.output_fn(
                "A PAixel não conseguiu responder agora. O nível "
                "gratuito permite 1 pedido de cada vez, 45s entre "
                "pedidos. Tenta daqui a pouco.")
            return
        self.output_fn("PAixel: " + answer)

    def open_uscinfo(self, topic: str = "todos") -> None:
        if topic not in {"todos", "estado", "jogadores", "motd"}:
            self.output_fn("Uso: USCinfo [estado|jogadores|motd]")
            return
        try:
            status = self.uscinfo_client.fetch_status()
        except USCInfoError as error:
            self.output_fn("Falha ao consultar USCinfo: " + str(error))
            return

        state = self._safe_api_text(
            status.state_label or ("Online" if status.online else "Offline")
        )
        phase = self._safe_api_text(status.phase or "")
        if topic in {"todos", "estado"}:
            self.output_fn("Estado: " + state + ((" (" + phase + ")") if phase else ""))
        if topic in {"todos", "jogadores"}:
            player_count = (
                str(status.players_now)
                if status.players_now is not None
                else "indisponível"
            )
            self.output_fn("Jogadores online: " + player_count)
        if topic in {"todos", "motd"}:
            motd = self._safe_api_text(status.motd or "")
            self.output_fn("MOTD: " + (motd or "indisponível"))
        if topic == "todos" and status.last_updated is not None:
            try:
                updated = datetime.fromtimestamp(
                    status.last_updated, tz=timezone.utc
                ).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
            except (OverflowError, OSError, ValueError):
                updated = ""
            if updated:
                self.output_fn("Atualizado: " + updated)

    @staticmethod
    def _safe_api_text(value: str) -> str:
        decoded = html.unescape(value)
        printable = "".join(
            " " if character in "\r\n\t" else character
            for character in decoded
            if character in "\r\n\t" or character.isprintable()
        )
        return " ".join(printable.split())[:500]

    def _search_workspace(self, query: str) -> None:
        normalized_query = query.casefold()
        workspace = self.workspace_path.resolve()
        text_extensions = {
            ".txt", ".md", ".py", ".json", ".html", ".css", ".js",
            ".toml", ".ini", ".bat", ".sh",
        }
        matches: List[Tuple[str, int, str]] = []
        scanned = 0
        unreadable = 0
        scan_limit_reached = False
        matches_truncated = False
        for path in workspace.rglob("*"):
            try:
                resolved = path.resolve()
                if (
                    not path.is_file()
                    or resolved.suffix.casefold() not in text_extensions
                    or workspace not in resolved.parents
                ):
                    continue
                if scanned >= 2000:
                    scan_limit_reached = True
                    break
                scanned += 1
                if resolved.stat().st_size > 1024 * 1024:
                    unreadable += 1
                    continue
                content = resolved.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                unreadable += 1
                continue
            for line_number, line in enumerate(content.splitlines(), start=1):
                if normalized_query in line.casefold():
                    if len(matches) >= 100:
                        matches_truncated = True
                        break
                    relative = resolved.relative_to(workspace).as_posix()
                    matches.append((relative, line_number, line.strip()))
            if matches_truncated:
                break

        if matches:
            self.output_fn(
                "Resultados da pesquisa por "
                + repr(query)
                + " ("
                + str(len(matches))
                + (", máximo apresentado" if matches_truncated else "")
                + "):"
            )
            for relative, line_number, line in matches:
                excerpt = line[:300] + ("..." if len(line) > 300 else "")
                self.output_fn("%s:%d: %s" % (relative, line_number, excerpt))
        else:
            self.output_fn("Não foram encontrados resultados para " + repr(query) + ".")
        if unreadable:
            self.output_fn(
                str(unreadable)
                + " ficheiro(s) ignorado(s) por excederem 1 MiB ou não poderem ser lidos."
            )
        if scan_limit_reached:
            self.output_fn("Pesquisa limitada aos primeiros 2000 ficheiros de texto.")

    def notify_if_update_available(self) -> None:
        try:
            update = self.updater.check()
        except UpdateError as error:
            self.os_update_check_completed = True
            self.os_update_available = False
            self.os_update_commit = None
            self.os_update_error = str(error)
            self.output_fn("Não foi possível verificar atualizações: " + str(error))
        else:
            self.os_update_check_completed = True
            self.os_update_available = update.available
            self.os_update_commit = update.commit if update.available else None
            self.os_update_error = ""
            if update.available:
                self.output_fn(
                    "Nova atualização do C_A OS disponível no GitHub "
                    + "("
                    + update.commit[:7]
                    + "). Executa update_check para instalar."
                )

        try:
            browser_update = (
                self.pixlet_go_updater.check()
                if self.pixlet_go_updater.is_installed()
                else None
            )
        except PixletGoError as error:
            self.output_fn(
                "Não foi possível verificar atualizações do Pixlet-Go: "
                + str(error)
            )
            return
        if browser_update is not None and browser_update.available:
            self.output_fn(
                "Nova atualização do Pixlet-Go disponível ("
                + browser_update.commit[:7]
                + "). Executa update_check ou pixlet-go update para instalar."
            )

    def open_pixlet_go(self) -> None:
        installed = self.pixlet_go_updater.is_installed()
        try:
            update = self.pixlet_go_updater.check()
            if update.available:
                self.output_fn(
                    "A instalar a versão Pixlet-Go " + update.commit[:7] + "..."
                )
                self.pixlet_go_updater.install(update, self.output_fn)
        except PixletGoError as error:
            if not installed:
                raise
            self.output_fn(
                "Atualização Pixlet-Go indisponível; a abrir a versão instalada: "
                + str(error)
            )
        self._pixlet_go_processes.append(self.pixlet_go_updater.launch())
        self.output_fn("Pixlet-Go foi iniciado.")

    @_marks_busy
    def _update_pixlet_go(self, only_if_installed: bool = False) -> None:
        try:
            if only_if_installed and not self.pixlet_go_updater.is_installed():
                self.output_fn(
                    "Pixlet-Go ainda não está instalado. Usa pixlet-go para o preparar."
                )
                return
            update = self.pixlet_go_updater.check()
            if not update.available:
                self.output_fn(
                    "Pixlet-Go já está atualizado (" + update.commit[:7] + ")."
                )
                return
            self.output_fn(
                "A instalar a atualização Pixlet-Go "
                + update.commit[:7]
                + "..."
            )
            updated_count = self.pixlet_go_updater.install(update, self.output_fn)
        except PixletGoError as error:
            self.output_fn("Falha na atualização Pixlet-Go: " + str(error))
            return
        self.output_fn(
            "Pixlet-Go atualizado ("
            + update.commit[:7]
            + "; "
            + str(updated_count)
            + " ficheiros)."
        )

    def _show_history(self, username: str, limit: int) -> None:
        entries = self.store.get_history(username, limit=limit)
        if not entries:
            self.output_fn("O histórico está vazio.")
            return
        self.output_fn("Histórico recente:")
        for command, output in entries:
            self.output_fn("> " + command)
            if output:
                self.output_fn(output)

    @_marks_busy
    def _update_from_github(self) -> bool:
        try:
            update = self.updater.check()
        except UpdateError as error:
            self.output_fn("Falha na atualização: " + str(error))
            self.os_update_check_completed = True
            self.os_update_available = False
            self.os_update_commit = None
            self.os_update_error = str(error)
            return False

        self.os_update_check_completed = True
        self.os_update_available = update.available
        self.os_update_commit = update.commit if update.available else None
        self.os_update_error = ""
        if not update.available:
            self.output_fn(
                "C_A OS já está atualizado (" + update.commit[:7] + ")."
            )
            return False

        self.output_fn(
            "Atualizar C_A OS para "
            + update.commit[:7]
            + " e reiniciar no terminal? As apps da App Store e o Pixlet-Go "
            "serão encerrados. [s/N]"
        )
        if self.input_fn("Confirmar atualização: ").strip().casefold() not in {
            "s",
            "sim",
            "y",
            "yes",
        }:
            self.output_fn("Atualização cancelada.")
            return False
        return self.start_update_supervisor()

    def start_update_supervisor(self) -> bool:
        if self.safe_mode:
            self.output_fn(
                "Modo de segurança ativo: a atualização está bloqueada."
            )
            return False
        try:
            python_executable = self._console_python_executable()
        except UpdateError as error:
            self.output_fn("Não foi possível preparar a atualização: " + str(error))
            return False
        try:
            closed_apps = self.app_store.terminate_running_apps()
            self._terminate_pixlet_go_process()
        except (AppStoreError, UpdateError) as error:
            self.output_fn("Não foi possível preparar a atualização: " + str(error))
            return False

        command = [
            python_executable,
            "-m",
            "caoatrevido_os.update_supervisor",
            "--project-root",
            str(self.project_root),
            "--wait-for-parent",
            "--update-pixlet-go",
            "--restart-terminal",
        ]
        try:
            self.update_supervisor_process = subprocess.Popen(
                command,
                cwd=str(self.project_root),
                stdin=subprocess.PIPE,
                shell=False,
            )
        except (OSError, ValueError) as error:
            self.output_fn("Não foi possível iniciar o gestor de atualização: " + str(error))
            return False
        self.output_fn(
            "Gestor de atualização iniciado; "
            + str(closed_apps)
            + " app(s) C_A OS encerrada(s). A reiniciar no terminal."
        )
        return True

    @staticmethod
    def _console_python_executable() -> str:
        if os.name == "nt" and Path(sys.executable).name.casefold() == "pythonw.exe":
            console_python = Path(sys.executable).with_name("python.exe")
            if console_python.is_file():
                return str(console_python)
            raise UpdateError(
                "O gestor de atualização precisa de python.exe, mas só foi "
                "encontrado pythonw.exe."
            )
        return sys.executable

    def _terminate_pixlet_go_process(self) -> None:
        running = [
            process for process in self._pixlet_go_processes if process.poll() is None
        ]
        failures: List[str] = []
        for process in running:
            try:
                process.terminate()
            except OSError as error:
                if process.poll() is None:
                    failures.append(str(error))
                continue
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                    process.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired) as error:
                    failures.append(str(error))
        self._pixlet_go_processes = [
            process
            for process in self._pixlet_go_processes
            if process.poll() is None
        ]
        if failures:
            raise UpdateError(
                "Não foi possível encerrar todas as instâncias do Pixlet-Go: "
                + "; ".join(failures)
            )

    def _show_update_summary(self) -> None:
        summary_path = self.data_path / "update-summary.txt"
        try:
            summary = summary_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except (OSError, UnicodeError) as error:
            self.output_fn("Não foi possível ler o resumo da atualização: " + str(error))
            return
        if not summary:
            return
        self.output_fn("Resumo do gestor de atualização:\n" + summary.rstrip())
        try:
            summary_path.unlink()
        except OSError as error:
            self.output_fn("Não foi possível limpar o resumo pendente: " + str(error))

    def _run_windows_command(self, command: str) -> None:
        if os.name != "nt":
            self.output_fn("winaccess só está disponível no Windows.")
            return
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self.workspace_path,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                text=True,
                errors="replace",
                timeout=30,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            partial_output = error.stdout or ""
            if isinstance(partial_output, bytes):
                partial_output = partial_output.decode(errors="replace")
            output = partial_output[:20000]
            if len(partial_output) > 20000:
                output += "\n[Saída truncada.]"
            self.output_fn(
                (output + "\n" if output else "")
                + "Comando interrompido após 30 segundos."
            )
            return
        except OSError as error:
            self.output_fn("Não foi possível executar o comando Windows: " + str(error))
            return

        output = result.stdout or ""
        if len(output) > 20000:
            output = output[:20000] + "\n[Saída truncada.]"
        if result.returncode:
            output += (
                ("\n" if output else "")
                + "Comando terminou com código de saída "
                + str(result.returncode)
                + "."
            )
        self.output_fn(output or "Comando concluído sem saída.")

    def _signal_return_to_terminal(self) -> None:
        """Ask the window UI to show the terminal again, best effort.

        Used when a running session ends on its own (revocation):
        the backend thread cannot touch Tk widgets, so the UI action
        is scheduled on the UI thread by the terminal frontend.
        """
        if self.ui_action_fn is None:
            return
        try:
            self.ui_action_fn("return_to_terminal")
        except Exception:
            pass

    def firebase_logout(self) -> None:
        # Presence offline while the token still works, so
        # friends see an honest "visto há…" instead of a stale
        # online dot. Best effort (see _write_presence).
        self._write_presence(False)
        if self.firebase_client is not None:
            self.firebase_client.logout()
        self.current_user_email = ""
        self._session_revoked = False

    def _cloud_authenticate(self, action: str) -> None:
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return
        operation, email = action.split(":", 1)
        password = ""
        try:
            password = self.password_fn("Palavra-passe Firebase para " + email + ": ")
            if not password:
                self.output_fn("Autenticação Firebase cancelada.")
                return
            if operation == "cloud_register":
                confirmation = self.password_fn("Confirma a palavra-passe: ")
                if password != confirmation:
                    self.output_fn("As palavras-passe não coincidem.")
                    return
                if len(password) < MIN_FIREBASE_PASSWORD_LENGTH:
                    self.output_fn(
                        "A palavra-passe Firebase precisa de ter pelo menos "
                        + str(MIN_FIREBASE_PASSWORD_LENGTH)
                        + " caracteres."
                    )
                    return
            authenticated_user_id = self.authenticate_firebase(
                email, password, register=operation == "cloud_register"
            )
            if self.current_user_id and authenticated_user_id != self.current_user_id:
                self.firebase_logout()
                raise FirebaseError(
                    "Esta sessão local pertence a outra conta Firebase; termina-a antes de trocar de conta."
                )
            self._activate_if_needed(authenticated_user_id)
            self._register_device(authenticated_user_id)
        except (FirebaseError, ValueError) as error:
            self.firebase_logout()
            self.output_fn("Firebase: " + str(error))
            return
        finally:
            password = ""
        self.output_fn("Firebase ligado como " + (self.firebase_client.email or email) + ".")

    @_marks_busy
    def _cloud_backup(self, username: str) -> None:
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return
        if not self.firebase_client.is_authenticated:
            self.output_fn("Faça cloud.login email@example.com primeiro.")
            return
        try:
            files = self._workspace_text_files()
            history: List[Dict[str, str]] = [
                {"command": command, "output": output}
                for command, output in self.store.get_history(username, limit=500)
            ]
            snapshot: Dict[str, Any] = {
                "version": 2,
                "files": files,
                "history": history,
            }
            snapshot_size = len(json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
            if snapshot_size > 700 * 1024:
                raise FirebaseError("Snapshot excede o limite seguro de 700 KiB do Firestore.")
            self.firebase_client.upload_snapshot(snapshot)
        except (FirebaseError, OSError, UnicodeError) as error:
            self.output_fn("Falha no backup Firebase: " + str(error))
            return
        self.output_fn("Ficheiros .txt da workspace e histórico enviados ao Firestore.")

    def _workspace_text_files(self) -> List[Dict[str, str]]:
        workspace = self.workspace_path.resolve()
        files: List[Dict[str, str]] = []
        for path in sorted(workspace.rglob("*.txt")):
            resolved = path.resolve()
            if workspace not in resolved.parents or not resolved.is_file():
                continue
            if resolved.stat().st_size > 700 * 1024:
                raise FirebaseError("Um ficheiro .txt excede o limite seguro do Firestore.")
            files.append(
                {
                    "path": path.relative_to(workspace).as_posix(),
                    "content": resolved.read_text(encoding="utf-8"),
                }
            )
            if len(files) > 200:
                raise FirebaseError("A workspace excede o limite de 200 ficheiros .txt por snapshot.")
        return files

    @_marks_busy
    def _cloud_restore(self, username: str) -> None:
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return
        if not self.firebase_client.is_authenticated:
            self.output_fn("Faça cloud.login email@example.com primeiro.")
            return
        try:
            snapshot = self.firebase_client.download_snapshot()
            if snapshot is None:
                self.output_fn("Não há snapshot Firestore para esta conta Firebase.")
                return
            version = snapshot.get("version")
            if version not in {1, 2}:
                raise FirebaseError("Versão de snapshot incompatível.")
            raw_history_value: Any = snapshot.get("history", [])
            if not isinstance(raw_history_value, list):
                raise FirebaseError("Formato de histórico remoto inválido.")
            raw_history = cast(List[Any], raw_history_value)
            history: List[Tuple[str, str]] = []
            for entry in raw_history:
                if not isinstance(entry, dict):
                    raise FirebaseError("Formato de histórico remoto inválido.")
                entry_data = cast(Dict[str, Any], entry)
                command = entry_data.get("command")
                output = entry_data.get("output")
                if not isinstance(command, str) or not isinstance(output, str):
                    raise FirebaseError("Formato de histórico remoto inválido.")
                history.append((command, output))

            if version == 1:
                note = snapshot.get("note", "")
                if not isinstance(note, str):
                    raise FirebaseError("Formato de nota remota inválido.")
                raw_files_value: Any = [{"path": "nota.txt", "content": note}]
            else:
                raw_files_value = snapshot.get("files", [])
            if not isinstance(raw_files_value, list):
                raise FirebaseError("Formato de ficheiros remoto inválido.")
            raw_files = cast(List[Any], raw_files_value)
            if len(raw_files) > 200:
                raise FirebaseError("Formato de ficheiros remoto inválido.")

            workspace = self.workspace_path.resolve()
            validated_files: List[Tuple[Path, str]] = []
            total_file_bytes = 0
            for entry in raw_files:
                if not isinstance(entry, dict):
                    raise FirebaseError("Formato de ficheiro remoto inválido.")
                entry_data = cast(Dict[str, Any], entry)
                relative_name = entry_data.get("path")
                content = entry_data.get("content")
                if not isinstance(relative_name, str) or not isinstance(content, str):
                    raise FirebaseError("Formato de ficheiro remoto inválido.")
                relative_path = PurePosixPath(relative_name)
                if (
                    relative_path.is_absolute()
                    or ".." in relative_path.parts
                    or "\\" in relative_name
                    or "\x00" in relative_name
                    or relative_path.suffix.lower() != ".txt"
                ):
                    raise FirebaseError("Caminho de ficheiro remoto inválido.")
                destination = (workspace / Path(*relative_path.parts)).resolve()
                if workspace not in destination.parents:
                    raise FirebaseError("Ficheiro remoto fora da workspace.")
                total_file_bytes += len(content.encode("utf-8"))
                if total_file_bytes > 700 * 1024:
                    raise FirebaseError("Ficheiros remotos excedem 700 KiB.")
                validated_files.append((destination, content))

            for destination, content in validated_files:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(content, encoding="utf-8")
            self.store.replace_history(username, history)
        except (FirebaseError, OSError, UnicodeError) as error:
            self.output_fn("Falha ao restaurar do Firebase: " + str(error))
            return
        self.output_fn("Ficheiros .txt e histórico restaurados do Firestore; ficheiros locais extra foram mantidos.")
        # Every cloud sync also re-checks the revocation and the
        # punishment: a revoked device or a suspended account ends
        # its session at the next loop iteration.
        self.maybe_check_revocation(force=True)
        self.maybe_check_punishment(force=True)
        # And rings the phone for friend/message notifications
        # that arrived while the OS was busy or off.
        self.maybe_check_notifications(force=True)
        # The normal sync also picks up installs queued on the site.
        self.process_pending_installs()
        # And a language change made on the site: the next
        # terminal messages use it without signing in again.
        if self.firebase_session_active():
            self._load_language_setting(self.current_user_id)
            # And a tier/profile change made on the site (a grant,
            # a link, a new name or color): same, no sign-in needed.
            self._load_premium_profile(self.current_user_id)

    def _list_files(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        entries = sorted(folder.iterdir(), key=lambda item: (item.is_file(), item.name.lower()))
        if not entries:
            self.output_fn("(pasta vazia)")
            return
        for entry in entries:
            kind = "arquivo" if entry.is_file() else "pasta"
            self.output_fn(kind + "  " + entry.name)

    def _show_app_store(self) -> None:
        try:
            published = self.app_store.published_catalog()
        except AppStoreError as error:
            self.output_fn("Falha ao consultar a App Store: " + str(error))
            return

        installed = self.app_store.installed_apps()
        self.output_fn("Aplicações disponíveis na App Store:")
        catalog = {app.app_id: app for app in STORE_CATALOG}
        catalog.update(published)
        for app in sorted(catalog.values(), key=lambda entry: entry.app_id):
            current = installed.get(app.app_id)
            if current is not None:
                status = "instalada " + current.version
            elif app.app_id in published:
                status = "disponível — appstore install " + app.app_id
            else:
                status = "a aguardar publicação"
            self.output_fn(
                "  " + app.app_id + " — " + app.name + " — " + status
            )

    def _show_installed_apps(self) -> None:
        installed = self.app_store.installed_apps()
        if not installed:
            self.output_fn("Não há aplicações da App Store instaladas.")
            return
        self.output_fn("Aplicações instaladas:")
        for app_id, app in sorted(installed.items()):
            self.output_fn("  " + app_id + " — " + app.name + " " + app.version)

    @_marks_busy
    def process_pending_installs(self) -> None:
        """Install apps queued on the site (users/{uid}/pendingInstalls).

        Runs after login and during cloud sync. Best-effort and never
        raising: unknown app ids are ignored (request cleared), failed
        installs are marked failed on the request so the site shows
        them, and nothing here blocks login, sync or the session.
        """
        client = self.firebase_client
        if client is None or not client.is_authenticated:
            return
        list_pending = getattr(client, "list_pending_installs", None)
        if not callable(list_pending):
            return
        user_id = getattr(client, "local_id", None)
        if not user_id:
            return
        try:
            requests = list_pending(user_id)
        except Exception:
            return
        if not isinstance(requests, list):
            return
        for request in requests:
            if not isinstance(request, dict):
                continue
            try:
                self._process_one_pending_install(client, user_id, request)
            except Exception:
                # One bad request must never break login or sync.
                continue

    def _process_one_pending_install(
        self, client: Any, user_id: str, request: Dict[str, Any]
    ) -> None:
        app_id = request.get("appId", "")
        if request.get("status") not in ("pending", ""):
            # A failed request stays visible on the site until the
            # user retries or dismisses it; it is not re-attempted.
            return
        if not isinstance(app_id, str) or not is_valid_app_id(app_id):
            self._clear_pending_install(client, user_id, app_id)
            self.output_fn(
                "App Store: pedido de instalação ignorado "
                "(app desconhecida: " + str(app_id) + ")."
            )
            return
        if app_id not in STORE_APP_BY_ID:
            self._clear_pending_install(client, user_id, app_id)
            self.output_fn(
                "App Store: pedido de instalação ignorado "
                "(app desconhecida: " + app_id + ")."
            )
            return
        name = STORE_APP_BY_ID[app_id].name
        # A request may name one device (targetDeviceId): only that
        # device installs it. An empty target means any device may
        # pick it up, as before — the request stays queued for the
        # other devices until one of them installs it.
        target_device_id = request.get("targetDeviceId", "") or ""
        if target_device_id:
            try:
                own_device_id = self.store.ensure_device_id()
            except Exception:
                own_device_id = ""
            if own_device_id and target_device_id != own_device_id:
                return
        try:
            installed = self.app_store.install(app_id, self.output_fn)
        except AppStoreError as error:
            try:
                client.mark_pending_install_failed(user_id, app_id, str(error))
            except Exception:
                pass
            self.output_fn(
                "App Store: falha ao instalar " + name + " pedida no site: "
                + str(error)
            )
            return
        self._clear_pending_install(client, user_id, app_id)
        self._record_installed_app(client, user_id, app_id)
        self.output_fn(
            installed.name + " " + installed.version + " instalada (pedido do site)."
        )

    def _clear_pending_install(
        self, client: Any, user_id: str, app_id: str
    ) -> None:
        delete_pending = getattr(client, "delete_pending_install", None)
        if not callable(delete_pending):
            return
        try:
            delete_pending(user_id, app_id)
        except Exception:
            pass

    def _record_installed_app(
        self, client: Any, user_id: str, app_id: str
    ) -> None:
        """Record that this device has a store app installed.

        Writes users/{userId}/installedApps/{appId}_{deviceId} so
        the site can show "Já adicionada" with this device's
        name. Best-effort and never raising: a failed write
        never blocks the install, and an unsigned-in session
        simply records nothing.
        """
        record = getattr(client, "record_installed_app", None)
        if not callable(record):
            return
        try:
            device_id = self.store.ensure_device_id()
            device_name = self._device_name()
        except Exception:
            return
        try:
            record(user_id, app_id, device_id, device_name)
        except Exception:
            pass

    def _remove_installed_app_record(
        self, client: Any, user_id: str, app_id: str
    ) -> None:
        """Remove this device's installed-app record (uninstalled).

        Best-effort and never raising, like the record itself.
        """
        remove = getattr(client, "remove_installed_app", None)
        if not callable(remove):
            return
        try:
            device_id = self.store.ensure_device_id()
        except Exception:
            return
        try:
            remove(user_id, app_id, device_id)
        except Exception:
            pass

    @_marks_busy
    def _install_store_app(self, app_id: str) -> None:
        app = STORE_APP_BY_ID.get(app_id)
        app_name = app.name if app is not None else app_id
        self.output_fn(
            "Aviso: a aplicação executa código Python com as permissões do teu utilizador. "
            "O ambiente virtual não é uma sandbox."
        )
        self.output_fn(
            "A instalação pode descarregar dependências Python. Instalar "
            + app_name
            + "? [s/N]"
        )
        if self.input_fn("Confirmar: ").strip().casefold() not in {
            "s",
            "sim",
            "y",
            "yes",
        }:
            self.output_fn("Instalação cancelada.")
            return
        try:
            installed = self.app_store.install(app_id, self.output_fn)
        except AppStoreError as error:
            self.output_fn("Falha ao instalar " + app_name + ": " + str(error))
            return
        client = self.firebase_client
        user_id = getattr(client, "local_id", None) if client is not None else None
        if client is not None and client.is_authenticated and user_id:
            self._record_installed_app(client, user_id, app_id)
        self.output_fn(installed.name + " " + installed.version + " instalada.")

    @_marks_busy
    def _uninstall_store_app(self, app_id: str) -> None:
        app = STORE_APP_BY_ID.get(app_id)
        app_name = app.name if app is not None else app_id
        installed = self.app_store.installed_apps().get(app_id)
        if installed is None:
            self.output_fn(app_name + " ainda não está instalada.")
            return
        self.output_fn(
            "Desinstalar " + app_name + " " + installed.version
            + "? A pasta da aplicação e os dados locais dela são apagados. [s/N]"
        )
        if self.input_fn("Confirmar: ").strip().casefold() not in {
            "s",
            "sim",
            "y",
            "yes",
        }:
            self.output_fn("Desinstalação cancelada.")
            return
        try:
            removed = self.app_store.uninstall(app_id)
        except AppStoreError as error:
            self.output_fn(
                "Falha ao desinstalar " + app_name + ": " + str(error)
            )
            return
        client = self.firebase_client
        user_id = getattr(client, "local_id", None) if client is not None else None
        if client is not None and client.is_authenticated and user_id:
            self._remove_installed_app_record(client, user_id, app_id)
        self.output_fn(removed.name + " " + removed.version + " desinstalada.")

    def _list_app_files(self, area: str) -> None:
        folder = self.data_path / "apps" / area
        folder.mkdir(parents=True, exist_ok=True)
        self.output_fn("Arquivos locais de " + area + ":")
        self._list_files(folder)

    def _edit_note(self, username: str) -> None:
        path = self.workspace_path / "nota.txt"
        self.output_fn("bbEditor local: digite .save para salvar ou .cancel para sair.")
        self.output_fn("O texto digitado substituirá a nota atual.")
        lines: List[str] = []
        while True:
            line = self.input_fn("| ")
            if line == ".save":
                path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                self.output_fn("Nota salva em data/workspace/nota.txt.")
                if self.firebase_client is not None and self.firebase_client.is_authenticated:
                    self._cloud_backup(username)
                return
            if line == ".cancel":
                self.output_fn("Edição cancelada.")
                return
            lines.append(line)

    def _create_backup(self) -> None:
        destination = self.data_path / "backups" / (
            "caoatrevido-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db"
        )
        try:
            self.store.create_backup(destination)
        except OSError as error:
            self.output_fn("Falha ao criar backup: " + str(error))
            return
        relative_path = destination.relative_to(self.project_root)
        self.output_fn("Backup local salvo em " + str(relative_path))

    def _play_text_game(self, slug: str) -> None:
        state = start_game(slug)
        if slug == "guess":
            self.output_fn("Adivinha o número entre 1 e 20. Escreve q para voltar.")
        else:
            self.output_fn("Conta relâmpago. Resolve a soma; escreve q para voltar.")
        while True:
            if slug == "guess":
                answer = self.input_fn("guess> ")
            else:
                answer = self.input_fn(
                    "math> " + str(state.left) + " + " + str(state.right) + " = "
                )
            if answer.strip().lower() in {"q", "quit", "exit"}:
                self.output_fn("Regressaste ao terminal.")
                return
            message, finished = submit_game_answer(state, answer)
            self.output_fn(message)
            if finished:
                return
    # --- Multiplayer (jogo do galo, Realtime Database) ---

    def _realtime(self, context: str = "multiplayer") -> Optional[RealtimeDatabase]:
        """The Realtime Database for this session, or None.

        Returns None (after printing why) when there is no
        Firebase session, or when the database was never
        configured — a missing database never crashes the
        session, it just means chat and multiplayer are off
        until the database is enabled and its address is in
        firebase_config.json. ``context`` picks the message
        flavour ("multiplayer" or "chat").
        """
        if not self.firebase_session_active():
            self.output_fn(self.t(context + "_needs_signin"))
            return None
        client = self.firebase_client
        if client is None:
            return None
        realtime = getattr(client, "realtime", None)
        if not callable(realtime):
            return None
        database = realtime()
        if not database.configured:
            self.output_fn(self.t(context + "_not_configured"))
            return None
        return database

    def _handle_multiplayer_action(self, action: str) -> None:
        """Run one multiplayer action from the terminal.

        Every action reads the session fresh from the database,
        so two players taking turns never play on a stale board.
        A database error is reported and never crashes the
        session.
        """
        parts = action.split(":")
        kind = parts[1] if len(parts) > 1 else ""
        if kind == "help":
            return
        database = self._realtime()
        if database is None:
            return
        try:
            if kind == "host":
                self._multiplayer_host(database)
            elif kind == "open":
                self._multiplayer_open(database)
            elif kind == "join":
                self._multiplayer_join(database, parts[2])
            elif kind == "board":
                self._multiplayer_board(database, parts[2])
            elif kind == "play":
                self._multiplayer_play(database, parts[2], int(parts[3]))
            elif kind == "leave":
                self._multiplayer_leave(database, parts[2])
        except (RTDBError, ValueError) as error:
            self.output_fn(
                self.t("multiplayer_error", error=str(error))
            )

    def _read_session(self, database: RealtimeDatabase, code: str):
        """One session from the database, parsed, or None."""
        return parse_session(database.get(session_path(code)), code)

    def _multiplayer_host(self, database: RealtimeDatabase) -> None:
        code = new_session_code()
        database.put(
            session_path(code),
            new_session_fields(
                self.current_user_id, self.firebase_client.email or "", code
            ),
        )
        self.output_fn(self.t("multiplayer_hosted", session_code=code))

    def _multiplayer_open(self, database: RealtimeDatabase) -> None:
        data = database.get(open_sessions_path())
        sessions = []
        if isinstance(data, dict):
            for code, raw in data.items():
                parsed = parse_session(raw, str(code))
                if parsed is not None and parsed.get("status") == "waiting":
                    sessions.append(parsed)
        if not sessions:
            self.output_fn(self.t("multiplayer_no_open"))
            return
        self.output_fn(self.t("multiplayer_open_list"))
        for session in sessions:
            self.output_fn("  " + describe_session(session))

    def _multiplayer_join(self, database: RealtimeDatabase, code: str) -> None:
        session = self._read_session(database, code)
        if session is None:
            self.output_fn(self.t("multiplayer_not_found", session_code=code))
            return
        uid = self.current_user_id
        if uid in (session.get("host"), session.get("guest")):
            self.output_fn(self.t("multiplayer_already_in"))
            return
        if session.get("status") != "waiting" or session.get("guest"):
            self.output_fn(self.t("multiplayer_full"))
            return
        database.patch(
            session_path(code),
            {
                "guest": uid,
                "guestEmail": self.firebase_client.email or "",
                "status": "playing",
                "updatedAt": datetime.now(timezone.utc).isoformat(),
            },
        )
        self.output_fn(self.t("multiplayer_joined", session_code=code))
        self._multiplayer_board(database, code)

    def _multiplayer_board(self, database: RealtimeDatabase, code: str) -> None:
        session = self._read_session(database, code)
        if session is None:
            self.output_fn(self.t("multiplayer_not_found", session_code=code))
            return
        for line in session_summary(session, self.current_user_id):
            self.output_fn(line)

    def _multiplayer_play(
        self, database: RealtimeDatabase, code: str, cell: int
    ) -> None:
        session = self._read_session(database, code)
        if session is None:
            self.output_fn(self.t("multiplayer_not_found", session_code=code))
            return
        uid = self.current_user_id
        mark = mark_for(session, uid)
        if mark is None:
            self.output_fn(self.t("multiplayer_not_in"))
            return
        if session.get("status") == "waiting":
            self.output_fn(self.t("multiplayer_waiting"))
            return
        if session.get("status") != "playing":
            for line in session_summary(session, uid):
                self.output_fn(line)
            return
        if session.get("turn") != mark:
            self.output_fn(self.t("multiplayer_not_your_turn"))
            return
        try:
            board = apply_move(session.get("board", ""), cell, mark)
        except ValueError as error:
            self.output_fn(str(error))
            return
        result = winner(board)
        update: Dict[str, Any] = {
            "board": board,
            "turn": "O" if mark == "X" else "X",
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }
        if result is not None:
            update["status"] = "finished"
            update["winner"] = result
        database.patch(session_path(code), update)
        self.output_fn(self.t("multiplayer_moved", cell=cell))
        self._multiplayer_board(database, code)

    def _multiplayer_leave(self, database: RealtimeDatabase, code: str) -> None:
        session = self._read_session(database, code)
        if session is None:
            self.output_fn(self.t("multiplayer_not_found", session_code=code))
            return
        uid = self.current_user_id
        if uid not in (session.get("host"), session.get("guest")):
            self.output_fn(self.t("multiplayer_not_in"))
            return
        if session.get("status") == "finished":
            self.output_fn(self.t("multiplayer_left", session_code=code))
            return
        database.patch(
            session_path(code),
            {
                "status": "finished",
                "winner": "",
                "updatedAt": datetime.now(timezone.utc).isoformat(),
            },
        )
        self.output_fn(self.t("multiplayer_left", session_code=code))

    # --- Friends (Firestore friendships) ---

    def _friends_client(self):
        """The Firebase client for friends, or None after a message.

        Friends live in Firestore, so there is nothing to do
        without a signed-in Firebase session.
        """
        if not self.firebase_session_active():
            self.output_fn(self.t("friends_needs_signin"))
            return None
        return self.firebase_client

    def _handle_friends_action(self, action: str) -> None:
        """Run one friends action from the terminal.

        A Firebase error is reported and never crashes the
        session; until Miguel republishes the Firestore rules,
        @nick resolution and friend requests are refused by the
        old live rules and the user sees the honest message
        instead of a silent failure.
        """
        parts = action.split(":")
        kind = parts[1] if len(parts) > 1 else ""
        client = self._friends_client()
        if client is None:
            return
        try:
            if kind == "list":
                self._show_friends(client)
            elif kind == "requests":
                self._show_friend_requests(client)
            elif kind in ("add", "accept", "decline", "remove"):
                # People are found by @nick; a raw UID still works.
                target = self._resolve_uid_arg(client, parts[2])
                if target is None:
                    return
                if kind == "add":
                    self._friends_add(client, target)
                elif kind == "accept":
                    self._friends_accept(client, target)
                elif kind == "decline":
                    self._friends_decline(client, target)
                else:
                    self._friends_remove(client, target)
        except (FirebaseError, ValueError) as error:
            self.output_fn(self.t("friends_error", error=str(error)))

    def _show_friends(self, client) -> None:
        friendships = client.list_friendships()
        accepted = [
            item for item in friendships if item.get("status") == "accepted"
        ]
        if not accepted:
            self.output_fn(self.t("friends_none"))
            return
        self.output_fn(self.t("friends_list_title"))
        other_uids = [
            friendship_other_side(item, self.current_user_id)
            for item in accepted
        ]
        self.output_fn(
            format_friendships(
                accepted,
                self.current_user_id,
                self._load_profiles(other_uids),
                self._ansi_enabled(),
                self._load_presences(other_uids),
            )
        )

    def _show_friend_requests(self, client) -> None:
        friendships = client.list_friendships()
        incoming = [
            item
            for item in friendships
            if item.get("status") == "pending"
            and item.get("userB") == self.current_user_id
        ]
        if not incoming:
            self.output_fn(self.t("friends_no_requests"))
            return
        self.output_fn(self.t("friends_requests_title"))
        self.output_fn(
            format_friendships(
                incoming,
                self.current_user_id,
                self._load_profiles(
                    friendship_other_side(item, self.current_user_id)
                    for item in incoming
                ),
                self._ansi_enabled(),
            )
        )

    def _friends_add(self, client, target_uid: str) -> None:
        if target_uid == self.current_user_id:
            self.output_fn(self.t("friends_cannot_add_self"))
            return
        if client.friendship_exists(target_uid):
            self.output_fn(self.t("friends_request_exists"))
            return
        client.send_friend_request(target_uid)
        # Best-effort inbox entry so the target is notified;
        # the request itself has already been sent.
        self._leave_notification(client, target_uid, "friend_request")
        self.output_fn(self.t("friends_request_sent"))

    def _friends_accept(self, client, requester_uid: str) -> None:
        friendship_id = requester_uid + "_" + self.current_user_id
        friendships = client.list_friendships()
        pending = next(
            (
                item
                for item in friendships
                if item.get("friendshipId") == friendship_id
                and item.get("status") == "pending"
            ),
            None,
        )
        if pending is None:
            self.output_fn(self.t("friends_no_such_request"))
            return
        client.accept_friend_request(friendship_id)
        self.output_fn(self.t("friends_accepted"))

    def _friends_decline(self, client, requester_uid: str) -> None:
        friendship_id = requester_uid + "_" + self.current_user_id
        if not client.delete_friendship(friendship_id):
            self.output_fn(self.t("friends_no_such_request"))
            return
        self.output_fn(self.t("friends_declined"))

    def _friends_remove(self, client, friend_uid: str) -> None:
        for friendship_id in (
            self.current_user_id + "_" + friend_uid,
            friend_uid + "_" + self.current_user_id,
        ):
            if client.delete_friendship(friendship_id):
                self.output_fn(self.t("friends_removed"))
                return
        self.output_fn(self.t("friends_no_such_friend"))

    # --- Chat (Realtime Database) ---

    def _handle_chat_action(self, action: str) -> None:
        """Run one chat action from the terminal.

        The action is split with maxsplit, so colons inside a
        message survive: ``chat:send:dm:<uid>:<message>`` and
        ``chat:send:general:<message>``. A database error is
        reported and never crashes the session; until the
        database is enabled and configured, the user sees the
        "not configured" message instead.
        """
        parts = action.split(":", 4)
        kind = parts[1] if len(parts) > 1 else ""
        target = parts[2] if len(parts) > 2 else ""
        database = self._realtime("chat")
        if database is None:
            return
        try:
            if kind == "read" and target == "general":
                self._chat_read_general(database)
            elif kind == "send" and target == "general":
                self._chat_send_general(database, parts[3])
            elif target == "dm" and kind in ("read", "send"):
                # People are found by @nick; a raw UID still works.
                friend_uid = self._resolve_uid_arg(
                    self.firebase_client, parts[3]
                )
                if friend_uid is None:
                    return
                if kind == "read":
                    self._chat_read_dm(database, friend_uid)
                else:
                    self._chat_send_dm(database, friend_uid, parts[4])
        except (RTDBError, FirebaseError, ValueError) as error:
            self.output_fn(self.t("chat_error", error=str(error)))

    def _chat_friendship(self, client, friend_uid: str):
        """My accepted friendship with another user, or None.

        Direct messages are friends-only: without an accepted
        friendship there is no conversation to read or write.
        """
        for item in client.list_friendships():
            if item.get("status") != "accepted":
                continue
            if friend_uid in (item.get("userA"), item.get("userB")):
                return item
        return None

    def _chat_read_general(self, database) -> None:
        messages = parse_messages(
            database.get(general_path(), query=read_query())
        )
        self.output_fn(self.t("chat_general_title"))
        if not messages:
            self.output_fn(self.t("chat_empty"))
            return
        self.output_fn(
            format_messages(
                messages,
                self.current_user_id,
                None,
                self._load_profiles(
                    [message.get("from", "") for message in messages]
                    + [self.current_user_id]
                ),
                self._ansi_enabled(),
            )
        )

    def _chat_read_dm(self, database, friend_uid: str) -> None:
        client = self.firebase_client
        if client is None:
            return
        friendship = self._chat_friendship(client, friend_uid)
        if friendship is None:
            self.output_fn(self.t("chat_friends_only"))
            return
        name = (
            friendship_other_email(friendship, self.current_user_id)
            or friend_uid
        )
        messages = parse_messages(
            database.get(
                dm_path(self.current_user_id, friend_uid),
                query=read_query(),
            )
        )
        self.output_fn(self.t("chat_dm_title", name=name))
        if not messages:
            self.output_fn(self.t("chat_empty"))
            return
        self.output_fn(
            format_messages(
                messages,
                self.current_user_id,
                {friend_uid: name},
                self._load_profiles(
                    [message.get("from", "") for message in messages]
                    + [self.current_user_id]
                ),
                self._ansi_enabled(),
            )
        )

    def _chat_send_general(self, database, text: str) -> None:
        try:
            fields = message_fields(self.current_user_id, text)
        except ValueError:
            self.output_fn(self.t("chat_invalid_message"))
            return
        database.post(general_path(), fields)
        self.output_fn(self.t("chat_sent"))

    def _chat_send_dm(self, database, friend_uid: str, text: str) -> None:
        client = self.firebase_client
        if client is None:
            return
        if self._chat_friendship(client, friend_uid) is None:
            self.output_fn(self.t("chat_friends_only"))
            return
        try:
            fields = message_fields(self.current_user_id, text)
        except ValueError:
            self.output_fn(self.t("chat_invalid_message"))
            return
        database.post(
            dm_path(self.current_user_id, friend_uid),
            fields,
        )
        # Best-effort inbox entry (short preview only) so the
        # friend is notified; the message itself is sent.
        self._leave_notification(
            client, friend_uid, "message", fields.get("text", "")
        )
        self.output_fn(self.t("chat_sent"))
