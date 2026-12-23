import json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHELL = (ROOT/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
class Fase37(unittest.TestCase):
    def test_boot_sem_escolha_logo_ultima_linha(self):
        grub=(ROOT/"os-image/config/grub.cfg").read_text()
        self.assertEqual(grub.count("menuentry"),2)
        self.assertIn("quiet splash",grub); self.assertNotIn("terminal",grub.split("menuentry")[1])
        theme=ROOT/"os-image/config/rootfs-overlay/usr/share/plymouth/themes/cao/cao.script"
        t=theme.read_text(); self.assertIn("C_A OS",t); self.assertIn("SetMessageFunction",t)
        self.assertIn("last_boot_line",SHELL); self.assertIn('anchor="se"',SHELL)
        self.assertIn("plymouth",(ROOT/"os-image/config/packages.txt").read_text())
    def test_primeiro_arranque_e_journey_uma_vez(self):
        for x in ("app_config_inicial","setup_done","diagnostics_opt_in",
                  "default_game","minecraft","roblox","fortnite",
                  "journey_should_show","assistant_intro_done"):
            self.assertIn(x,SHELL)
        self.assertIn("needs_first_setup(self.cfg)",SHELL)
    def test_redondo_e_versao(self):
        self.assertIn("_rounded",SHELL); self.assertIn("create_polygon",SHELL)
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
if __name__=="__main__": unittest.main()
