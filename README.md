# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is a local text terminal, similar to a DOS prompt, not a replacement operating system. It uses only Python's standard library, with no HTML, Tkinter, pip packages, Homebrew, npm, or administrator access.

## Run

Python 3.9 or newer is sufficient.

On macOS:

```sh
python3 main.py
```

This opens the curses text interface in the current terminal. To open a separate native Terminal.app window from Finder, double-click `C_A_OS.command` (or run `chmod +x C_A_OS.command` once if macOS asks for permission, then double-click it). Enter macOS Terminal fullscreen with `Control+Command+F`.

On Windows:

```powershell
py main.py
```

At startup, choose `1` to sign in or `2` to create a Firebase Authentication account, then enter its email and password. Password input is masked and sent to Firebase over HTTPS; C_A OS does not save it locally. Email/Password sign-in must be enabled in the Firebase Console. In the full-screen text interface, use `↑`/`↓` to move through menus, `Enter` to open the selected item, and `Esc` to return to the previous menu. Use `off` to close C_A OS, `logout` to return to Firebase sign-in, or `Ctrl+C` to return to the shell. The operating system's own window controls and security shortcuts remain available; this is a full-screen terminal, not a locked-down device mode.

If you prefer the simpler line-by-line REPL:

```sh
python3 main.py --terminal
```

The line-by-line mode uses the same Firebase sign-in. SQLite stores command history keyed by Firebase UID, plus local app data. Existing local account rows from earlier versions are retained but are no longer used to authenticate; they are never uploaded.

## Commands

- `help`, `logout`, `off`
- `osaccess normal` or `osaccess safety-mode`
- `winaccess editor`, `winaccess browser`, `winaccess files`
- `browse https://example.com`, `files`, `bbEditor`
- `load` opens the game catalog; `load guess` and `load math` start built-in games.
- `PAixel <question>`, `USCinfo <topic>`, `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `cloud.register email@example.com`, `cloud.login email@example.com`, `cloud.logout`
- `implode false` creates a local SQLite backup; `implode true` uploads the cloud snapshot.
- `cloud.refresh` downloads and restores the cloud snapshot.

`files` lists the local C_A workspace. `bbEditor` opens a note prompt; finish with `.save` or `.cancel`. `uimode` toggles high-contrast text. The built-in `guess` and `math` games need no downloads; type `q` in a game to return. `browse` opens only an `http://` or `https://` address in the default browser. `winaccess` maps to built-in C_A features and never executes arbitrary OS commands. `off` stops C_A OS; it does not shut down the computer.

AI, information, and update commands are offline placeholders. Automatic startup is not included; launch the app from a terminal window when needed. The `.command` launcher opens the app in Terminal.app; it does not disable Alt+F4, Ctrl+Alt+Del, or macOS system shortcuts.

## Firebase Cloud Sync

The provided Firebase web-app config is in the local `firebase_config.json` file, which is ignored by Git. It contains a client API key, not an administrative credential. Firebase Analytics and Cloud Storage are not used by this terminal app.

In the Firebase Console for `pixelcloudarchive`:

1. Enable **Authentication > Sign-in method > Email/Password**.
2. Create the default **Cloud Firestore** database.
3. Publish rules that restrict each account to its own document path:

```text
rules_version = '2';
service cloud.firestore {
	match /databases/{database}/documents {
		match /users/{userId}/sync/{documentId} {
			allow read, write: if request.auth != null && request.auth.uid == userId;
		}
	}
}
```

Then, in C_A OS, create or sign in to a Firebase account and upload:

```text
cloud.register email@example.com
implode true
```

On later sessions, use `cloud.login email@example.com`. The Firebase password is requested invisibly and is never stored. The ID token exists only in memory until `cloud.logout` or the local C_A session ends.

The Firestore document is `users/{Firebase UID}/sync/state`. It contains up to 200 UTF-8 `.txt` files from `data/workspace/` (including `nota.txt`) and up to 500 command/output history entries; no local account records, salts, or password hashes are uploaded. Saving a note in `bbEditor` uploads the text snapshot when online; `implode true` uploads it manually. `cloud.refresh` overwrites matching remote `.txt` paths and restores history, but leaves extra local files untouched. Uploads larger than 700 KiB are rejected. Firebase API keys identify the client app and are not secret; access control is enforced by Authentication and Firestore Security Rules.

## Tests

macOS:

```sh
python3 -m unittest discover -s tests -v
```

Windows:

```powershell
py -m unittest discover -s tests -v
```
