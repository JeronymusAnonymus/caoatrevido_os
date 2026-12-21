"""C_A AutoBuild (fase 8): classificador de risco e gate de aprovação."""
import importlib.util
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = (REPO / "os-image/config/rootfs-overlay/usr/local/bin"
          / "cao-autobuild")
loader = SourceFileLoader("cao_autobuild", str(SCRIPT))
spec = importlib.util.spec_from_loader("cao_autobuild", loader)
autobuild = importlib.util.module_from_spec(spec)
loader.exec_module(autobuild)


class RiskClassifierTests(unittest.TestCase):
    def test_low_risk_texts_wiki_themes_apps(self):
        for paths in (["site/wiki-atalhos.md"], ["README.md"],
                      ["site/themes/novo.css"],
                      ["cao_atrevido_os/caoatrevido_os/store_apps/x.py"]):
            risk, _ = autobuild.classify(paths)
            self.assertEqual(risk, "low", paths)

    def test_high_risk_areas_need_human(self):
        for paths in (["site/firestore.rules"],
                      ["site/realtime-database.rules.json"],
                      [".github/workflows/iso.yml"],
                      ["os-image/config/rootfs-overlay/usr/local/bin/cao-shell"],
                      ["cao_atrevido_os/caoatrevido_os/admin.py"],
                      ["site/app.js"], ["qualquer/coisa.py"]):
            risk, _ = autobuild.classify(paths)
            self.assertEqual(risk, "high", paths)

    def test_any_deletion_is_high_risk(self):
        risk, reasons = autobuild.classify(["README.md"],
                                           deletions=["velho.md"])
        self.assertEqual(risk, "high")
        self.assertTrue(any("elimina" in r for r in reasons))

    def test_mixed_low_and_high_is_high(self):
        risk, _ = autobuild.classify(["README.md", "site/firestore.rules"])
        self.assertEqual(risk, "high")

    def test_dry_run_and_push_off_by_default(self):
        self.assertTrue(autobuild.DEFAULT_CONFIG["dry_run"])
        self.assertFalse(autobuild.DEFAULT_CONFIG["push_enabled"])
        self.assertGreater(autobuild.DEFAULT_CONFIG["daily_cap"], 0)

    def test_admin_only_by_default(self):
        self.assertTrue(autobuild.DEFAULT_CONFIG["admin_only"])

    def test_is_admin_nick_and_uid(self):
        cfg = {"admin_only": True}
        self.assertTrue(autobuild.is_admin(
            cfg, {"nick": "cao_atrevido"}))
        self.assertTrue(autobuild.is_admin(
            cfg, {"nick": "@Cao_Atrevido"}))
        self.assertTrue(autobuild.is_admin(
            cfg, {"uid": autobuild.ADMIN_UID}))
        self.assertFalse(autobuild.is_admin(cfg, {"nick": "outro"}))
        self.assertFalse(autobuild.is_admin(cfg, {}))
        self.assertFalse(autobuild.is_admin(
            cfg, {"uid": "uid-de-outra-pessoa"}))

    def test_admin_only_off_never_opens(self):
        # 27.8: so para o Miguel, sem bypass por config.
        self.assertFalse(autobuild.is_admin({"admin_only": False}, {}))
        self.assertFalse(autobuild.is_admin(
            {"admin_only": False}, {"nick": "outro"}))

    def test_cli_refuses_non_admin(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"CAO_NICK": "outro"}), \
                mock.patch.object(autobuild, "load_identity",
                                  return_value={"nick": "outro"}):
            self.assertEqual(autobuild.main(["status"]), 3)
            self.assertEqual(autobuild.main(["list"]), 3)
            self.assertEqual(
                autobuild.main(["config", "--set",
                                "admin_only=false"]), 3)

    def test_shell_hides_autobuild_from_non_admin(self):
        shell = (REPO / "os-image/config/rootfs-overlay/usr/local/bin"
                 / "cao-shell").read_text()
        self.assertIn("def is_admin():", shell)
        self.assertIn('if app_id == "autobuild" and not is_admin():',
                      shell)
        # A entrada da dock/Launchpad/Spotlight só entra p/ admin.
        self.assertIn('base.insert(14, ("autobuild"', shell)

    def test_shell_has_autobuild_app(self):
        shell = (REPO / "os-image/config/rootfs-overlay/usr/local/bin"
                 / "cao-shell").read_text()
        self.assertIn("app_autobuild", shell)
        self.assertIn("AutoBuild", shell)


if __name__ == "__main__":
    unittest.main()
