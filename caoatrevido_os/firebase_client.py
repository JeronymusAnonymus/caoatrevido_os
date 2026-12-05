"""Firebase Authentication and Firestore REST client using urllib only."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, cast

from .access_keys import parse_access_keys, serialize_access_keys
from .wiki import (
    ERROR_FIREBASE_CONFIG,
    ERROR_FIRESTORE_PERMISSION_DENIED,
    ERROR_TOKEN_STRING_FORMAT,
    format_error,
)


class FirebaseError(Exception):
    """A Firebase request or configuration error safe to show in the terminal."""


class FirebaseClient:
    AUTH_BASE = "https://identitytoolkit.googleapis.com/v1"
    FIRESTORE_BASE = "https://firestore.googleapis.com/v1"

    def __init__(self, config_path: Path) -> None:
        self.config_path = Path(config_path)
        try:
            self.config = json.loads(self.config_path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise FirebaseError(
                format_error(
                    ERROR_FIREBASE_CONFIG,
                    "Config Firebase não encontrado em " + str(self.config_path),
                )
            ) from error
        except (OSError, json.JSONDecodeError) as error:
            raise FirebaseError(
                format_error(
                    ERROR_FIREBASE_CONFIG,
                    "Não foi possível ler firebase_config.json.",
                )
            ) from error

        self.api_key = self.config.get("apiKey")
        self.project_id = self.config.get("projectId")
        if not self.api_key or not self.project_id:
            raise FirebaseError(
                format_error(
                    ERROR_FIREBASE_CONFIG,
                    "firebase_config.json precisa de apiKey e projectId.",
                )
            )
        self.id_token: Optional[str] = None
        self.local_id: Optional[str] = None
        self.email: Optional[str] = None

    @property
    def is_authenticated(self) -> bool:
        return bool(self.id_token and self.local_id)

    def register(self, email: str, password: str) -> None:
        self._authenticate("accounts:signUp", email, password)

    def login(self, email: str, password: str) -> None:
        self._authenticate("accounts:signInWithPassword", email, password)

    def logout(self) -> None:
        self.id_token = None
        self.local_id = None
        self.email = None

    def _authenticate(self, endpoint: str, email: str, password: str) -> None:
        url = self.AUTH_BASE + "/" + endpoint + "?" + urllib.parse.urlencode(
            {"key": self.api_key}
        )
        response = self._request(
            url,
            method="POST",
            payload={"email": email, "password": password, "returnSecureToken": True},
        )
        self.id_token = response.get("idToken")
        self.local_id = response.get("localId")
        self.email = response.get("email", email)
        if not self.id_token or not self.local_id:
            self.logout()
            raise FirebaseError("Firebase Authentication não retornou uma sessão válida.")

    def upload_snapshot(self, snapshot: Dict[str, Any]) -> None:
        document_url = self._document_url()
        fields = {
            "payload": {"stringValue": json.dumps(snapshot, ensure_ascii=False)},
            "updatedAt": {"timestampValue": datetime.now(timezone.utc).isoformat()},
        }
        self._request(
            document_url,
            method="PATCH",
            payload={"fields": fields},
            authenticated=True,
        )

    def download_snapshot(self) -> Optional[Dict[str, Any]]:
        try:
            document = self._request(self._document_url(), authenticated=True)
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        fields = document.get("fields", {})
        encoded = fields.get("payload", {}).get("stringValue")
        if not encoded:
            return None
        try:
            snapshot = json.loads(encoded)
        except json.JSONDecodeError as error:
            raise FirebaseError("O snapshot remoto não contém JSON válido.") from error
        if not isinstance(snapshot, dict):
            raise FirebaseError("Formato de snapshot remoto inválido.")
        return cast(Dict[str, Any], snapshot)

    def upload_access_keys(self, access_keys: Sequence[str]) -> None:
        encoded = serialize_access_keys(access_keys)
        self._request(
            self._security_document_url(),
            method="PATCH",
            payload={
                "fields": {
                    "tokens": {"stringValue": encoded},
                    "updatedAt": {
                        "timestampValue": datetime.now(timezone.utc).isoformat()
                    },
                }
            },
            authenticated=True,
        )

    def download_access_keys(self) -> Optional[List[str]]:
        try:
            document = self._request(
                self._security_document_url(), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        fields = document.get("fields")
        if not isinstance(fields, dict):
            return None
        token_field = fields.get("tokens")
        if token_field is None:
            return None
        if not isinstance(token_field, dict):
            raise FirebaseError(
                format_error(
                    ERROR_TOKEN_STRING_FORMAT,
                    "O campo tokens tem de ser uma string com os 12 tokens, um por linha.",
                )
            )
        encoded = token_field.get("stringValue")
        if not isinstance(encoded, str):
            raise FirebaseError(
                format_error(
                    ERROR_TOKEN_STRING_FORMAT,
                    "O campo tokens tem de ser uma string com os 12 tokens, um por linha.",
                )
            )
        try:
            return parse_access_keys(encoded)
        except ValueError as error:
            raise FirebaseError(
                format_error(
                    ERROR_TOKEN_STRING_FORMAT,
                    "O campo tokens tem de conter 12 tokens válidos, um por linha.",
                )
            ) from error

    def _document_url(self) -> str:
        if not self.is_authenticated or self.local_id is None:
            raise FirebaseError("Faça cloud.login email@example.com primeiro.")
        uid = urllib.parse.quote(self.local_id, safe="")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + uid
            + "/sync/state"
        )

    def _security_document_url(self) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar as chaves de acesso.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/systemConfig/accessKeys"
        )

    def _request(
        self,
        url: str,
        method: str = "GET",
        payload: Optional[Dict[str, Any]] = None,
        authenticated: bool = False,
    ) -> Dict[str, Any]:
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if authenticated:
            if not self.id_token:
                raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
            headers["Authorization"] = "Bearer " + self.id_token
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            body = error.read()
            detail = self._error_message(body)
            if (
                error.code == 403
                and urllib.parse.urlparse(url).hostname == "firestore.googleapis.com"
            ):
                detail = format_error(
                    ERROR_FIRESTORE_PERMISSION_DENIED,
                    "Firestore recusou o pedido: " + detail,
                )
            raise FirebaseError("HTTP " + str(error.code) + ": " + detail) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise FirebaseError("Falha de ligação ao Firebase: " + str(error)) from error
        if not body:
            return {}
        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise FirebaseError("O Firebase devolveu uma resposta inválida.") from error
        if not isinstance(result, dict):
            raise FirebaseError("O Firebase devolveu uma resposta inesperada.")
        return cast(Dict[str, Any], result)

    @staticmethod
    def _error_message(body: bytes) -> str:
        try:
            payload = json.loads(body.decode("utf-8"))
            message = payload.get("error", {}).get("message")
            if message:
                return str(message)
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            pass
        return "pedido rejeitado pelo Firebase"