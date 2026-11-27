# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is an interactive terminal program, not a replacement operating system. It uses only Python's standard library: no Tkinter, pip packages, Homebrew, npm, or administrator access is required.

## Run

Python 3.9 or newer is sufficient.

On macOS:

```sh
python3 main.py
```

On Windows:

```powershell
py main.py
```

The first run asks you to create a local account. Password input is hidden, and the password is stored as a salted PBKDF2 hash. The SQLite database, command history, notes, and local backups stay inside `data/` in this project folder.

## Commands

- `help`, `logout`, `off`
- `osaccess normal` or `osaccess safety-mode`
- `winaccess editor`, `winaccess browser`, `winaccess files`
- `browse https://example.com`, `files`, `bbEditor`
- `load <game>`, `PAixel <question>`, `USCinfo <topic>`, `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `implode false` creates a local database backup; cloud commands remain offline.

`files` lists the local C_A workspace. `bbEditor` accepts lines until `.save` or `.cancel`. `uimode` toggles ANSI prompt color. `browse` opens only an `http://` or `https://` address in the default browser. `winaccess` maps to built-in C_A terminal features and never executes arbitrary OS commands. `off` closes C_A OS; it does not shut down the computer.

The game, AI, information, update, and cloud commands are offline placeholders for future integrations. Automatic startup is not included in this terminal-only version because it needs an interactive terminal for login and commands.

## Tests

macOS:

```sh
python3 -m unittest discover -s tests -v
```

Windows:

```powershell
py -m unittest discover -s tests -v
```
