# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is a local desktop-shell prototype built with Python, Tkinter and ttkbootstrap. It is an application that runs inside Windows, not a replacement operating system. Its terminal uses a small allowlist and never passes typed commands to PowerShell, Command Prompt, `eval`, or another system shell.

## Run

Requires Python 3.9+ with Tcl/Tk available.

```powershell
py -m pip install -r requirements.txt
py main.py
```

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

## Start With Windows

Install the requirements in the same Python installation that provides `pythonw.exe`, then run PowerShell from this project folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_startup.ps1
```

This creates one shortcut in the current Windows user's Startup folder. To undo it:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\remove_startup.ps1
```

The startup shortcut is optional and user-level; no registry, service, administrator access, or Windows login changes are made.

## Tests

```powershell
py -m unittest discover -s tests -v
```
