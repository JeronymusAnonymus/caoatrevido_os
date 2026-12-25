import importlib.util, json, os, pathlib, subprocess, tempfile, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin"

def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod

def fake_bin(td, uid=None):
    """apt-get/flatpak falsos que registam os argumentos."""
    b = pathlib.Path(td) / "bin"; b.mkdir()
    log = pathlib.Path(td) / "log"
    for c in ("apt-get", "flatpak"):
        f = b / c
        f.write_text(f'#!/bin/sh\necho "{c} $@" >> {log}\nexit 0\n')
        f.chmod(0o755)
    if uid is not None:
        f = b / "id"
        f.write_text(f'#!/bin/sh\nif [ "$1" = "-u" ]; then echo {uid}; '
                     f'else echo uid={uid}; fi\n')
        f.chmod(0o755)
    return b, log

def correr_loja(td, args, uid=None):
    b, log = fake_bin(td, uid)
    env = dict(os.environ, HOME=str(pathlib.Path(td) / "home"),
               PATH=f"{b}:/usr/bin:/bin",
               CAO_LOJA_LOCK=str(pathlib.Path(td) / "loja.lock"))
    pathlib.Path(env["HOME"]).mkdir(exist_ok=True)
    env.pop("SUDO_USER", None)
    r = subprocess.run(["sh", str(BIN / "cao-loja")] + args,
                       capture_output=True, text=True, env=env)
    linhas = log.read_text().splitlines() if log.exists() else []
    return r, linhas

class T(unittest.TestCase):
    def test_discord_adiciona_flathub_e_instala_sem_apt(self):
        # Utilizador normal: remoto --user ANTES do install, e o
        # apt nem é tocado (era o lock que prendia tudo).
        with tempfile.TemporaryDirectory() as td:
            r, linhas = correr_loja(td, ["discord"], uid=1000)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(linhas[0],
                "flatpak remote-add --user --if-not-exists flathub "
                "https://dl.flathub.org/repo/flathub.flatpakrepo")
            self.assertEqual(linhas[1],
                "flatpak install --user -y flathub "
                "com.discordapp.Discord")
            self.assertFalse(any(l.startswith("apt-get")
                                 for l in linhas))

    def test_flatpak_existente_nao_toca_no_apt(self):
        with tempfile.TemporaryDirectory() as td:
            r, linhas = correr_loja(td, ["flatpak"], uid=1000)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(linhas), 1)
            self.assertIn("remote-add --user", linhas[0])

    def test_uma_so_instalacao_de_cada_vez(self):
        # Trava ocupada (outra instalação a decorrer): recusa com
        # mensagem clara e NÃO lança outro apt-get à espera do lock.
        import fcntl
        with tempfile.TemporaryDirectory() as td:
            lock = pathlib.Path(td) / "loja.lock"
            with open(lock, "w") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                r, linhas = correr_loja(td, ["instalar", "vlc"])
            self.assertEqual(r.returncode, 3)
            self.assertIn("Já há uma instalação", r.stderr)
            self.assertEqual(linhas, [])

    def test_apt_com_espera_limitada_e_sem_perguntas(self):
        s = (BIN / "cao-loja").read_text()
        self.assertIn("DPkg::Lock::Timeout=180", s)
        self.assertIn("--force-confold", s)
        self.assertIn("NEEDRESTART_MODE=a", s)
        self.assertIn("listas_frescas", s)  # sem update sempre
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('estado_loja["ocupada"]', shell)
        self.assertIn('"discord", "Discord', shell)
        self.assertIn('["cao-loja", "discord"]', shell)

    def test_loja_real_discord_flathub(self):
        m = load("cao-loja-real")
        self.assertEqual(m.comando("instalar", "discord"),
                         ["cao-loja", "discord"])
        self.assertNotIn("discord", m.CATALOGO)  # já não é web
        cmd = m.comando("instalar", "vlc")
        self.assertIn("DPkg::Lock::Timeout=180", " ".join(cmd))

    def test_update_garante_flatpak_e_flathub(self):
        m = load("cao-update")
        self.assertIn("flatpak", m.REMOTE_PACKAGES)
        chamadas = []
        class P: returncode = 0
        avisos = m.ensure_flathub(
            runner=lambda c: chamadas.append(c) or P(),
            which=lambda n: "/usr/bin/flatpak")
        self.assertEqual(avisos, [])
        self.assertEqual(chamadas[0][:3],
                         ["flatpak", "remote-add", "--if-not-exists"])
        self.assertIn("flathub", chamadas[0])
        # sem flatpak: nenhum comando, nenhum aviso inventado
        self.assertEqual(m.ensure_flathub(which=lambda n: None), [])

    def test_versao(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 108)  # 27.12.40+ por cima
        self.assertTrue(any("Discord" in u["descricao"] for u in json.loads((R / "site/updates.json").read_text())["atualizacoes"]))
        d = json.loads((R / "site/updates.json").read_text())
        self.assertGreaterEqual(d["atual"]["build"], 108)
        self.assertTrue(any(u["versao"] == "27.12.39" for u in d["atualizacoes"]))
        for f in ("site/atualizacoes.html",
                  "os-image/config/rootfs-overlay/usr/share/cao/"
                  "atualizacoes.html"):
            self.assertIn('id="versao-27.12.39"', (R / f).read_text())

if __name__ == "__main__":
    unittest.main()
