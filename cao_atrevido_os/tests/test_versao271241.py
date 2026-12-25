import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(
        name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    code = (BIN / name).read_text()
    exec(compile(code, name, "exec"), mod.__dict__)
    return mod


class Fake:
    def __init__(self, default_source="alsa_input.mic"):
        self.calls = []
        self.default_source = default_source

    def __call__(self, cmd):
        self.calls.append(cmd)
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        if cmd[:2] == ["pactl", "get-default-source"]:
            R.stdout = self.default_source + "\n"
        elif cmd[:2] == ["pactl", "get-default-sink"]:
            R.stdout = "alsa_output.analog\n"
        elif cmd[:3] == ["pactl", "list", "short"]:
            R.stdout = ("1 alsa_output.analog.monitor module\n"
                        "2 alsa_input.mic module\n")
        elif cmd[:2] == ["pactl", "set-default-source"]:
            self.default_source = cmd[2]
        return R()


class Test271241(unittest.TestCase):
    def test_monitor_corrigido_para_microfone(self):
        m = load("cao-audio")
        fake = Fake("alsa_output.analog.monitor")
        r = m.reparar(runner=fake, which=lambda n: "/usr/bin/flatpak")
        self.assertTrue(r["fonte_mudou"])
        self.assertEqual(r["fonte"], "alsa_input.mic")
        self.assertIn(["pactl", "set-default-source", "alsa_input.mic"],
                      fake.calls)

    def test_microfone_escolhido_nao_mexe(self):
        m = load("cao-audio")
        fake = Fake("alsa_input.headset")
        r = m.reparar(runner=fake, which=lambda n: "/usr/bin/flatpak")
        self.assertFalse(r["fonte_mudou"])
        self.assertEqual(r["fonte"], "alsa_input.headset")

    def test_reparar_reinicia_som_e_permissoes(self):
        m = load("cao-audio")
        fake = Fake()
        m.reparar(runner=fake, which=lambda n: "/usr/bin/flatpak")
        self.assertIn(["systemctl", "--user", "restart", "pipewire",
                       "wireplumber", "pipewire-pulse",
                       "xdg-desktop-portal"], fake.calls)
        self.assertTrue(any(c[:3] == ["flatpak", "override", "--user"]
                            and "--socket=pulseaudio" in c
                            and "--device=all" in c
                            for c in fake.calls))
        self.assertIn(["pactl", "set-source-mute",
                       "@DEFAULT_SOURCE@", "0"], fake.calls)

    def test_sessao_portal_e_pulse_server(self):
        x = (ROOT / "os-image/config/rootfs-overlay/home/cao/.xinitrc"
             ).read_text()
        self.assertIn("xdg-desktop-portal", x)
        self.assertIn("PULSE_SERVER", x)
        self.assertIn("cao-audio preparar-sessao", x)

    def test_update_garante_audio(self):
        m = load("cao-update")
        for pkg in ("pipewire", "wireplumber", "pipewire-pulse",
                    "pulseaudio-utils", "rtkit"):
            self.assertIn(pkg, m.REMOTE_PACKAGES)

    def test_versao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.41", 110))
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"]["versao"], "27.12.41")


if __name__ == "__main__":
    unittest.main()
