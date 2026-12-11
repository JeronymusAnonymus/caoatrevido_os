"""Read-only client for the Uma Simples Casa public server-status API."""

import json
import math
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Optional, cast


USCINFO_API_URL = (
    "https://uscofficial.netlify.app/.netlify/functions/server-status"
)
MAX_RESPONSE_BYTES = 64 * 1024
REQUEST_TIMEOUT_SECONDS = 10


class USCInfoError(Exception):
    """Raised when the USC server-status API cannot be read or validated."""


@dataclass(frozen=True)
class USCInfoStatus:
    online: bool
    players_now: Optional[int]
    motd: Optional[str]
    phase: Optional[str]
    state_label: Optional[str]
    last_updated: Optional[float]


class USCInfoClient:
    @staticmethod
    def fetch_status() -> USCInfoStatus:
        request = urllib.request.Request(
            USCINFO_API_URL,
            headers={
                "Accept": "application/json",
                "User-Agent": "C-A-OS-USCinfo",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=REQUEST_TIMEOUT_SECONDS
            ) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as error:
            raise USCInfoError(
                "A API USCinfo respondeu com HTTP " + str(error.code) + "."
            ) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise USCInfoError(
                "Não foi possível consultar a API USCinfo: " + str(error)
            ) from error

        if len(body) > MAX_RESPONSE_BYTES:
            raise USCInfoError("A resposta da API USCinfo excede o limite permitido.")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise USCInfoError("A API USCinfo devolveu JSON inválido.") from error
        if not isinstance(payload, dict):
            raise USCInfoError("A API USCinfo devolveu um formato inesperado.")
        return USCInfoClient._parse_status(cast(Dict[str, Any], payload))

    @staticmethod
    def _parse_status(payload: Dict[str, Any]) -> USCInfoStatus:
        online = payload.get("online")
        if not isinstance(online, bool):
            raise USCInfoError("A resposta USCinfo não contém um estado válido.")

        players = payload.get("playersNow")
        if players is not None:
            if (
                isinstance(players, bool)
                or not isinstance(players, (int, float))
                or players < 0
                or (
                    isinstance(players, float)
                    and (
                        not math.isfinite(players)
                        or not players.is_integer()
                    )
                )
            ):
                raise USCInfoError(
                    "A API USCinfo devolveu uma contagem de jogadores inválida."
                )
            players = int(players)

        def optional_string(key: str) -> Optional[str]:
            value = payload.get(key)
            if value is not None and not isinstance(value, str):
                raise USCInfoError("A API USCinfo devolveu um campo de texto inválido.")
            return cast(Optional[str], value)

        last_updated = payload.get("lastUpdated")
        if last_updated is not None and (
            isinstance(last_updated, bool)
            or not isinstance(last_updated, (int, float))
            or last_updated < 0
            or (
                isinstance(last_updated, float)
                and not math.isfinite(last_updated)
            )
        ):
            raise USCInfoError("A API USCinfo devolveu uma data inválida.")

        return USCInfoStatus(
            online=online,
            players_now=players,
            motd=optional_string("motd"),
            phase=optional_string("phase"),
            state_label=optional_string("stateLabel"),
            last_updated=last_updated,
        )
