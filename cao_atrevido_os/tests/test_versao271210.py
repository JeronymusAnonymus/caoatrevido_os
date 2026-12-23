import importlib.util, json, unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_loader("cao_update", SourceFileLoader(
    "cao_update", str(ROOT/"os-image/config/rootfs-overlay/usr/local/bin/cao-update")))
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

class HardwareReq(unittest.TestCase):
    def test_optiplex_3010_supported(self):
        # Ivy Bridge i3/i5, 2-4 nucleos, RAM reportada < nominal
        hw = mod.hardware_status(detected={"arch":"x86_64","cores":2,
            "ram_mb":1900,"free_disk_gb":50})
        self.assertTrue(hw["supported"], hw)
    def test_obsolete_blocked(self):
        for det in [{"arch":"i686","cores":2,"ram_mb":4096,"free_disk_gb":50},
                    {"arch":"x86_64","cores":1,"ram_mb":4096,"free_disk_gb":50},
                    {"arch":"x86_64","cores":4,"ram_mb":1024,"free_disk_gb":50},
                    {"arch":"x86_64","cores":4,"ram_mb":4096,"free_disk_gb":1}]:
            self.assertFalse(mod.hardware_status(detected=det)["supported"], det)
    def test_unknown_never_blocks(self):
        hw = mod.hardware_status(detected={"arch":None,"cores":None,
            "ram_mb":None,"free_disk_gb":None})
        self.assertTrue(hw["supported"])
    def test_remote_requirements_and_version(self):
        v = json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.10", 79))
        self.assertEqual(v["hardware_requirements"]["min_ram_mb"], 2048)
        hw = mod.hardware_status(remote=v, detected={"arch":"x86_64",
            "cores":4,"ram_mb":8192,"free_disk_gb":100})
        self.assertTrue(hw["supported"]); self.assertEqual(hw["warnings"], [])
    def test_docs(self):
        for fp in ["site/atualizacoes.html",
                   "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
            self.assertIn("27.12.10", (ROOT/fp).read_text())
        self.assertIn("Não suportado", (ROOT/"site/descarregar.html").read_text())
if __name__ == "__main__":
    unittest.main()
