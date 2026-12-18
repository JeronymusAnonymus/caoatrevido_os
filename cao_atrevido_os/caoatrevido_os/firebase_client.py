"""Firebase Authentication and Firestore REST client using urllib only."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, cast

from .admin import (
    MAX_ACCESS_LOG,
    MAX_FRIENDS,
    MAX_NOTIFICATIONS,
    MAX_PUNISHMENTS,
    MAX_REPORTS,
    MAX_WARNINGS,
    access_log_fields,
    directory_fields,
    friendship_accept_fields,
    friendship_fields,
    installed_app_fields,
    installed_app_record_id,
    is_valid_nick,
    language_fields,
    login_approval_fields,
    nick_fields,
    notification_fields,
    notification_id,
    profile_fields,
    parse_access_log_document,
    parse_friendship_document,
    parse_hack_warning_document,
    parse_installed_app_document,
    parse_language_setting,
    parse_preferences_setting,
    parse_linked_account_document,
    parse_login_approval_document,
    parse_auth_mode_setting,
    parse_login_approval_setting,
    parse_security_alert_document,
    parse_nick_document,
    parse_notification_document,
    parse_presence,
    presence_record,
    parse_premium_document,
    parse_profile_document,
    parse_punishment_document,
    parse_report_document,
    parse_rtdb_hack_warning,
    parse_rtdb_report,
    premium_grant_fields,
    punishment_fields,
    security_alert_fields,
)
from .realtime import RealtimeDatabase
from .webpush import parse_push_settings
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

    @property
    def database_url(self) -> Optional[str]:
        """The Realtime Database URL from firebase_config.json.

        None when the key was never written — the database was
        never enabled in the Firebase Console, or its address was
        never copied into the config. The OS never invents this
        address: without it, chat and multiplayer report that the
        database is not configured instead of guessing.
        """
        url = self.config.get("databaseURL")
        return url if isinstance(url, str) and url.strip() else None

    def realtime(self) -> RealtimeDatabase:
        """The Realtime Database bound to this client's session.

        The database reads the current ID token on every call, so
        a fresh sign-in takes effect without rebuilding the
        client. When the database is not configured, the returned
        object still works — every call fails with a clear
        "not configured" message instead of crashing.
        """
        return RealtimeDatabase(self.database_url, lambda: self.id_token)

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
        ``trusted``, ``osVersion`` and ``lastSeen`` keys, or None
        when the device has no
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
            "trusted": _bool_value("trusted"),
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
        (via an update mask). The ``revoked`` and ``trusted`` flags
        are deliberately never written here: trust only comes from
        an approval or the owner's Shield action, so a device
        cannot un-revoke or trust itself by logging in.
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
            # targetDeviceId is optional: "" (or missing) means any
            # device may pick the request up, as before; a device id
            # means only that device installs it.
            target = fields.get("targetDeviceId", {}).get("stringValue") or ""
            if not isinstance(app_id, str) or not app_id:
                continue
            requests.append(
                {
                    "appId": app_id,
                    "status": status,
                    "error": error,
                    "targetDeviceId": target if isinstance(target, str) else "",
                }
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

    def _remote_commands_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (self.FIRESTORE_BASE + "/projects/" + urllib.parse.quote(str(self.project_id), safe="") + "/databases/(default)/documents/users/" + urllib.parse.quote(uid, safe="") + "/remoteCommands")

    def list_remote_commands(self, uid: str):
        result = self._request(self._remote_commands_url(uid), authenticated=True)
        out=[]
        for document in result.get("documents", []) if isinstance(result.get("documents", []), list) else []:
            if not isinstance(document, dict): continue
            fields=document.get("fields", {})
            if not isinstance(fields, dict): continue
            def sv(k):
                v=fields.get(k, {}).get("stringValue", "")
                return v if isinstance(v,str) else ""
            out.append({"id": str(document.get("name","")).rsplit("/",1)[-1], "type": sv("type"), "targetDeviceId": sv("targetDeviceId"), "status": sv("status") or "pending"})
        return out

    def complete_remote_command(self, uid: str, command_id: str, status: str, result: str) -> None:
        url=self._remote_commands_url(uid)+"/"+urllib.parse.quote(command_id, safe="")
        mask="&".join("updateMask.fieldPaths="+f for f in ("status","result","completedAt"))
        payload={"fields":{"status":{"stringValue":status},"result":{"stringValue":result[:500]},"completedAt":{"timestampValue":datetime.now(timezone.utc).isoformat()}}}
        self._request(url+"?"+mask, method="PATCH", payload=payload, authenticated=True)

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

    def _installed_apps_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/installedApps"
        )

    def _installed_app_document_url(
        self, uid: str, record_id: str
    ) -> str:
        return (
            self._installed_apps_url(uid)
            + "/"
            + urllib.parse.quote(record_id, safe="")
        )

    def record_installed_app(
        self, uid: str, app_id: str, device_id: str, device_name: str
    ) -> str:
        """Record that this device has a store app installed.

        Writes users/{uid}/installedApps/{appId}_{deviceId} (one
        record per app per device) so the site can show "Já
        adicionada" with the device name. Best-effort by the
        caller: a failed write never blocks the install itself.
        Returns the record id.
        """
        record_id = installed_app_record_id(app_id, device_id)
        self._request(
            self._installed_app_document_url(uid, record_id),
            method="PATCH",
            payload={
                "fields": installed_app_fields(
                    app_id, device_id, device_name
                )
            },
            authenticated=True,
        )
        return record_id

    def remove_installed_app(
        self, uid: str, app_id: str, device_id: str
    ) -> bool:
        """Remove one installed-app record (app uninstalled here).

        Returns True when a record was deleted, False when there
        was none (404).
        """
        record_id = installed_app_record_id(app_id, device_id)
        try:
            self._request(
                self._installed_app_document_url(uid, record_id),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return False
            raise
        return True

    def list_installed_apps(self, uid: str) -> List[Dict[str, Any]]:
        """List this user's installed-app records (all devices).

        One dict per record ({recordId, appId, deviceId,
        deviceName, installedAt}); an empty collection is an
        empty list, never an error.
        """
        result = self._request(
            self._installed_apps_url(uid), authenticated=True
        )
        documents = result.get("documents", [])
        records: List[Dict[str, Any]] = []
        if not isinstance(documents, list):
            return records
        for document in documents:
            parsed = parse_installed_app_document(document)
            if parsed is not None:
                records.append(parsed)
        return records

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

    def get_linked_accounts(self, uid: str) -> List[Dict[str, Any]]:
        """List one user's verified linked accounts (owner read).

        Returns one dict per linked account ({provider, verified,
        uid, email}); unknown providers and unusable documents are
        skipped. An empty list means no linked accounts on record.
        Reading the signed-in user's own links is allowed by the
        rules; a 403 is raised so the caller can treat it as
        \"unknown\" and fall back to the grant alone.
        """
        url = (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/linkedAccounts"
        )
        result = self._request(url, authenticated=True)
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        linked: List[Dict[str, Any]] = []
        for document in documents:
            parsed = parse_linked_account_document(document)
            if parsed is not None:
                linked.append(parsed)
        return linked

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

    def _access_log_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/accessLog"
        )

    def log_access(
        self, uid: str, device_id: str, method: str = "password"
    ) -> None:
        """Write one successful sign-in to users/{uid}/accessLog.

        The entry records when, from which device and with which
        method the sign-in happened — never a password, token or
        code. Firestore assigns the entry id. The caller treats a
        failure as best-effort: a sign-in that succeeded must not
        be refused because the log write failed.
        """
        self._request(
            self._access_log_url(uid),
            method="POST",
            payload={"fields": access_log_fields(device_id, method)},
            authenticated=True,
        )

    def list_access_log(
        self, uid: str, limit: int = MAX_ACCESS_LOG
    ) -> List[Dict[str, Any]]:
        """List one user's access-log entries, newest first.

        Returns an empty list when the user has no entries yet.
        Reading another user's log needs the admin UID (the rules
        enforce it); a permission error is raised for the caller
        to report honestly.
        """
        query = urllib.parse.urlencode(
            {"orderBy": "createdAt desc", "pageSize": max(1, min(limit, 50))}
        )
        result = self._request(
            self._access_log_url(uid) + "?" + query, authenticated=True
        )
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        entries: List[Dict[str, Any]] = []
        for document in documents:
            parsed = parse_access_log_document(document)
            if parsed is not None:
                entries.append(parsed)
        return entries

    def _login_approvals_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/loginApprovals"
        )

    def _security_settings_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/settings/security"
        )

    def get_login_approval_setting(self, uid: str) -> Optional[bool]:
        """Read the user's login-approval 2FA setting.

        Returns True when it is on, False when it is off, and None
        when the setting was never written (no document, 404).
        Other Firebase errors are raised so the caller can decide
        how to fail.
        """
        try:
            document = self._request(
                self._security_settings_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_login_approval_setting(document)

    def get_auth_mode_setting(self, uid: str) -> Optional[str]:
        """Read the sign-in mode from settings/security.

        Returns 'password', 'password-approval' or
        'approval-only', and None when the setting was never
        written (404) or has no usable shape. Legacy documents
        without authMode derive the mode from loginApproval.
        """
        try:
            document = self._request(
                self._security_settings_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_auth_mode_setting(document)

    def _preferences_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/settings/preferences"
        )

    def get_language_setting(self, uid: str) -> Optional[str]:
        """Read the user's per-account language preference.

        Returns 'pt' or 'en' when the setting was written, and
        None when it was never written (404) or has no usable
        language. Other Firebase errors are raised so the caller
        can fall back to Portuguese.
        """
        try:
            document = self._request(
                self._preferences_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_language_setting(document)

    def set_language_setting(self, uid: str, language: str) -> None:
        """Create or replace the language preference (own account).

        Writes language, theme and updatedAt. The stored theme
        (Batch C) is read first and preserved — changing the
        language never resets it; a document without one gets
        the default 'auto'. The rules refuse this from anyone
        but the owner.
        """
        base_url = self._preferences_url(uid)
        theme = "auto"
        try:
            existing = parse_preferences_setting(
                self._request(base_url, authenticated=True)
            )
            if existing:
                theme = existing["theme"]
        except FirebaseError:
            pass
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in ("language", "theme", "updatedAt")
        )
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload={"fields": language_fields(language, theme)},
            authenticated=True,
        )

    def _profile_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        # users/{uid}/profile/main — users/{uid}/profile alone has
        # an odd number of segments and names a collection, not a
        # document, which is why profile saves always failed.
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/profile/main"
        )

    def get_profile(self, uid: str) -> Optional[Dict[str, Any]]:
        """Read one users/{uid}/profile/main document as plain values.

        Returns None when there is no profile yet (404) or the
        document fails validation. Other Firebase errors are raised
        so the caller can fall back to \"no profile\". Any signed-in
        user may read a profile (friends see each other's names and
        colors); the rules refuse writes from anyone but the owner.
        """
        try:
            document = self._request(
                self._profile_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_profile_document(document)

    def set_profile(
        self,
        uid: str,
        display_name: str,
        bio: str,
        accent_key: str,
        tier: str,
        nick: str = "",
        minecraft_name: str = "",
        listed: bool = False,
    ) -> None:
        """Create or replace the profile (own account).

        Writes the five original fields plus Batch B's
        minecraftName and listed at users/{uid}/profile/main.
        Callers pass the stored values so a name/bio/color save
        never erases them. The tier comes from
        compute_premium_tier; the rules refuse anything else.
        """
        base_url = self._profile_url(uid)
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in (
                "displayName",
                "bio",
                "accentColor",
                "tier",
                "nick",
                "minecraftName",
                "listed",
            )
        )
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload={
                "fields": profile_fields(
                    display_name,
                    bio,
                    accent_key,
                    tier,
                    nick,
                    minecraft_name,
                    listed,
                )
            },
            authenticated=True,
        )

    # --- Presence + public directory (Batch B) ---

    def set_presence(self, uid: str, online: bool) -> None:
        """Write presence/{uid} in the RTDB (where: 'os').

        Exactly {online, lastSeen, where}, as the rules validate.
        Best-effort at the call sites: presence never blocks a
        sign-in or a session.
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.realtime().put(
            "presence/" + uid, presence_record(online, now_ms, "os")
        )

    def get_presence(self, uid: str) -> Optional[Dict[str, Any]]:
        """Read one presence/{uid} node, or None when absent/bad."""
        return parse_presence(self.realtime().get("presence/" + uid))

    def _directory_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/directory/"
            + urllib.parse.quote(uid, safe="")
        )

    def set_directory_entry(
        self,
        uid: str,
        nick: str,
        display_name: str,
        tier: str,
        minecraft_name: str = "",
    ) -> None:
        """Create/replace directory/{uid} (opt-in public list).

        The rules require the nick claimed by this UID and the
        tier to be the real computed tier — callers pass both
        from the session profile/tier, never invented values.
        """
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in (
                "nick",
                "displayName",
                "tier",
                "minecraftName",
                "updatedAt",
            )
        )
        self._request(
            self._directory_url(uid) + "?" + update_mask,
            method="PATCH",
            payload={
                "fields": directory_fields(
                    nick, display_name, tier, minecraft_name
                )
            },
            authenticated=True,
        )

    def delete_directory_entry(self, uid: str) -> bool:
        """Leave the public list. False when there was no entry."""
        try:
            self._request(
                self._directory_url(uid),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return False
            raise
        return True

    def _nicks_base_url(self) -> str:
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/nicks"
        )

    def resolve_nick(self, nick: str) -> Optional[str]:
        """Resolve an @nick to its owner's UID, or None.

        Reads nicks/{nick} (any signed-in user may read the
        registry). None means the nick is not claimed — or the
        read was refused, which with the current rules only
        happens before Miguel republishes them; callers show the
        honest "not found" either way and never invent a UID.
        """
        if not is_valid_nick(nick):
            return None
        try:
            document = self._request(
                self._nicks_base_url()
                + "/"
                + urllib.parse.quote(nick, safe=""),
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith(("HTTP 404:", "HTTP 403:")):
                return None
            raise
        parsed = parse_nick_document(document)
        return parsed["uid"] if parsed is not None else None

    def claim_nick(self, nick: str) -> bool:
        """Claim an @nick for the signed-in user; True when claimed.

        Create-only (POST with documentId): the rules refuse an
        update, and creating over an existing document counts as
        an update, so a taken nick is refused (409/403) and this
        returns False — the caller retries with the next
        candidate. Network and other errors raise.
        """
        if not is_valid_nick(nick):
            return False
        if self.local_id is None:
            raise FirebaseError("Faça cloud.login email@example.com primeiro.")
        try:
            self._request(
                self._nicks_base_url()
                + "?documentId="
                + urllib.parse.quote(nick, safe=""),
                method="POST",
                payload={"fields": nick_fields(self.local_id)},
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith(("HTTP 409:", "HTTP 403:")):
                return False
            raise
        return True

    def delete_nick(self, nick: str) -> bool:
        """Delete the signed-in user's own @nick; True when gone.

        Only the owner may delete (the rules check the record's
        UID), which is how changing nicks frees the old one. A
        missing or refused delete returns False.
        """
        if not is_valid_nick(nick):
            return False
        try:
            self._request(
                self._nicks_base_url()
                + "/"
                + urllib.parse.quote(nick, safe=""),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith(("HTTP 404:", "HTTP 403:")):
                return False
            raise
        return True

    def create_login_approval(
        self,
        uid: str,
        device_id: str,
        device_name: str,
        source: str = "os",
    ) -> str:
        """Create a pending login-approval request, return its id.

        The id is Firestore's random auto-id, so it is
        unguessable. The request starts as status "pending"; the
        site approves or denies it. Only the device id and name
        are recorded — never a password, token or code.
        """
        document = self._request(
            self._login_approvals_url(uid),
            method="POST",
            payload={
                "fields": login_approval_fields(
                    device_id, device_name, source
                )
            },
            authenticated=True,
        )
        name = document.get("name", "")
        request_id = name.rsplit("/", 1)[-1] if isinstance(name, str) else ""
        if not request_id:
            raise FirebaseError(
                "O Firestore não devolveu o pedido de aprovação."
            )
        return request_id

    def get_login_approval(
        self, uid: str, request_id: str
    ) -> Optional[Dict[str, Any]]:
        """Read one login-approval request, or None when it is gone."""
        url = (
            self._login_approvals_url(uid)
            + "/"
            + urllib.parse.quote(request_id, safe="")
        )
        try:
            document = self._request(url, authenticated=True)
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_login_approval_document(document)

    def delete_login_approval(self, uid: str, request_id: str) -> None:
        """Delete one login-approval request (timeout/cancel).

        A request that is already gone (404) is not an error.
        """
        url = (
            self._login_approvals_url(uid)
            + "/"
            + urllib.parse.quote(request_id, safe="")
        )
        try:
            self._request(url, method="DELETE", authenticated=True)
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return
            raise

    def _push_settings_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/settings/push"
        )

    def get_push_settings(self, uid: str) -> Optional[Dict[str, Any]]:
        """Read the owner's Web Push settings, or None.

        The PWA writes users/{uid}/settings/push when the user
        enables notifications (subscription + per-user VAPID
        keypair, owner-only in the rules). None means "do not
        push": never enabled, disabled, missing or malformed.
        Other Firebase errors are raised; push callers are
        best-effort and catch everything anyway.
        """
        try:
            document = self._request(
                self._push_settings_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_push_settings(document)

    def _security_alerts_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/securityAlerts"
        )

    def create_security_alert(
        self,
        uid: str,
        alert_type: str,
        device_id: str,
        device_name: str,
    ) -> str:
        """Record one security alert in the owner's own area.

        Written when a revoked device tries to sign in or a
        running session is ended by a revocation. Exactly the
        fields the rules validate (type, deviceId, deviceName,
        createdAt) — never an IP, never a credential. Returns
        the alert id (Firestore's random auto-id).
        """
        document = self._request(
            self._security_alerts_url(uid),
            method="POST",
            payload={
                "fields": security_alert_fields(
                    alert_type, device_id, device_name
                )
            },
            authenticated=True,
        )
        name = document.get("name", "")
        alert_id = name.rsplit("/", 1)[-1] if isinstance(name, str) else ""
        if not alert_id:
            raise FirebaseError(
                "O Firestore não devolveu o alerta de segurança."
            )
        return alert_id

    def list_security_alerts(
        self, uid: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """The owner's security alerts, newest first (capped)."""
        query = urllib.parse.urlencode(
            {"orderBy": "createdAt desc", "pageSize": max(1, min(limit, 50))}
        )
        result = self._request(
            self._security_alerts_url(uid) + "?" + query,
            authenticated=True,
        )
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        entries: List[Dict[str, Any]] = []
        for document in documents:
            parsed = parse_security_alert_document(document)
            if parsed is not None and parsed["uid"] == uid:
                entries.append(parsed)
        return entries

    def list_login_approvals(
        self, uid: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """The owner's login-approval requests, newest first."""
        query = urllib.parse.urlencode(
            {"orderBy": "createdAt desc", "pageSize": max(1, min(limit, 50))}
        )
        result = self._request(
            self._login_approvals_url(uid) + "?" + query,
            authenticated=True,
        )
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        entries: List[Dict[str, Any]] = []
        for document in documents:
            parsed = parse_login_approval_document(document)
            if parsed is not None and parsed["uid"] == uid:
                entries.append(parsed)
        return entries

    def _notifications_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/notifications"
        )

    def _notification_document_url(
        self, uid: str, entry_id: str
    ) -> str:
        return (
            self._notifications_url(uid)
            + "/"
            + urllib.parse.quote(entry_id, safe="")
        )

    def write_notification(
        self,
        target_uid: str,
        notification_type: str,
        from_nick: str = "",
        preview: str = "",
    ) -> str:
        """Leave one friend/message notification in an inbox.

        Writes users/{target}/notifications/{type_ownUid} with
        exactly the five rule-validated fields. The PATCH has
        no update mask, so it replaces the whole entry — a
        repeat from the same sender overwrites the pending
        entry and clears any notifiedAt, ringing anew instead
        of piling up. Callers treat this as best-effort: the
        friend request / message itself has already happened.
        """
        if not self.is_authenticated or self.local_id is None:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        entry_id = notification_id(notification_type, self.local_id)
        self._request(
            self._notification_document_url(target_uid, entry_id),
            method="PATCH",
            payload={
                "fields": notification_fields(
                    notification_type,
                    self.local_id,
                    from_nick,
                    preview,
                )
            },
            authenticated=True,
        )
        return entry_id

    def write_autobuild_message(self, uid, text, kind="resumo", proposal_id=""):
        """AutoBuild (admin session) writes its conversation message."""
        if not self.is_authenticated:
            raise FirebaseError("login necessario")
        url=(self.FIRESTORE_BASE+"/projects/"+urllib.parse.quote(str(self.project_id),safe="")
             +"/databases/(default)/documents/users/"+urllib.parse.quote(uid,safe="")+"/autobuildMessages")
        fields={"text":{"stringValue":str(text)[:2000]},"kind":{"stringValue":kind if kind in ("resumo","autorizacao") else "resumo"},
                "proposalId":{"stringValue":str(proposal_id)[:128]},"status":{"stringValue":"pendente"},
                "createdAt":{"timestampValue":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat().replace("+00:00","Z")}}
        doc=self._request(url,method="POST",payload={"fields":fields},authenticated=True)
        return str(doc.get("name","")).rsplit("/",1)[-1]

    def list_notifications(
        self, uid: str, limit: int = MAX_NOTIFICATIONS
    ) -> List[Dict[str, Any]]:
        """My inbox entries, newest first (owner only).

        A plain collection list (no orderBy, so no extra index
        is needed); entries are parsed strictly, sorted here by
        createdAt and capped. Malformed entries are skipped.
        """
        result = self._request(
            self._notifications_url(uid), authenticated=True
        )
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        entries: List[Dict[str, Any]] = []
        for document in documents:
            parsed = parse_notification_document(document)
            if parsed is not None and parsed.get("uid") == uid:
                entries.append(parsed)
        entries.sort(
            key=lambda item: item.get("createdAt", ""), reverse=True
        )
        return entries[: max(1, min(limit, MAX_NOTIFICATIONS))]

    def mark_notification_notified(
        self, uid: str, entry: Dict[str, Any]
    ) -> None:
        """Add notifiedAt to one of my entries, changing nothing else.

        The update mask names only notifiedAt, so the five
        sender fields stay exactly as written — the shape
        validNotificationNotified enforces. This is what stops
        the app and the OS ringing twice for the same entry.
        """
        entry_id = str(entry.get("notificationId") or "")
        if not entry_id:
            raise FirebaseError("Notificação sem identificador.")
        self._request(
            self._notification_document_url(uid, entry_id)
            + "?updateMask.fieldPaths=notifiedAt",
            method="PATCH",
            payload={
                "fields": {
                    "notifiedAt": {
                        "timestampValue": datetime.now(
                            timezone.utc
                        ).isoformat()
                    }
                }
            },
            authenticated=True,
        )

    def _punishment_document_url(self, uid: str) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/punishments/"
            + urllib.parse.quote(uid, safe="")
        )

    def get_punishment(self, uid: str) -> Optional[Dict[str, Any]]:
        """Read one punishments/{uid} record, or None.

        A missing document (404) means "no punishment", never an
        error. Other Firebase errors are raised so the caller can
        decide whether to fail open (login) or report (admin).
        """
        try:
            document = self._request(
                self._punishment_document_url(uid), authenticated=True
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return None
            raise
        return parse_punishment_document(document)

    def set_punishment(
        self, uid: str, punishment_type: str, reason: str, issued_by: str
    ) -> None:
        """Create or replace a punishments/{uid} record (admin only).

        Writes exactly the five fields the Firestore rules
        validate (type, reason, issuedBy, issuedAt, active). The
        rules refuse this from anyone but the admin.
        """
        base_url = self._punishment_document_url(uid)
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in ("type", "reason", "issuedBy", "issuedAt", "active")
        )
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload={
                "fields": punishment_fields(punishment_type, reason, issued_by)
            },
            authenticated=True,
        )

    def delete_punishment(self, uid: str) -> bool:
        """Delete a punishments/{uid} record (admin only, lifts it).

        Returns True when a record was deleted, False when there
        was no record to delete (404). Other errors are raised.
        """
        try:
            self._request(
                self._punishment_document_url(uid),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return False
            raise
        return True

    def list_punishments(self, limit: int = MAX_PUNISHMENTS) -> List[Dict[str, Any]]:
        """List punishment records, newest first (admin only).

        A plain collection list (no orderBy, so no extra index is
        needed); the entries are sorted here by issuedAt, newest
        first, and capped. Only the admin may read them (the rules
        enforce it).
        """
        url = (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/punishments"
        )
        result = self._request(url, authenticated=True)
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        punishments: List[Dict[str, Any]] = []
        for document in documents:
            parsed = parse_punishment_document(document)
            if parsed is not None:
                punishments.append(parsed)
        punishments.sort(key=lambda item: item.get("issuedAt", ""), reverse=True)
        return punishments[: max(1, min(limit, 50))]

    def _friendships_url(self) -> str:
        if not self.is_authenticated:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        return (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/friendships"
        )

    def _friendship_document_url(self, friendship_id: str) -> str:
        return (
            self._friendships_url()
            + "/"
            + urllib.parse.quote(friendship_id, safe="")
        )

    def send_friend_request(self, target_uid: str) -> str:
        """Send a friend request to another user.

        Creates friendships/{ownUid_targetUid} with status
        "pending". The caller checks first that no friendship
        already exists in either direction (see
        friendship_exists): creating over an existing record is
        refused by the rules. Returns the friendship id.
        """
        if not self.is_authenticated or self.local_id is None:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        friendship_id = self.local_id + "_" + target_uid
        self._request(
            self._friendship_document_url(friendship_id),
            method="PATCH",
            payload={
                "fields": friendship_fields(
                    self.local_id, target_uid, self.email or ""
                )
            },
            authenticated=True,
        )
        return friendship_id

    def friendship_exists(self, other_uid: str) -> bool:
        """True when a friendship (pending or accepted) already
        exists with another user, in either direction.

        With the current rules a get on a missing friendship
        returns 404 (the get rule allows resource == null). The
        rules published before 14 Dec 2026 denied that get (403)
        by dereferencing resource.data — that denial is what
        broke adding friends — so a 403 here is treated as "no
        record found" instead of failing the request; creating
        the friendship then surfaces any real refusal honestly.
        """
        if not self.is_authenticated or self.local_id is None:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        for friendship_id in (
            self.local_id + "_" + other_uid,
            other_uid + "_" + self.local_id,
        ):
            try:
                self._request(
                    self._friendship_document_url(friendship_id),
                    authenticated=True,
                )
                return True
            except FirebaseError as error:
                if str(error).startswith(("HTTP 404:", "HTTP 403:")):
                    continue
                raise
        return False

    def list_friendships(
        self, limit: int = MAX_FRIENDS
    ) -> List[Dict[str, Any]]:
        """List my friendships (pending and accepted), newest first.

        Two runQuery calls — one where I am userA, one where I
        am userB — merged and de-duplicated by document id, so
        both sides see the same record. The rules only let me
        read friendships I am part of.
        """
        if not self.is_authenticated or self.local_id is None:
            raise FirebaseError("Faça login no Firebase antes de usar a nuvem.")
        url = (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents:runQuery"
        )
        seen: Dict[str, Dict[str, Any]] = {}
        for field in ("userA", "userB"):
            payload = {
                "structuredQuery": {
                    "from": [{"collectionId": "friendships"}],
                    "where": {
                        "fieldFilter": {
                            "field": {"fieldPath": field},
                            "op": "EQUAL",
                            "value": {"stringValue": self.local_id},
                        }
                    },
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
                continue
            for entry in result:
                if not isinstance(entry, dict):
                    continue
                parsed = parse_friendship_document(entry.get("document"))
                if parsed is not None:
                    seen[parsed["friendshipId"]] = parsed
        friendships = sorted(
            seen.values(),
            key=lambda item: item.get("createdAt", ""),
            reverse=True,
        )
        return friendships[: max(1, min(limit, 50))]

    def accept_friend_request(self, friendship_id: str) -> None:
        """Accept an incoming friend request (target only).

        Sets status "accepted" and fills in my email and the
        decision time. The rules refuse this from anyone but
        the target, and only from "pending".
        """
        base_url = self._friendship_document_url(friendship_id)
        update_mask = "&".join(
            "updateMask.fieldPaths=" + field
            for field in ("status", "emailB", "decidedAt")
        )
        self._request(
            base_url + "?" + update_mask,
            method="PATCH",
            payload={
                "fields": friendship_accept_fields(self.email or "")
            },
            authenticated=True,
        )

    def delete_friendship(self, friendship_id: str) -> bool:
        """Delete a friendship (decline a request, or remove a
        friend). Either side may delete it. Returns True when a
        record was deleted, False when there was none (404)."""
        try:
            self._request(
                self._friendship_document_url(friendship_id),
                method="DELETE",
                authenticated=True,
            )
        except FirebaseError as error:
            if str(error).startswith("HTTP 404:"):
                return False
            raise
        return True

    def list_hack_warnings(self, limit: int = MAX_WARNINGS) -> List[Dict[str, Any]]:
        """List hack warnings across all users, newest first.

        Reads the Realtime Database node "hackWarnings" — the
        same node the site's admin warnings view reads — ordered
        by createdAt with limitToLast, then reversed to newest
        first. Only the admin may read them (the RTDB rules
        enforce it). When the database is not configured, the
        realtime client raises RTDBError, like chat does — the
        caller reports it and nothing crashes.
        """
        data = self.realtime().get(
            "hackWarnings",
            {"orderBy": '"createdAt"', "limitToLast": str(limit)},
        )
        if not isinstance(data, dict):
            return []
        warnings: List[Dict[str, Any]] = []
        for push_id, entry in data.items():
            parsed = parse_rtdb_hack_warning(push_id, entry)
            if parsed is not None:
                warnings.append(parsed)
        warnings.sort(
            key=lambda warning: (
                warning.get("createdAt", ""),
                warning.get("warningId", ""),
            ),
            reverse=True,
        )
        return warnings

    def list_devices(self, uid: str) -> List[Dict[str, Any]]:
        """List one user's device records (admin use: ban).

        Returns one dict per device ({deviceId, name, revoked,
        activated, trusted}). An empty list means no devices.
        Reading another user's devices needs the admin UID (the
        rules enforce it).
        """
        url = (
            self.FIRESTORE_BASE
            + "/projects/"
            + urllib.parse.quote(str(self.project_id), safe="")
            + "/databases/(default)/documents/users/"
            + urllib.parse.quote(uid, safe="")
            + "/devices"
        )
        result = self._request(url, authenticated=True)
        documents = result.get("documents", [])
        if not isinstance(documents, list):
            return []
        devices: List[Dict[str, Any]] = []
        for document in documents:
            if not isinstance(document, dict):
                continue
            name = document.get("name", "")
            device_id = name.rsplit("/", 1)[-1] if isinstance(name, str) else ""
            fields = document.get("fields", {})
            if not isinstance(fields, dict) or not device_id:
                continue
            revoked = fields.get("revoked", {})
            activated = fields.get("activated", {})
            trusted = fields.get("trusted", {})
            devices.append(
                {
                    "deviceId": device_id,
                    "name": fields.get("name", {}).get("stringValue") or "",
                    "revoked": bool(revoked.get("booleanValue", False))
                    if isinstance(revoked, dict)
                    else False,
                    "activated": bool(activated.get("booleanValue", False))
                    if isinstance(activated, dict)
                    else False,
                    "trusted": bool(trusted.get("booleanValue", False))
                    if isinstance(trusted, dict)
                    else False,
                }
            )
        return devices

    def revoke_device(self, uid: str, device_id: str) -> None:
        """Mark one device revoked and untrusted (admin use: ban).

        Revocation removes approval-only trust immediately, so
        both flags are written (via an update mask) and nothing
        else about the device record changes.
        """
        base_url = self._device_document_url(uid, device_id)
        self._request(
            base_url
            + "?updateMask.fieldPaths=revoked"
            + "&updateMask.fieldPaths=trusted",
            method="PATCH",
            payload={
                "fields": {
                    "revoked": {"booleanValue": True},
                    "trusted": {"booleanValue": False},
                }
            },
            authenticated=True,
        )

    def list_reports(self, limit: int = MAX_REPORTS) -> List[Dict[str, Any]]:
        """List wiki reports across all users, newest first.

        Reads the Realtime Database node "reports" — the same
        node the site's admin reports view reads — ordered by
        createdAt with limitToLast, then reversed to newest
        first. Only the admin may read them (the RTDB rules
        enforce it). When the database is not configured, the
        realtime client raises RTDBError, like chat does — the
        caller reports it and nothing crashes.
        """
        data = self.realtime().get(
            "reports",
            {"orderBy": '"createdAt"', "limitToLast": str(limit)},
        )
        if not isinstance(data, dict):
            return []
        reports: List[Dict[str, Any]] = []
        for push_id, entry in data.items():
            parsed = parse_rtdb_report(push_id, entry)
            if parsed is not None:
                reports.append(parsed)
        reports.sort(
            key=lambda report: (
                report.get("createdAt", ""),
                report.get("reportId", ""),
            ),
            reverse=True,
        )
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