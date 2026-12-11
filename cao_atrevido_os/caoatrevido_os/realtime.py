"""Firebase Realtime Database REST client, using urllib only.

The Realtime Database is a different Firebase product from
Firestore: it stores plain JSON trees (chat messages, live game
sessions) instead of documents, and the OS talks to it through
its REST API (``GET/PUT/PATCH/POST/DELETE …/.json?auth=…``) with
the signed-in user's ID token. No new dependencies, no SDK.

The database URL comes from ``firebase_config.json``
(``databaseURL``) — it is a public endpoint identifier, like the
``apiKey`` and ``projectId`` already in that file, never a secret.
When the key is missing, or the database was never enabled in the
Firebase Console, the database is simply unavailable: every
operation fails with a clear message and nothing blocks the
sign-in or the session. The OS never invents a database URL.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Optional

# RTDB REST requests get a shorter timeout than Firestore: a
# chat message or a game move is a small, interactive call.
RTDB_TIMEOUT_SECONDS = 10


class RTDBError(Exception):
    """A Realtime Database error safe to show in the terminal."""


class RealtimeDatabase:
    """One Realtime Database, bound to a signed-in session.

    ``database_url`` is the ``databaseURL`` from
    ``firebase_config.json`` (or None when it was never written);
    ``get_token`` returns the current Firebase ID token (or None
    when there is no session). Both are read on every call, so a
    URL added to the config or a fresh sign-in takes effect
    without restarting.
    """

    def __init__(
        self,
        database_url: Optional[str],
        get_token: Callable[[], Optional[str]],
    ) -> None:
        self._database_url = (database_url or "").strip().rstrip("/")
        self._get_token = get_token

    @property
    def configured(self) -> bool:
        """True when a database URL is set in the config."""
        return bool(self._database_url)

    def _require_configured(self) -> str:
        if not self._database_url:
            raise RTDBError(
                "A Realtime Database ainda não está configurada: "
                "ativa-a no Console do Firebase e escreve o endereço "
                "(databaseURL) em firebase_config.json."
            )
        return self._database_url

    def _url(self, path: str, query: Optional[Dict[str, str]] = None) -> str:
        """The REST URL for one JSON path, with the session token.

        ``query`` adds extra REST parameters after the token
        (e.g. ``orderBy`` / ``limitToLast`` for reading the last
        messages of a chat); values are URL-encoded as given.
        """
        base = self._require_configured()
        token = self._get_token()
        if not token:
            raise RTDBError(
                "É preciso ter sessão iniciada no Firebase para "
                "usar a Realtime Database."
            )
        clean = "/".join(
            urllib.parse.quote(part, safe="")
            for part in str(path).strip("/").split("/")
            if part
        )
        url = (
            base
            + "/"
            + clean
            + ".json?auth="
            + urllib.parse.quote(token, safe="")
        )
        for name, value in (query or {}).items():
            url += (
                "&"
                + urllib.parse.quote(str(name), safe="")
                + "="
                + urllib.parse.quote(str(value), safe="")
            )
        return url

    def get(self, path: str, query: Optional[Dict[str, str]] = None) -> Any:
        """Read one JSON path, or None when it does not exist."""
        return self._request(self._url(path, query), method="GET")

    def put(self, path: str, value: Any) -> Any:
        """Write one JSON path, replacing whatever was there."""
        return self._request(self._url(path), method="PUT", payload=value)

    def patch(self, path: str, value: Any) -> Any:
        """Update the given fields of one JSON path."""
        return self._request(self._url(path), method="PATCH", payload=value)

    def post(self, path: str, value: Any) -> str:
        """Append a child under one JSON path; returns its key.

        The key is the server-generated push id, so two messages
        sent at the same time never overwrite each other.
        """
        result = self._request(self._url(path), method="POST", payload=value)
        if not isinstance(result, dict) or not result.get("name"):
            raise RTDBError(
                "A Realtime Database não devolveu a chave do novo registo."
            )
        return str(result["name"])

    def delete(self, path: str) -> None:
        """Delete one JSON path (a missing path is not an error)."""
        try:
            self._request(self._url(path), method="DELETE")
        except RTDBError as error:
            if str(error).startswith("HTTP 404:"):
                return
            raise

    def _request(
        self,
        url: str,
        method: str,
        payload: Any = None,
    ) -> Any:
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(
                request, timeout=RTDB_TIMEOUT_SECONDS
            ) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            body = error.read()
            detail = _error_message(body)
            if error.code == 404:
                raise RTDBError(
                    "HTTP 404: A Realtime Database não existe neste projeto ou "
                    "o caminho não foi encontrado (" + detail + "). "
                    "Ativa a base de dados no Console do Firebase."
                ) from error
            if error.code in (401, 403):
                raise RTDBError(
                    "A Realtime Database recusou o pedido (" + detail + "). "
                    "Confirma as regras da base de dados no Console "
                    "do Firebase."
                ) from error
            raise RTDBError(
                "HTTP " + str(error.code) + ": " + detail
            ) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise RTDBError(
                "Falha de ligação à Realtime Database: " + str(error)
            ) from error
        if not body:
            return None
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RTDBError(
                "A Realtime Database devolveu uma resposta inválida."
            ) from error


def _error_message(body: bytes) -> str:
    try:
        payload = json.loads(body.decode("utf-8"))
        message = payload.get("error")
        if isinstance(message, str) and message:
            return message
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        pass
    return "pedido rejeitado pela Realtime Database"


def conversation_id(uid_a: str, uid_b: str) -> str:
    """The direct-message conversation id for two users.

    The UIDs are sorted, so both sides compute the same id no
    matter who writes first. A conversation id is never a
    secret — it is just the two UIDs joined — and the database
    rules only let those two users read or write it.
    """
    first, second = sorted((uid_a, uid_b))
    return first + "_" + second
