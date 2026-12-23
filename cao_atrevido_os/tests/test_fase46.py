import importlib.util, json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod

class Fase46UpdateArranque(unittest.TestCase):
    def test_boot_check_sem_rede_nao_bloqueia(self):
        upd = load("cao-update")
        upd.fetch_manifest = lambda timeout=6: (_ for _ in ()).throw(OSError("sem rede"))
        info = upd.boot_check(timeout=1)
        self.assertFalse(info["update"])

    def test_boot_check_deteta_novo(self):
        upd = load("cao-update")
        upd.current = lambda: {"version": "4.3", "build": 45}
        upd.fetch_manifest = lambda timeout=6: {
            "version": "4.4", "build": 46,
            "description": "Fase 46: aviso. Fase 45: resto"}
        info = upd.boot_check()
        self.assertTrue(info["update"])
        self.assertEqual(info["remote_build"], 46)
        self.assertNotIn("Fase 45", info["description"])

    def test_popup_sim_nao_sem_insistir(self):
        shell = load("cao-shell")
        info = {"update": True, "remote_build": 46}
        self.assertTrue(shell.update_prompt_should_show({}, info, "2026-12-20"))
        snoozed = {"update_snooze_build": 46,
                   "update_snooze_date": "2026-12-20"}
        self.assertFalse(shell.update_prompt_should_show(snoozed, info, "2026-12-20"))
        self.assertTrue(shell.update_prompt_should_show(snoozed, info, "2026-12-21"))
        self.assertTrue(shell.update_prompt_should_show(
            snoozed, {"update": True, "remote_build": 47}, "2026-12-20"))
        self.assertFalse(shell.update_prompt_should_show(
            {"updater_auto_check": False}, info, "2026-12-20"))
        self.assertFalse(shell.update_prompt_should_show(
            {}, {"update": False}, "2026-12-20"))

    def test_shell_liga_arranque_e_versao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
        shell = (BIN / "cao-shell").read_text()
        self.assertIn("_update_boot_check", shell)
        self.assertIn("Sim, atualizar", shell)
        self.assertIn("Nao, arrancar", shell)
        self.assertIn('"cao-update", "arranque"', shell)
