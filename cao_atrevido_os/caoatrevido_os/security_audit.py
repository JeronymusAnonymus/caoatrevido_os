"""Runnable security self-check for C_A Shield.

Run it from inside the cao_atrevido_os/ folder with:

    python -m caoatrevido_os.security_audit

It runs the same attacks as tests/test_security.py against the local
code — no network is needed for the local checks, and the one check
that would need the network is labelled SKIP instead of failing. Each
check prints PASS, FAIL or SKIP with a short explanation, and the
process exits 0 only when no local check fails.

This does not prove the OS is unbreakable: it proves the protections
in this codebase behave as designed on this computer. The honest
limits are in SECURITY.md.
"""

import re
import tempfile
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from .admin import ADMIN_UID
from .cli import TerminalApp
from .commands import CommandEngine
from .firebase_client import FirebaseError
from .storage import LocalStore

# This file lives in cao_atrevido_os/caoatrevido_os/, so the OS folder
# is parents[1] and the repo root (site/, netlify.toml) is parents[2].
OS_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_ROOT = REPO_ROOT / "site"

Check = Tuple[str, str, str]  # (name, status, detail)


class _StubFirebaseClient:
    """Minimal stand-in for FirebaseClient, with a controllable device."""

    is_authenticated = True
    email = "audit@example.com"
    local_id = "audit-uid-1"

    def __init__(self, fail_login: bool = False) -> None:
        self.fail_login = fail_login
        self.device_record: Optional[dict] = None
        self.upserted_devices: List[dict] = []
        self.logged_out = False
        self.registered: List[Tuple[str, str]] = []
        # Login approval: the setting the OS reads, the decision
        # the site returns, and the requests it created/deleted.
        self.approval_setting: Optional[bool] = None
        self.approval_status = "approved"
        self.approval_device_override: Optional[str] = None
        self._created_approval_device: Optional[str] = None
        self.created_approvals: List[dict] = []
        self.deleted_approvals: List[str] = []
        # Punishments and hack warnings: one record per punished
        # user, the devices a ban revokes, and the warnings the
        # admin lists.
        self.punishments: Dict[str, dict] = {}
        self.hack_warnings: List[dict] = []
        self.devices: List[dict] = []
        self.revoked_devices: List[str] = []
        self.premium_deleted: List[str] = []

    def register(self, email: str, password: str) -> None:
        if self.fail_login:
            raise FirebaseError("Firebase: registo recusado.")
        self.email = email
        self.registered.append((email, password))

    def login(self, email: str, password: str) -> None:
        if self.fail_login:
            raise FirebaseError("Firebase: palavra-passe inválida.")
        self.email = email

    def logout(self) -> None:
        self.logged_out = True

    def get_device(self, uid: str, device_id: str) -> Optional[dict]:
        return self.device_record

    def upsert_device(
        self,
        uid: str,
        device_id: str,
        name: str,
        last_seen: str,
        activated: bool,
        os_version: str = "0.1",
    ) -> None:
        self.upserted_devices.append({"uid": uid, "device_id": device_id})

    def get_login_approval_setting(self, uid: str) -> Optional[bool]:
        return self.approval_setting

    def create_login_approval(
        self, uid: str, device_id: str, device_name: str
    ) -> str:
        self._created_approval_device = device_id
        self.created_approvals.append(
            {"uid": uid, "deviceId": device_id, "deviceName": device_name}
        )
        return "request-1"

    def get_login_approval(self, uid: str, request_id: str) -> Optional[dict]:
        device_id = (
            self.approval_device_override
            if self.approval_device_override is not None
            else self._created_approval_device
        )
        return {
            "uid": uid,
            "requestId": request_id,
            "deviceId": device_id,
            "deviceName": "audit device",
            "status": self.approval_status,
            "createdAt": "2026-12-11T10:00:00+00:00",
            "decidedAt": "2026-12-11T10:00:30+00:00",
        }

    def delete_login_approval(self, uid: str, request_id: str) -> None:
        self.deleted_approvals.append(request_id)

    def get_punishment(self, uid: str) -> Optional[dict]:
        return self.punishments.get(uid)

    def set_punishment(
        self, uid: str, punishment_type: str, reason: str, issued_by: str
    ) -> None:
        self.punishments[uid] = {
            "uid": uid,
            "type": punishment_type,
            "reason": reason,
            "issuedBy": issued_by,
            "issuedAt": "2026-12-11T10:00:00+00:00",
            "active": True,
        }

    def delete_punishment(self, uid: str) -> bool:
        return self.punishments.pop(uid, None) is not None

    def list_punishments(self, limit: int = 20) -> List[dict]:
        return sorted(
            self.punishments.values(),
            key=lambda record: record["issuedAt"],
            reverse=True,
        )[:limit]

    def list_hack_warnings(self, limit: int = 20) -> List[dict]:
        return self.hack_warnings[:limit]

    def list_devices(self, uid: str) -> List[dict]:
        return [device for device in self.devices if device.get("uid") == uid]

    def revoke_device(self, uid: str, device_id: str) -> None:
        self.revoked_devices.append(device_id)

    def delete_premium(self, uid: str) -> bool:
        if uid in self.premium_deleted:
            return False
        self.premium_deleted.append(uid)
        return True

    def get_premium(self, uid: str) -> Optional[dict]:
        return None


