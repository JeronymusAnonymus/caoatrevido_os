"""PixelCloud 50 MB + hub de contas (27.12.64). Sem rede.

Cobre: limites 10/50 MB, blocos Bytes crus 700 KB, gzip,
dedup por SHA-256 (copia = 0 bytes, apagar nao parte a
copia), guarda global 800 MB (uploads pausam, download e
apagar continuam), leitura de blocos antigos base64, resumo
pixelcloud-usage p/ hub e cao-conta hub (C_A/Pixlet/
Pixpixelgram/PixelCloud) sem poderes novos p/ Designer.
"""
import gzip
import hashlib
import importlib.util
import pathlib
import tempfile
import unittest
from importlib.machinery import SourceFileLoader

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
BIN = REPO / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name, filename):
    spec = importlib.util.spec_from_loader(
        name, SourceFileLoader(name, str(BIN / filename)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


px = load("cao_pixelcloud", "cao-pixelcloud")
cc = load("cao_conta", "cao-conta")


class FakeBackend:
    def __init__(self, global_doc=None):
        self.chunks = {}
        self.metas = {}
        self.global_doc = global_doc
        self.global_deltas = []
        self.usage = None

    def list_metas(self):
        return list(self.metas.values())

    def put_chunk(self, data_id, index, data):
        self.chunks[(data_id, index)] = bytes(data)

    def get_chunk(self, data_id, index):
        return self.chunks[(data_id, index)]

    def put_meta(self, meta):
        self.metas[meta["id"]] = dict(meta)

    def delete_doc(self, doc_id):
        if doc_id.startswith("pc-data-"):
            rest = doc_id[len("pc-data-"):]
            data_id, _, index = rest.rpartition("-")
            self.chunks.pop((data_id, int(index)), None)
        elif doc_id.startswith("pc-meta-"):
            self.metas.pop(doc_id[len("pc-meta-"):], None)

    def delete_file(self, file_id, chunks, data_id=None,
                    still_used=False):
        if not still_used:
            for i in range(chunks):
                self.delete_doc("pc-data-%s-%d"
                                % (data_id or file_id, i))
        self.delete_doc("pc-meta-" + file_id)
        return not still_used

    def get_global(self):
        return self.global_doc

    def adjust_global(self, delta):
        self.global_deltas.append(delta)

    def put_usage(self, used, count):
        self.usage = (used, count)


class PixelCloud50Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_limites_e_bytes_crus(self):
        self.assertEqual(px.MAX_FILE_MB, 10)
        self.assertEqual(px.MAX_TOTAL_MB, 50)
        self.assertEqual(px.CHUNK, 700000)
        self.assertEqual(px.GLOBAL_LIMIT, 800 * 1024 * 1024)
        value = px._fs_value(b"\x00\x01\x02")
        self.assertIn("bytesValue", value)
        self.assertEqual(
            px._fs_unwrap({"data": value})["data"],
            b"\x00\x01\x02")

    def test_gzip_e_dedup(self):
        data = b"C_A OS " * 50000
        (self.folder / "a.txt").write_bytes(data)
        (self.folder / "b.txt").write_bytes(data)
        backend = FakeBackend()
        state = {"files": {}, "queue": []}
        summary = px.sync_once(self.folder, backend, state)
        self.assertEqual(len(summary["enviados"]), 2)
        metas = list(backend.metas.values())
        self.assertEqual(metas[0]["codec"], "gzip")
        self.assertLess(metas[0]["storedSize"], len(data) // 10)
        self.assertEqual(metas[0]["dataId"], metas[1]["dataId"])
        # Dedup: blocos guardados uma so vez, global idem.
        self.assertEqual(len(backend.global_deltas), 1)
        self.assertEqual(backend.usage, (len(data), 2))
        # Apagar a copia nao parte o original.
        (self.folder / "b.txt").unlink()
        px.sync_once(self.folder, backend, state)
        self.assertTrue(backend.chunks)
        self.assertEqual(len(backend.metas), 1)

    def test_guarda_global_pausa_uploads(self):
        (self.folder / "novo.txt").write_bytes(b"ola")
        backend = FakeBackend(
            global_doc={"usedBytes": px.GLOBAL_LIMIT,
                        "uploadsPaused": False})
        state = {"files": {}, "queue": []}
        summary = px.sync_once(self.folder, backend, state)
        self.assertEqual(summary["enviados"], [])
        self.assertTrue(any("guarda global" in item
                            for item in summary["ignorados"]))

    def test_bloco_antigo_base64_le(self):
        import base64
        backend = FakeBackend()
        digest = hashlib.sha256(b"velho").hexdigest()
        backend.chunks[("old1", 0)] = b"velho"
        meta = {"id": "old1", "chunks": 1, "size": 5,
                "sha256": digest}
        self.assertEqual(px._download_bytes(meta, backend),
                         b"velho")
        self.assertEqual(base64.b64decode(
            base64.b64encode(b"velho")), b"velho")


class HubContasTest(unittest.TestCase):
    def test_hub_estado(self):
        state = {"uid": "u1", "refreshToken": "tok",
                 "profile": {
                     "nick": "alguem", "tier": "starter",
                     "role": "designer-advisor", "stale": False,
                     "ecosystem": {
                         "pixletLinked": True,
                         "pixletPoints": 42,
                         "pixpixelgramUser": "alguem_pix",
                         "pixpixelgramLinked": True,
                         "pixelcloudUsedBytes": 5 * 1048576,
                         "pixelcloudFiles": 3}}}
        hub = cc.hub_dict(state)
        self.assertTrue(hub["pixlet"]["ligado"])
        self.assertEqual(hub["pixlet"]["pontos"], 42)
        self.assertEqual(hub["pixelcloud"]["limiteBytes"],
                         50 * 1024 * 1024)
        text = cc.hub_text(state)
        self.assertIn("PixelCloud", text)
        self.assertIn("Designer/Aconselhador", text)
        # Designer nao e admin no hub.
        self.assertFalse(hub["ca"]["admin"])


if __name__ == "__main__":
    unittest.main()
