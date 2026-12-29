import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod


class Test271243(unittest.TestCase):
    def test_versao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.47", 116))
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.47", "build": 116})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.47")

    def test_tag_do_feed_ignora_release_hud(self):
        m = load("cao-launcher")
        atom = ('<a href="https://github.com/x/y/releases/tag/hud-v1.4.0"/>'
                '<a href="https://github.com/x/y/releases/tag/v2.2.8"/>'
                '<a href="https://github.com/x/y/releases/tag/v2.2.10"/>')
        m.fetch = lambda url, max_bytes, accept=None: atom.encode()
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(m.CaLauncher(td).latest_launcher_tag(),
                             "v2.2.10")

    def test_hash_errado_recusa_e_binario_velho_afastado(self):
        m = load("cao-launcher")
        atom = '<a href="https://github.com/x/y/releases/tag/v2.2.9"/>'
        blob = b"\x7fELF" + b"x" * 100
        sums = ("0" * 64 + "  C_A-Launcher-linux-x64\n").encode()
        m.fetch = lambda url, max_bytes, accept=None: (
            atom.encode() if url.endswith(".atom")
            else sums if url.endswith("SHA256SUMS.txt") else blob)
        with tempfile.TemporaryDirectory() as td:
            launcher = m.CaLauncher(td)
            with self.assertRaises(m.LauncherError):
                launcher.install_binary(print_fn=lambda *a: None)
            self.assertFalse(launcher.binary_path.exists())
            launcher.binary_path.parent.mkdir(parents=True)
            launcher.binary_path.write_bytes(b"\x7fELF antigo")
            launcher.retire_stale_binary(print_fn=lambda *a: None)
            self.assertFalse(launcher.binary_path.exists())
            self.assertTrue(
                launcher.binary_path.with_suffix(".old").exists())

    def test_fallback_copia_tudo_o_que_o_motor_importa(self):
        m = load("cao-launcher")
        for ficheiro in ("native/ca-hud-jar-263.ts", "native/python-win-1.ts",
                         "native/python-win-2.ts", "native/python-win-3.ts",
                         "native/python-win-4.ts"):
            self.assertIn(ficheiro, m.MANAGED_FILES)
        s = (BIN / "cao-launcher").read_text()
        self.assertIn("CA_LAUNCHER_VERSION", s)
        self.assertNotIn("C_A-Launcher/releases/latest", s)


if __name__ == "__main__":
    unittest.main()
