"""27.12.29: aplicar atualiza tudo + stable/unstable + opt-out."""
import os, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = (ROOT / "os-image/config/rootfs-overlay/usr/local/bin/cao-update")

def load():
    g = {}
    exec(SRC.read_text().split('if __name__')[0], g)
    return g

class TestTagsOptOut(unittest.TestCase):
    def test_tags(self):
        g = load()
        self.assertTrue(g["channel_accepts_tag"]("stable", "stable"))
        self.assertFalse(g["channel_accepts_tag"]("stable", "unstable"))
        self.assertTrue(g["channel_accepts_tag"]("unstable", "unstable"))
        self.assertTrue(g["channel_accepts_tag"]("unstable", "stable"))
        self.assertFalse(g["channel_accepts_tag"]("nenhum", "stable"))
        self.assertEqual(g["normalize_channel"]("dev"), "unstable")

    def test_aplicar_tudo_e_optout_no_codigo(self):
        s = SRC.read_text()
        for needle in ("update_extras", "cao-launcher\", \"atualizar",
                       "ca-launcher", "flatpak", "updates desligados"):
            self.assertIn(needle, s)

if __name__ == "__main__":
    unittest.main()
