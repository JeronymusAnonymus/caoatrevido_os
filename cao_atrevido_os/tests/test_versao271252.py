"""27.12.52: PixelCloud sincronizacao em segundo plano (opt-in)
+ integracao no site. Motor testado com backend falso em memoria
(mesmo formato pc-meta/pc-data do site); sem rede nem conta real.
"""
import importlib.util
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "os-image/config/rootfs-overlay"
BIN = OVERLAY / "usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(
        name.replace("-", "_"), loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"),
         mod.__dict__)
    return mod


class FakeBackend:
    """Cloud em memoria com o formato do site PixelCloud."""

    def __init__(self):
        self.metas = {}
        self.chunks = {}
        self.offline = False

    def _check(self):
        if self.offline:
            raise pc.OfflineError("sem rede (teste)")

    def list_metas(self):
        self._check()
        return [dict(m) for m in self.metas.values()]

    def get_chunk(self, file_id, index):
        self._check()
        return self.chunks[(file_id, index)]

    def put_chunk(self, file_id, index, data):
        self._check()
        self.chunks[(file_id, index)] = bytes(data)

    def put_meta(self, meta):
        self._check()
        self.metas[meta["id"]] = dict(meta)

    def delete_doc(self, doc_id):
        self._check()
        if doc_id.startswith("pc-meta-"):
            self.metas.pop(doc_id[8:], None)
        elif doc_id.startswith("pc-data-"):
            fid, _, idx = doc_id[8:].rpartition("-")
            self.chunks.pop((fid, int(idx)), None)

    def delete_file(self, file_id, chunks):
        for i in range(chunks):
            self.delete_doc("pc-data-%s-%d" % (file_id, i))
        self.delete_doc("pc-meta-" + file_id)

    def content(self, name):
        for meta in self.metas.values():
            if meta.get("name") == name:
                return b"".join(
                    self.chunks[(meta["id"], i)]
                    for i in range(meta["chunks"]))
        return None


pc = load("cao-pixelcloud")


