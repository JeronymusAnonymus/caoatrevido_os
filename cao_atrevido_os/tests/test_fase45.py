import importlib.util, json, pathlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod

class Fase45Hardware(unittest.TestCase):
    def _sysfs(self, td):
        s = pathlib.Path(td)
        for d in ["class/drm/card0", "class/drm/card0-HDMI-A-1",
                  "class/sound/card0", "class/bluetooth/hci0",
                  "class/video4linux/video0",
                  "bus/usb/devices/1-2"]:
            (s / d).mkdir(parents=True)
        (s / "bus/usb/devices/1-2/bDeviceClass").write_text("07")
        for nome, wifi, carrier in [("wlan0", True, "1"),
                                    ("enp3s0", False, "1"),
                                    ("lo", False, "1")]:
            d = s / "class/net" / nome
            (d / "device").mkdir(parents=True)
            (d / "carrier").write_text(carrier)
            (d / "type").write_text("1")
            if wifi: (d / "wireless").mkdir()
        return s

    def test_deteta_todas_categorias(self):
        hwmod = load("cao-hardware")
        with tempfile.TemporaryDirectory() as td:
            hw = hwmod.detetar(self._sysfs(td))
        self.assertEqual(hw["gpu"], ["card0"])
        self.assertEqual(hw["audio"], ["card0"])
        self.assertEqual(hw["wifi"], ["wlan0"])
        self.assertIn("cabo ligado", hw["ethernet"][0])
        self.assertEqual(hw["bluetooth"], ["hci0"])
        self.assertEqual(hw["camara"], ["video0"])
        self.assertEqual(len(hw["impressora"]), 1)

    def test_em_falta_so_lista_fechada_e_instalar_seguro(self):
        hwmod = load("cao-hardware")
        hw = {"gpu": ["card0"], "wifi": [], "ethernet": [],
              "bluetooth": [], "camara": []}
        falta = hwmod.em_falta(hw, {"firmware-linux", "cups"})
        self.assertIn("xserver-xorg-video-all", falta)
        self.assertNotIn("firmware-iwlwifi", falta)  # sem Wi-Fi
        self.assertTrue(all(p in hwmod.PACOTES_PERMITIDOS
                            for p in falta))
        self.assertIsNone(hwmod.comando_instalar(["rm", "-rf"]))
        cmd = hwmod.comando_instalar(["bluez"])
        self.assertEqual(cmd[:2], ["apt-get", "install"])

    def test_arranque_e_limpeza_segura(self):
        hwmod = load("cao-hardware")
        with tempfile.TemporaryDirectory() as td:
            home = pathlib.Path(td)
            auto = home / ".config/autostart"; auto.mkdir(parents=True)
            (auto / "exemplo.desktop").write_text(
                "[Desktop Entry]\nName=Exemplo\nExec=exemplo\n")
            cache = home / ".cache"; cache.mkdir()
            (cache / "x.bin").write_bytes(b"x" * 2048)
            docs = home / "Documentos"; docs.mkdir()
            (docs / "importante.txt").write_text("nao apagar")
            self.assertTrue(hwmod.arranque_listar(home)[0]["ligado"])
            hwmod.arranque_definir("exemplo", False, home)
            self.assertFalse(hwmod.arranque_listar(home)[0]["ligado"])
            self.assertIsNone(hwmod.arranque_definir("../x", False, home))
            previa = hwmod.limpeza_previa(home)
            self.assertGreater(sum(t for _r, _p, t in previa), 0)
            hwmod.limpeza_aplicar(home)
            self.assertFalse(cache.exists())
            self.assertTrue((docs / "importante.txt").exists())

    def test_versao_e_app_no_shell(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('"Hardware e Drivers"', shell)
        self.assertIn("def app_hardware", shell)
        self.assertIn("cao-hardware", shell)
        pkg = (ROOT / "os-image/config/packages.txt").read_text()
        for p in ("pciutils", "usbutils", "v4l-utils"):
            self.assertIn("\n" + p + "\n", pkg)
