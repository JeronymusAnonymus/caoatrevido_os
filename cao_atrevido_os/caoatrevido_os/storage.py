"""Local account and session storage for C_A OS."""

import hashlib
import hmac
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, List, Optional, Tuple


class LocalStore:
    """Store app state and command history in a local SQLite database."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(str(self.database_path))
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    username TEXT PRIMARY KEY COLLATE NOCASE,
                    salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS command_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL COLLATE NOCASE,
                    command TEXT NOT NULL,
                    output TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS app_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS failed_logins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def is_activated(self) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT value FROM app_state WHERE key = 'activated'"
            ).fetchone()
        return row is not None and row["value"] == "1"

    def activate(self) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO app_state (key, value) VALUES ('activated', '1') "
                "ON CONFLICT(key) DO UPDATE SET value = '1'"
            )

    def _app_state_value(self, key: str) -> Optional[str]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT value FROM app_state WHERE key = ?", (key,)
            ).fetchone()
        return row["value"] if row is not None else None

    def _set_app_state_value(self, key: str, value: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO app_state (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    def get_device_id(self) -> Optional[str]:
        """Return this device's persistent ID, or None if it has none yet."""
        return self._app_state_value("device_id")

    def ensure_device_id(self) -> str:
        """Return this device's persistent ID, generating it once if needed.

        The ID is generated once with secrets.token_urlsafe and stored in
        app_state; a device that already has one never gets a new one from
        this method. Deleting or changing the stored ID makes the device
        register as a *new* device on the C_A Shield site — it does not
        inherit the old device's activation.
        """
        existing = self.get_device_id()
        if existing:
            return existing
        new_id = secrets.token_urlsafe(24)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO app_state (key, value) VALUES ('device_id', ?) "
                "ON CONFLICT(key) DO NOTHING",
                (new_id,),
            )
        stored = self.get_device_id()
        return stored if stored is not None else new_id

    def is_device_revoked_cached(self) -> bool:
        """Whether this device was previously seen revoked on the server."""
        return self._app_state_value("device_revoked") == "1"

    def set_device_revoked_cached(self, revoked: bool) -> None:
        """Cache the server's revoked flag for this device locally."""
        self._set_app_state_value("device_revoked", "1" if revoked else "0")

    @staticmethod
    def _derive_password(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 180_000)

    def has_accounts(self) -> bool:
        with self._connect() as connection:
            row = connection.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
        return row is not None

    def list_usernames(self) -> List[str]:
        """Local account usernames, in creation order."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT username FROM accounts ORDER BY rowid"
            ).fetchall()
        return [row["username"] for row in rows]

    def get_local_username(self) -> Optional[str]:
        """The local username recorded at first-run setup, if any."""
        return self._app_state_value("local_username")

    def set_local_username(self, username: str) -> None:
        """Remember which local account this computer's session uses.

        The auto-lock asks for this account's password to unlock,
        so the name is recorded when the first local account is
        created. Older installs without it fall back to the first
        account in the database.
        """
        self._set_app_state_value("local_username", username)

    def create_account(self, username: str, password: str) -> None:
        normalized = username.strip()
        if not 3 <= len(normalized) <= 32:
            raise ValueError("O usuário precisa ter entre 3 e 32 caracteres.")
        if not normalized.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Use apenas letras, números, hífen ou sublinhado no usuário.")
        if len(password) < 8:
            raise ValueError("A senha precisa ter pelo menos 8 caracteres.")

        salt = secrets.token_bytes(16)
        password_hash = self._derive_password(password, salt)
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO accounts (username, salt, password_hash, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        normalized,
                        salt,
                        password_hash,
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("Esse usuário já existe.") from error

    def verify_account(self, username: str, password: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT salt, password_hash FROM accounts WHERE username = ?",
                (username.strip(),),
            ).fetchone()
        if row is None:
            return False
        candidate = self._derive_password(password, row["salt"])
        return hmac.compare_digest(candidate, row["password_hash"])

    def add_history(self, username: str, command: str, output: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO command_history (username, command, output, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    username,
                    command,
                    output,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def get_history(self, username: str, limit: int = 100) -> List[Tuple[str, str]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT command, output FROM command_history "
                "WHERE username = ? ORDER BY id DESC LIMIT ?",
                (username, max(1, min(limit, 500))),
            ).fetchall()
        return [(row["command"], row["output"]) for row in reversed(rows)]

    def replace_history(self, username: str, history: List[Tuple[str, str]]) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM command_history WHERE username = ?", (username,)
            )
            connection.executemany(
                "INSERT INTO command_history (username, command, output, created_at) "
                "VALUES (?, ?, ?, ?)",
                [
                    (
                        username,
                        command,
                        output,
                        datetime.now(timezone.utc).isoformat(),
                    )
                    for command, output in history[-500:]
                ],
            )

    def record_failed_login(self, email: str, reason: str) -> None:
        """Record one failed Firebase sign-in, locally only.

        Failed sign-ins cannot go to Firestore (there is no
        authenticated session yet), so they live in this SQLite
        table next to the other local data. Only the email
        attempted and a reason category are stored — never the
        password. The table keeps the newest 200 entries.
        """
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO failed_logins (email, reason, created_at) "
                "VALUES (?, ?, ?)",
                (email, reason, datetime.now(timezone.utc).isoformat()),
            )
            connection.execute(
                "DELETE FROM failed_logins WHERE id NOT IN "
                "(SELECT id FROM failed_logins ORDER BY id DESC LIMIT 200)"
            )

    def list_failed_logins(
        self, limit: int = 50
    ) -> List[Tuple[str, str, str]]:
        """Failed Firebase sign-ins, newest first: (email, reason, time)."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT email, reason, created_at FROM failed_logins "
                "ORDER BY id DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            ).fetchall()
        return [
            (row["email"], row["reason"], row["created_at"]) for row in rows
        ]

    def create_backup(self, destination: Path) -> Path:
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as source, sqlite3.connect(str(destination)) as backup:
            source.backup(backup)
        return destination