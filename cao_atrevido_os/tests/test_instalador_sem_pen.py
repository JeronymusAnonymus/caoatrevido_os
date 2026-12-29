"""Instalador sem pen (prototipo): gates de seguranca do programa
Windows e do modo cao.sempen=1 no cao-instalar.

O PowerShell nao corre aqui (sem Windows), por isso estes testes
prendem as regras duras no codigo: se alguem remover uma protecao,
o teste falha. A prova de arranque/instalacao e em VM (QEMU/OVMF).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PS1 = (ROOT / "instalador-sem-pen/Instalar-CA-OS.ps1").read_text()
INST = (ROOT / "os-image/config/rootfs-overlay/usr/local/bin/cao-instalar").read_text()


class TestProgramaWindows(unittest.TestCase):
    def test_bitlocker_recusa(self):
        self.assertIn("BitLocker", PS1)
        self.assertIn("RECUSO", PS1)
        # Nunca suspender/desencriptar BitLocker por tras do utilizador.
        self.assertNotIn("Suspend-BitLocker", PS1)
        self.assertNotIn("Disable-BitLocker", PS1)
        self.assertNotIn("manage-bde -off", PS1)
        self.assertNotIn("manage-bde -protectors -disable", PS1)

    def test_hash_antes_de_encolher(self):
        self.assertLess(PS1.index("Get-IsoVerificada"), PS1.index("Resize-Partition -DriveLetter C -Size $novoC"))
        self.assertIn("SHA256SUMS", PS1)
        self.assertIn("Get-FileHash", PS1)

    def test_so_bootsequence_uma_vez(self):
        self.assertIn("bootsequence", PS1)
        # Nunca mudar a ordem/defeito de arranque.
        self.assertNotIn("/set {fwbootmgr} bootorder", PS1)
        self.assertNotIn("displayorder", PS1)
        self.assertNotIn("/default", PS1)

    def test_formatar_so_staging_nova(self):
        formatos = re.findall(r"Format-Volume[^\n]*", PS1)
        self.assertEqual(len(formatos), 1)
        self.assertIn("CAO-INSTALL", formatos[0])
        self.assertIn("UniqueId", PS1)

    def test_desfazer_so_registado_e_verificado(self):
        self.assertIn("estado.json", PS1)
        self.assertIn("rotulo -ne 'CAO-INSTALL'", PS1)
        self.assertIn("NAO apago", PS1)
        # Remove-Partition so uma vez, no Desfazer, por numero registado.
        self.assertEqual(PS1.count("Remove-Partition"), 2)  # staging + raiz vazia
        self.assertIn("bcdedit /export", PS1)

    def test_esp_nunca_sobrescreve(self):
        self.assertIn("Nao sobrescrevo", PS1)
        self.assertIn(r"\EFI\C_AOS\shimx64.efi", PS1)
        self.assertIn("mountvol", PS1)

    def test_preflight_completo(self):
        for termo in ("Uefi", "GPT", "WinRE", "Bateria", "ReinicioPendente",
                      "CEncolhivelGiB", "ESP"):
            self.assertIn(termo, PS1)


class TestCaoInstalarSemPen(unittest.TestCase):
    def test_dois_sinais_obrigatorios(self):
        self.assertIn("cao.sempen=1", INST)
        self.assertIn("live-media=/dev/disk/by-label/CAO-INSTALL", PS1)
        self.assertIn('"CAO-INSTALL"', INST)
        self.assertIn("SEM_PEN=1", INST)

    def test_so_modo_lado_no_mesmo_disco(self):
        self.assertIn('rootUniqueId', INST)
        self.assertIn('PARTUUID', INST)
        self.assertIn('.strip("{}")', INST)  # UniqueId Windows vem com chavetas
        self.assertIn("WINDOWS_EFI", INST)
        self.assertIn("EXISTING_ESP", INST)

    def test_recusa_antiga_intacta_sem_sinais(self):
        self.assertIn('"$SEM_PEN" != "1"', INST)
        self.assertIn("pen/ISO live). Recuso.", INST)


if __name__ == "__main__":
    unittest.main()
