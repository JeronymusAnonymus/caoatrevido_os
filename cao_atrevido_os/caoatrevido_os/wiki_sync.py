"""Fetch the shared C_A OS wiki from the site, with a local cache.

The wiki lives in site/wiki.json (the same content as the bundled
pages in wiki.py). The OS downloads it from
https://caoos.netlify.app/wiki.json, validates it as data only —
nothing from the download is ever executed — and caches it in
data/wiki.json so it survives restarts. When the download fails, the
cached copy is used; when there is no cache, the bundled pages from
wiki.py are used. A failed refresh never raises and never blocks
startup or login.
"""

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .wiki import bundled_pages

WIKI_URL = "https://caoos.netlify.app/wiki.json"
WIKI_CACHE_FILENAME = "wiki.json"
MAX_RESPONSE_BYTES = 256 * 1024
MAX_PAGES = 200
MAX_FIELD_CHARS = 20000
REQUEST_TIMEOUT_SECONDS = 10
STARTUP_TIMEOUT_SECONDS = 3


class WikiSyncError(Exception):
    """Raised when the site wiki cannot be read or validated."""


def validate_wiki_payload(payload: object) -> Dict[str, object]:
    """Check a downloaded wiki payload and return a clean copy.

    Only the known fields survive, with the right types and sane
    sizes. Anything else is rejected — the payload is data, never
    code, and it is never executed.
    """
    if not isinstance(payload, dict):
        raise WikiSyncError("A wiki do site devolveu um formato inesperado.")
    version = payload.get("version", 1)
    if not isinstance(version, int) or isinstance(version, bool):
        raise WikiSyncError("A wiki do site devolveu uma versão inválida.")
    updated = payload.get("updated", "")
    if not isinstance(updated, str):
        raise WikiSyncError("A wiki do site devolveu uma data inválida.")
    pages = payload.get("pages")
    if not isinstance(pages, list) or not pages:
        raise WikiSyncError("A wiki do site não contém páginas.")
    if len(pages) > MAX_PAGES:
        raise WikiSyncError("A wiki do site tem páginas a mais.")

    seen = set()
    normalized: List[Dict[str, object]] = []
    for page in pages:
        if not isinstance(page, dict):
            raise WikiSyncError("A wiki do site contém uma página inválida.")
        page_id = page.get("id")
        kind = page.get("kind")
        title = page.get("title")
        summary = page.get("summary")
        body = page.get("body")
        page_updated = page.get("updated")
        if not isinstance(page_id, str) or not page_id or len(page_id) > 64:
            raise WikiSyncError("A wiki do site contém um ID de página inválido.")
        if page_id in seen:
            raise WikiSyncError(
                "A wiki do site contém a página repetida: " + page_id
            )
        seen.add(page_id)
        if kind not in ("guia", "erro"):
            raise WikiSyncError(
                "A wiki do site contém um tipo de página inválido: " + str(kind)
            )
        for field, value in (
            ("title", title),
            ("summary", summary),
            ("body", body),
            ("updated", page_updated),
        ):
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > MAX_FIELD_CHARS
            ):
                raise WikiSyncError(
                    "A wiki do site contém um campo inválido na página "
                    + page_id
                    + "."
                )
        tags = page.get("tags", [])
        if not isinstance(tags, list) or any(
            not isinstance(tag, str) for tag in tags
        ):
            raise WikiSyncError(
                "A wiki do site contém etiquetas inválidas na página "
                + page_id
                + "."
            )
        normalized.append(
            {
                "id": page_id,
                "kind": kind,
                "title": title,
                "summary": summary,
                "body": body,
                "updated": page_updated,
                "tags": list(tags),
            }
        )
    return {"version": version, "updated": updated, "pages": normalized}


def _is_local_test_url(url: str) -> bool:
    return url.startswith("http://127.0.0.1") or url.startswith(
        "http://localhost"
    )


def fetch_wiki(
    url: str = WIKI_URL, timeout: int = REQUEST_TIMEOUT_SECONDS
) -> Dict[str, object]:
    """Download and validate the wiki JSON from the site.

    HTTPS only. Plain HTTP is accepted only for the local loopback
    addresses, so the fetcher can be tested against a local copy of
    the site; production always uses https://caoos.netlify.app.
    """
    if not (url.startswith("https://") or _is_local_test_url(url)):
        raise WikiSyncError("A wiki do site só pode ser consultada por HTTPS.")
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "C-A-OS-WikiSync",
        },
    )
    try:
        with urllib.request.urlopen(
            request, timeout=timeout
        ) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        raise WikiSyncError(
            "A wiki do site respondeu com HTTP " + str(error.code) + "."
        ) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise WikiSyncError(
            "Não foi possível consultar a wiki do site: " + str(error)
        ) from error

    if len(body) > MAX_RESPONSE_BYTES:
        raise WikiSyncError("A resposta da wiki excede o limite permitido.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeError, ValueError) as error:
        raise WikiSyncError("A wiki do site devolveu JSON inválido.") from error
    return validate_wiki_payload(payload)


def cache_path(data_path: Path) -> Path:
    return Path(data_path) / WIKI_CACHE_FILENAME


def load_cached_wiki(data_path: Path) -> Optional[Dict[str, object]]:
    """Return the validated cached wiki, or None if there is none."""
    try:
        payload = json.loads(cache_path(data_path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return None
    try:
        return validate_wiki_payload(payload)
    except WikiSyncError:
        return None


def save_cached_wiki(data_path: Path, payload: Dict[str, object]) -> None:
    """Validate and store a wiki payload in the local cache."""
    validated = validate_wiki_payload(payload)
    path = cache_path(data_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(validated, ensure_ascii=False, indent=2)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


class WikiSync:
    """The OS side of the shared wiki: fetch, cache, fall back."""

    def __init__(self, data_path: Path, url: str = WIKI_URL) -> None:
        self.data_path = Path(data_path)
        self.url = url

    def pages(self) -> List[dict]:
        """The pages to show: cached site wiki, else the bundled pages."""
        cached = load_cached_wiki(self.data_path)
        if cached is not None:
            return list(cached["pages"])  # type: ignore[arg-type]
        return bundled_pages()

    def refresh(
        self, timeout: int = REQUEST_TIMEOUT_SECONDS
    ) -> Tuple[bool, int, str]:
        """Fetch the site wiki and cache it.

        Returns (ok, page_count, message) and never raises: on failure
        the cached (or bundled) pages stay in use and the message says
        what went wrong.
        """
        try:
            payload = fetch_wiki(self.url, timeout=timeout)
        except WikiSyncError as error:
            cached = load_cached_wiki(self.data_path)
            count = len(cached["pages"]) if cached is not None else 0
            return (False, count, str(error))
        try:
            save_cached_wiki(self.data_path, payload)
        except OSError as error:
            return (
                False,
                len(payload["pages"]),
                "Não foi possível guardar a wiki: " + str(error),
            )
        count = len(payload["pages"])
        return (True, count, "Wiki atualizada: " + str(count) + " páginas.")
