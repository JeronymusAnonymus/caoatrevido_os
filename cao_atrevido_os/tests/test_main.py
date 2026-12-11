"""Entry-point tests: python main.py --admin (phase 6).

The --admin flag must parse, imply terminal mode (no desktop
window), and accept --terminal alongside it. The gate itself
(UID check after sign-in) is covered in test_cli.AdminModeTests.
"""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main as main_module


class MainEntryTests(unittest.TestCase):
    def test_admin_flag_parses_and_implies_terminal_mode(self):
        arguments = main_module.parse_args(["--admin"])
        self.assertTrue(arguments.admin)
        self.assertFalse(arguments.terminal)

    def test_admin_and_terminal_together_are_accepted(self):
        arguments = main_module.parse_args(["--admin", "--terminal"])
        self.assertTrue(arguments.admin)
        self.assertTrue(arguments.terminal)

    def test_terminal_alone_is_not_admin_mode(self):
        arguments = main_module.parse_args(["--terminal"])
        self.assertFalse(arguments.admin)
        self.assertTrue(arguments.terminal)

    def test_no_flags_is_not_admin_mode(self):
        arguments = main_module.parse_args([])
        self.assertFalse(arguments.admin)
        self.assertFalse(arguments.terminal)

    def test_admin_starts_the_terminal_app_in_admin_mode(self):
        created = {}

        class FakeTerminalApp:
            def __init__(self, **kwargs):
                created.update(kwargs)
                self.ran = False

            def run(self):
                self.ran = True
                created["ran"] = True

        with patch.object(main_module, "TerminalApp", FakeTerminalApp):
            main_module.main(["--admin"])

        self.assertTrue(created.get("admin_mode"))
        self.assertTrue(created.get("ran"))
        self.assertTrue(created.get("wiki_auto_refresh"))

    def test_admin_with_terminal_still_starts_admin_mode(self):
        created = {}

        class FakeTerminalApp:
            def __init__(self, **kwargs):
                created.update(kwargs)

            def run(self):
                created["ran"] = True

        with patch.object(main_module, "TerminalApp", FakeTerminalApp):
            main_module.main(["--admin", "--terminal"])

        self.assertTrue(created.get("admin_mode"))
        self.assertTrue(created.get("ran"))

    def test_terminal_alone_starts_normal_mode(self):
        created = {}

        class FakeTerminalApp:
            def __init__(self, **kwargs):
                created.update(kwargs)

            def run(self):
                created["ran"] = True

        with patch.object(main_module, "TerminalApp", FakeTerminalApp):
            main_module.main(["--terminal"])

        self.assertFalse(created.get("admin_mode"))
        self.assertTrue(created.get("ran"))

    def test_help_mentions_admin(self):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py"), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("--admin", result.stdout)
        self.assertIn("admin-only terminal entry", result.stdout)
        self.assertIn("UID-checked", result.stdout)


if __name__ == "__main__":
    unittest.main()
