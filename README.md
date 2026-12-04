# caoatrevido_os

The most sofisticated OS from the C_A Studios.

C_A OS is a fullscreen Tkinter desktop simulation with a command terminal, not a replacement for Windows or a real operating system. It uses Python's standard library plus Pillow for scaled wallpaper and JPEG support; no administrator access is required.

The Tkinter terminal, desktop, and VS Code integrated terminal use the Mojangles v2 font family. The font and its SIL Open Font License are included in `assets/fonts/`. The workspace config selects Mojangles v2 for VS Code's integrated terminal; install `assets/fonts/mojangles-v2.otf` on the computer running VS Code for it to render there. The Windows setup assistant installs and registers it for the current user without administrator access. On macOS or Linux, install the font for your user before launching C_A OS. Other terminal emulators control their own font settings and must be configured separately. If the font is unavailable, the interface uses the operating system's font fallback and the Tkinter terminal displays a notice.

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

Choose `1` to sign in or `2` to create a Firebase Authentication account, then enter its email/password. The Firebase account configured in `admin_email.txt` skips token entry, including on first use; the file contains only the admin email. This does not mark the device activated, so other accounts still need to pass the token check. On first activation of a device by other accounts in fullscreen Tkinter mode, choose the provided `TOKENS_OS_CA.txt` in the file picker, or cancel to enter all 12 shared activation tokens manually. The line-by-line `--terminal` mode continues to use manual entry. The file must contain one token per line in order; numbered lines such as `01: token` are accepted. Tokens are hidden during manual entry, must have at least 12 characters, and are checked against Firebase. The file is read locally and its tokens are not saved or uploaded; only the activation flag is saved locally. The tokens are requested again only if the local app data is removed. The token file is excluded from Git to avoid committing shared credentials. If Firebase configuration is missing or invalid, choose `s` at the offline prompt to use local features without Firebase or token activation; cloud sign-in and sync are unavailable in that session. Firebase password input is masked and sent over HTTPS; neither it nor raw tokens are saved locally. These tokens are an application gate, not a replacement for Firebase MFA. Email/Password sign-in must be enabled in the Firebase Console. Use `off` to close C_A OS or `logout` to return to Firebase sign-in. The fullscreen Tkinter terminal uses a single black-and-white `Text` console with the `>>` prompt; F11 and Alt+F4 are ignored. Enter `start os` after login to show the Minecraft-face `bootlogo.png` splash, then open the Cão Atrevido desktop in the same window; its Start menu and taskbar provide local files, notes, settings, and a return to the terminal. The desktop's `Desligar` option closes the app. These window protections do not block Windows security shortcuts and are not a locked-down device mode.

If you prefer the simpler line-by-line REPL:

```sh
python main.py --terminal
```

The line-by-line mode uses the same first-activation token and Firebase sign-in flow. On terminals with Python `readline`, it supports persistent up/down command history, Ctrl+R history search, and Tab completion for commands and common options; other terminals retain ordinary line input. Unknown commands offer a likely correction. `search <texto>` searches UTF-8 text files in the C_A workspace (up to 2,000 files, 1 MiB per file, and 100 displayed matches). SQLite stores command history keyed by Firebase UID, plus the local activation flag. Existing local account rows from earlier versions are retained but are no longer used to authenticate; they are never uploaded.

## Commands

