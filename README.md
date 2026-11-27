# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is a local desktop-shell prototype built with Python, Tkinter and ttkbootstrap. It is an application that runs inside Windows or macOS, not a replacement operating system. Its terminal uses a small allowlist and never passes typed commands to PowerShell, Command Prompt, `eval`, or another system shell.

## Windows Setup

Requires Python 3.9+ with Tcl/Tk available.

```powershell
py -m pip install -r requirements.txt
py main.py
```

## macOS Setup

Requires Homebrew. The macOS system Python and some pyenv builds do not include a usable Tk; this setup installs Homebrew's Python 3.13/Tk package and creates an isolated `.venv-macos` environment.

```sh
sh scripts/setup_macos.sh
.venv-macos/bin/python main.py
```

The setup script runs `brew install python-tk@3.13` and installs the project dependency into the local virtual environment. It does not change the system Python. Homebrew selects the correct installation prefix for Apple Silicon or Intel.

The first launch asks you to create a local account. Passwords are stored as salted PBKDF2 hashes. The SQLite database, command history, editor note, and local backups are kept in `data/` inside this project folder. Do not delete that folder if you want to keep the account and session memory.

## Commands

- `help`, `logout`, `off`
- `osaccess normal` or `osaccess safety-mode`
- `winaccess editor`, `winaccess browser`, `winaccess files`
- `browse https://example.com`, `files`, `bbEditor`
- `load <game>`, `PAixel <question>`, `USCinfo <topic>`, `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `implode false` creates a local database backup; cloud commands remain offline until a service is configured.

`winaccess` only opens built-in C_A OS features from its allowlist. It does not launch arbitrary Windows commands. The game, AI, information, update, and cloud commands are local/offline placeholders for future integrations.

## Start At Login

On macOS, after setup, install a per-user LaunchAgent:

```sh
sh scripts/install_macos_startup.sh
```

Remove it with:

```sh
sh scripts/remove_macos_startup.sh
```

The LaunchAgent runs only in the current user's GUI session and writes logs under `~/Library/Logs`.

On Windows, install the requirements in the same Python installation that provides `pythonw.exe`, then run PowerShell from this project folder:

Install the requirements in the same Python installation that provides `pythonw.exe`, then run PowerShell from this project folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_startup.ps1
```

This creates one shortcut in the current Windows user's Startup folder. To undo it:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\remove_startup.ps1
```

Both startup methods are optional and user-level. The Windows shortcut does not modify the registry or install a service; the macOS option uses a LaunchAgent in the current user's Library folder.

## Tests

```powershell
py -m unittest discover -s tests -v
```

On macOS, run tests with `.venv-macos/bin/python -m unittest discover -s tests -v`.
