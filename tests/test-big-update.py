#!/usr/bin/env python3
"""Big Update 27.12.73: jogo/PvP, janelas, instalador sem live."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name):
    loader = importlib.machinery.SourceFileLoader(
        name.replace("-", "_"), str(BIN / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


shell = load("cao-shell")
# Screensaver/toasts bloqueados em jogo/fullscreen/video/manual.
assert shell.game_block_reason(
    [{"title": "Minecraft 1.16.5", "cls": "java", "active": True,
      "hidden": False}], {"enabled": False, "auto": True})
assert shell.game_block_reason(
    [{"title": "YouTube", "cls": "chromium", "active": True,
      "hidden": False, "fullscreen": True}],
    {"enabled": False, "auto": True})
assert shell.game_block_reason(
    [{"title": "Notas", "cls": "cao", "active": True,
      "hidden": False, "fullscreen": True}],
    {"enabled": False, "auto": True})
assert shell.game_block_reason([], {"enabled": True, "auto": False})
assert shell.game_block_reason(
    [{"title": "Notas", "cls": "cao", "active": True,
      "hidden": False}], {"enabled": False, "auto": True}) is None
assert shell.game_block_reason(
    [{"title": "Minecraft", "cls": "java", "active": True,
      "hidden": True}], {"enabled": False, "auto": True}) is None
src = (BIN / "cao-shell").read_text()
for needle in ("_NET_WM_STATE_FULLSCREEN", "game_block_reason",
               "Mod4-g", "Shift-Print", "Control-Print",
               "bottom_right_corner", "top-left", "shadow",
               "spot_w", "cc_w"):
    assert needle in src, needle

# cao-jogo / diagnostico / busca / clipboard fixar+procurar.
with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, CAO_JOGO_CFG=f"{tmp}/jogo.json",
               CAO_CLIPBOARD_FILE=f"{tmp}/clip.json", HOME=tmp)
    out = subprocess.run(["python3", str(BIN / "cao-jogo"), "ligar"],
                         capture_output=True, text=True, env=env)
    assert "ligado" in out.stdout
    out = subprocess.run(["python3", str(BIN / "cao-jogo"), "estado", "--json"],
                         capture_output=True, text=True, env=env)
    assert json.loads(out.stdout)["enabled"] is True
    out = subprocess.run(["python3", str(BIN / "cao-diagnostico"), "--json"],
                         capture_output=True, text=True, env=env)
    report = json.loads(out.stdout)
    assert report["disk_free_gb"] > 0 and report["suggestions"]
    pathlib.Path(tmp, "relatorio-escola.txt").write_text("x")
    out = subprocess.run(
        ["python3", str(BIN / "cao-busca"), "relatorio", "--json", tmp],
        capture_output=True, text=True, env=env)
    assert any(i["kind"] == "ficheiro"
               for i in json.loads(out.stdout))
    out = subprocess.run(
        ["python3", str(BIN / "cao-busca"), "definicoes", "--json", tmp],
        capture_output=True, text=True, env=env)
    assert any(i["kind"] == "definicoes"
               for i in json.loads(out.stdout))
    for cmd in (["adicionar", "ola mundo"], ["adicionar", "outro"],
                ["fixar", "2"], ["procurar", "ola"]):
        out = subprocess.run(["python3", str(BIN / "cao-clipboard"), *cmd],
                             capture_output=True, text=True, env=env)
        assert out.returncode == 0, out.stdout + out.stderr
    assert "ola mundo" in out.stdout
    entries = json.loads(pathlib.Path(tmp, "clip.json").read_text())
    assert entries[0]["text"] == "ola mundo" and entries[0]["pinned"]

# Instalador: uma janela escura, sem sessao live.
gui = (BIN / "cao-instalar-gui").read_text()
for needle in ('"lang"', '"keyboard"', '"account"', '"network"',
               '"privacy"', '"install"', "CAO_INSTALL_NAME",
               "pty.openpty", 'BG = "#0b1220"'):
    assert needle in gui, needle
xinit = (ROOT / "os-image/config/rootfs-overlay/home/cao/.xinitrc"
         ).read_text()
assert "cao-instalar-gui" in xinit and "boot=live" in xinit
grub = (ROOT / "os-image/config/grub.cfg").read_text()
assert "Instalar o C_A OS" in grub and "persistence" not in grub
installer = (BIN / "cao-instalar").read_text()
assert "CAO_INSTALL_STATS" in installer

# Versao Big Update PT/EN documentada + trigger ISO.
version = json.loads((ROOT / "os-image/VERSION.json").read_text())
assert version["version"] == "27.12.73" and version["build"] == 142
assert "Big Update" in version["description"]
assert "Big Update" in version["description_en"]
updates = json.loads((ROOT / "site/updates.json").read_text())
assert updates["atual"] == {"versao": "27.12.73", "build": 142}
assert "Big Update" in updates["atualizacoes"][0]["titulo"]
assert "27.12.73" in (ROOT / "iso/trigger.txt").read_text()
print("test-big-update OK")