class TestSync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.folder = pc.ensure_folder(self.home / "PixelCloud")
        self.backend = FakeBackend()
        self.state = {"enabled": True, "files": {}, "queue": []}

    def tearDown(self):
        self.tmp.cleanup()

    def sync(self):
        return pc.sync_once(self.folder, self.backend, self.state,
                            home=self.home)

    def test_envia_e_recebe_formato_do_site(self):
        (self.folder / "nota.txt").write_text("ola cloud")
        (self.folder / "Escola").mkdir()
        (self.folder / "Escola" / "trabalho.txt").write_text("tpc")
        resumo = self.sync()
        self.assertEqual(sorted(resumo["enviados"]),
                         ["Escola/trabalho.txt", "nota.txt"])
        meta = [m for m in self.backend.metas.values()
                if m["name"] == "nota.txt"][0]
        # Campos que o site le (compatibilidade real).
        for campo in ("kind", "name", "size", "type", "folder",
                      "chunks", "uploadedAt"):
            self.assertIn(campo, meta)
        self.assertEqual(meta["kind"], "pixelcloud-meta")
        self.assertEqual(self.backend.content("nota.txt"),
                         b"ola cloud")
        # Segunda passagem: nada muda, nada se envia outra vez.
        self.assertEqual(self.sync()["enviados"], [])
        # Ficheiro novo vindo do site (meta sem path/sha256).
        self.backend.metas["web1"] = {
            "id": "web1", "kind": "pixelcloud-meta",
            "name": "foto.txt", "size": 4, "type": "text/plain",
            "folder": "Fotos", "chunks": 1, "uploadedAt": 123}
        self.backend.chunks[("web1", 0)] = b"foto"
        resumo = self.sync()
        self.assertIn("Fotos/foto.txt", resumo["recebidos"])
        self.assertEqual(
            (self.folder / "Fotos" / "foto.txt").read_bytes(),
            b"foto")

    def test_alteracao_local_e_remota(self):
        (self.folder / "a.txt").write_text("v1")
        self.sync()
        (self.folder / "a.txt").write_text("v2 local")
        self.assertEqual(self.sync()["enviados"], ["a.txt"])
        self.assertEqual(self.backend.content("a.txt"), b"v2 local")
        # Alteracao na cloud (outro aparelho) desce.
        meta = list(self.backend.metas.values())[0]
        self.backend.chunks[(meta["id"], 0)] = b"v3 cloud"
        meta["size"] = 8
        meta["sha256"] = pc.sha256_bytes(b"v3 cloud")
        meta["uploadedAt"] += 1000
        self.assertEqual(self.sync()["recebidos"], ["a.txt"])
        self.assertEqual((self.folder / "a.txt").read_text(),
                         "v3 cloud")

    def test_conflito_guarda_os_dois(self):
        (self.folder / "doc.txt").write_text("base")
        self.sync()
        (self.folder / "doc.txt").write_text("versao local")
        meta = list(self.backend.metas.values())[0]
        self.backend.chunks[(meta["id"], 0)] = b"versao cloud"
        meta["size"] = 12
        meta["sha256"] = pc.sha256_bytes(b"versao cloud")
        meta["uploadedAt"] += 1000
        resumo = self.sync()
        self.assertEqual(len(resumo["conflitos"]), 1)
        copia = resumo["conflitos"][0]
        self.assertIn("(conflito ", copia)
        self.assertEqual((self.folder / "doc.txt").read_text(),
                         "versao cloud")
        self.assertEqual((self.folder / copia).read_text(),
                         "versao local")
        # A copia tambem subiu: nada se perdeu dos dois lados.
        self.assertEqual(self.backend.content(Path(copia).name),
                         b"versao local")

    def test_apagar_dos_dois_lados(self):
        (self.folder / "x.txt").write_text("x")
        (self.folder / "y.txt").write_text("y")
        self.sync()
        (self.folder / "x.txt").unlink()  # apagado localmente
        resumo = self.sync()
        self.assertIsNone(self.backend.content("x.txt"))
        self.assertIn("x.txt (cloud)", resumo["apagados"])
        # Apagado na cloud: local vai para o lixo recuperavel.
        meta = [m for m in self.backend.metas.values()
                if m["name"] == "y.txt"][0]
        self.backend.delete_file(meta["id"], meta["chunks"])
        resumo = self.sync()
        self.assertFalse((self.folder / "y.txt").exists())
        lixo = list((self.home / ".local" / "share" / "cao"
                     / "pixelcloud-lixo").rglob("y.txt"))
        self.assertEqual(len(lixo), 1)
        self.assertEqual(lixo[0].read_text(), "y")

    def test_offline_fila_e_limites(self):
        (self.folder / "grande.bin").write_bytes(
            b"x" * (6 * 1024 * 1024))
        (self.folder / "ok.txt").write_text("ok")
        resumo = self.sync()
        self.assertEqual(resumo["enviados"], ["ok.txt"])
        self.assertTrue(any("grande.bin" in i
                            for i in resumo["ignorados"]))
        self.backend.offline = True
        (self.folder / "ok.txt").write_text("mudou offline")
        with self.assertRaises(pc.OfflineError):
            self.sync()
        self.assertIn("ok.txt", self.state["queue"])
        self.backend.offline = False
        self.assertEqual(self.sync()["enviados"], ["ok.txt"])
        self.assertEqual(self.state["queue"], [])

    def test_sessao_sem_palavra_passe(self):
        def http_falso(url, payload=None, headers=None,
                       method=None, form=False):
            self.assertEqual(payload["password"], "segredo-123456")
            return {"localId": "uid1", "email": payload["email"],
                    "refreshToken": "refresh-abc",
                    "idToken": "id-xyz"}
        sessao = pc.sign_in("a@b.pt", "segredo-123456",
                            http=http_falso)
        self.assertNotIn("segredo", json.dumps(sessao))
        caminho = pc.save_session(sessao, self.home)
        self.assertEqual(stat.S_IMODE(caminho.stat().st_mode), 0o600)
        self.assertEqual(pc.load_session(self.home)["uid"], "uid1")
        self.assertTrue(pc.clear_session(self.home))
        self.assertIsNone(pc.load_session(self.home))

    def test_estado_opt_in_honesto(self):
        texto = pc.estado_text(self.folder, home=self.home)
        self.assertIn("nao ha sincronizacao em segundo plano", texto)
        self.assertIn("cao-pixelcloud ligar", texto)
        estado = pc.load_state(self.home)
        estado["enabled"] = True
        pc.save_state(estado, self.home)
        pc.save_session({"uid": "u", "email": "a@b.pt",
                         "refreshToken": "r"}, self.home)
        texto = pc.estado_text(self.folder, home=self.home)
        self.assertIn("LIGADA", texto)
        self.assertIn("a@b.pt", texto)

    def test_daemon_desligado_nao_faz_nada(self):
        # Sem opt-in o daemon sai logo (nao sincroniza escondido).
        self.assertEqual(pc.daemon(folder=self.folder,
                                   home=self.home, max_passes=1), 0)
        estado = pc.load_state(self.home)
        estado["enabled"] = True
        pc.save_state(estado, self.home)
        (self.folder / "d.txt").write_text("daemon")
        self.assertEqual(
            pc.daemon(folder=self.folder, home=self.home,
                      backend=self.backend, max_passes=1,
                      sleep=lambda s: None), 0)
        self.assertEqual(self.backend.content("d.txt"), b"daemon")

    def test_servico_e_update(self):
        unit = (OVERLAY / "usr/lib/systemd/user"
                / "cao-pixelcloud-sync.service").read_text()
        self.assertIn("ExecStart=/usr/local/bin/cao-pixelcloud daemon",
                      unit)
        self.assertIn("WantedBy=default.target", unit)
        update = (BIN / "cao-update").read_text()
        self.assertIn(
            "usr/lib/systemd/user/cao-pixelcloud-sync.service",
            update)
        # Ligar escreve a unit do utilizador (sem systemd aqui,
        # cai para autostart XDG - ambos sao opt-in).
        como = pc.enable_service(self.home)
        self.assertTrue((self.home / ".config" / "systemd" / "user"
                         / "cao-pixelcloud-sync.service").exists())
        self.assertTrue(como)


class TestVersaoESite(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]),
                         ("27.12.52", 121))
        for needle in ("PixelCloud", "segundo plano", "conflito",
                       "27.12.45"):
            self.assertIn(needle, v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"],
                         {"versao": "27.12.52", "build": 121})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.52")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.51")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.52"',
                          (ROOT / rel).read_text())
        self.assertIn("27.12.52 · build 121",
                      (ROOT / "site/descarregar.html").read_text())

    def test_site_ecossistema_pixelcloud(self):
        for rel in ("site/index.html", "site/conta.html"):
            html = (ROOT / rel).read_text()
            self.assertIn("https://mcai14.github.io/PixelCloud/",
                          html, rel)
            self.assertIn("PixelCloud", html, rel)
        index = (ROOT / "site/index.html").read_text()
        self.assertIn("segundo plano", index)


if __name__ == "__main__":
    unittest.main()
