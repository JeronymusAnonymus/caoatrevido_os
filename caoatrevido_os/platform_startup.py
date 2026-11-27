"""Build the per-user LaunchAgent plist used by the macOS startup scripts."""

import plistlib
from pathlib import Path
from typing import Dict, Optional, Union


AGENT_LABEL = "com.castudios.caoatrevido-os"
PathLike = Union[str, Path]


def launch_agent_path(home: Optional[PathLike] = None) -> Path:
    home_path = Path(home) if home is not None else Path.home()
    return home_path / "Library" / "LaunchAgents" / (AGENT_LABEL + ".plist")


def build_launch_agent(
    python_executable: PathLike,
    project_root: PathLike,
    home: Optional[PathLike] = None,
) -> Dict[str, object]:
    root = Path(project_root).resolve()
    home_path = Path(home) if home is not None else Path.home()
    log_directory = home_path / "Library" / "Logs"
    return {
        "Label": AGENT_LABEL,
        "ProgramArguments": [str(Path(python_executable).resolve()), str(root / "main.py")],
        "WorkingDirectory": str(root),
        "RunAtLoad": True,
        "KeepAlive": False,
        "StandardOutPath": str(log_directory / "caoatrevido-os.log"),
        "StandardErrorPath": str(log_directory / "caoatrevido-os-error.log"),
    }


def write_launch_agent(
    python_executable: PathLike,
    project_root: PathLike,
    home: Optional[PathLike] = None,
) -> Path:
    destination = launch_agent_path(home)
    destination.parent.mkdir(parents=True, exist_ok=True)
    log_directory = destination.parent.parent / "Logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as plist_file:
        plistlib.dump(
            build_launch_agent(python_executable, project_root, home),
            plist_file,
            sort_keys=True,
        )
    return destination


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Install the C_A OS macOS Login Agent")
    parser.add_argument("python_executable")
    parser.add_argument("project_root")
    arguments = parser.parse_args()
    path = write_launch_agent(arguments.python_executable, arguments.project_root)
    print("LaunchAgent plist written to " + str(path))


if __name__ == "__main__":
    main()