- `help [comando]`, `history [1-100]`, `search <texto>`, `clear`/`cls`, `logout`, `off`
- `appstore list`, `appstore installed`, `appstore install <id>` consultam, listam ou instalam aplicações opcionais; a instalação pede confirmação e explica que as aplicações executam com as permissões do utilizador
- `start os` opens the Cão Atrevido desktop from the Tkinter terminal. The desktop has 21 standard apps, including the App Store; the admin account also sees the app publisher. Its catalog covers CodePode, calculator, offline games, calendar, tasks, timer, stopwatch, unit converter, color palette, text statistics, random numbers, system information, image viewer, Pomodoro, and PAixel AI; those optional apps can be replaced by packages from the public App Store repository. The redesigned taskbar includes app search, pinned shortcuts, Firebase/local status, clock and direct access to settings; the searchable Start menu and desktop shortcuts expose the full app catalog. Definições can change the light/dark theme, accent color, taskbar position/size/alignment, desktop icon size, wallpaper, and Explorer icon. These preferences and the task list are stored locally. The Start menu can launch a Windows `.exe` selected by the user. CodePode edits text files in the C_A workspace but does not execute code. The calculator evaluates a restricted arithmetic syntax rather than Python code. The MIROBOTS multiplayer entry was only a placeholder, so online multiplayer is not included.
- `pixlet-go` opens Pixlet-Go Browser; `pixlet-go update` updates it without opening.
- `osaccess` shows the safety-mode state; `osaccess normal` or `osaccess safety-mode` disables or enables it.
- `winaccess <comando do Windows>`; por exemplo, `winaccess dir`, `winaccess ipconfig` ou `winaccess notepad`
- `browse https://example.com`, `files`, `bbEditor`
- `load` opens the game catalog; `load guess` and `load math` start built-in games.
- `PAixel [pergunta]` opens the official PAixel chat in the browser; if you supply a question, C_A OS displays it for copying but does not send it automatically. The website sends chat prompts to Puter AI and stores its conversation in browser local storage.
- `USCinfo [estado|jogadores|motd]` reads public server status from the USC website; `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `cloud.register email@example.com`, `cloud.login email@example.com`, `cloud.logout`
- `implode false` creates a local SQLite backup; `implode true` uploads the cloud snapshot.
- `cloud.refresh` downloads and restores the cloud snapshot.
- `wiki` lists help guides and registered error IDs; `wiki terminal`, `wiki pixlet-go`, or `wiki CAO26x00001` opens an article.

`help [comando]` displays the full command reference. `history [1-100]` shows recent saved commands and results; `search <texto>` finds case-insensitive matches in workspace text files; `clear` and `cls` clear the terminal display. `files` lists the local C_A workspace. `bbEditor` opens a note prompt; finish with `.save` or `.cancel`. `uimode` toggles high-contrast text. The built-in `guess` and `math` games need no downloads; type `q` in a game to return. Wallpaper supports PNG, JPEG, GIF, BMP, WebP, TIFF, PPM, and PGM images when Pillow is installed; it scales to fill the desktop and keeps the selected preference locally. `RUN_THIS_FIRST.bat` installs Pillow on Windows; on macOS/Linux, install it with `python -m pip install -r requirements.txt`. `Executar programa...` opens a file picker for a Windows `.exe` and launches it without shell arguments, using the current Windows user's permissions. Only run programs you trust. `browse` opens only an `http://` or `https://` address in the default browser. `winaccess` runs the supplied command through Windows CMD from the C_A workspace, with a 30-second timeout; its raw command text is not saved in command history. Commands run with the current Windows user's permissions, so use only commands you understand. Safety mode is an offline command allowlist: it blocks OS commands, browsing, USCinfo requests, synchronization, and update/install actions until `osaccess normal` is selected, and remains active across logouts for the lifetime of the app process. `off` stops C_A OS; it does not shut down the computer.

`USCinfo` uses the public `/.netlify/functions/server-status` endpoint on `uscofficial.netlify.app`. It issues a read-only HTTPS GET with a timeout and bounded response size; it does not request or transmit login credentials.

