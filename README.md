# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is a fullscreen Tkinter desktop simulation with a command terminal, not a replacement for Windows or a real operating system. It uses Python's standard library plus Pillow for scaled wallpaper and JPEG support; no administrator access is required.

## Run

Python 3.9 or newer is sufficient.

On macOS:

```sh
python3 -m pip install -r requirements.txt
python3 main.py
```

This opens the Tkinter fullscreen window. To start it from Finder, double-click `C_A_OS.command` (or run `chmod +x C_A_OS.command` once if macOS asks for permission, then double-click it).

On Windows:

1. Double-click `RUN_THIS_FIRST.bat` to open the setup assistant. It checks for Python 3.9 or newer with `pip`, `Tkinter`/Tcl-Tk, and `pythonw`. If a compatible runtime is missing, choose **Install Python 3.12** to install it for your Windows user with `winget`; an internet connection and App Installer/winget are required.
2. Finish the wizard to optionally launch C_A OS, or double-click `C_A_OS.bat` later to start the fullscreen app without a console window.

The assistant verifies Python and its bundled components, installs Pillow for wallpaper support, and can start the app when setup finishes. Tkinter is included with the official Python installer; it is not installed with `pip`.

Choose `1` to sign in or `2` to create a Firebase Authentication account, then enter its email/password. The Firebase account configured in `admin_email.txt` skips token entry, including on first use; the file contains only the admin email. This does not mark the device activated, so other accounts still need to pass the token check. On first activation of a device by other accounts in fullscreen Tkinter mode, choose the provided `TOKENS_OS_CA.txt` in the file picker, or cancel to enter all 12 shared activation tokens manually. The line-by-line `--terminal` mode continues to use manual entry. The file must contain one token per line in order; numbered lines such as `01: token` are accepted. Tokens are hidden during manual entry, must have at least 12 characters, and are compared in order with the Firebase `tokens` string. The file is read locally and is not uploaded; only the activation flag is saved locally. The tokens are requested again only if the local app data is removed. The token file is excluded from Git to avoid committing shared credentials. If Firebase configuration is missing or invalid, choose `s` at the offline prompt to use local features without Firebase or token activation; cloud sign-in and sync are unavailable in that session. Firebase password input is masked and sent over HTTPS; neither it nor raw tokens are saved locally. These tokens are an application gate, not a replacement for Firebase MFA. Email/Password sign-in must be enabled in the Firebase Console. Use `off` to close C_A OS or `logout` to return to Firebase sign-in. The fullscreen Tkinter terminal uses a single black-and-white `Text` console with the `>>` prompt; F11 and Alt+F4 are ignored. Enter `start os` after login to show the Minecraft-face `bootlogo.png` splash, then open the Cão Atrevido desktop in the same window; its Start menu and taskbar provide local files, notes, settings, and a return to the terminal. The desktop's `Desligar` option closes the app. These window protections do not block Windows security shortcuts and are not a locked-down device mode.

If you prefer the simpler line-by-line REPL:

```sh
python main.py --terminal
```

The line-by-line mode uses the same first-activation token and Firebase sign-in flow. SQLite stores command history keyed by Firebase UID, plus the local activation flag. Existing local account rows from earlier versions are retained but are no longer used to authenticate; they are never uploaded.

## Commands

- `help`, `logout`, `off`
- `start os` opens the Cão Atrevido desktop from the Tkinter terminal. The desktop includes Ficheiros, a local text editor, the CodePode multi-tab editor, a safe scientific calculator, offline games, settings, and a return to the terminal. The Ficheiros desktop shortcut uses the bundled Explorer icon. Users can choose a wallpaper and a custom Explorer icon in Definições; preferences are stored locally. The Start menu can launch a Windows `.exe` selected by the user. CodePode edits text files in the C_A workspace but does not execute code. The calculator evaluates a restricted arithmetic syntax rather than Python code. The MIROBOTS multiplayer entry was only a placeholder, so online multiplayer is not included.
- `osaccess normal` or `osaccess safety-mode`
- `winaccess <comando do Windows>`; por exemplo, `winaccess dir`, `winaccess ipconfig` ou `winaccess notepad`
- `browse https://example.com`, `files`, `bbEditor`
- `load` opens the game catalog; `load guess` and `load math` start built-in games.
- `PAixel <question>`, `USCinfo <topic>`, `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `cloud.register email@example.com`, `cloud.login email@example.com`, `cloud.logout`
- `implode false` creates a local SQLite backup; `implode true` uploads the cloud snapshot.
- `cloud.refresh` downloads and restores the cloud snapshot.
- `wiki` lists registered error IDs; `wiki CAO26x00001` opens an error article.

`files` lists the local C_A workspace. `bbEditor` opens a note prompt; finish with `.save` or `.cancel`. `uimode` toggles high-contrast text. The built-in `guess` and `math` games need no downloads; type `q` in a game to return. Wallpaper supports PNG, JPEG, GIF, BMP, WebP, TIFF, PPM, and PGM images when Pillow is installed; it scales to fill the desktop and keeps the selected preference locally. `RUN_THIS_FIRST.bat` installs Pillow on Windows; on macOS/Linux, install it with `python -m pip install -r requirements.txt`. `Executar programa...` opens a file picker for a Windows `.exe` and launches it without shell arguments, using the current Windows user's permissions. Only run programs you trust. `browse` opens only an `http://` or `https://` address in the default browser. `winaccess` runs the supplied command through Windows CMD from the C_A workspace, with a 30-second timeout; its raw command text is not saved in command history. Commands run with the current Windows user's permissions, so use only commands you understand. The `editor`, `browser`, and `files` shortcuts remain available. `winaccess` is blocked in safety mode. `off` stops C_A OS; it does not shut down the computer.

