import plistlib
import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.platform_startup import (
    AGENT_LABEL,
    build_launch_agent,
    launch_agent_path,
    write_launch_agent,
)


class MacOSStartupTests(unittest.TestCase):
    def test_launch_agent_uses_project_python_and_paths_with_spaces(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            home = base / "User Home"
            project = base / "C_A OS"
            python = base / "Python Env" / "bin" / "python"
            agent = build_launch_agent(python, project, home)

            self.assertEqual(agent["Label"], AGENT_LABEL)
            self.assertEqual(
                agent["ProgramArguments"],
                [str(python.resolve()), str((project / "main.py").resolve())],
            )
            self.assertEqual(agent["WorkingDirectory"], str(project.resolve()))
            self.assertTrue(agent["RunAtLoad"])
            self.assertFalse(agent["KeepAlive"])

    def test_launch_agent_is_written_as_a_valid_plist(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            home = base / "home"
            project = base / "project"
            python = base / "python"
            destination = write_launch_agent(python, project, home)

            self.assertEqual(destination, launch_agent_path(home))
            with destination.open("rb") as plist_file:
                agent = plistlib.load(plist_file)
            self.assertEqual(agent["Label"], AGENT_LABEL)
            self.assertTrue((home / "Library" / "Logs").is_dir())


if __name__ == "__main__":
    unittest.main()