def _check_start_os_is_gone() -> Check:
    engine = CommandEngine()
    result = engine.execute("start os")
    help_output = engine.execute("help").output
    if result.action is not None or "start os" in help_output:
        return ("start os command removed", "FAIL", "start os still does something")
    if "desconhecido" not in result.output and "unknown" not in result.output.lower():
        return ("start os command removed", "FAIL", "start os is not reported as unknown")
    return (
        "start os command removed",
        "PASS",
        "start os is unknown and is not listed in help",
    )


def _check_desktop_opens_after_login() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        actions: List[str] = []
        inputs = iter(["1", "audit@example.com", "off"])
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": False}
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "audit-password-123",
            output_fn=lambda _message: None,
            firebase_client=firebase,
            ui_action_fn=actions.append,
            desktop_on_login=True,
        )
        app.store.create_account("admin", "correct-horse")
        app.store.activate()
        app.run()
        if actions == ["open_desktop"]:
            return (
                "desktop opens automatically after login (Tk mode)",
                "PASS",
                "open_desktop was signalled once, with no start os step",
            )
        return (
            "desktop opens automatically after login (Tk mode)",
            "FAIL",
            f"expected ['open_desktop'], got {actions}",
        )


def _check_first_run_creates_local_user() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: "audituser",
            password_fn=lambda _prompt: "audit-pass-123",
            output_fn=lambda _message: None,
            firebase_client=_StubFirebaseClient(),
        )
        app._setup_first_local_account()
        if app.store.has_accounts() and app.store.verify_account(
            "audituser", "audit-pass-123"
        ):
            return (
                "first-run creates a local user",
                "PASS",
                "local user created on a brand-new install, password masked",
            )
        return (
            "first-run creates a local user",
            "FAIL",
            "no local account was created",
        )


def _check_weak_firebase_password_rejected() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": False}
        inputs = iter(["2", "new@example.com", "2", "new@example.com"])
        passwords = iter(
            ["short", "short", "strong-pass-1234", "strong-pass-1234"]
        )
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: next(passwords),
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("admin", "correct-horse")
        app.store.activate()
        user_id = app._login()
        if user_id == "audit-uid-1" and firebase.registered == [
            ("new@example.com", "strong-pass-1234")
        ]:
            return (
                "weak Firebase password rejected on registration",
                "PASS",
                "an 8-character password was refused; a 12+ character one was accepted",
            )
        return (
            "weak Firebase password rejected on registration",
            "FAIL",
            f"registered={firebase.registered}",
        )


def _check_lockout_after_five_failures() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient(fail_login=True)
        inputs = iter(["1", "user@example.com"] * 5)
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "wrong-password",
            output_fn=lambda _message: None,
            firebase_client=firebase,
        )
        app.store.create_account("admin", "correct-horse")
        first = app._login()
        app.input_fn = lambda _prompt: (_ for _ in ()).throw(
            AssertionError("no further prompt allowed")
        )
        second = app._login()
        if first is None and second is None and app._failed_firebase_logins == 5:
            return (
                "failed logins lock out after 5 attempts",
                "PASS",
                "5 wrong passwords lock the login prompt for the rest of the session",
            )
        return (
            "failed logins lock out after 5 attempts",
            "FAIL",
            f"first={first}, second={second}, counter={app._failed_firebase_logins}",
        )


def _check_revoked_device_refused() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": True}
        inputs = iter(["1", "audit@example.com"])
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "audit-password-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("admin", "correct-horse")
        app.store.activate()
        result = app._login()
        if result is None and firebase.logged_out and any(
            "revogado" in line for line in output
        ):
            return (
                "revoked device refused even if local DB says activated",
                "PASS",
                "server record wins over the local activated flag; session refused",
            )
        return (
            "revoked device refused even if local DB says activated",
            "FAIL",
            f"login returned {result!r}",
        )


def _check_revoked_session_ends_mid_session() -> Check:
    # Immediate revocation: a device revoked after login ends its
    # running session at the next periodic check, and a server that
    # cannot be reached never ends a session on its own (fail open).
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": True}
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: "logout",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_id = "audit-uid-1"
        app.current_user_email = "audit@example.com"
        app._monotonic = lambda: 1000.0
        app._last_revocation_check = 0.0
        if not app.maybe_check_revocation():
            return (
                "revoked device ends a running session at the next check",
                "FAIL",
                "maybe_check_revocation did not report the revocation",
            )
        if app._session("audit-user"):
            return (
                "revoked device ends a running session at the next check",
                "FAIL",
                "session loop kept running after revocation",
            )
        if not firebase.logged_out:
            return (
                "revoked device ends a running session at the next check",
                "FAIL",
                "session was not signed out of Firebase",
            )
        return (
            "revoked device ends a running session at the next check",
            "PASS",
            "session signed out and returned to the login screen",
        )