The desktop's built-in apps work locally; the task list is saved in `data/desktop_tasks.json`. The CodePode editor edits text files in the C_A workspace but does not execute them. The Pixlet-Go Browser's first launch downloads runtime files from the public `main` branch of [MCAI14/Pixlet-Go](https://github.com/MCAI14/Pixlet-Go), verifies them against GitHub's Git blob hashes, and installs browser Python dependencies in a dedicated virtual environment under `data/apps/pixlet_go/`; it does not need administrator access or change C_A OS dependencies. Chromium/PySide6 dependencies can require a large download. C_A OS checks for updates at startup. Available OS updates appear in the desktop Notification Hub; selecting one asks for confirmation, closes the C_A OS instance and managed apps, then hands control to a separate supervisor. The supervisor updates the files and requirements, records a summary in `data/update-history.log`, and starts `main.py --terminal`; the terminal displays the latest summary. `update_check` uses the same restart flow. `pixlet-go update` updates only the browser; opening the browser also applies its available update. Browser files and its local profile are kept separate from C_A OS files.

The desktop App Store reads packages from [JeronymusAnonymus/ca-os-appstore](https://github.com/JeronymusAnonymus/ca-os-appstore), branch `main`. Every valid `apps/<app-id>/manifest.json` is discovered dynamically; new IDs do not need to be added to the C_A OS catalog. The ID must match `^[a-z0-9][a-z0-9_-]{0,63}$`. A manifest declares `id`, `version`, `entrypoint` (a relative `.py` path), `files` (relative package paths, including the entrypoint), and optional `dependencies` (PyPI package names with optional version constraints); `name` and `description` are optional display metadata. Example:

```json
{
  "id": "calculator",
  "name": "Calculator",
  "description": "A community calculator app.",
  "version": "1.0.0",
  "entrypoint": "main.py",
  "files": ["main.py"],
  "dependencies": []
}
```

Packages are downloaded from a pinned GitHub commit and every file is checked against its Git blob hash before installation. Each app gets its own Python virtual environment and persistent `data/apps/store/<app-id>/data` directory. Installing asks for confirmation because the app's Python code runs with the current user's permissions; a virtual environment isolates dependencies, **not** the app from the operating system. Once installed, a package with a built-in ID replaces its corresponding launcher; a new ID gets a desktop shortcut.

### Publicar uma aplicação (sem custos)

O publicador envia diretamente para a API do GitHub. Não usa Firebase Functions, não exige o plano Blaze, GitHub CLI, nem um servidor. **Não atives a faturação do Firebase e não faças deploy da antiga Firebase Function.**

1. **Confirma a conta admin.** `admin_email.txt` tem de conter o email da tua conta Firebase, e essa conta tem de estar autenticada no C_A OS. O email pode ser público; serve apenas para mostrar o botão **Publicar aplicação** e não concede acesso de escrita ao GitHub.
2. **Cria um token GitHub.** Abre [Fine-grained personal access tokens](https://github.com/settings/personal-access-tokens/fine-grained/new) e escolhe:
   - **Resource owner:** `JeronymusAnonymus`
   - **Repository access:** apenas `ca-os-appstore`
   - **Repository permissions → Contents:** **Read and write**
   - Define uma validade para o token.

   Gera o token e guarda-o num gestor de palavras-passe: o GitHub só o mostra uma vez. Não o coloques no repositório, no Firebase ou no chat.
3. **Prepara o ZIP.** O ZIP deve conter `apps/<id-da-app>/` diretamente na raiz, sem uma pasta adicional por fora. Exemplo:

   ```text
   apps/
   └── minha_app/
       ├── manifest.json
       └── main.py
   ```

   No manifesto, `id` tem de corresponder ao nome da pasta, `entrypoint` tem de constar em `files` e os ficheiros incluídos têm de corresponder exatamente a essa lista. O pacote pode ter até 20 MiB descomprimido. O código publicado é público e corre com as permissões do utilizador que instalar a app.
4. **Publica pelo desktop.** Abre **Publicar aplicação**, escolhe o ZIP e cola o token quando aparecer o pedido. O campo é mascarado; o token é usado apenas durante esse envio e não é guardado pelo C_A OS. O publicador cria um commit na branch `main`, substituindo os ficheiros antigos dessa app sem alterar as outras.
5. **Confirma a publicação.** Quando aparecer a confirmação, fecha e volta a abrir a App Store para atualizar o catálogo. Outros utilizadores podem ver e instalar a app sem token.

Se o botão não aparecer, confirma a sessão Firebase e o email em `admin_email.txt`. Se o GitHub recusar a publicação, verifica se o token ainda é válido e se tem permissão **Contents: Read and write** para o repositório correto. Revoga o token nas definições do GitHub quando já não for necessário.

The Explorer recognizes C_A OS-specific `.caonote`, `.caourl`, and `.caofidencial` files. `.caonote` is UTF-8 note text and opens in Notes. `.caourl` contains one HTTP(S) URL and opens it in the default browser; other schemes, embedded credentials and multi-line content are rejected. `.caofidencial` stores UTF-8 notes encrypted with Scrypt key derivation and AES-256-GCM authentication. It prompts for the password whenever opened and asks for it twice when saved; the OS does not store it, and forgotten passwords cannot be recovered. The format is versioned, and encrypted text is limited to 10 MiB.

The 15 prepared packages have been published to [JeronymusAnonymus/ca-os-appstore](https://github.com/JeronymusAnonymus/ca-os-appstore): `codepode`, `calculator`, `games`, `calendar`, `tasks`, `timer`, `stopwatch`, `converter`, `colors`, `text_stats`, `random`, `system`, `images`, `pomodoro`, and `paixel`.

Error IDs use the stable `CAO26xNNNNN` format. The Wiki includes guides for startup, terminal commands, safety mode, Pixlet-Go, backups/sync, and errors covering Firebase configuration, activation tokens, payloads, and token input/mismatch. The `wiki` command is available at the Firebase sign-in prompt as well as after login.

The updater verifies downloaded application files against GitHub tree hashes and preserves local data, Firebase configuration, admin settings, token files, and browser profile data. Update failures are recorded in the supervisor summary; the terminal is restarted even if an update fails. Internet access and public repositories are required. The Windows `C_A_OS.bat` launcher starts the Tkinter window without leaving a console window open. The app does not disable operating-system security shortcuts.

## Firebase Cloud Sync

The repository includes `firebase_config.json`, the public Firebase web-app configuration required for sign-in and cloud sync on fresh downloads. It contains a client API key, not an administrative credential or service-account key. Do not put private keys or service-account credentials in this file. The desktop reuses the authenticated C_A OS session; Firebase Analytics and Cloud Storage are not used.

The desktop app set is a Python/Tkinter reimplementation inspired by the MIROBOTS apps (calculator, text editor, CodePode, settings, and games): [MCAI14/MIROBOTS](https://github.com/MCAI14/MIROBOTS), licensed under MIT. This desktop does not run host shutdown/restart commands.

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

Before users sign in, create the operator's Firebase Authentication account in the Console, copy its UID into the `OPERATOR_FIREBASE_UID` rule above, and publish the rules.

### Manually create the activation-token document

The app expects one Firestore document at `systemConfig/accessKeys`. Do not put the raw tokens in Firestore: the rules allow every authenticated user to read this document. Instead, generate random tokens and their salted PBKDF2 hashes locally. From the repository root, run this once in PowerShell:

```powershell
python -c "import json,secrets; from caoatrevido_os.access_keys import hash_access_keys; tokens=[secrets.token_urlsafe(18) for _ in range(12)]; print(json.dumps(hash_access_keys(tokens),separators=(',',':'))); [print(f'{i:02}: {token}') for i,token in enumerate(tokens,1)]"
```

The first output line is the hash payload. Copy it; keep the following 12 raw token values private on paper. In Firebase Console, open **Firestore Database > Data**:

1. Select **Start collection** and enter `systemConfig` as the collection ID.
2. Set the document ID to `accessKeys`.
3. Add a field named `payload`, choose **string**, and paste the complete first output line as its value.
4. Save the document. No `updatedAt` field is required by the app.

The `payload` string must contain the complete JSON object with `version`, `iterations`, and 12 ordered `{salt, digest}` entries. Do not paste the raw tokens into Firestore. If you lose the raw values or paste the wrong payload, generate a fresh set and replace the document. Alternatively, the operator can let the app create the same document automatically with:

```sh
python3 main.py --provision-access-keys
```

That command signs the operator into Firebase, creates exactly 12 tokens, uploads only their salted PBKDF2 hashes, and displays the raw values once for copying to paper. It does not generate tokens during normal logins. If a document already exists, replacement requires typing `SUBSTITUIR`. On each device, the first authenticated user enters the 12 tokens in order; later logins on that device do not ask for them again. Once signed in, `implode true` uploads the workspace snapshot. Keep the raw tokens on paper; they cannot be recovered from Firestore.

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
