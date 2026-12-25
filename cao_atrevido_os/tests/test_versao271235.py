import json, time, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
OV = R / "os-image/config/rootfs-overlay"
SHELL = (OV / "usr/local/bin/cao-shell").read_text()


def load_ns():
    # exec so das funcoes puras da dock (sem Tk/ecra)
    start = SHELL.index("ESSENTIAL_DOCK = [")
    end = SHELL.index("\n\ndef trash_count")
    import shutil
    ns = {"shutil": shutil, "time": time}
    exec(SHELL[start:end], ns)
    return ns


class T(unittest.TestCase):
    def test_browser_real_primeiro(self):
        ns = load_ns()
        both = lambda c: "/usr/bin/" + c
        self.assertEqual(ns["browser_choice"](both)[1], "Google Chrome")
        only_chromium = lambda c: "/usr/bin/chromium" if c == "chromium" else None
        self.assertEqual(ns["browser_choice"](only_chromium)[1], "Chromium")
        self.assertIsNone(ns["browser_choice"](lambda c: None))
        # Chromium nunca etiquetado Chrome
        self.assertNotIn('"Chromium": "Chrome"', SHELL)
        wrap = (OV / "usr/local/bin/cao-chromium").read_text()
        self.assertLess(wrap.index("google-chrome-stable"),
                        wrap.index("chromium chromium-browser"))

    def test_dedupe_browser(self):
        ns = load_ns()
        for name, did in (("Google Chrome", "google-chrome.desktop"),
                          ("Chromium", "chromium.desktop"),
                          ("Chrome", "x.desktop")):
            self.assertTrue(ns["is_browser_duplicate"](name, "", did))
        self.assertFalse(ns["is_browser_duplicate"](
            "Chrome Web Store", "", "chrome-webstore.desktop"))
        # mas na dock e o mesmo icone
        self.assertEqual(ns["dock_canonical_key"](
            "ext:chrome-webstore.desktop", "Chrome Web Store"),
            "browser")

    def test_so_interessantes_por_defeito(self):
        ns = load_ns()
        self.assertFalse(ns["dock_interesting"]("Openbox Configuration Manager"))
        self.assertFalse(ns["dock_interesting"]("Picom"))
        self.assertFalse(ns["dock_interesting"]("Extensions"))
        self.assertTrue(ns["dock_interesting"]("Discord"))
        self.assertTrue(ns["dock_interesting"]("LibreOffice Writer"))
        self.assertTrue(ns["dock_interesting"]("Jogo X", "", "Game;"))
        self.assertFalse(ns["dock_interesting"]("Coisa", "", "System;Settings;"))

    def test_pin_unpin_e_recentes(self):
        ns = load_ns()
        apps = list(ns["ESSENTIAL_DOCK"]) + [
            ("notas", "✎", "Notas"), ("ext:discord.desktop", "◆", "Discord"),
            ("ext:openbox.desktop", "◆", "Openbox")]
        # defeito: interessante entra, lixo nao
        ids = [a[0] for a in ns["dock_pinned"](
            apps, interesting_ids=["ext:discord.desktop"])]
        self.assertIn("ext:discord.desktop", ids)
        self.assertNotIn("ext:openbox.desktop", ids)
        self.assertEqual(ids.count("chrome"), 1)
        # escolha do utilizador manda (desafixar essenciais incl.)
        ids = [a[0] for a in ns["dock_pinned"](
            apps, pinned_ids=["notas", "ext:openbox.desktop"])]
        self.assertEqual(ids, ["notas", "ext:openbox.desktop", "launchpad"])
        # recentes expiram apos 7 dias e nao duplicam fixas/abertas
        now = 1_000_000_000
        recent = [{"id": "notas", "ts": now - 3600},
                  {"id": "velha", "ts": now - 8 * 86400},
                  {"id": "chrome", "ts": now}]
        self.assertEqual(ns["dock_recent_ids"](
            recent, {"chrome"}, set(), now=now), ["notas"])
        # menu existe
        for needle in ("Fixar na dock", "Remover da dock",
                       "Remover dos recentes", "_dock_toggle_pin",
                       "dock_pinned_ids", "dock_recent"):
            self.assertIn(needle, SHELL)

    def test_update_instala_chrome_real(self):
        upd = (OV / "usr/local/bin/cao-update").read_text()
        self.assertIn("ensure_google_chrome", upd)
        self.assertIn("google-chrome-stable_current_amd64.deb", upd)

    def test_versao_documentada(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 104)
        for rel in ("site/updates.json", "site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn("27.12.35", (R / rel).read_text(), rel)


if __name__ == "__main__":
    unittest.main()
