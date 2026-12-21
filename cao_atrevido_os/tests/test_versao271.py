import importlib.util, json, os, pathlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"

def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod

class Versao271(unittest.TestCase):
    def test_versao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.11.1", 65))

    def test_shell_launchpad_desktop(self):
        s = (BIN / "cao-shell").read_text()
        for trecho in ("_parse_desktop", "_resolve_app_icon",
                       "_launch_ext_app", "TryExec", "OnlyShowIn",
                       "flatpak/exports", "_ext_icon_image",
                       "já está", "shlex.split"):
            self.assertIn(trecho, s)
        self.assertNotIn('subprocess.Popen(cmd, shell=True)', s)

    def test_loja_cli(self):
        s = (BIN / "cao-loja").read_text()
        for trecho in ("remover)", "info)", "instaladas|launchpad)",
                       "validar_pkg", "Adicionada ao Launchpad"):
            self.assertIn(trecho, s)

    def test_loja_real_launchpad(self):
        m = load("cao-loja-real")
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            (d / "vlc.desktop").write_text(
                "[Desktop Entry]\nName=VLC\nExec=vlc %U\n")
            (d / "oculta.desktop").write_text(
                "[Desktop Entry]\nName=Oculta\nExec=x\nNoDisplay=true\n")
            self.assertEqual(m.launchpad_apps([d]), ["VLC"])
        self.assertEqual(m.main(["launchpad"]), 0)

    def test_jogos_offline_cache(self):
        app = ROOT / "site/app"
        jogos = (app / "jogos.js").read_text()
        for nome in ("Snake", "2048", "Memória", "Galo vs PC",
                     "localStorage", "navigator.onLine"):
            self.assertIn(nome, jogos)
        # sem rede: nada de fetch/XHR nos jogos
        self.assertNotIn("fetch(", jogos)
        self.assertNotIn("XMLHttpRequest", jogos)
        sw = (app / "sw.js").read_text()
        self.assertIn('"./jogos.js"', sw)
        self.assertIn('"./jogos.css"', sw)
        self.assertIn("cao-app-v32", sw)
        html = (app / "index.html").read_text()
        self.assertIn('id="jogos-offline"', html)
        self.assertIn('src="jogos.js"', html)
        self.assertTrue((app / "jogos.css").is_file())

if __name__ == "__main__":
    unittest.main()
