import importlib.util, json, pathlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod

class Fase44RemotoEthernet(unittest.TestCase):
    def _sysfs(self, td):
        raiz = pathlib.Path(td)
        def iface(nome, carrier="1", speed="1000", wireless=False,
                  device=True, tipo="1", oper="up"):
            d = raiz / nome; d.mkdir(parents=True)
            (d / "carrier").write_text(carrier)
            (d / "speed").write_text(speed)
            (d / "duplex").write_text("full")
            (d / "operstate").write_text(oper)
            (d / "type").write_text(tipo)
            (d / "address").write_text("aa:bb:cc:dd:ee:ff")
            if wireless: (d / "wireless").mkdir()
            if device: (d / "device").mkdir()
        iface("enp3s0")
        iface("eth1", carrier="0", speed="-1", oper="down")
        iface("wlan0", wireless=True)
        iface("lo", tipo="772")
        iface("veth0", device=False)  # virtual: fora
        return raiz

    def test_ethernet_deteta_cabo_velocidade_sem_wifi_virtual(self):
        rem = load("cao-remoto")
        with tempfile.TemporaryDirectory() as td:
            ifaces = rem.ethernet_interfaces(self._sysfs(td))
        self.assertEqual([i["nome"] for i in ifaces],
                         ["enp3s0", "eth1"])
        self.assertTrue(ifaces[0]["cabo"])
        self.assertEqual(ifaces[0]["velocidade"], 1000)
        self.assertFalse(ifaces[1]["cabo"])
        texto = rem.formatar_ethernet(
            ifaces, {"enp3s0": [("192.168.1.50", 24)]},
            "192.168.1.1")
        self.assertIn("cabo ligado · 1000 Mb/s full", texto)
        self.assertIn("sem cabo", texto)
        self.assertIn("IP 192.168.1.50/24", texto)
        self.assertIn("Gateway: 192.168.1.1", texto)

    def test_x11vnc_fechado_pin_aprovacao_uma_ligacao(self):
        rem = load("cao-remoto")
        cmd = rem.comando_x11vnc("192.168.1.50", "/tmp/x.passwd",
                                 display=":0")
        self.assertEqual(cmd[cmd.index("-listen") + 1],
                         "192.168.1.50")
        self.assertEqual(cmd[cmd.index("-accept") + 1], "popup:60")
        self.assertIn("-once", cmd)
        self.assertIn("-noipv6", cmd)
        self.assertIn("-noshared", cmd)
        self.assertIn("-rfbauth", cmd)
        self.assertNotIn("-forever", cmd)
        self.assertNotIn("-nopw", cmd)
        # firewall so sub-rede local, porta VNC + mDNS
        regras = rem.regras_firewall("192.168.1.0/24")
        self.assertTrue(all("192.168.1.0/24" in r for r in regras))
        self.assertTrue(any("5900" in r for r in regras))

    def test_destino_so_rede_local(self):
        rem = load("cao-remoto")
        self.assertEqual(rem.validar_destino("192.168.1.9"),
                         "192.168.1.9")
        self.assertEqual(rem.validar_destino("cao-os.local"),
                         "cao-os.local")
        self.assertIsNone(rem.validar_destino("8.8.8.8"))
        self.assertIsNone(rem.validar_destino("exemplo.com"))

    def test_descobrir_parse_avahi(self):
        rem = load("cao-remoto")
        linha = ("=;enp3s0;IPv4;C_A\\032OS\\032optiplex;"
                 "_cao-remoto._tcp;local;optiplex.local;"
                 "192.168.1.50;5900;\"ip=192.168.1.50\"")
        achados = rem.parse_avahi(linha)
        self.assertEqual(achados, [{"nome": "C_A OS optiplex",
                                     "ip": "192.168.1.50",
                                     "porta": "5900"}])

    def test_pacotes_imagem_e_updater_instala_em_falta(self):
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        for pkg in ("x11vnc", "tigervnc-viewer", "avahi-utils",
                    "iproute2"):
            self.assertIn("\n" + pkg + "\n", pkgs)
        upd = load("cao-update"); calls = []
        class R: returncode = 0; stdout = ""
        avisos = upd.ensure_remote_packages(
            runner=lambda c: (calls.append(c), R())[1],
            installed=set())
        self.assertEqual(avisos, [])
        self.assertTrue(any("x11vnc" in c and
                            "tigervnc-viewer" in c for c in calls))
        calls.clear()
        avisos = upd.ensure_remote_packages(
            runner=lambda c: (calls.append(c), R())[1],
            installed=set(upd.REMOTE_PACKAGES))
        self.assertEqual((avisos, calls), ([], []))

    def test_shell_app_e_definicoes_ethernet(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('("remoto", "🖥", "Remoto e Ethernet")', shell)
        self.assertIn("def app_remoto(self):", shell)
        self.assertIn('"cao-remoto", "ethernet"', shell)
        self.assertIn("Ethernet ●", shell)
        icons = (ROOT / "os-image/config/make-icons.py").read_text()
        self.assertIn('"remoto": ("Remoto e Ethernet"', icons)

    def test_versao_42_44(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 74)
        self.assertIn("Fase 44", (ROOT/"site/atualizacoes.html").read_text())

if __name__ == "__main__":
    unittest.main()