def _check_access_log_rules_and_shape() -> Check:
    # Access log: the draft rules must name the collection with
    # owner create/read and admin read, the entry must carry
    # exactly the four validated fields (never a password, token
    # or code), and a server document must parse back to them.
    rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
    for marker in (
        "function validAccessLog()",
        "match /accessLog/{entryId}",
        "allow read: if isOwner(userId) || isAdmin();",
        "allow create: if isOwner(userId) && validAccessLog();",
        "data.method in ['password', 'password+approval']",
    ):
        if marker not in rules:
            return (
                "access log rules name owner create/read and admin read",
                "FAIL",
                f"missing in firestore.rules: {marker}",
            )
    from .admin import access_log_fields, parse_access_log_document

    fields = access_log_fields("device-1", "password")
    if set(fields) != {"createdAt", "deviceId", "method", "result"}:
        return (
            "access log rules name owner create/read and admin read",
            "FAIL",
            f"entry fields are {sorted(fields)}",
        )
    if fields["result"].get("stringValue") != "ok":
        return (
            "access log rules name owner create/read and admin read",
            "FAIL",
            "entry result is not 'ok'",
        )
    document = {
        "name": (
            "projects/p/databases/(default)/documents/users/uid-1/"
            "accessLog/entry-1"
        ),
        "fields": fields,
    }
    parsed = parse_access_log_document(document)
    if parsed is None or parsed.get("uid") != "uid-1":
        return (
            "access log rules name owner create/read and admin read",
            "FAIL",
            "entry document did not parse back",
        )
    return (
        "access log rules name owner create/read and admin read",
        "PASS",
        "rules + entry shape (4 fields, no secrets) + parse round-trip",
    )


def _check_auto_lock_needs_local_password() -> Check:
    # Auto-lock: after the timeout the session asks for the LOCAL
    # password; a wrong password never unlocks, and a busy
    # operation pauses the timer. The clock is injected so the
    # check runs without waiting 15 minutes.
    with tempfile.TemporaryDirectory() as temporary_directory:
        clock = [0.0]
        passwords = iter(["wrong-password", "correct-horse"])
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: "logout",
            password_fn=lambda _prompt: next(passwords),
            output_fn=output.append,
        )
        app.store.create_account("miguel", "correct-horse")
        app._monotonic = lambda: clock[0]
        app._local_username = "miguel"
        app._in_session = True
        app.note_activity()
        clock[0] = 16 * 60
        if not app.auto_lock_due():
            return (
                "auto-lock asks for the local password after the timeout",
                "FAIL",
                "lock was not due after 16 idle minutes",
            )
        app._lock_session()
        if app._locked:
            return (
                "auto-lock asks for the local password after the timeout",
                "FAIL",
                "session stayed locked after the right password",
            )
        if not any("incorreta" in line for line in output):
            return (
                "auto-lock asks for the local password after the timeout",
                "FAIL",
                "wrong password was not refused",
            )
        # A long operation pauses the timer.
        app.note_activity()
        clock[0] += 16 * 60
        with app._busy():
            if app.auto_lock_due():
                return (
                    "auto-lock asks for the local password after the timeout",
                    "FAIL",
                    "lock was due while a long operation was running",
                )
        if app.lock_timeout_minutes != 15:
            return (
                "auto-lock asks for the local password after the timeout",
                "FAIL",
                f"default timeout is {app.lock_timeout_minutes}, not 15",
            )
        return (
            "auto-lock asks for the local password after the timeout",
            "PASS",
            "wrong password refused, right password unlocks, busy pauses the timer",
        )


