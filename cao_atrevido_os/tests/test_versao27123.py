import importlib.util,importlib.machinery,json,pathlib,unittest
R=pathlib.Path(__file__).resolve().parents[2]
BIN=R/"os-image/config/rootfs-overlay/usr/local/bin"
def load():
 spec=importlib.util.spec_from_loader("cao_shell_dock",importlib.machinery.SourceFileLoader("cao_shell_dock",str(BIN/"cao-shell")))
 m=importlib.util.module_from_spec(spec)
 try: spec.loader.exec_module(m)
 except SystemExit: pass
 return m
class V(unittest.TestCase):
 def test_versao_docs(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
  self.assertIn("Dock arranjada",v["description"])
  d=json.loads((R/"site/updates.json").read_text())
  self.assertEqual(d["atual"],{"versao":"27.12.3","build":72})
  for f in ["site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
   self.assertIn("Versão 27.12.3",(R/f).read_text())
 def test_dock_cabe(self):
  m=load()
  for w in (800,1024,1280,1366,1920):
   lay=m.dock_layout(w,15)
   self.assertLessEqual(lay["width"],w-32,(w,lay))
   self.assertGreaterEqual(lay["icon"],24)
  self.assertEqual(m.dock_layout(1920,15)["icon"],44)
  self.assertLess(m.dock_layout(800,15)["icon"],44)
  src=(BIN/"cao-shell").read_text()
  self.assertNotIn("self.W - 32, 112",src)
  self.assertIn("pack_propagate(False)",src)
