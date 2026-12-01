# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is a local text terminal in a native Tkinter window, not a replacement operating system. It uses only Python's standard library and does not require pip packages, Homebrew, npm, or administrator access.

## Run

Python 3.9 or newer is sufficient.

On macOS:

```sh
python3 main.py
```

This opens the Tkinter fullscreen window. To start it from Finder, double-click `C_A_OS.command` (or run `chmod +x C_A_OS.command` once if macOS asks for permission, then double-click it).

On Windows:

1. Double-click `Install-C_A_OS.bat`. It checks for Python with Tkinter and, if needed, installs Python 3.12 with bundled Tcl/Tk using `winget`.
2. Double-click `C_A_OS.bat` to launch the fullscreen app without a console window.

No pip packages are required. Tkinter is part of the Python installer; it is not installed with `pip`.

Choose `1` to sign in or `2` to create a Firebase Authentication account, then enter its email/password. On first activation of a device, enter all 12 shared activation tokens in order; each token is hidden and must have at least 12 characters. The hashes are checked against Firebase, and only the activation flag is saved locally. The tokens are requested again only if the local app data is removed. Firebase password input is masked and sent over HTTPS; neither it nor raw tokens are saved locally. These tokens are an application gate, not a replacement for Firebase MFA. Email/Password sign-in must be enabled in the Firebase Console. Use `off` to close C_A OS or `logout` to return to Firebase sign-in. The fullscreen window ignores F11; Alt+F4 asks for confirmation, and the visible **Sair** button also offers a confirmed exit. This is not a locked-down device mode; operating-system security shortcuts remain available.

If you prefer the simpler line-by-line REPL:

```sh
python main.py --terminal
```

The line-by-line mode uses the same first-activation token and Firebase sign-in flow. SQLite stores command history keyed by Firebase UID, plus the local activation flag. Existing local account rows from earlier versions are retained but are no longer used to authenticate; they are never uploaded.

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

AI, information, and update commands are offline placeholders. Automatic startup is not included. The Windows `C_A_OS.bat` launcher starts the Tkinter window without leaving a console window open. The app does not disable operating-system security shortcuts.

## Firebase Cloud Sync

The provided Firebase web-app config is in the local `firebase_config.json` file, which is ignored by Git. It contains a client API key, not an administrative credential. Firebase Analytics and Cloud Storage are not used by this terminal app.

In the Firebase Console for `pixelcloudarchive`:

1. Enable **Authentication > Sign-in method > Email/Password**.
2. Create the default **Cloud Firestore** database.
3. Publish rules that restrict sync data per user and allow only the operator UID to update shared access-key hashes:

```text
rules_version = '2';
service cloud.firestore {
	match /databases/{database}/documents {
		match /users/{userId}/sync/{documentId} {
			allow read, write: if request.auth != null && request.auth.uid == userId;
		}
		match /systemConfig/accessKeys {
			allow read: if request.auth != null;
			allow write: if request.auth != null && request.auth.uid == "OPERATOR_FIREBASE_UID";
		}
	}
}
```

Before users sign in, create the operator's Firebase Authentication account in the Console, copy its UID into the `OPERATOR_FIREBASE_UID` rule above, publish the rules, then run:

```sh
python3 main.py --provision-access-keys
```

The operator signs into Firebase and the command generates exactly 12 shared random tokens. It writes only salted PBKDF2 hashes to the global document `systemConfig/accessKeys`, then displays the raw values in that local terminal window for the operator to copy to paper. Press Enter afterward to clear the terminal display/scrollback. The app does not generate tokens during normal user logins. If a global set already exists, replacing it requires typing `SUBSTITUIR`. On each device, the first authenticated user enters the 12 tokens in order; later logins on that device do not ask for them again. Once signed in, `implode true` uploads the workspace snapshot. Keep the raw tokens on paper; they cannot be recovered from Firestore. To rotate a lost set, the operator reruns the provision command and confirms replacement.

Firebase passwords are managed by Firebase Authentication and never saved in the local SQLite database. Raw activation tokens are discarded after verification; Firestore holds only their hashes. The Firebase ID token stays in memory until logout or session end.

The sync document is `users/{Firebase UID}/sync/state`; shared hashes live at `systemConfig/accessKeys`. The sync snapshot contains up to 200 UTF-8 `.txt` files from `data/workspace/` (including nested folders) and up to 500 command/output history entries; no local account records or password hashes are uploaded. Saving a note in `bbEditor` uploads the text snapshot when online; `implode true` uploads it manually. `cloud.refresh` overwrites matching remote `.txt` paths and restores history, but leaves extra local files untouched. Uploads larger than 700 KiB are rejected. Firebase API keys identify the client app and are not secret; access control is enforced by Authentication and Firestore Security Rules.

## Tests

macOS:

```sh
python3 -m unittest discover -s tests -v
```

Windows:

```powershell
python -m unittest discover -s tests -v
```