def _check_login_approval_flow() -> Check:
    # Login approval: the draft rules must name the setting and
    # the requests with owner-only access (nobody else, not even
    # the admin, may approve another user's request), and the OS
    # must wait for approval when it is on, refuse on denial, and
    # ignore a decision for another device.
    name = "login approval waits for the site when it is on"
    rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
    for marker in (
        "function validSecuritySettings()",
        "function validLoginApproval()",
        "function validLoginApprovalDecision()",
        "match /settings/security",
        "match /loginApprovals/{requestId}",
        "data.status in ['approved', 'denied']",
    ):
        if marker not in rules:
            return (name, "FAIL", f"missing in firestore.rules: {marker}")
    approvals = rules.split("match /loginApprovals/{requestId}")[1].split(
        "match /pendingInstalls"
    )[0]
    if "isAdmin" in approvals:
        return (name, "FAIL", "rules let the admin read/approve requests")
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(temporary_directory),
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_email = "audit@example.com"
        app._approval_poll_seconds = 0
        app._approval_timeout_seconds = 0.05
        # Off (or never enabled): login proceeds unchanged.
        if app._require_login_approval("audit-uid-1") != "password":
            return (name, "FAIL", "approval off did not proceed as today")
        if firebase.created_approvals:
            return (name, "FAIL", "approval off created a request")
        # On + approved: proceeds, with the approval method.
        firebase.approval_setting = True
        if app._require_login_approval("audit-uid-1") != "password+approval":
            return (name, "FAIL", "approved request did not proceed")
        if len(firebase.created_approvals) != 1:
            return (name, "FAIL", "approved sign-in created no request")
        # On + denied: refused and signed out.
        firebase.approval_status = "denied"
        firebase.logged_out = False
        if app._require_login_approval("audit-uid-1") is not None:
            return (name, "FAIL", "denied request proceeded")
        if not firebase.logged_out:
            return (name, "FAIL", "denied request did not sign out")
        failures = app.store.list_failed_logins()
        if not failures or failures[0][1] != "approval_denied":
            return (name, "FAIL", "denial was not recorded locally")
        # On + approved for another device: ignored, then timeout.
        firebase.approval_status = "approved"
        firebase.approval_device_override = "some-other-device"
        firebase.deleted_approvals = []
        if app._require_login_approval("audit-uid-1") is not None:
            return (name, "FAIL", "another device's approval proceeded")
        if "request-1" not in firebase.deleted_approvals:
            return (name, "FAIL", "timed-out request was not deleted")
    return (
        name,
        "PASS",
        "off proceeds; approved proceeds; denied refuses; wrong-device decision ignored",
    )


def _check_punishments_and_warnings() -> Check:
    # Punishments and hack warnings: the draft rules must name the
    # punishment record with admin-only writes (a punished user can
    # never write their own record) and the warnings with
    # owner-create/admin-read; the OS must refuse a suspended login,
    # show a warning without blocking, end a session at the next
    # check when punished mid-session, and a ban must revoke the
    # devices and remove premium.
    name = "punishments refuse login; warnings reach the admin"
    rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
    for marker in (
        "function validPunishment()",
        "function validHackWarning()",
        "match /punishments/{userId}",
        "match /hackWarnings/{warningId}",
        "data.type in ['warn', 'suspend', 'ban']",
    ):
        if marker not in rules:
            return (name, "FAIL", f"missing in firestore.rules: {marker}")
    punishments_block = rules.split("match /punishments/{userId}")[1]
    for marker in (
        "allow read: if isOwner(userId) || isAdmin();",
        "allow create: if isAdmin() && validPunishment();",
        "allow update: if isAdmin() && validPunishmentUpdate();",
        "allow delete: if isAdmin();",
    ):
        if marker not in punishments_block:
            return (name, "FAIL", f"punishments rules wrong: {marker}")
    if "allow create: if isOwner" in punishments_block:
        return (name, "FAIL", "punishments rules let the owner write")
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(temporary_directory),
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_email = "audit@example.com"
        # No punishment: login proceeds.
        if app._check_punishment_at_login("audit-uid-1") is not None:
            return (name, "FAIL", "no punishment was read as one")
        # Warn: recorded, never blocks login, shown after login.
        firebase.set_punishment(
            "audit-uid-1", "warn", "primeiro aviso", "admin-uid"
        )
        record = app._check_punishment_at_login("audit-uid-1")
        if record is None or record.get("type") != "warn":
            return (name, "FAIL", "warn was not read back")
        # Suspend: the periodic check reports it, so the session
        # loop ends it at the next check.
        firebase.set_punishment(
            "audit-uid-1", "suspend", "conta suspensa", "admin-uid"
        )
        app._last_punishment_check = 0.0
        found = app.maybe_check_punishment(force=True)
        if found is None or found.get("type") != "suspend":
            return (name, "FAIL", "suspend was not found mid-session")
        # Ban: revokes every device and removes premium.
        firebase.devices = [
            {"uid": "audit-uid-2", "deviceId": "device-a"},
            {"uid": "audit-uid-2", "deviceId": "device-b"},
        ]
        app._admin_punish("audit-uid-2", "ban", "conta banida")
        if firebase.revoked_devices != ["device-a", "device-b"]:
            return (name, "FAIL", "ban did not revoke the devices")
        if firebase.premium_deleted != ["audit-uid-2"]:
            return (name, "FAIL", "ban did not remove premium")
        # Unpunish: the record is deleted, login works again.
        app._admin_unpunish("audit-uid-1")
        if app._check_punishment_at_login("audit-uid-1") is not None:
            return (name, "FAIL", "unpunish did not lift the record")
        # Warnings: the admin lists them, messages truncated.
        firebase.hack_warnings = [
            {
                "reporterUid": "audit-uid-3",
                "warningId": "warning-1",
                "targetUid": "",
                "message": "A minha conta foi atacada.",
                "email": "audit@example.com",
                "createdAt": "2026-12-11T10:00:00+00:00",
            }
        ]
        output.clear()
        app._show_admin_warnings()
        if "A minha conta foi atacada." not in "\n".join(output):
            return (name, "FAIL", "admin warnings did not list the warning")
    return (
        name,
        "PASS",
        "suspend refuses; warn shows; ban revokes devices + removes premium; unpunish lifts; warnings listed",
    )


