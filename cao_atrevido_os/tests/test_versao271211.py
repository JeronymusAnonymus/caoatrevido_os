import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text()
class BootSemPreto(unittest.TestCase):
    def test_watchdog_nao_mata_splash(self):
        s=read('os-image/config/rootfs-overlay/etc/systemd/system/cao-boot-watchdog.service')
        self.assertIn('sleep 180',s); self.assertNotIn('sleep 30',s)
        self.assertIn('cao-desktop|startx|Xorg|cao-shell',s)
    def test_plymouth_ate_ao_shell(self):
        d=read('os-image/config/rootfs-overlay/usr/local/bin/cao-desktop')
        self.assertNotIn('\nplymouth_fora\nif',d)
        x=read('os-image/config/rootfs-overlay/home/cao/.xinitrc')
        self.assertNotIn('plymouth quit --retain-splash',x)
        sh=read('os-image/config/rootfs-overlay/usr/local/bin/cao-shell')
        self.assertIn('A arrancar...',sh); self.assertIn('--retain-splash',sh)
        self.assertIn('cao-grafico-ok',sh)
    def test_supervisor_e_rapidez(self):
        x=read('os-image/config/rootfs-overlay/home/cao/.xinitrc')
        self.assertIn('TENTATIVAS',x); self.assertNotIn('sleep 1\n    wireplumber',x)
        sh=read('os-image/config/rootfs-overlay/usr/local/bin/cao-shell')
        self.assertIn('win.after(700, done)',sh)
    def test_versao_docs(self):
        v=json.loads(read('os-image/VERSION.json'))
        self.assertEqual((v['version'],v['build']),('27.12.11',80))
        for fp in ['site/atualizacoes.html','os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html']:
            self.assertIn('27.12.11',read(fp))
if __name__=='__main__': unittest.main()
