"""Nucleo do C_A Tools (Windows/macOS/Linux) - tipo 3uTools para o C_A OS.

Sem interface grafica: logica testavel. Ferramentas:
- pedido de update limpo (cao-tools-pedido.json, compativel com o
  `cao-tools aplicar` dentro do C_A OS)
- chave USB de inicio de sessao (.cao-usb-key, compativel com o shell:
  segredo aleatorio na pen, no OS fica so o SHA-256)
- backup/restaurar pasta (tar.gz, restauracao segura sem path traversal)
- verificar ISO (SHA-256 contra SHA256SUMS.txt)
- informacao de discos (so leitura)
- script de recuperacao (destravar updater/dpkg) para gravar numa pen

Seguranca: escrever numa pen apaga-a. Este modulo nao escreve em
discos fisicos sozinho - a GUI pede confirmacao escrita e recusa o
disco do sistema. Nunca formata particoes Windows (NTFS) nem Mac
(APFS) automaticamente.
"""
import hashlib
import json
import os
import platform
import secrets
import shutil
import subprocess
import tarfile
import time
import urllib.request
from pathlib import Path

CONFIG_NAME = "cao-tools-pedido.json"
BACKUP_NAME = "cao-tools-backup.tar.gz"
USB_KEY_NAME = ".cao-usb-key"
VERSION = "1.0"
ISO_ACTIONS_URL = ("https://github.com/JeronymusAnonymus/caoatrevido_os/"
                   "actions/workflows/iso.yml")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verificar_iso(iso, sums=None):
    """(ok, digest, esperado|None). Sem SHA256SUMS, ok=True mas
    esperado=None (nao verificado contra fonte - dizer isso ao user)."""
    digest = sha256_file(iso)
    esperado = None
    candidatos = [sums] if sums else [str(Path(iso).parent / "SHA256SUMS.txt")]
    for cand in candidatos:
        if cand and Path(cand).exists():
            for linha in Path(cand).read_text(errors="replace").splitlines():
                partes = linha.split()
                if len(partes) >= 2 and Path(iso).name in partes[1]:
                    esperado = partes[0].lower()
    return (esperado is None or esperado == digest), digest, esperado


def validar_pedido(p):
    if p.get("modo") not in ("preservar", "limpo"):
        raise ValueError("modo tem de ser preservar ou limpo")
    if not str(p.get("versao", "")).strip():
        raise ValueError("versao em falta")
    return {"versao": str(p["versao"]).strip(), "modo": p["modo"],
            "backup": bool(p.get("backup", True)),
            "criado": p.get("criado") or time.strftime("%Y-%m-%dT%H:%M:%S")}


def escrever_pedido(destino_dir, versao, modo="preservar", backup=True):
    pedido = validar_pedido({"versao": versao, "modo": modo, "backup": backup})
    destino = Path(destino_dir) / CONFIG_NAME
    destino.write_text(json.dumps(pedido, ensure_ascii=False, indent=2))
    return destino, pedido


def criar_chave_usb(destino_dir):
    """Cria .cao-usb-key na pen. Devolve (caminho, sha256_do_segredo).

    O segredo nunca sai da pen; o hash e o que o C_A OS guarda em
    ~/.config/cao-shell.json (usb_key_hash). Quem tiver a pen entra -
    guarda-a bem. PIN/palavra-passe continuam como alternativa.
    """
    destino = Path(destino_dir)
    if not destino.is_dir():
        raise ValueError(f"Pasta nao encontrada: {destino}")
    secret = secrets.token_urlsafe(32)
    key_file = destino / USB_KEY_NAME
    key_file.write_text(secret)
    try:
        key_file.chmod(0o600)
    except OSError:
        pass  # FAT32/exFAT nao tem permissoes Unix
    digest = hashlib.sha256(secret.encode()).hexdigest()
    # Cartao de registo SEM o segredo: so o hash + instrucoes.
    cartao = destino / "cao-chave-usb-registo.txt"
    cartao.write_text(
        "Chave USB de inicio de sessao do C_A OS\n"
        "======================================\n\n"
        "Quem tiver esta pen entra no C_A OS. Guarda-a bem.\n"
        "PIN/palavra-passe continuam como alternativa.\n\n"
        "Para registar no C_A OS (forma simples):\n"
        "  Definicoes > Contas > Chave USB > Registar/substituir\n"
        "  (o OS gera um segredo novo e substitui este ficheiro)\n\n"
        "Para usar ESTA chave tal como esta, no C_A OS poe em\n"
        "~/.config/cao-shell.json:\n"
        f'  "usb_key_hash": "{digest}",\n'
        '  "login_screen": true\n\n'
        f"SHA-256 do segredo: {digest}\n")
    return key_file, digest