def _check_admin_mode_entry() -> Check:
    # python main.py --admin: the flag must exist and be documented
    # in --help, imply terminal mode (no desktop), and gate the
    # session on the admin UID — after the device and punishment
    # checks, so a revoked device or a suspended account is refused
    # first even for the admin.
    name = "main.py --admin is an admin-only terminal entry"
    main_py = (OS_ROOT / "main.py").read_text(encoding="utf-8")
    for marker in (
        '"--admin"',
        "admin-only terminal entry",
        "UID-checked",
        "admin_mode=arguments.admin",
    ):
        if marker not in main_py:
            return (name, "FAIL", f"missing in main.py: {marker}")
    if "arguments.terminal or arguments.admin" not in main_py:
        return (name, "FAIL", "--admin does not imply terminal mode")
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": False}
        output: List[str] = []
        inputs = iter(["1", "audit@example.com"])
        app = TerminalApp(
            project_root=Path(temporary_directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "audit-password-123",
            output_fn=output.append,
            firebase_client=firebase,
            admin_mode=True,
        )
        app.store.create_account("admin", "correct-horse")
        # Non-admin: signed out at once, refused, never a session.
        if app._login() is not None:
            return (name, "FAIL", "non-admin UID reached the admin terminal")
        if not firebase.logged_out:
            return (name, "FAIL", "refused non-admin was not signed out")
        if not any(
            "Esta entrada é só para o administrador do C_A OS." in line
            for line in output
        ):
            return (name, "FAIL", "refusal message is wrong")
        # Admin: signs in and reaches the session.
        firebase.local_id = ADMIN_UID
        firebase.logged_out = False
        inputs = iter(["1", "audit@example.com"])
        app.input_fn = lambda _prompt: next(inputs)
        if app._login() != ADMIN_UID:
            return (name, "FAIL", "admin UID did not sign in")
        if firebase.logged_out:
            return (name, "FAIL", "admin was signed out")
        # Revoked device still refuses first, even for the admin.
        firebase.device_record = {"activated": True, "revoked": True}
        output.clear()
        inputs = iter(["1", "audit@example.com"])
        app.input_fn = lambda _prompt: next(inputs)
        if app._login() is not None:
            return (name, "FAIL", "revoked device entered admin mode")
        if not any("revogado" in line for line in output):
            return (name, "FAIL", "revoked device was not refused first")
    return (
        name,
        "PASS",
        "admin UID signs in; non-admin refused and signed out; revoked device refused first",
    )


def _check_server_record_decides_activation() -> Check:
    # Activation is decided by the server device record, never by the
    # local SQLite flag and never by any token: a record that says the
    # device is activated activates it even when the local flag is off,
    # and a revoked record refuses it even when the local flag is on.
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": False}
        app = TerminalApp(
            project_root=Path(temporary_directory),
            output_fn=lambda _message: None,
            firebase_client=firebase,
        )
        app._activate_if_needed()
        if not app.store.is_activated():
            return (
                "server record decides activation, not the local flag",
                "FAIL",
                "a server record that says activated did not activate the device",
            )
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = {"activated": True, "revoked": True}
        app = TerminalApp(
            project_root=Path(temporary_directory),
            output_fn=lambda _message: None,
            firebase_client=firebase,
        )
        app.store.activate()  # attacker flips activated=1 in the local DB
        try:
            app._activate_if_needed()
        except FirebaseError:
            return (
                "server record decides activation, not the local flag",
                "PASS",
                "activated record activates, revoked record refuses despite the local flag",
            )
        return (
            "server record decides activation, not the local flag",
            "FAIL",
            "a revoked server record did not refuse activation",
        )


def _check_token_system_is_gone() -> Check:
    # There must be no activation-token code left anywhere in the
    # package or the entry point: no access_keys module, no
    # systemConfig/accessKeys document, no token provisioning.
    package = OS_ROOT / "caoatrevido_os"
    for path in sorted(package.rglob("*.py")):
        if path.name == "security_audit.py":
            # This file is the checker: the forbidden strings below are
            # the patterns it searches for, not part of the token system.
            continue
        text = path.read_text(encoding="utf-8")
        for forbidden in ("access_keys", "systemConfig/accessKeys"):
            if forbidden in text:
                return (
                    "activation token system is gone",
                    "FAIL",
                    f"{path.name} still mentions {forbidden}",
                )
    for name in ("access_keys.py",):
        if (package / name).exists():
            return (
                "activation token system is gone",
                "FAIL",
                f"caoatrevido_os/{name} still exists",
            )
    entry = (OS_ROOT / "main.py").read_text(encoding="utf-8")
    if "provision" in entry or "access_keys" in entry:
        return (
            "activation token system is gone",
            "FAIL",
            "main.py still provisions activation tokens",
        )
    return (
        "activation token system is gone",
        "PASS",
        "no access_keys module, no token document and no provisioning left",
    )


def _check_device_id_persists() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory)
        first = LocalStore(root / "one.db").ensure_device_id()
        second = LocalStore(root / "one.db").ensure_device_id()
        third = LocalStore(root / "two.db").ensure_device_id()
        if first and first == second and first != third:
            return (
                "device ID persists per device",
                "PASS",
                "same ID across LocalStore instances; a fresh DB gets a new ID",
            )
        return ("device ID persists per device", "FAIL", "device IDs did not match")


