import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
class CanalMuse(unittest.TestCase):
    def test_versao(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.11.3", 67))
        d = json.loads((R/"site/updates.json").read_text())
        self.assertEqual(d["atual"], {"versao": "27.11.3", "build": 67})
    def test_canal_admin_only(self):
        app = (R/"site/app/app.js").read_text()
        self.assertIn("museConversationRow", app)
        self.assertIn('collection(db, "users", currentUser.uid, "museMessages")', app)
        self.assertIn('from: "miguel"', app)
        # row only appended for admin, thread/send refuse non-admin
        self.assertIn("isAdminUser(currentUser)) { listEl.append(museConversationRow())", app)
        self.assertGreaterEqual(app.count('kind === "muse"'), 3)
    def test_regras(self):
        rules = (R/"site/firestore.rules").read_text()
        self.assertIn("match /museMessages/{messageId}", rules)
        self.assertIn("isOwner(userId) && isAdmin()", rules.split("museMessages")[1][:400])
        self.assertIn("'miguel','muse'", rules)
    def test_sem_segredos(self):
        app = (R/"site/app/app.js").read_text().lower()
        self.assertNotIn("museMessages".lower()+" token", app)
if __name__ == "__main__":
    unittest.main()
