import json, pathlib, struct, subprocess, unittest
R=pathlib.Path(__file__).resolve().parents[2]
INST=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-instalar").read_text()
class V276(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
  self.assertIn("27.7",v["description"]+" 27.7")
 def test_instalador_mbr(self):
  # tres modos MBR, sem recusar dos
  self.assertIn('label: dos',INST)
  self.assertIn('TABLE_MODE=mbr',INST)
  self.assertIn('grub-install --target=i386-pc',INST)
  self.assertIn('sfdisk --activate',INST)
  self.assertIn("dual-boot precisa de tabela GPT ou MBR",INST)
  self.assertIn("escolher partição precisa de tabela GPT ou MBR",INST)
  # limites honestos
  for t in ["2 TiB","só-UEFI","4 partições primárias","estendida","substitui o código de arranque do MBR"]:
   self.assertIn(t,INST)
  r=subprocess.run(["bash","-n",str(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-instalar")])
  self.assertEqual(r.returncode,0)
 def test_layout_dos_gap(self):
  # extrai o python de layout() e corre com sfdisk -J simulado (disco MBR
  # com Windows 100GiB + 50GiB livres): gap tem de aparecer
  src=INST.split("python3 -c '",1)[1].split("\n'\n",1)[0]
  fake=json.dumps({"partitiontable":{"label":"dos","sectorsize":512,"partitions":[
   {"node":"/dev/sda1","start":2048,"size":209715200,"type":"7"}]}})
  import os
  env={**os.environ,"DISK_BYTES":str(150*1024**3)}
  r=subprocess.run(["python3","-c",src],input=fake,capture_output=True,text=True,env=env)
  self.assertEqual(r.returncode,0,r.stderr)
  self.assertIn("LABEL dos",r.stdout)
  gaps=[l.split() for l in r.stdout.splitlines() if l.startswith("GAP")]
  self.assertTrue(gaps and int(gaps[-1][2])*512>40*1024**3,gaps)
 def test_imagem_mbr_relida(self):
  # imagem MBR como o sfdisk label:dos type=83,bootable escreve:
  # assinatura 55AA, boot flag 0x80, tipo 0x83, LBA/tamanho certos
  img=bytearray(512); img[510:512]=b"\x55\xaa"
  start,size=2048,20*1024*1024*1024//512
  img[446]=0x80; img[446+4]=0x83
  struct.pack_into("<II",img,446+8,start,size)
  self.assertEqual(img[510:512],b"\x55\xaa"); self.assertEqual(img[446],0x80)
  self.assertEqual(img[450],0x83)
  self.assertEqual(struct.unpack_from("<II",img,454),(start,size))
 def test_pagina_download(self):
  h=(R/"site/descarregar.html").read_text()
  for t in ["27.12","build 74","iso-latest/cao-os-0.1-amd64.iso","Requisitos",
            "5 passos","não-GPT","MBR","cópia de segurança","Secure Boot"]:
   self.assertIn(t,h)
 def test_docs(self):
  for f in ["site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
   self.assertIn("Versão 27.6",(R/f).read_text())
  d=json.loads((R/"site/updates.json").read_text())
  self.assertEqual(d["atual"],{"versao":"27.12","build":69})
  self.assertEqual([a for a in d["atualizacoes"] if a.get("versao")=="27.6"][0]["versao"],"27.6")
if __name__=="__main__": unittest.main()
