import importlib.util, importlib.machinery, json, os, pathlib, tempfile, unittest
R=pathlib.Path(__file__).resolve().parents[2]
UP=R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update"
_HOME0=os.environ.get("HOME")
def load(home):
    os.environ["HOME"]=str(home); os.environ.pop("SUDO_USER",None)
    spec=importlib.util.spec_from_loader("cao_update271225",importlib.machinery.SourceFileLoader("cao_update271225",str(UP)))
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def home(t,nick,canal=None):
    h=pathlib.Path(t)/nick; (h/".config/cao").mkdir(parents=True)
    (h/".config/cao/identity.json").write_text(json.dumps({"nick":nick}))
    if canal: (h/".config/cao/update-channel").write_text(canal)
    return h
class T(unittest.TestCase):
    def test_versao_publica(self):
        v=json.loads((R/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.25",94))
        self.assertNotIn("admin_revision",v)  # stable sem revisao escondida
        self.assertIn("27.12.25",(R/"site/atualizacoes.html").read_text())
    def test_admin_recebe_stable_mais_escondido(self):
        with tempfile.TemporaryDirectory() as t:
            m=load(home(t,"cao_atrevido","admin"))
            manifests={
              "main":{"version":"27.12.26","build":95,"channel":"stable"},
              "admin":{"version":"27.12.25","build":94,"channel":"admin","admin_revision":3}}
            m._fetch_one=lambda b,timeout: dict(manifests[b],_branch=b)
            r=m.fetch_manifest()  # stable mais novo ganha: nunca fica atras
            self.assertEqual((r["version"],r["_branch"]),("27.12.26","main"))
            manifests["admin"]={"version":"27.12.26","build":95,"channel":"admin","admin_revision":1}
            r=m.fetch_manifest()  # mesma versao publica + escondido A1
            self.assertEqual(r["_branch"],"admin")
            self.assertEqual(r["display_version"],"27.12.26-A1")
            self.assertTrue(m.is_newer(r,{"version":"27.12.26","build":95,"admin_revision":0}))
            self.assertFalse(m.is_newer(r,{"version":"27.12.26","build":95,"admin_revision":1}))
    def test_outro_nunca_ve_admin(self):
        with tempfile.TemporaryDirectory() as t:
            m=load(home(t,"outro","admin"))  # ficheiro adulterado
            self.assertEqual(m.update_channel(),"stable")
            seen=[]
            def fake(b,timeout):
                seen.append(b)
                return {"version":"27.12.25","build":94,"channel":"stable","_branch":b}
            m._fetch_one=fake
            r=m.fetch_manifest()
            self.assertEqual(seen,["main"])  # nem le a branch admin
            self.assertEqual(r["display_version"],"27.12.25")
            self.assertEqual(m.display_version({"version":"27.12.25","admin_revision":9}),"27.12.25")
            with self.assertRaises(PermissionError): m.set_channel("admin")
def tearDownModule():
    if _HOME0: os.environ["HOME"]=_HOME0
if __name__=="__main__": unittest.main()
