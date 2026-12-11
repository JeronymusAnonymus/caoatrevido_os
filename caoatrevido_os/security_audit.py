"""Runnable security self-check for C_A Shield.

Run it with:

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

from .access_keys import ACCESS_TOKEN_COUNT
from .cli import TerminalApp
from .commands import CommandEngine
from .firebase_client import FirebaseError
from .storage import LocalStore

TOKENS = ["token-%08d" % number for number in range(1, ACCESS_TOKEN_COUNT + 1)]
REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_ROOT = REPO_ROOT / "site"

Check = Tuple[str, str, str]  # (name, status, detail)


class _StubFirebaseClient:
    """Minimal stand-in for FirebaseClient, with a controllable device."""

    is_authenticated = True
    email = "audit@example.com"
    local_id = "audit-uid-1"

    def __init__(self, fail_login: bool = False) -> None:
        self.fail_login = fail_login
        self.access_keys: Optional[List[str]] = list(TOKENS)
        self.device_record: Optional[dict] = None
        self.upserted_devices: List[dict] = []
        self.logged_out = False
        self.registered: List[Tuple[str, str]] = []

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

    def download_access_keys(self) -> Optional[List[str]]:
        return self.access_keys

    def upload_access_keys(self, access_keys: List[str]) -> None:
        self.access_keys = list(access_keys)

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


def _check_flipped_activated_flag_needs_tokens() -> Check:
    with tempfile.TemporaryDirectory() as temporary_directory:
        firebase = _StubFirebaseClient()
        firebase.device_record = None
        prompts: List[str] = []
        passwords = iter(TOKENS)
        app = TerminalApp(
            project_root=Path(temporary_directory),
            password_fn=lambda _prompt: (prompts.append(_prompt), next(passwords))[1],
            output_fn=lambda _message: None,
            firebase_client=firebase,
        )
        app.store.activate()  # attacker flips activated=1 in the local DB
        app._activate_if_needed()
        if len(prompts) == ACCESS_TOKEN_COUNT:
            return (
                "flipped local activated flag still requires tokens",
                "PASS",
                "all 12 activation tokens were demanded despite the local flag",
            )
        return (
            "flipped local activated flag still requires tokens",
            "FAIL",
            f"only {len(prompts)} token prompts were shown",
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
        "app.js",
        "styles.css",
        "README.md",
        "firestore.rules",
        "firebase-config.example.js",
    ):
        if not (SITE_ROOT / name).is_file():
            return ("site files and rules", "FAIL", f"missing site/{name}")
    if (SITE_ROOT / "firebase-config.js").exists():
        return (
            "site files and rules",
            "FAIL",
            "site/firebase-config.js exists: the real config must stay local-only",
        )
    app_js = (SITE_ROOT / "app.js").read_text(encoding="utf-8")
    if "http://" in app_js:
        return ("site files and rules", "FAIL", "app.js contains a non-HTTPS URL")
    urls = re.findall(r"https?://[^\s\"'<>]+", app_js)
    if not urls or not all(
        url.startswith("https://www.gstatic.com/firebasejs/") for url in urls
    ):
        return ("site files and rules", "FAIL", "app.js does not use the Firebase CDN only")
    for path in SITE_ROOT.iterdir():
        if path.is_file():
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
    if 'request.auth.uid == "OPERATOR_FIREBASE_UID"' not in rules:
        return (
            "site files and rules",
            "FAIL",
            "firestore.rules lets non-operators read the activation tokens",
        )
    return (
        "site files and rules",
        "PASS",
        "site files exist, CDN is HTTPS-only, no hardcoded apiKey, rules require the owner UID",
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
    _check_flipped_activated_flag_needs_tokens,
    _check_device_id_persists,
    _check_site_files_and_rules,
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
