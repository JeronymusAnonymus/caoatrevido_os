import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "os-image/config/rootfs-overlay"
BIN = OVERLAY / "usr/local/bin"
NATIVE = OVERLAY / "usr/local/share/pixlet-go/native"


class Test271248(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.48", 117))
        self.assertIn("Pixlet-Go sem Python", v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.48", "build": 117})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.48")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.47")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.48"', (ROOT / rel).read_text())
        self.assertIn("27.12.48 · build 117",
                      (ROOT / "site/descarregar.html").read_text())

    def test_pixlet_go_sem_python(self):
        launcher = (BIN / "cao-pixlet-go").read_text()
        # Nada de Python/venv/pip no caminho do browser.
        self.assertTrue(launcher.startswith("#!/bin/sh"))
        for proibido in ("qt_browser.py", "pip install", "venv",
                         "PySide6", "python3"):
            self.assertNotIn(proibido, launcher)
        self.assertIn("/usr/local/lib/pixlet-go/Pixlet-Go", launcher)
        self.assertIn("cmake", launcher)
        self.assertIn("CA_OS_USER_AGENT", launcher)
        # Fonte nativo incluido no overlay (compila na ISO/update).
        main = (NATIVE / "src/main.cpp").read_text()
        self.assertIn("QWebEngineView", main)
        self.assertIn("pixgo://login", main)
        self.assertIn("Pixlet-Go/", main)
        self.assertTrue((NATIVE / "CMakeLists.txt").exists())
        self.assertTrue((NATIVE / "src/url_utils.h").exists())
        # ISO: pacotes Qt6 + compilacao no chroot.
        packages = (ROOT / "os-image/config/packages.txt").read_text()
        self.assertIn("qt6-webengine-dev", packages)
        chroot = (ROOT / "os-image/config/chroot-setup.sh").read_text()
        self.assertIn("/usr/local/lib/pixlet-go/Pixlet-Go", chroot)
        # Update entrega fonte + .desktop a instalacoes antigas.
        update = (BIN / "cao-update").read_text()
        self.assertIn("usr/local/share/pixlet-go/native/src/main.cpp",
                      update)
        self.assertIn("usr/share/applications/cao-pixlet-go.desktop",
                      update)
        desktop = (OVERLAY / "usr/share/applications/"
                   "cao-pixlet-go.desktop").read_text()
        self.assertIn("Exec=cao-pixlet-go", desktop)

    def test_launcher_estado_sem_binario(self):
        # Sem binario nem fonte: estado diz a verdade, nao rebenta.
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home,
                       PIXLET_GO_SRC="/nao/existe")
            out = subprocess.run(
                ["sh", str(BIN / "cao-pixlet-go"), "estado"],
                capture_output=True, text=True, env=env, timeout=20)
        self.assertEqual(out.returncode, 0)
        self.assertIn("Pixlet-Go", out.stdout)


if __name__ == "__main__":
    unittest.main()