Error IDs use the stable `CAO26xNNNNN` format. The first wiki entries cover Firebase configuration, the activation-token document and permissions, the token string format, and token input/mismatch errors. The `wiki` command is available at the Firebase sign-in prompt as well as after login.

The Tkinter OS checks the public GitHub `main` branch on startup and displays a notice when application files differ from the latest commit. Run `update_check` to download and apply that commit; restart C_A OS afterward. The updater verifies downloaded application files against GitHub's tree hashes and only replaces application code/launchers, preserving local data, Firebase configuration, admin settings, and token files. Internet access and a public repository are required; if GitHub is unavailable, the updater reports the error and the OS remains usable. The Windows `C_A_OS.bat` launcher starts the Tkinter window without leaving a console window open. The app does not disable operating-system security shortcuts.

## Firebase Cloud Sync

The repository includes `firebase_config.json`, the public Firebase web-app configuration required for sign-in and cloud sync on fresh downloads. It contains a client API key, not an administrative credential or service-account key. Do not put private keys or service-account credentials in this file. The desktop reuses the authenticated C_A OS session; Firebase Analytics and Cloud Storage are not used.

The desktop app set is a Python/Tkinter reimplementation inspired by the MIROBOTS apps (calculator, text editor, CodePode, settings, and games): [MCAI14/MIROBOTS](https://github.com/MCAI14/MIROBOTS), licensed under MIT. This desktop does not run host shutdown/restart commands.

In the Firebase Console for `pixelcloudarchive`:

1. Enable **Authentication > Sign-in method > Email/Password**.
2. Create the default **Cloud Firestore** database.
3. Publish rules that restrict sync data per user and allow only the operator UID to update the shared token string:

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

Before users sign in, create the operator's Firebase Authentication account in the Console, copy its UID into the `OPERATOR_FIREBASE_UID` rule above, and publish the rules.

### Configure the activation-token document

The app expects one Firestore document at `systemConfig/accessKeys`, with a `tokens` string containing exactly 12 raw tokens, one per line and in order. **This stores the tokens in plaintext.** The rules below allow every authenticated user to read the document, so any signed-in user can retrieve the full token list. This is suitable only if that exposure is intentional; for a security-sensitive activation gate, keep hashed tokens or validate them server-side instead.

```powershell
python -c "import secrets; print('\n'.join(secrets.token_urlsafe(18) for _ in range(12)))"
```

Copy the 12 output lines and keep a matching ordered copy in the token file. In Firebase Console, open **Firestore Database > Data**:

1. Select **Start collection** and enter `systemConfig` as the collection ID.
2. Set the document ID to `accessKeys`.
3. Add a field named `tokens`, choose **string**, and paste the 12 tokens, one per line, without line numbers.
4. Remove any old `payload` field and save the document. No `updatedAt` field is required by the app.

If you lose the raw values or enter them incorrectly, generate a fresh set and replace the document. Alternatively, the operator can let the app create the document automatically with:

```sh
python3 main.py --provision-access-keys
```

That command signs the operator into Firebase, creates exactly 12 tokens, uploads them as the `tokens` string, and displays the values once for copying to the token file. It does not generate tokens during normal logins. If a token string already exists, replacement requires typing `SUBSTITUIR`. On each device, the first authenticated user enters the 12 tokens in order; later logins on that device do not ask for them again. Once signed in, `implode true` uploads the workspace snapshot.

Firebase passwords are managed by Firebase Authentication and never saved in the local SQLite database. Raw activation tokens are not saved locally, but are stored in plaintext in Firestore and readable by authenticated clients under these rules. The Firebase ID token stays in memory until logout or session end.

The sync document is `users/{Firebase UID}/sync/state`; shared tokens live at `systemConfig/accessKeys`. The sync snapshot contains up to 200 UTF-8 `.txt` files from `data/workspace/` (including nested folders) and up to 500 command/output history entries; no local account records or password hashes are uploaded. Saving a note in `bbEditor` uploads the text snapshot when online; `implode true` uploads it manually. `cloud.refresh` overwrites matching remote `.txt` paths and restores history, but leaves extra local files untouched. Uploads larger than 700 KiB are rejected. Firebase API keys identify the client app and are not secret; access control is enforced by Authentication and Firestore Security Rules.

## Tests

macOS:

```sh
python3 -m unittest discover -s tests -v
```

Windows:

```powershell
python -m unittest discover -s tests -v
```
