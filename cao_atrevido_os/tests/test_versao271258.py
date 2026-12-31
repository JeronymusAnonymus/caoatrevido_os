"""27.12.58: PixelCloud web ativa em https://pixcloud.netlify.app.

O endereco antigo (GitHub Pages mcai14.github.io/PixelCloud, 404)
sai de todas as superficies publicas e do OS; o botao Abrir a
PixelCloud aparece na pagina inicial, na conta e no cartao da
Gestao de conta (site + app), e cao-pixelcloud abre o site certo
por defeito. Sem rede nem conta real.
"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "os-image/config/rootfs-overlay"
BIN = OVERLAY / "usr/local/bin"
URL = "https://pixcloud.netlify.app"
OLD = "mcai14.github.io/PixelCloud"


def load(name):
    spec = importlib.util.spec_from_loader(
        name.replace("-", "_"), loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"),
         mod.__dict__)
    return mod


class Test271258(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]),
                         ("27.12.58", 127))
        self.assertIn(URL, v["description"])
        self.assertIn(URL, v["description_en"])
        self.assertIn("SW v44", v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"],
                         {"versao": "27.12.58", "build": 127})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.58")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.57")
        self.assertIn(URL, u["atualizacoes"][0]["descricao"])
        self.assertIn(URL, u["atualizacoes"][0]["descricao_en"])
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.58"',
                          (ROOT / rel).read_text(), rel)
        sw = (ROOT / "site/app/sw.js").read_text()
        self.assertIn('CACHE_NAME = "cao-app-v44"', sw)

    def test_link_certo_nas_superficies_publicas(self):
        for rel in ("site/index.html", "site/conta.html"):
            html = (ROOT / rel).read_text()
            self.assertIn(f'href="{URL}"', html, rel)
            self.assertIn("Abrir a PixelCloud", html, rel)
            self.assertNotIn(OLD, html, rel)
            self.assertNotIn("ainda não está ativa", html, rel)
            self.assertNotIn("PixelCloud web em breve", html, rel)
        for rel in ("site/conta.html", "site/app/index.html"):
            html = (ROOT / rel).read_text()
            self.assertIn(f'data-cloud="{URL}"', html, rel)
            self.assertNotIn(OLD, html, rel)
        lang = (ROOT / "site/lang.js").read_text()
        self.assertNotIn("eco_cloud_inactive", lang)
        self.assertNotIn("ainda não está ativa", lang)
        self.assertNotIn("not active yet", lang)
        # O botao da conta traduz PT/EN pela chave existente.
        self.assertEqual(lang.count("eco_cloud_button:"), 2)

    def test_cartao_gestao_conta_com_botao(self):
        module = (ROOT / "site/conta-gestao.js").read_text()
        self.assertIn('cloud: "mesma-conta"', module)
        self.assertNotIn("mesma-conta-web-inativa", module)
        self.assertNotIn("cloud_web_inactive", module)
        self.assertIn("está ativa", module)
        self.assertIn("is live", module)
        self.assertIn("ctx.urls.cloud", module)
        # Enderecos chegam por data-*; o modulo nao tem URLs.
        self.assertNotIn("https://", module)

    def test_novidades_ecossistema(self):
        news = json.loads(
            (ROOT / "site/ecosystem-news.json").read_text())
        item = [i for i in news["items"]
                if i["product"] == "pixelcloud"]
        self.assertEqual(len(item), 1)
        self.assertEqual(item[0]["url"], URL)
        self.assertIn("pixcloud.netlify.app", item[0]["body_pt"])
        self.assertIn("pixcloud.netlify.app", item[0]["body_en"])
        self.assertNotIn("pendente", item[0]["body_pt"])
        self.assertNotIn("pending", item[0]["body_en"])
        # A app so mostra links de anfitrioes permitidos.
        app_js = (ROOT / "site/app/ecosystem-news.js").read_text()
        self.assertIn('"pixcloud.netlify.app"', app_js)

    def test_os_abre_site_certo(self):
        pc = load("cao-pixelcloud")
        self.assertEqual(pc.DEFAULT_URL, URL)
        self.assertEqual(
            pc.pixelcloud_url(env={}, home="/nada"), URL)
        # Override explicito continua a mandar.
        self.assertEqual(
            pc.pixelcloud_url(
                env={"CAO_PIXELCLOUD_URL": "https://exemplo.pt/"},
                home="/nada"), "https://exemplo.pt/")
        src = (BIN / "cao-pixelcloud").read_text()
        self.assertNotIn(OLD, src)
        desktop = (OVERLAY / "usr/share/applications/"
                   "cao-pixelcloud.desktop").read_text()
        self.assertIn("StartupWMClass=pixcloud.netlify.app",
                      desktop)
        self.assertNotIn("mcai14.github.io", desktop)


if __name__ == "__main__":
    unittest.main()
