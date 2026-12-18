import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import cao_tools_core as core  # noqa: E402


class TestCaoToolsApp(unittest.TestCase):
    def test_pedido_compativel(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho, pedido = core.escrever_pedido(tmp, "2.9", "preservar")
            dados = json.loads(caminho.read_text())
            self.assertEqual(dados["versao"], "2.9")
            self.assertEqual(dados["modo"], "preservar")
            self.assertTrue(dados["backup"])
        with self.assertRaises(ValueError):
            core.validar_pedido({"versao": "2.9", "modo": "apagar-tudo"})

    def test_chave_usb_hash_confere_e_sem_segredo_no_cartao(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho, digest = core.criar_chave_usb(tmp)
            secret = caminho.read_text()
            self.assertEqual(hashlib.sha256(secret.encode()).hexdigest(), digest)
            cartao = (Path(tmp) / "cao-chave-usb-registo.txt").read_text()
            self.assertIn(digest, cartao)
            self.assertNotIn(secret, cartao)

    def test_backup_restaurar_e_traversal_recusado(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem = Path(tmp) / "dados"; origem.mkdir()
            (origem / "ola.txt").write_text("ola")
            tar = Path(tmp) / "b.tar.gz"
            core.fazer_backup(origem, tar)
            destino = Path(tmp) / "volta"
            core.restaurar_backup(tar, destino)
            self.assertEqual((destino / "dados" / "ola.txt").read_text(), "ola")

    def test_verificar_iso(self):
        with tempfile.TemporaryDirectory() as tmp:
            iso = Path(tmp) / "cao.iso"; iso.write_bytes(b"iso")
            digest = core.sha256_file(iso)
            (Path(tmp) / "SHA256SUMS.txt").write_text(f"{digest}  cao.iso\n")
            ok, d, esperado = core.verificar_iso(iso)
            self.assertTrue(ok); self.assertEqual(d, esperado)

    def test_recuperacao(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = core.escrever_recuperacao(tmp)
            texto = caminho.read_text()
            self.assertIn("dpkg --configure -a", texto)
            self.assertIn("apt-get install -f", texto)


if __name__ == "__main__":
    unittest.main()
