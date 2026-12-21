import importlib.util, importlib.machinery, json, os, pathlib, tempfile, unittest
R=pathlib.Path(__file__).resolve().parents[2]
UP=R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update"
SHELL=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
_HOME0=os.environ.get("HOME")
def load(home):
    os.environ["HOME"]=str(home); os.environ.pop("SUDO_USER",None)
    spec=importlib.util.spec_from_loader("cao_update279",importlib.machinery.SourceFileLoader("cao_update279",str(UP)))
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
class V279(unittest.TestCase):
    def test_versao_docs(self):
        v=json.loads((R/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.11.1",65))
        self.assertIn("Premium",(R/"site/atualizacoes.html").read_text()); self.assertIn("stable",(R/"site/atualizacoes.html").read_text())
        d=json.loads((R/"site/updates.json").read_text())
        self.assertEqual(d["atual"],{"versao":"27.11.1","build":65})
        for f in ["site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
            self.assertIn("Versão 27.9",(R/f).read_text())
    def _home(self,tmp,nick,canal=None):
        h=pathlib.Path(tmp)/nick; (h/".config/cao").mkdir(parents=True)
        (h/".config/cao/identity.json").write_text(json.dumps({"nick":nick}))
        if canal: (h/".config/cao/update-channel").write_text(canal)
        return h
    def test_admin_so_miguel(self):
        with tempfile.TemporaryDirectory() as t:
            m=load(self._home(t,"cao_atrevido"))
            self.assertTrue(m.is_miguel()); self.assertEqual(m.set_channel("admin"),"admin")
            self.assertEqual(m.update_channel(),"admin"); self.assertEqual(m._branch(),"admin")
            m.set_channel("stable"); self.assertEqual(m.update_channel(),"stable")
    def test_outro_recusado_e_forcado_stable(self):
        with tempfile.TemporaryDirectory() as t:
            # mesmo com ficheiro adulterado p/ admin: stable
            m=load(self._home(t,"outro","admin"))
            self.assertFalse(m.is_miguel()); self.assertEqual(m.update_channel(),"stable")
            self.assertEqual(m._branch(),"main")
            with self.assertRaises(PermissionError): m.set_channel("admin")
    def test_wallpaper_inspiration(self):
        self.assertIn('"The inspiration", "inspiracao"',SHELL)
        self.assertIn("inspiration-wallpaper.png",SHELL)
        gen=(R/"os-image/config/make-inspiration-wallpaper.py").read_text()
        self.assertIn("The inspiration",gen); self.assertIn("DOG_JPG_B64",gen)
    def test_gui_so_admin(self):
        self.assertIn("Linha de updates admin",SHELL)
        i=SHELL.index("Linha de updates admin")
        self.assertIn("if is_admin():",SHELL[max(0,i-400):i])
def tearDownModule():
    if _HOME0: os.environ["HOME"]=_HOME0
if __name__=="__main__": unittest.main()
