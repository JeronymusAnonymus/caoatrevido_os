import base64,importlib.util,importlib.machinery,json,pathlib,tempfile,unittest
R=pathlib.Path(__file__).resolve().parents[2]
BIN=R/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
 spec=importlib.util.spec_from_loader(name,importlib.machinery.SourceFileLoader(name,str(BIN/"cao-update")))
 m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
class V(unittest.TestCase):
 def test_versao_docs(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertGreaterEqual(v["build"],74)
  self.assertIn("kernel unico",(R/"site/atualizacoes.html").read_text()); self.assertIn("NAO substitui o Debian",(R/"site/atualizacoes.html").read_text())
  self.assertIn("sem premir Enter",(R/"site/atualizacoes.html").read_text())
  d=json.loads((R/"site/updates.json").read_text())
  self.assertGreaterEqual(d["atual"]["build"],74)
  for f in ["site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
   self.assertIn("Versão 27.12",(R/f).read_text())
 def test_kernel_fonte_e_imagem(self):
  for f in ["boot.S","kernel.c","linker.ld","build.sh","README.md"]:
   self.assertTrue((R/"kernel"/f).exists(),f)
   self.assertEqual((R/"kernel"/f).read_bytes(),
    (R/"os-image/config/rootfs-overlay/usr/share/cao/kernel"/f).read_bytes())
  elf=base64.b64decode((R/"os-image/config/rootfs-overlay/usr/share/cao/kernel/cao-kernel.elf.b64").read_text())
  self.assertEqual(elf[:4],b"\x7fELF"); self.assertIn(b"C_A Kernel 0.2",elf)
  self.assertIn("Roadmap",(R/"kernel/README.md").read_text())
 def test_updater_kernel_grub(self):
  m=load("cao_update_2712")
  with tempfile.TemporaryDirectory() as t:
   root=pathlib.Path(t); k=root/"usr/share/cao/kernel"; k.mkdir(parents=True)
   src=R/"os-image/config/rootfs-overlay/usr/share/cao/kernel"
   (k/"cao-kernel.elf.b64").write_text((src/"cao-kernel.elf.b64").read_text())
   (k/"VERSION").write_text("0.2\n")
   self.assertEqual(m.ensure_cao_kernel(root),[])
   self.assertEqual((root/"boot/cao-kernel.elf").read_bytes()[:4],b"\x7fELF")
   grub=(root/"etc/grub.d/40_cao_kernel").read_text()
   self.assertIn("C_A Kernel 0.2",grub); self.assertIn("multiboot /boot/cao-kernel.elf",grub)
   self.assertIn("Debian continua omissao",grub)
 def test_crash_menu_sem_enter(self):
  d=(BIN/"cao-desktop").read_text()
  self.assertIn("exec cao-recuperar menu </dev/tty1",d)
  self.assertIn("sem precisares de Enter",d)
  w=(R/"os-image/config/rootfs-overlay/etc/systemd/system/cao-boot-watchdog.service").read_text()
  self.assertIn("sleep 30",w)
  rec=(BIN/"cao-recuperar").read_text(); self.assertIn("flush=True",rec)

 def test_100_coisas_e_terminal_pt(self):
  src=(R/"kernel/kernel.c").read_text()
  import re
  m=re.search(r"COISAS\[100\]=\{(.*?)\};",src,re.S)
  self.assertEqual(len(re.findall(r'"[^"]+"',m.group(1))),100)
  readme=(R/"kernel/README.md").read_text()
  self.assertIn("100. coisas",readme);self.assertIn("tudo no kernel",readme.lower())
  for cmd in ["ajuda","coisas","calc","notas","gfx","memteste","adivinha"]:
   self.assertIn('"'+cmd+'"',src)
  term=(R/"os-image/config/rootfs-overlay/etc/profile.d/cao-terminal.sh").read_text()
  self.assertIn("command_not_found_handle",term)
  self.assertIn("ajuda()",term);self.assertIn("C_A-OS",term)
  upd=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update").read_text()
  self.assertIn("etc/profile.d/cao-terminal.sh",upd)
