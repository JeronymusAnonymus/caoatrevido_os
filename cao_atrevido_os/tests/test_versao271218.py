import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_boot(self):
  d=(R/'os-image/config/rootfs-overlay/usr/local/bin/cao-desktop').read_text()
  self.assertIn('plymouth_fora\n    if tentar',d)
  self.assertIn('sleep 45',d); self.assertIn('cao-grafico-ok',d)
  s=(R/'os-image/config/rootfs-overlay/usr/share/plymouth/themes/cao/cao.script').read_text()
  self.assertNotIn('↻',s); self.assertNotIn('.Rotate(',s)
  pkgs=(R/'os-image/config/packages.txt').read_text().splitlines()
  self.assertIn('console-setup',pkgs); self.assertIn('kbd',pkgs)
  v=json.loads((R/'os-image/VERSION.json').read_text())
  self.assertGreaterEqual(v['build'],87)
  self.assertIn('27.12.18',(R/'site/atualizacoes.html').read_text())
if __name__=='__main__': unittest.main()
