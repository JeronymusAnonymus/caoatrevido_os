"""Firebase Authentication and Firestore REST client using urllib only."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, cast

from .admin import (
    MAX_REPORTS,
    parse_premium_document,
    parse_report_document,
    premium_grant_fields,
)
from .wiki import (
    ERROR_FIREBASE_CONFIG,
    ERROR_FIRESTORE_PERMISSION_DENIED,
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

    def _device_document_url(self, uid: str, device_id: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/devices/"
            + urllib.parse.quote(device_id, safe="")
        )

    def get_device(self, uid: str, device_id: str) -> Optional[Dict[str, Any]]:
        """Fetch one device record from users/{uid}/devices/{deviceId}.

        Returns a dict with ``name``, ``revoked``, ``activated``,
        ``osVersion`` and ``lastSeen`` keys, or None when the device has no
        record on the server (404). Other Firebase errors are raised so the
        caller can decide whether to fail closed or fall back.
        """
        try:
            document = self._request(
                self._device_document_url(uid, device_id), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        fields = document.get("fields", {})
        if not isinstance(fields, dict):
            return None

        def _string_value(name: str) -> Optional[str]:
            value = fields.get(name, {})
            if not isinstance(value, dict):
                return None
            return value.get("stringValue") or value.get("timestampValue")

        def _bool_value(name: str) -> bool:
            value = fields.get(name, {})
            if not isinstance(value, dict):
                return False
            return bool(value.get("booleanValue"))

        return {
            "name": _string_value("name"),
            "revoked": _bool_value("revoked"),
            "activated": _bool_value("activated"),
            "osVersion": _string_value("osVersion"),
            "lastSeen": _string_value("lastSeen"),
        }

    def upsert_device(
        self,
        uid: str,
        device_id: str,
        name: str,
        last_seen: str,
        activated: bool,
        os_version: str = "0.1",
    ) -> None:
        """Create or update a device record under users/{uid}/devices.

        Only the name, lastSeen, activated and osVersion fields are written
        (via an update mask). The ``revoked`` flag is deliberately never
        written here: only the website can set it, so a device cannot
        un-revoke itself by logging in.
        """
        base_url = self._device_document_url(uid, device_id)
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in ("name", "lastSeen", "activated", "osVersion")
        )
        payload = {
            "fields": {
                "name": {"stringValue": name},
                "lastSeen": {"timestampValue": last_seen},
                "activated": {"booleanValue": activated},
                "osVersion": {"stringValue": os_version},
            }
        }
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload=payload,
            authenticated=True,
        )

    def _pending_installs_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/pendingInstalls"
        )

    def _pending_install_document_url(self, uid: str, app_id: str) -> str:
        return (
            self._pending_installs_url(uid)
            + "/"
            + urllib.parse.quote(app_id, safe="")
        )

    def list_pending_installs(self, uid: str) -> List[Dict[str, str]]:
        """List app installs queued on the site for this user.

        Returns one dict per request ({appId, status, error}). An
        empty queue — or no collection yet — is an empty list, never
        an error.
        """
        result = self._request(
            self._pending_installs_url(uid), authenticated=True
        )
        documents = result.get("documents", [])
        requests: List[Dict[str, str]] = []
        if not isinstance(documents, list):
            return requests
        for document in documents:
            if not isinstance(document, dict):
                continue
            name = document.get("name", "")
            doc_id = (
                name.rsplit("/", 1)[-1] if isinstance(name, str) else ""
            )
            fields = document.get("fields", {})
            if not isinstance(fields, dict):
                continue
            app_id = fields.get("appId", {}).get("stringValue") or doc_id
            status = fields.get("status", {}).get("stringValue") or "pending"
            error = fields.get("error", {}).get("stringValue") or ""
            if not isinstance(app_id, str) or not app_id:
                continue
            requests.append(
                {"appId": app_id, "status": status, "error": error}
            )
        return requests

    def delete_pending_install(self, uid: str, app_id: str) -> None:
        """Clear one queued install request (installed, or unknown id)."""
        try:
            self._request(
                self._pending_install_document_url(uid, app_id),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return
            raise

    def mark_pending_install_failed(
        self, uid: str, app_id: str, error: str
    ) -> None:
        """Mark a queued install as failed so the site can show it."""
        base_url = self._pending_install_document_url(uid, app_id)
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in ("status", "error", "failedAt")
        )
        payload = {
            "fields": {
                "status": {"stringValue": "failed"},
                "error": {"stringValue": error[:500]},
                "failedAt": {
                    "timestampValue": datetime.now(timezone.utc).isoformat()
                },
            }
        }
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload=payload,
            authenticated=True,
        )

    def _premium_document_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/premium/"
            + urllib.parse.quote(uid, safe="")
        )

    def get_premium(self, uid: str) -> Optional[Dict[str, Any]]:
        """Read one premium/{uid} grant as plain values, or None.

        A missing document (404) means "no premium record", never an
        error. Other Firebase errors are raised so the caller can
        report them (a 403 here carries the CAO26x00002 wiki id).
        """
        try:
            document = self._request(
                self._premium_document_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_premium_document(document)

    def set_premium(self, uid: str, level: str, granted_by: str) -> None:
        """Create or replace a premium/{uid} grant (admin only).

        Writes exactly the four fields the Firestore rules validate
        (level, active, grantedBy, grantedAt). The rules refuse this
        from anyone but the admin, so a non-admin call fails here
        with a permission error instead of writing anything.
        """
        base_url = self._premium_document_url(uid)
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in ("level", "active", "grantedBy", "grantedAt")
        )
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload={"fields": premium_grant_fields(level, granted_by)},
            authenticated=True,
        )

    def delete_premium(self, uid: str) -> bool:
        """Delete a premium/{uid} grant (admin only).

        Returns True when a grant was deleted, False when there was
        no grant to delete (404). Other errors are raised.
        """
        try:
            self._request(
                self._premium_document_url(uid),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return False
            raise
        return True

    def list_reports(self, limit: int = MAX_REPORTS) -> List[Dict[str, Any]]:
        """List wiki reports across all users, newest first.

        Uses a Firestore runQuery over the "reports" collection
        group — the same query the site's admin reports view runs.
        The query needs the one-time "reports" collection-group index
        in the Firebase Console; without it Firestore answers with
        an error the caller reports. Only the admin may read other
        users' reports (the rules enforce it).
        """
        url = (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents:runQuery"
        )
        payload = {
            "structuredQuery": {
                "from": [
                    {"collectionId": "reports", "allDescendants": True}
                ],
                "orderBy": [
                    {
                        "field": {"fieldPath": "createdAt"},
                        "direction": "DESCENDING",
                    }
                ],
                "limit": limit,
            }
        }
        result = self._request_json(
            url, method="POST", payload=payload, authenticated=True
        )
        if not isinstance(result, list):
            return []
        reports: List[Dict[str, Any]] = []
        for entry in result:
            if not isinstance(entry, dict):
                continue
            parsed = parse_report_document(entry.get("document"))
            if parsed is not None:
                reports.append(parsed)
        return reports

    def _request(
        self,
        url: str,
        method: str = "GET",
        payload: Optional[Dict[str, Any]] = None,
        authenticated: bool = False,
    ) -> Dict[str, Any]:
        result = self._request_json(
            url, method=method, payload=payload, authenticated=authenticated
        )
        if not isinstance(result, dict):
            raise FirebaseError("O Firebase devolveu uma resposta inesperada.")
        return cast(Dict[str, Any], result)

    def _request_json(
        self,
        url: str,
        method: str = "GET",
        payload: Optional[Dict[str, Any]] = None,
        authenticated: bool = False,
    ) -> Any:
        """Run one Firebase HTTP request and return the parsed JSON.

        The body may be an object (documents) or an array (runQuery);
        callers that need an object use _request, which validates it.
        A 403 from Firestore carries the permission-denied wiki id.
        """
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
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise FirebaseError("O Firebase devolveu uma resposta inválida.") from error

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