import http.server
import json
import tempfile
import threading
import unittest
import urllib.error
from functools import partial
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.commands import CommandEngine
from caoatrevido_os.wiki import bundled_pages, bundled_wiki_payload
from caoatrevido_os.wiki_sync import (
    MAX_RESPONSE_BYTES,
    WikiSync,
    WikiSyncError,
    fetch_wiki,
    load_cached_wiki,
    save_cached_wiki,
    validate_wiki_payload,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_ROOT = REPO_ROOT / "site"


def _sample_payload():
    return {
        "version": 1,
        "updated": "2026-12-11",
        "pages": [
            {
                "id": "inicio",
                "kind": "guia",
                "title": "Primeiros passos",
                "summary": "Começa aqui.",
                "body": "Começa aqui, passo a passo.",
                "updated": "2026-12-11",
                "tags": ["início"],
            },
            {
                "id": "CAO26x00007",
                "kind": "erro",
                "title": "Configuração Firebase inválida",
                "summary": "Config em falta.",
                "body": "Causa: config em falta.\nComo resolver: repõe a config.",
                "updated": "2026-12-11",
                "tags": ["erro"],
            },
        ],
    }


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        del _exc_type, _exc_value, _traceback
        return False

    def read(self, _size=-1):
        del _size
        return self.body


class ValidateWikiPayloadTests(unittest.TestCase):
    def test_valid_payload_is_normalized_and_unknown_fields_dropped(self):
        payload = _sample_payload()
        payload["extra"] = "ignored"
        payload["pages"][0]["surprise"] = True
        validated = validate_wiki_payload(payload)
        self.assertEqual(validated["version"], 1)
        self.assertEqual(len(validated["pages"]), 2)
        self.assertNotIn("extra", validated)
        self.assertNotIn("surprise", validated["pages"][0])

    def test_invalid_payloads_are_rejected(self):
        bad = [
            "not a dict",
            {"pages": []},
            {"pages": [{"id": "x"}]},
            {"pages": [{"id": "x", "kind": "poema", "title": "T", "summary": "S", "body": "B", "updated": "2026-12-11"}]},
            {"pages": [{"id": "x", "kind": "guia", "title": "T", "summary": "S", "body": "B", "updated": "2026-12-11", "tags": ["ok", 7]}]},
            {"pages": [{"id": "x", "kind": "guia", "title": "", "summary": "S", "body": "B", "updated": "2026-12-11"}]},
            {"version": "1", "pages": _sample_payload()["pages"]},
            {"pages": [{"id": "dup", "kind": "guia", "title": "T", "summary": "S", "body": "B", "updated": "2026-12-11"}, {"id": "dup", "kind": "guia", "title": "T", "summary": "S", "body": "B", "updated": "2026-12-11"}]},
            {"pages": [{"id": "x", "kind": "guia", "title": "T", "summary": "S", "body": "B", "updated": "2026-12-11"} for _ in range(201)]},
        ]
        for payload in bad:
            with self.subTest(payload=str(payload)[:60]):
                with self.assertRaises(WikiSyncError):
                    validate_wiki_payload(payload)


class FetchWikiTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_fetch_validates_and_returns_the_payload(self, urlopen):
        urlopen.return_value = FakeResponse(
            json.dumps(_sample_payload()).encode("utf-8")
        )
        payload = fetch_wiki("https://example.invalid/wiki.json")
        self.assertEqual(len(payload["pages"]), 2)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.invalid/wiki.json")

    @patch("urllib.request.urlopen")
    def test_fetch_http_error_and_bad_json_become_wiki_errors(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(
            "https://example.invalid/wiki.json", 404, "Not Found", None, None
        )
        with self.assertRaises(WikiSyncError):
            fetch_wiki("https://example.invalid/wiki.json")
        urlopen.side_effect = None
        urlopen.return_value = FakeResponse(b"{not json")
        with self.assertRaises(WikiSyncError):
            fetch_wiki("https://example.invalid/wiki.json")

    @patch("urllib.request.urlopen")
    def test_fetch_rejects_oversized_responses(self, urlopen):
        urlopen.return_value = FakeResponse(b"x" * (MAX_RESPONSE_BYTES + 1))
        with self.assertRaises(WikiSyncError):
            fetch_wiki("https://example.invalid/wiki.json")

    def test_fetch_requires_https_except_local_loopback(self):
        with self.assertRaises(WikiSyncError):
            fetch_wiki("http://example.invalid/wiki.json")
        with self.assertRaises(WikiSyncError):
            fetch_wiki("file:///tmp/wiki.json")


class CacheTests(unittest.TestCase):
    def test_save_and_load_round_trip_and_corrupt_cache_is_none(self):
        with tempfile.TemporaryDirectory() as directory:
            data_path = Path(directory)
            self.assertIsNone(load_cached_wiki(data_path))
            save_cached_wiki(data_path, _sample_payload())
            loaded = load_cached_wiki(data_path)
            self.assertIsNotNone(loaded)
            self.assertEqual(len(loaded["pages"]), 2)
            self.assertEqual(loaded["pages"][0]["id"], "inicio")
            # The cache survives a restart (a new process reads it).
            self.assertIsNotNone(load_cached_wiki(data_path))
            (data_path / "wiki.json").write_text("{broken", encoding="utf-8")
            self.assertIsNone(load_cached_wiki(data_path))


class WikiSyncTests(unittest.TestCase):
    def test_pages_fall_back_to_bundled_without_a_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            sync = WikiSync(Path(directory))
            self.assertEqual(
                [page["id"] for page in sync.pages()],
                [page["id"] for page in bundled_pages()],
            )

    @patch("urllib.request.urlopen")
    def test_refresh_saves_the_cache_and_failed_refresh_keeps_it(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            data_path = Path(directory)
            sync = WikiSync(data_path)
            urlopen.return_value = FakeResponse(
                json.dumps(_sample_payload()).encode("utf-8")
            )
            ok, count, message = sync.refresh()
            self.assertTrue(ok)
            self.assertEqual(count, 2)
            self.assertIn("2 páginas", message)
            self.assertEqual(
                [page["id"] for page in sync.pages()],
                ["inicio", "CAO26x00007"],
            )
            # Now the server fails: the cached pages stay in use.
            urlopen.side_effect = urllib.error.URLError("down")
            ok, count, message = sync.refresh()
            self.assertFalse(ok)
            self.assertEqual(count, 2)
            self.assertIn("Não foi possível", message)
            self.assertEqual(
                [page["id"] for page in sync.pages()],
                ["inicio", "CAO26x00007"],
            )

    @patch("urllib.request.urlopen")
    def test_refresh_without_a_cache_falls_back_to_bundled(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            sync = WikiSync(Path(directory))
            urlopen.side_effect = urllib.error.URLError("down")
            ok, count, _message = sync.refresh()
            self.assertFalse(ok)
            self.assertEqual(count, 0)
            self.assertEqual(
                [page["id"] for page in sync.pages()],
                [page["id"] for page in bundled_pages()],
            )


class CommandEngineWikiSyncTests(unittest.TestCase):
    def test_wiki_renders_synced_pages_and_update_refreshes_them(self):
        synced = _sample_payload()["pages"]
        engine = CommandEngine(
            wiki_pages=lambda: synced,
            wiki_refresh=lambda: (True, len(synced), "Wiki atualizada: 2 páginas."),
        )
        self.assertIn("Primeiros passos", engine.execute("wiki").output)
        self.assertIn("Começa aqui", engine.execute("wiki inicio").output)
        self.assertIn("2 páginas", engine.execute("wiki update").output)

    def test_wiki_update_failure_keeps_the_saved_version(self):
        engine = CommandEngine(
            wiki_refresh=lambda: (False, 1, "Não foi possível consultar a wiki do site."),
        )
        output = engine.execute("wiki update").output
        self.assertIn("Não foi possível atualizar a wiki", output)
        self.assertIn("versão guardada", output)

    def test_wiki_update_is_blocked_in_safety_mode(self):
        engine = CommandEngine(
            wiki_refresh=lambda: (True, 2, "Wiki atualizada: 2 páginas."),
        )
        output = engine.execute("wiki update", safe_mode=True).output
        self.assertIn("Modo de segurança", output)
        self.assertNotIn("atualizada", output)

    def test_wiki_update_without_a_refresh_is_unavailable_not_a_crash(self):
        engine = CommandEngine()
        output = engine.execute("wiki update").output
        self.assertIn("não está disponível", output)
        # Plain wiki still works from the bundled pages.
        self.assertIn("Primeiros passos", engine.execute("wiki").output)

    def test_wiki_update_survives_a_refresh_that_raises(self):
        def boom():
            raise RuntimeError("boom")

        engine = CommandEngine(wiki_refresh=boom)
        self.assertIn(
            "Não foi possível atualizar a wiki",
            engine.execute("wiki update").output,
        )


class SiteWikiMatchesBundledTests(unittest.TestCase):
    def test_site_wiki_json_matches_the_bundled_pages(self):
        site_payload = json.loads(
            (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
        )
        bundled = bundled_wiki_payload()
        self.assertEqual(site_payload["version"], bundled["version"])
        self.assertEqual(site_payload["updated"], bundled["updated"])
        self.assertEqual(
            [page["id"] for page in site_payload["pages"]],
            [page["id"] for page in bundled["pages"]],
        )
        for site_page, bundled_page in zip(
            site_payload["pages"], bundled["pages"]
        ):
            self.assertEqual(site_page, bundled_page)
        self.assertEqual(
            [page["id"] for page in site_payload["pages"]],
            [
                "inicio",
                "instalar",
                "terminal",
                "modo-seguro",
                "pixlet-go",
                "sincronizacao",
                "terminal-admin",
                "revogacao-imediata",
                "registo-acessos",
                "bloqueio-automatico",
                "aprovacao-inicio-sessao",
                "avisos-punicoes",
                "fake-os",
                "multijogador",
                "amigos",
                "conversas",
                "aplicacoes",
                "idioma",
                "premium",
                "arranque-problemas",
                "bootlogo-preso",
                "recovery-mode",
                "desbloquear-disco",
                "ecra-preto-arranque",
                "letras-estranhas-arranque",
                "atualizar-recovery",
                "desktop-janelas",
                "CAO26x00002",
                "CAO26x00007",
                "CAO26x00008",
            ],
        )


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


class LocalSiteServerWikiTests(unittest.TestCase):
    def _start_server(self):
        handler = partial(_QuietHandler, directory=str(SITE_ROOT))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_fetch_against_the_local_site_server(self):
        server = self._start_server()
        try:
            port = server.server_address[1]
            with tempfile.TemporaryDirectory() as directory:
                sync = WikiSync(
                    Path(directory),
                    url=f"http://127.0.0.1:{port}/wiki.json",
                )
                ok, count, _message = sync.refresh(timeout=5)
                self.assertTrue(ok)
                self.assertEqual(count, 30)
                site_payload = json.loads(
                    (SITE_ROOT / "wiki.json").read_text(encoding="utf-8")
                )
                self.assertEqual(
                    [page["id"] for page in sync.pages()],
                    [page["id"] for page in site_payload["pages"]],
                )
        finally:
            server.shutdown()
            server.server_close()

    def test_startup_refresh_never_blocks_when_the_server_is_down(self):
        with tempfile.TemporaryDirectory() as directory:
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda prompt: "n",
                password_fn=lambda prompt: "",
                output_fn=lambda message: None,
            )
            app.wiki_sync.url = "http://127.0.0.1:1/wiki.json"
            # Must return quickly and never raise, even with no server.
            app._refresh_wiki_best_effort()
            self.assertEqual(
                [page["id"] for page in app.wiki_sync.pages()],
                [page["id"] for page in bundled_pages()],
            )


if __name__ == "__main__":
    unittest.main()
