import importlib.util, importlib.machinery, json, pathlib, tempfile, unittest
R=pathlib.Path(__file__).resolve().parents[2]
BIN=R/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
 spec=importlib.util.spec_from_loader(name,importlib.machinery.SourceFileLoader(name,str(BIN/"cao-update")))
 m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
class V(unittest.TestCase):
 def test_versao_teste_docs(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.11.2",66))
  d=json.loads((R/"site/updates.json").read_text())
  hist=[a for a in d["atualizacoes"] if a.get("versao")=="27.11.1"][0]; self.assertIn("TESTE",hist["descricao"])
  self.assertEqual(d["atual"],{"versao":"27.11.2","build":66})
  for f in ["site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
   self.assertIn("Versão 27.11.1",(R/f).read_text())
 def test_comparacao_3_partes(self):
  m=load("cao_update_27111")
  self.assertTrue(m.is_newer({"version":"27.11.1","build":65},{"version":"27.11","build":64}))
  self.assertFalse(m.is_newer({"version":"27.11","build":99},{"version":"27.11.1","build":65}))
  self.assertTrue(m.is_newer({"version":"27.12","build":66},{"version":"27.11.1","build":65}))
 def test_quit_wait_noop_sync_e_ensure(self):
  conf=(R/"os-image/config/rootfs-overlay/etc/systemd/system/plymouth-quit-wait.service.d/cao.conf").read_text()
  self.assertIn("ExecStart=/bin/true",conf)
  upd=(BIN/"cao-update").read_text()
  self.assertIn("plymouth-quit-wait.service.d/cao.conf",upd)
  m=load("cao_update_27111b")
  with tempfile.TemporaryDirectory() as t:
   m.ensure_boot_splash(pathlib.Path(t))
   got=(pathlib.Path(t)/"etc/systemd/system/plymouth-quit-wait.service.d/cao.conf").read_text()
   self.assertIn("ExecStart=/bin/true",got)
