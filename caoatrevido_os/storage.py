"""Local account and session storage for C_A OS."""

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple


class LocalStore:
    """Store credentials and command history in a local SQLite database."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path))
        connection.row_factory = sqlite3.Row
        return connection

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
                """
            )

    @staticmethod
    def _derive_password(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 180_000)

    def has_accounts(self) -> bool:
        with self._connect() as connection:
            row = connection.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
        return row is not None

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

    def create_backup(self, destination: Path) -> Path:
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as source, sqlite3.connect(str(destination)) as backup:
            source.backup(backup)
        return destination