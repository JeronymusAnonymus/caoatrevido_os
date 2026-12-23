import importlib.util, json, os, pathlib, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
BIN=ROOT/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec=importlib.util.spec_from_loader(name,loader=None); mod=importlib.util.module_from_spec(spec)
    exec(compile((BIN/name).read_text(),name,"exec"),mod.__dict__); return mod
class Fase48(unittest.TestCase):
    def test_contador_seguro_recuperacao_sucesso(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["CAO_STATE_DIR"]=td; r=load("cao-recuperar")
            self.assertEqual(r.modo(),"normal")
            r.falha("grafico-normal"); self.assertEqual(r.modo(),"seguro")
            r.falha("grafico-seguro"); self.assertEqual(r.modo(),"recuperacao")
            self.assertTrue((pathlib.Path(td)/"cao-boot.log").exists())
            r.sucesso(); self.assertEqual(r.modo(),"normal")
            del os.environ["CAO_STATE_DIR"]
    def test_menu_e_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["CAO_STATE_DIR"]=td; r=load("cao-recuperar")
            escolhas=iter(["9","5","0"])
            self.assertEqual(r.menu(input_fn=lambda p: next(escolhas)),0)
            base=pathlib.Path(td); (base/"opt/cao-os/data").mkdir(parents=True)
            (base/"opt/cao-os/data/x.txt").write_text("dados")
            (base/"opt/cao-os.backup").mkdir(parents=True)
            (base/"opt/cao-os.backup/main.py").write_text("velho")
            self.assertEqual(r.rollback(base/"opt/cao-os",base/"opt/cao-os.backup"),0)
            self.assertEqual((base/"opt/cao-os/data/x.txt").read_text(),"dados")
            self.assertTrue((base/"opt/cao-os/main.py").exists())
            del os.environ["CAO_STATE_DIR"]
    def test_desktop_watchdog_plymouth_seguro(self):
        d=(BIN/"cao-desktop").read_text()
        for s in ("plymouth timeout 45s","normal seguro","CAO_SAFE_DESKTOP","cao-recuperar falha","watchdog mata startx"): self.assertIn(s,d)
        bp=(ROOT/"os-image/config/rootfs-overlay/home/cao/.bash_profile").read_text()
        self.assertIn("cao-recuperar menu",bp); self.assertIn("cao.mode=recovery",bp)
        svc=(ROOT/"os-image/config/rootfs-overlay/etc/systemd/system/cao-boot-watchdog.service").read_text()
        self.assertIn("sleep 30",svc)  # watchdog encurtado 90->30s (27.12); self.assertIn("getty@tty1",svc)
        grub=(ROOT/"os-image/config/grub.cfg").read_text(); self.assertIn("cao.mode=recovery",grub)
    def test_update_rollback_e_versao(self):
        u=load("cao-update")
        with tempfile.TemporaryDirectory() as td:
            base=pathlib.Path(td); (base/"usr/local/bin").mkdir(parents=True)
            (base/"usr/local/bin/cao-x").write_text("novo")
            self.assertEqual(u.backup_commands(base),1)
            (base/"usr/local/bin/cao-x").write_text("partido")
            (base/"opt/cao-os/data").mkdir(parents=True); (base/"opt/cao-os/data/y").write_text("d")
            (base/"opt/cao-os.backup").mkdir(parents=True)
            u.rollback_update(base)
            self.assertEqual((base/"usr/local/bin/cao-x").read_text(),"novo")
            self.assertEqual((base/"opt/cao-os/data/y").read_text(),"d")
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 74)
        self.assertIn("cao-recuperar",(BIN/"cao-update").read_text())
if __name__=="__main__": unittest.main()