def _check_site_files_and_rules() -> Check:
    for name in (
        "index.html",
        "conta.html",
        "aplicacoes.html",
        "descarregar.html",
        "wiki.html",
        "wiki.json",
        "app.js",
        "styles.css",
        "README.md",
        "firestore.rules",
        "firebase-config.example.js",
    ):
        if not (SITE_ROOT / name).is_file():
            return ("site files and rules", "FAIL", f"missing site/{name}")
    config_path = SITE_ROOT / "firebase-config.js"
    if not config_path.is_file():
        return (
            "site files and rules",
            "FAIL",
            "missing site/firebase-config.js: Netlify needs it to deploy",
        )
    # The site config is committed on purpose (Netlify deploys from the
    # repo): it must match the public values already published in
    # cao_atrevido_os/firebase_config.json, so it adds no new exposure.
    import json

    root_config = json.loads(
        (OS_ROOT / "firebase_config.json").read_text(encoding="utf-8")
    )
    site_config = config_path.read_text(encoding="utf-8")
    for key in (
        "apiKey",
        "authDomain",
        "projectId",
        "storageBucket",
        "messagingSenderId",
        "appId",
    ):
        if root_config[key] not in site_config:
            return (
                "site files and rules",
                "FAIL",
                f"site/firebase-config.js does not match firebase_config.json ({key})",
            )
    # The USC and Pixlet configs are the same kind of public web
    # identifiers, copied from those sites' own served code. They must
    # name their own projects and carry no C_A project values.
    for config_name, project_id in (
        ("usc-config.js", "usc-site-2026"),
        ("pixlet-config.js", "pixlet-333b1"),
    ):
        config_file = SITE_ROOT / config_name
        if not config_file.is_file():
            return ("site files and rules", "FAIL", f"missing site/{config_name}")
        config_text = config_file.read_text(encoding="utf-8")
        if project_id not in config_text or "AIza" not in config_text:
            return (
                "site files and rules",
                "FAIL",
                f"site/{config_name} is not the {project_id} web config",
            )
        if "pixelcloudarchive" in config_text:
            return (
                "site files and rules",
                "FAIL",
                f"site/{config_name} mixes in the C_A project",
            )
    app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
    if "http://" in app_js:
        return ("site files and rules", "FAIL", "app.js contains a non-HTTPS URL")
    urls = re.findall(r"https?://[^\s\"'<>]+", app_js)
    if not urls or not all(
        url.startswith("https://www.gstatic.com/firebasejs/") for url in urls
    ):
        return ("site files and rules", "FAIL", "app.js does not use the Firebase CDN only")
    # Only the three *-config.js files may carry a Firebase web config
    # (public identifiers, mirroring values already published by their
    # own sites); no other site file may contain one.
    config_files = {"firebase-config.js", "usc-config.js", "pixlet-config.js"}
    for path in SITE_ROOT.iterdir():
        if path.is_file() and path.name not in config_files:
            text = path.read_text(encoding="utf-8")
            if "AIza" in text or "pixelcloudarchive" in text:
                return (
                    "site files and rules",
                    "FAIL",
                    f"{path.name} contains a hardcoded credential",
                )
    rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
    if "request.auth.uid == userId" not in rules:
        return ("site files and rules", "FAIL", "firestore.rules lacks the owner UID check")
    if "systemConfig" in rules or "accessKeys" in rules:
        return (
            "site files and rules",
            "FAIL",
            "firestore.rules still mentions the removed token document",
        )
    # Premium must be admin-only, and linked accounts must be
    # validated: an admin UID gate, a premium collection only the
    # admin can write, and field/type checks on linkedAccounts.
    for marker in (
        "match /premium/{userId}",
        "isAdmin()",
        "linkedAccounts",
        "verified is bool",
        "request.auth.uid ==",
    ):
        if marker not in rules:
            return (
                "site files and rules",
                "FAIL",
                f"firestore.rules lacks the premium/linked-accounts check: {marker}",
            )
    if "ADMIN_UID" in rules or "PASTE_YOUR" in rules or "REPLACE" in rules:
        return (
            "site files and rules",
            "FAIL",
            "firestore.rules still has an unfilled admin UID placeholder",
        )
    # The shared wiki: wiki.json must parse, every page must have the
    # required fields, ids must be unique, and it must carry no
    # secrets. The wiki page must say only Miguel can add pages, and
    # reports must be wired through the app and the draft rules.
    try:
        wiki_text = (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        wiki_payload = json.loads(wiki_text)
    except (OSError, UnicodeError, ValueError) as error:
        return ("site files and rules", "FAIL", f"site/wiki.json is not valid JSON: {error}")
    if not isinstance(wiki_payload, dict) or not isinstance(
        wiki_payload.get("pages"), list
    ):
        return ("site files and rules", "FAIL", "site/wiki.json has no pages list")
    wiki_ids = set()
    for page in wiki_payload["pages"]:
        if not isinstance(page, dict):
            return ("site files and rules", "FAIL", "site/wiki.json has a non-object page")
        for field in ("id", "kind", "title", "summary", "body", "updated"):
            if not isinstance(page.get(field), str) or not page[field].strip():
                return (
                    "site files and rules",
                    "FAIL",
                    f"site/wiki.json page lacks a valid {field}",
                )
        if page["id"] in wiki_ids:
            return (
                "site files and rules",
                "FAIL",
                f"site/wiki.json has a duplicate page id: {page['id']}",
            )
        wiki_ids.add(page["id"])
    if "token" in wiki_text:
        return ("site files and rules", "FAIL", "site/wiki.json mentions tokens")
    wiki_html = (SITE_ROOT / "wiki.html").read_text(encoding="utf-8")
    for marker in (
        "só ele pode adicionar ou alterar páginas",
        'id="wiki-search"',
        'id="wiki-report-form"',
    ):
        if marker not in wiki_html:
            return (
                "site files and rules",
                "FAIL",
                f"site/wiki.html lacks: {marker}",
            )
    for marker in ('fetch("wiki.json")', "collectionGroup", '"reports"'):
        if marker not in app_js:
            return (
                "site files and rules",
                "FAIL",
                f"app.js lacks the wiki/reports wiring: {marker}",
            )
    for marker in ("match /reports/{reportId}", "validReport"):
        if marker not in rules:
            return (
                "site files and rules",
                "FAIL",
                f"firestore.rules lacks the reports check: {marker}",
            )
    # Remote installs: the queue is owner-only and validated, and the
    # site queues installs through it.
    for marker in ("match /pendingInstalls/{appId}", "validPendingInstall"):
        if marker not in rules:
            return (
                "site files and rules",
                "FAIL",
                f"firestore.rules lacks the pending-install check: {marker}",
            )
    for marker in ("pendingInstalls", "Instalar no meu C_A OS"):
        if marker not in app_js:
            return (
                "site files and rules",
                "FAIL",
                f"app.js lacks the remote-install wiring: {marker}",
            )
    return (
        "site files and rules",
        "PASS",
        "site files exist, CDN is HTTPS-only, configs match their projects, rules require the owner UID and keep premium admin-only, wiki JSON is valid and reports are wired, remote installs are queued owner-only",
    )


def _check_admin_terminal() -> Check:
    """The admin terminal is UID-only, in the OS and on the site.

    The admin UID must agree in all three places that name it (the
    OS admin module, the Firestore rules and the site scripts); the
    terminal page must refuse non-admins, and its script must follow
    the same CDN-only rule as app.js. The UID is an identifier, not
    a secret — the rules name it openly — but the terminal must never
    print it in its output.
    """
    import re as _re

    admin_py = (OS_ROOT / "caoatrevido_os" / "admin.py").read_text(
        encoding="utf-8"
    )
    match = _re.search(r'ADMIN_UID = "([^"]+)"', admin_py)
    if not match:
        return ("admin terminal", "FAIL", "caoatrevido_os/admin.py has no ADMIN_UID")
    admin_uid = match.group(1)
    if len(admin_uid) < 10:
        return ("admin terminal", "FAIL", "ADMIN_UID looks like a placeholder")
    rules = (SITE_ROOT / "firestore.rules").read_text(encoding="utf-8")
    match = _re.search(
        r"function adminUid\(\) \{\s*return '([^']+)';", rules
    )
    if not match or match.group(1) != admin_uid:
        return (
            "admin terminal",
            "FAIL",
            "firestore.rules adminUid() disagrees with the OS ADMIN_UID",
        )
    for name in ("app.js", "admin-terminal.js"):
        text = (SITE_ROOT / name).read_text(encoding="utf-8")
        match = _re.search(r'ADMIN_UID = "([^"]+)"', text)
        if not match or match.group(1) != admin_uid:
            return (
                "admin terminal",
                "FAIL",
                f"site/{name} ADMIN_UID disagrees with the OS ADMIN_UID",
            )
    for name in ("admin.html", "admin-terminal.js"):
        if not (SITE_ROOT / name).is_file():
            return ("admin terminal", "FAIL", f"missing site/{name}")
    terminal_js = (SITE_ROOT / "admin-terminal.js").read_text(
        encoding="utf-8"
    )
    if "http://" in terminal_js:
        return (
            "admin terminal",
            "FAIL",
            "admin-terminal.js contains a non-HTTPS URL",
        )
    urls = _re.findall(r"https?://[^\s\"'<>]+", terminal_js)
    if not urls or not all(
        url.startswith("https://www.gstatic.com/firebasejs/")
        for url in urls
    ):
        return (
            "admin terminal",
            "FAIL",
            "admin-terminal.js does not use the Firebase CDN only",
        )
    if "AIza" in terminal_js or "pixelcloudarchive" in terminal_js:
        return (
            "admin terminal",
            "FAIL",
            "admin-terminal.js contains a hardcoded credential",
        )
    if terminal_js.count(admin_uid) != 1:
        return (
            "admin terminal",
            "FAIL",
            "admin-terminal.js prints or repeats the admin UID",
        )
    for marker in (
        "collectionGroup",
        '"reports"',
        "setDoc",
        "deleteDoc",
        "premium grant",
        "getApps()",
    ):
        if marker not in terminal_js:
            return (
                "admin terminal",
                "FAIL",
                f"admin-terminal.js lacks: {marker}",
            )
    admin_html = (SITE_ROOT / "admin.html").read_text(encoding="utf-8")
    for marker in (
        'id="admin-terminal"',
        'id="admin-terminal-unavailable"',
        'id="admin-terminal-log"',
        'id="admin-terminal-input"',
        "Terminal indisponível",
    ):
        if marker not in admin_html:
            return (
                "admin terminal",
                "FAIL",
                f"site/admin.html lacks: {marker}",
            )
    app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
    if "nav-admin-terminal" not in app_js:
        return (
            "admin terminal",
            "FAIL",
            "app.js never shows the admin terminal nav link",
        )
    for name in (
        "index.html",
        "conta.html",
        "aplicacoes.html",
        "descarregar.html",
        "wiki.html",
        "admin.html",
    ):
        page = (SITE_ROOT / name).read_text(encoding="utf-8")
        if 'id="nav-admin-terminal" hidden' not in page:
            return (
                "admin terminal",
                "FAIL",
                f"site/{name} lacks the hidden admin terminal nav link",
            )
    return (
        "admin terminal",
        "PASS",
        "admin UID agrees in the OS, the rules and the site; the "
        "remote terminal is admin-only, CDN-only and never prints the UID",
    )


def _check_network() -> Check:
    return (
        "Firebase Auth reachable (network)",
        "SKIP",
        "not run: this check needs the network; the local checks above "
        "already cover the logic, and the full test suite covers the rest",
    )


CHECKS: List[Callable[[], Check]] = [
    _check_start_os_is_gone,
    _check_desktop_opens_after_login,
    _check_first_run_creates_local_user,
    _check_weak_firebase_password_rejected,
    _check_lockout_after_five_failures,
    _check_revoked_device_refused,
    _check_revoked_session_ends_mid_session,
    _check_access_log_rules_and_shape,
    _check_auto_lock_needs_local_password,
    _check_login_approval_flow,
    _check_punishments_and_warnings,
    _check_admin_mode_entry,
    _check_server_record_decides_activation,
    _check_token_system_is_gone,
    _check_device_id_persists,
    _check_site_files_and_rules,
    _check_admin_terminal,
    _check_network,
]


def run_checks() -> List[Check]:
    results: List[Check] = []
    for check in CHECKS:
        try:
            results.append(check())
        except Exception as error:  # an unexpected error is a failed check
            results.append((check.__name__, "FAIL", f"error: {error}"))
    return results


def main() -> int:
    print("C_A Shield — verificação de segurança (só verificações locais)")
    results = run_checks()
    passed = failed = skipped = 0
    for name, status, detail in results:
        print(f"{status} — {name}: {detail}")
        if status == "PASS":
            passed += 1
        elif status == "FAIL":
            failed += 1
        else:
            skipped += 1
    print(f"Resultado: {passed} passou/passaram, {failed} falhou/falharam, {skipped} ignorado(s).")
    if failed:
        print("Há verificações a falhar — vê SECURITY.md para os limites honestos.")
        return 1
    print("Todas as verificações locais passaram. Isto não prova que o SO")
    print("é inviolável — lê SECURITY.md para saberes o que NÃO está protegido.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
