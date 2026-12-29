import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"


class Test271251(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]),
                         ("27.12.52", 121))
        for needle in ("Loja", "categorias", "Ecossistema",
                       "null", "27.12.45"):
            self.assertIn(needle, v["description"])
        u = json.loads((SITE / "updates.json").read_text())
        self.assertEqual(u["atual"],
                         {"versao": "27.12.52", "build": 121})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.52")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.51")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.51"',
                          (ROOT / rel).read_text())
        self.assertIn("27.12.52 · build 121",
                      (SITE / "descarregar.html").read_text())

    def test_ligar_contas_sem_null_recusado(self):
        # As regras recusam minecraftName/premiumUntil a null
        # (validLinkedAccount: se o campo existe, tem de ser
        # string valida / int). O linkAccount omite os campos
        # opcionais vazios em vez de os enviar como null.
        rules = (SITE / "firestore.rules").read_text()
        self.assertIn("function validLinkedAccount()", rules)
        self.assertIn("data.minecraftName is string", rules)
        self.assertIn("data.premiumUntil is int", rules)
        app_js = (SITE / "app.js").read_text()
        link = app_js[app_js.index("async function linkAccount"):]
        link = link[:link.index("async function unlinkAccount")]
        self.assertIn("uscFields", link)
        self.assertIn("pixletFields", link)
        self.assertIn("isValidMinecraftName(minecraftName)", link)
        self.assertIn("Math.trunc", link)
        # Nunca escrever os opcionais crus (podiam ser null).
        self.assertNotIn("minecraftName,\n", link)
        self.assertNotIn("premiumUntil,\n", link)
        self.assertNotIn("points,\n", link)
        # site/app/app.js nao escreve linkedAccounts (so le):
        # o mesmo padrao nao existe la.
        inner = (SITE / "app/app.js").read_text()
        self.assertNotIn("async function linkAccount", inner)
        # Erro continua visivel para o utilizador.
        self.assertIn("Não foi possível ligar a conta", link)

    def test_loja_pesquisa_categorias_ordenacao(self):
        app_js = (SITE / "app.js").read_text()
        app_ids = re.findall(r'\{ id: "([a-z0-9_]+)", name:', app_js)
        self.assertEqual(len(app_ids), 89)
        self.assertEqual(len(set(app_ids)), 89)
        segment = app_js[app_js.index("const STORE_CATEGORIES"):]
        segment = segment[:segment.index("const APP_CATEGORY")]
        category_ids = re.findall(r'id: "([a-z_]+)"', segment)
        self.assertEqual(
            category_ids,
            ["todas", "produtividade", "jogos", "educacao",
             "matematica", "financas", "criatividade",
             "programacao", "utilitarios", "minecraft", "saude"])
        mapped = [name for name in re.findall(r'"([a-z0-9_]+)"', segment)
                  if name not in category_ids]
        # Cada app em exatamente uma categoria, sem faltas.
        self.assertEqual(sorted(mapped), sorted(app_ids))
        # Pesquisa sem acentos + ordenacao + estado vazio.
        for marker in ("normalizeStoreText", '\\u0300-\\u036f',
                       "visibleStoreApps", "renderStoreChips",
                       "clearStoreFilters", "store_empty",
                       "store_count", "badge-free", "app-category",
                       '"az"', '"za"', "localeCompare"):
            self.assertIn(marker, app_js, marker)
        # Instalacao remota/pendentes/instalada intactos.
        for marker in ("requestRemoteInstall", "pendingInstalls",
                       "installedApps", "Já adicionada",
                       "Instalar no meu C_A OS"):
            self.assertIn(marker, app_js, marker)
        html = (SITE / "aplicacoes.html").read_text()
        for marker in ('id="apps-search"', 'id="apps-sort"',
                       'id="apps-categories"', 'id="apps-count"',
                       'id="apps-list"'):
            self.assertIn(marker, html, marker)
        # Rotulos das categorias nas duas linguas.
        lang = (SITE / "lang.js").read_text()
        for category_id in category_ids:
            self.assertEqual(
                lang.count(f"store_cat_{category_id}:"), 2,
                category_id)

    def test_ecossistema_conta_e_inicio(self):
        links = (
            "aplicacoes.html",
            "https://pixlet.netlify.app",
            "https://pixpixelgram.netlify.app/",
            "https://mcai14.github.io/PixelCloud/",
            "https://mcai14.github.io/PixletWEBAPP/pixelcorp.html",
        )
        for name in ("conta.html", "index.html"):
            html = (SITE / name).read_text()
            self.assertIn('id="ecosystem"', html, name)
            self.assertIn("Pixel Corporation", html, name)
            self.assertIn("mesma conta", html, name)
            for link in links:
                self.assertIn(link, html, f"{name}: {link}")
        conta = (SITE / "conta.html").read_text()
        # Explicacao honesta: Pixlet/USC sao contas proprias.
        self.assertIn('data-i18n="eco_honest"', conta)
        lang = (SITE / "lang.js").read_text()
        for key in ("eco_title", "eco_lead", "eco_honest",
                    "store_free", "store_empty", "store_clear"):
            self.assertEqual(lang.count(f"{key}:"), 2, key)

    def test_app_js_sintaxe_modulo(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node nao disponivel")
        proc = subprocess.run(
            [node, "--input-type=module", "--check"],
            input=(SITE / "app.js").read_text(),
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
