import importlib.util, importlib.machinery, json, pathlib, unittest
R=pathlib.Path(__file__).resolve().parents[2]
SHELL=R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell"
def load():
 spec=importlib.util.spec_from_loader("cao_shell_liquid",importlib.machinery.SourceFileLoader("cao_shell_liquid",str(SHELL)))
 m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
class V(unittest.TestCase):
 def test_liquid_glass_default(self):
  m=load()
  self.assertEqual(m.DEFAULT_THEME,"liquid-glass")
  for old in (None,"","escuro","liquid-glass","outro"):
   self.assertEqual(m.normalize_theme(old),"liquid-glass")
  self.assertEqual(m.normalize_theme("claro"),"claro")
  self.assertEqual(m.glass_colors(None),m.LIQUID_GLASS)
  self.assertNotEqual(m.glass_colors("claro")["glass"],m.LIQUID_GLASS["glass"])
  s=SHELL.read_text()
  self.assertIn("GLASS_SPECULAR",s); self.assertGreater(s.count("bg=GLASS_BG"),200)
  self.assertIn('("Liquid Glass", "liquid-glass")',s)
  self.assertIn('cfg.get("icon_theme", "vidro")',s)
 def test_versao_docs_com_kernel(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
  self.assertIn("kernel unico",v["description"])
  self.assertTrue((R/"kernel/kernel.c").exists())  # 27.12 publicou o kernel
  d=json.loads((R/"site/updates.json").read_text())
  self.assertEqual(d["atual"],{"versao":"27.12","build":69})
  for f in ["site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
   self.assertIn("Versão 27.11.3",(R/f).read_text())
