import importlib.util, json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod
class Fase43Boot(unittest.TestCase):
    def test_plymouth_quit_antes_do_startx_e_watchdog(self):
        code = (BIN / "cao-desktop").read_text()
        self.assertLess(code.index("plymouth quit --retain-splash"),
                        code.index("startx /home/cao/.xinitrc"))
        self.assertIn("watchdog fase 43", code)
        self.assertIn("/tmp/.X0-lock", code)
    def test_drivers_na_imagem(self):
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        self.assertIn("\nxserver-xorg-video-all\n", pkgs)
        self.assertIn("\nfirmware-linux\n", pkgs)
    def test_updater_instala_drivers_em_falta(self):
        upd = load("cao-update"); calls = []
        class R: returncode = 0; stdout = ""
        avisos = upd.ensure_graphics_drivers(
            runner=lambda c: (calls.append(c), R())[1], installed=set())
        self.assertEqual(avisos, [])
        self.assertTrue(any("xserver-xorg-video-all" in c for c in calls))
        calls.clear()
        avisos = upd.ensure_graphics_drivers(
            runner=lambda c: (calls.append(c), R())[1],
            installed={"xserver-xorg-video-all", "firmware-linux"})
        self.assertEqual((avisos, calls), ([], []))
    def test_bootlogo_no_tema_sem_or_true(self):
        # ISO release em QEMU: tema sem bootlogo.png = sem splash
        setup = (ROOT / "os-image/config/chroot-setup.sh").read_text()
        self.assertIn("test -s /usr/share/plymouth/themes/cao/bootlogo.png", setup)
        self.assertNotIn("bootlogo.png 2>/dev/null || true", setup)
        inst = (BIN / "cao-instalar").read_text()
        self.assertIn("sem ele o Plymouth nao mostra splash", inst)
    def test_versao_41_43(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
if __name__ == "__main__":
    unittest.main()
