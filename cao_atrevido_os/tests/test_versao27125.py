import json
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class MickeyMacumbasTest(unittest.TestCase):
    def test_versao_e_docs(self):
        version = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((version["version"], version["build"]), ("27.12.5", 74))
        self.assertIn("Mickey Macumbas", version["description"])
        updates = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(updates["atual"], {"versao": "27.12.5", "build": 74})
        self.assertEqual(updates["atualizacoes"][0]["versao"], "27.12.5")
        for path in (
            "site/atualizacoes.html",
            "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html",
            "site/descarregar.html",
        ):
            self.assertIn("27.12.5", (ROOT / path).read_text(), path)

    def test_bot_na_app_sem_firebase(self):
        app = (ROOT / "site/app/app.js").read_text()
        self.assertIn("mickeyConversationRow", app)
        self.assertIn("Mickey Macumbas", app)
        self.assertIn("cao-mickey-history-", app)
        self.assertIn("mickeyReply(text)", app)
        # Local only: the Mickey send path writes nothing to Firebase.
        send = app.split('openConversation.kind === "mickey"', 1)[1].split(
            'openConversation.kind === "paixel"', 1
        )[0]
        self.assertNotIn("addDoc", send)
        self.assertNotIn("rtdbPush", send)
        sw = (ROOT / "site/app/sw.js").read_text()
        self.assertIn("cao-app-v35", sw)

    @unittest.skipUnless(shutil.which("node"), "node nao disponivel")
    def test_respostas_comecam_sempre_oh_oh(self):
        script = (
            "import { mickeyReply, ensureMickeyPrefix,"
            " sanitizeMickeyHistory } from './site/premium.js';\n"
            "const cases = ['Ola', 'quem es tu?', 'ajuda',"
            " 'conta uma piada', 'adoro minecraft', 'e o C_A OS?',"
            " 'obrigado', 'adeus', 'Oh Oh!', 'porque?', 'banana', ''];\n"
            "for (const c of cases) {\n"
            "  const r = mickeyReply(c);\n"
            "  if (!r.startsWith('Oh Oh!')) {"
            " console.error(c, r); process.exit(1); }\n"
            "}\n"
            "if (ensureMickeyPrefix('x') !== 'Oh Oh! x') process.exit(1);\n"
            "if (ensureMickeyPrefix('Oh Oh! x') !== 'Oh Oh! x')"
            " process.exit(1);\n"
            "const h = sanitizeMickeyHistory("
            "[{role:'assistant',content:'sem prefixo',createdAt:''}]);\n"
            "if (h[0].content !== 'Oh Oh! sem prefixo') process.exit(1);\n"
            "console.log('mickey ok');\n"
        )
        result = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("mickey ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