def fazer_backup(origem, destino_tar):
    origem = Path(origem)
    if not origem.exists():
        raise ValueError(f"Origem nao encontrada: {origem}")
    with tarfile.open(destino_tar, "w:gz") as tar:
        tar.add(origem, arcname=origem.name or "backup")
    return Path(destino_tar)


def restaurar_backup(tar_path, destino_dir):
    destino = Path(destino_dir)
    destino.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path) as tar:
        membros = []
        for m in tar.getmembers():
            nome = m.name.replace("\\", "/")
            if nome.startswith("/") or ".." in nome.split("/"):
                continue  # nunca escrever fora do destino
            membros.append(m)
        tar.extractall(destino, members=membros)
    return destino


def script_recuperacao():
    """Script para destravar um C_A OS com dpkg/updater interrompido."""
    return (
        "#!/bin/bash\n"
        "# Recuperacao C_A OS - destravar updater/dpkg interrompido.\n"
        "# Arranca o C_A OS, abre terminal (Ctrl+Alt+F3 se preciso) e:\n"
        "#   bash cao-recuperacao.sh\n"
        "set -x\n"
        "sudo dpkg --configure -a\n"
        "sudo apt-get install -f -y\n"
        "sudo dpkg --configure -a\n"
        "echo 'Pronto. Abre Definicoes > Updater outra vez.'\n")


def escrever_recuperacao(destino_dir):
    destino = Path(destino_dir) / "cao-recuperacao.sh"
    destino.write_text(script_recuperacao())
    try:
        destino.chmod(0o755)
    except OSError:
        pass
    return destino


def info_discos():
    """Lista de discos (so leitura), texto por plataforma."""
    sistema = platform.system()
    try:
        if sistema == "Windows":
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "Get-Disk | Format-Table Number,FriendlyName,"
                 "Size,BusType,IsSystem -AutoSize | Out-String"],
                text=True, timeout=30)
        elif sistema == "Darwin":
            out = subprocess.check_output(
                ["diskutil", "list"], text=True, timeout=30)
        else:
            out = subprocess.check_output(
                ["lsblk", "-o", "NAME,SIZE,TYPE,RM,MOUNTPOINT,MODEL"],
                text=True, timeout=30)
    except Exception as exc:
        return f"Nao consegui listar discos: {exc}"
    return out.strip() or "(sem discos listados)"


def disco_sistema_windows():
    """Numero do disco do Windows (para recusar), ou None."""
    if platform.system() != "Windows":
        return None
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Partition -DriveLetter $env:SystemDrive[0]).DiskNumber"],
            text=True, timeout=30).strip()
        return int(out)
    except Exception:
        return None


def descarregar(url, destino, progresso=None):
    """Download simples com progresso opcional (bytes, total|None)."""
    req = urllib.request.Request(url, headers={"User-Agent": "C_A-Tools"})
    with urllib.request.urlopen(req) as resp, open(destino, "wb") as fh:
        total = resp.headers.get("Content-Length")
        total = int(total) if total else None
        feito = 0
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            fh.write(chunk)
            feito += len(chunk)
            if progresso:
                progresso(feito, total)
    return Path(destino)


def espaco_livre(path):
    return shutil.disk_usage(path).free


def comando_gravar_pen(iso, disco):
    """Comando sugerido (macOS/Linux) para gravar a ISO na pen.

    Windows escreve via GUI (PhysicalDrive, admin). Nunca apontar
    para o disco do sistema - a GUI confirma antes.
    """
    if platform.system() == "Darwin":
        return (f"diskutil unmountDisk {disco} && "
                f"sudo dd if={iso} of={disco} bs=4m && diskutil eject {disco}")
    return f"sudo dd if={iso} of={disco} bs=4M status=progress conv=fsync"
