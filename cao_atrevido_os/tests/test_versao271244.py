import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OV = ROOT / "os-image/config/rootfs-overlay"
BIN = OV / "usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod


class Test271244(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.44", 113))
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.44", "build": 113})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.44")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn('id="versao-27.12.44"', (ROOT / rel).read_text())
        self.assertIn("27.12.44 · build 113",
                      (ROOT / "site/descarregar.html").read_text())

    def test_identidade_gerada_e_sincronizada(self):
        m = load("cao-update")
        files = m.identity_contents("27.12.44", 113)
        self.assertIn('PRETTY_NAME="C_A OS 27.12.44', files["etc/os-release"])
        self.assertIn("ID=cao-os", files["etc/os-release"])
        self.assertIn("ID_LIKE=debian", files["etc/os-release"])
        self.assertIn("DISTRIB_ID=C_A OS", files["etc/lsb-release"])
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "etc").mkdir()
            # symlink tipo Debian nao pode ser seguido
            alvo = root / "usr-lib-os-release"; alvo.write_text("Debian\n")
            (root / "etc/os-release").symlink_to(alvo)
            written = m.sync_identity("27.12.44", 113, dest_root=root)
            self.assertEqual(len(written), 3)
            self.assertFalse((root / "etc/os-release").is_symlink())
            self.assertIn("C_A OS 27.12.44",
                          (root / "etc/os-release").read_text())
            self.assertEqual(alvo.read_text(), "Debian\n")
            self.assertIn("VERSION=27.12.44",
                          (root / "etc/cao-os-release").read_text())
        # apply sincroniza identidade, nao so cao-os-release
        self.assertIn("sync_identity(remote.get('version')",
                      (BIN / "cao-update").read_text())

    def test_iso_e_sessao(self):
        chroot = (ROOT / "os-image/config/chroot-setup.sh").read_text()
        self.assertIn("/tmp/VERSION.json", chroot)
        self.assertNotIn('VERSION_ID="0.1"', chroot)
        self.assertIn("/etc/lsb-release", chroot)
        build = (ROOT / "os-image/build.sh").read_text()
        self.assertIn('cp VERSION.json "$ROOTFS/tmp/VERSION.json"', build)
        xinitrc = (OV / "home/cao/.xinitrc").read_text()
        self.assertIn("export XDG_CURRENT_DESKTOP=C_A", xinitrc)
        self.assertIn("export DESKTOP_SESSION=cao", xinitrc)
        sess = (OV / "usr/share/xsessions/cao.desktop").read_text()
        self.assertIn("Name=C_A OS", sess)
        self.assertIn("usr/share/xsessions/cao.desktop",
                      (BIN / "cao-update").read_text())
        self.assertEqual((OV / "etc/cao-os-release").read_text(),
                         "VERSION=27.12.44\nBUILD=113\nCHANNEL=stable\n")

    def test_browser_ua_e_site(self):
        wrap = (BIN / "cao-chromium").read_text()
        self.assertIn("C_A OS $CAO_VER", wrap)
        self.assertIn("Linux x86_64", wrap)  # compatibilidade
        self.assertIn("sem-identidade-browser", wrap)
        self.assertIn("--user-agent", wrap)
        ident = (BIN / "cao-identidade").read_text()
        self.assertIn("desligar", ident)
        pix = (BIN / "cao-pixlet-go").read_text()
        self.assertIn("CA_OS_USER_AGENT", pix)
        app = (ROOT / "site/app.js").read_text()
        self.assertLess(app.index("/C_A OS/"), app.index("/Linux/"))


if __name__ == "__main__":
    unittest.main()
