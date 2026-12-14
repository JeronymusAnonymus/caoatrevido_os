# caoatrevido_os

The most sophisticated OS from the C_A Studios.

This folder is the C_A OS itself. The repository root holds the
website (`site/`, published to caoos.netlify.app) and this folder;
every command in this file runs from inside `cao_atrevido_os/`
unless it says otherwise. To get here from a fresh clone or download:

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/JeronymusAnonymus/caoatrevido_os
cd caoatrevido_os
git sparse-checkout set cao_atrevido_os
cd cao_atrevido_os
```

This downloads only the `cao_atrevido_os/` folder — the website code
in `site/` is not included. (The repository itself is public, so the
site code is still visible to anyone browsing GitHub; it just isn't
part of the download.) If you don't have git yet, install it first
(on Windows: `winget install --id Git.Git`). A sparse checkout also
keeps updates working: the OS updater uses the same git checkout
(`git fetch` + fast-forward merge) and only ever touches OS files.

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

On a brand-new install with no local accounts yet, C_A OS first guides you through creating a local user for this computer (username 3–32 characters, local password at least 8 characters, confirmed; the password is hashed locally with PBKDF2 and never uploaded). Then choose `1` to sign in or `2` to create a Firebase Authentication account, then enter its email/password. Creating a Firebase account now requires a password of at least 12 characters, confirmed; after 5 failed Firebase sign-ins in one session, the login prompt stops offering immediate retries and asks you to wait and try again later. There is no activation-token system any more: the 12 shared tokens were removed, and a device is activated simply by signing in with Firebase — on first sign-in the device registers itself in C_A Shield (see Website below) and is activated there. The Firebase account configured in `admin_email.txt` is the admin account for the desktop App Store publisher button; the file contains only the admin email, and it no longer skips any activation step, because there is no activation step to skip. On every Firebase login the device registers itself in C_A Shield: if the device was revoked on the site, login is refused — even if the local database was edited to say the device is activated. If Firebase configuration is missing or invalid, choose `s` at the offline prompt to use local features without Firebase; cloud sign-in and sync are unavailable in that session. Firebase password input is masked and sent over HTTPS; it is never saved locally. Email/Password sign-in must be enabled in the Firebase Console. Use `off` to close C_A OS or `logout` to return to Firebase sign-in. The fullscreen Tkinter terminal uses a single black-and-white `Text` console with the `>>` prompt; F11 and Alt+F4 are ignored. After a successful login, the window opens straight to the desktop: it shows the Minecraft-face `bootlogo.png` splash, then the Cão Atrevido desktop in the same window, with no `start os` step — that command no longer exists. Its Start menu and taskbar provide local files, notes, settings, and a return to the terminal. The desktop's `Desligar` option closes the app. These window protections do not block Windows security shortcuts and are not a locked-down device mode.

If you prefer the simpler line-by-line REPL:

```sh
python main.py --terminal
```

The line-by-line mode uses the same first-run local-user setup and Firebase sign-in flow, but the desktop does not open there: after login you stay in the terminal, and `start os` is an unknown command (use `help` to see the available commands). On terminals with Python `readline`, it supports persistent up/down command history, Ctrl+R history search, and Tab completion for commands and common options; other terminals retain ordinary line input. Unknown commands offer a likely correction. `search <texto>` searches UTF-8 text files in the C_A workspace (up to 2,000 files, 1 MiB per file, and 100 displayed matches). SQLite stores command history keyed by Firebase UID, plus the local activation flag. Existing local account rows from earlier versions are retained but are no longer used to authenticate; they are never uploaded.

## Commands

- `help [comando]`, `history [1-100]`, `search <texto>`, `clear`/`cls`, `logout`, `off`
- `appstore list`, `appstore installed`, `appstore install <id>`, `appstore uninstall <id>` consultam, listam, instalam ou desinstalam aplicações opcionais; a instalação pede confirmação e explica que as aplicações executam com as permissões do utilizador. Instalar regista a aplicação na conta (`users/{uid}/installedApps/{appId}_{deviceId}`, um registo por aplicação e por dispositivo) e desinstalar apaga esse registo, por isso o site mostra «Já adicionada» com os dispositivos que a têm. Um pedido de instalação feito no site pode indicar um dispositivo (`targetDeviceId`); sem ele, qualquer dispositivo pode instalar — um pedido dirigido a outro dispositivo fica à espera. Se a aplicação já estiver instalada na mesma versão, o pedido é só registado, sem voltar a descarregar; se houver uma versão mais recente publicada, o pedido atualiza-a.
- After login, the Cão Atrevido desktop opens automatically in the window (there is no `start os` command any more). The desktop has the built-in apps — files, notes, Pixlet-Go browser, terminal, settings and the App Store; the admin account also sees the app publisher. The App Store's 15 optional apps (CodePode, calculator, offline games, calendar, tasks, timer, stopwatch, unit converter, color palette, text statistics, random numbers, system information, image viewer, Pomodoro, and PAixel AI) only appear in the Start menu and on the desktop after they are installed from the App Store — a fresh install shows none of them. The redesigned taskbar includes app search, pinned shortcuts, Firebase/local status, clock and direct access to settings; the searchable Start menu and desktop shortcuts expose the installed apps. Definições can change the light/dark theme, accent color, taskbar position/size/alignment, desktop icon size, wallpaper, and Explorer icon. These preferences are stored locally. The Start menu can launch a Windows `.exe` selected by the user. Online multiplayer is the terminal `multiplayer` command (tic-tac-toe over the Realtime Database); the old MIROBOTS multiplayer entry was only a placeholder and is gone.
- `pixlet-go` opens Pixlet-Go Browser; `pixlet-go update` updates it without opening.
- `osaccess` shows the safety-mode state; `osaccess normal` or `osaccess safety-mode` disables or enables it.
- `winaccess <comando do Windows>`; por exemplo, `winaccess dir`, `winaccess ipconfig` ou `winaccess notepad`
- `browse https://example.com`, `files`, `bbEditor`
- `load` opens the game catalog; `load guess` and `load math` start built-in games.
- `multiplayer host | open | join <código> | board <código> | play <código> <1-9> | leave <código>` plays tic-tac-toe (jogo do galo) with a friend over the Firebase Realtime Database: the host creates a session and shares the code, the guest joins with it. The host plays X and moves first. The Realtime Database must be enabled in the Firebase Console, with its address (`databaseURL`) in `firebase_config.json` and the draft rules in `site/realtime-database.rules.json` published — without it, multiplayer reports that the database is not configured and nothing blocks. The session code is the invitation: anyone signed in who knows it can join.
- `friends` lists your friends; `friends requests` lists incoming requests; `friends add @nick` sends a request by the @nick the site assigns each account (a raw Firebase UID still works); `friends accept @nick` / `friends decline @nick` answer a request; `friends remove @nick` removes a friend. A friendship is one shared document in the top-level Firestore collection `friendships`, id `userA_userB` (requester_target), pending until the target accepts. Only the two users in the record may read or write it — not even the admin. The same friends section exists on the site's account page. The rules in `site/firestore.rules` (`validFriendship`, `validFriendshipAccept`, the `nicks` registry) must be published in the Firebase Console — until then, requests are refused with a permission error and nothing blocks.
- `chat geral [mensagem]` reads or writes the general channel; `chat @nick [mensagem]` reads or writes the direct conversation with that friend (a raw UID still works) — without a message it shows the last 20 messages, with one it sends it (1–500 characters). Chat uses the Firebase Realtime Database, not Firestore: direct messages live under `chat/dm/{conv}/messages`, the general channel under `chat/general/messages`, each message only `{from, text, createdAt}` as the draft rules in `site/realtime-database.rules.json` validate. Direct messages are friends-only (an accepted friendship is required); the general channel is open to any signed-in user. The terminal never polls — run `chat` again to see new messages. The database must be enabled in the Firebase Console, with its address (`databaseURL`) in `firebase_config.json` and the draft rules published — without it, chat reports that the database is not configured and nothing blocks.
- `PAixel [pergunta]` opens the official PAixel chat in the browser; if you supply a question, C_A OS displays it for copying but does not send it automatically. The website sends chat prompts to Puter AI and stores its conversation in browser local storage.
- `USCinfo [estado|jogadores|motd]` reads public server status from the USC website; `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `cloud.register email@example.com`, `cloud.login email@example.com`, `cloud.logout`
- `implode false` creates a local SQLite backup; `implode true` uploads the cloud snapshot.
- `cloud.refresh` downloads and restores the cloud snapshot.
- `wiki` lists help guides and registered error IDs; `wiki terminal`, `wiki pixlet-go`, or `wiki CAO26x00001` opens an article.
- `language` shows the account language; `language pt` or `language en` changes it (Portuguese or English). The language follows the account: the same setting is used by the site, the terminal and the desktop, and it is also changeable on the account page of the site or in the desktop Settings app.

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

Error IDs use the stable `CAO26xNNNNN` format. The Wiki includes guides for startup, terminal commands, safety mode, Pixlet-Go, backups/sync, and errors covering Firebase configuration and payloads. The `wiki` command is available at the Firebase sign-in prompt as well as after login.

Admin terminal: the `admin` command is only for Miguel, the admin — the terminal checks the signed-in Firebase UID, not the email (the UID is named in `caoatrevido_os/admin.py`, `../site/firestore.rules` and `../site/app.js`; it is an identifier, not a secret). `admin` shows the account, device and premium status; `admin help` lists the commands; `admin premium grant <uid> <starter|premium|plus>` grants premium, `admin premium revoke <uid>` removes it and `admin premium show <uid>` shows it; `admin reports` lists the wiki reports, newest first; `admin accesslog <uid>` lists one account's sign-ins, newest first; `admin warnings` lists the hack warnings, newest first; `admin punish <uid> <warn|suspend|ban> <reason>` punishes an account, `admin unpunish <uid>` lifts it and `admin punishments [uid]` lists punishments. Admin commands are hidden from `help` and tab completion for everyone else, refused outright for non-admins, and blocked in safety mode. They never run OS commands or evaluate text as code. The real enforcement is the Firestore rules for premium and punishments (only the admin can write `premium/{uid}` and write punishments) and the Realtime Database rules for reports and warnings (only the admin can read them; reports written before the migration stay in Firestore under the old rules). The same commands exist remotely on the site (`../site/admin.html`), running in the browser with the admin's signed-in session. On a PC, `python main.py --admin` starts the OS directly in the terminal in admin mode (it implies `--terminal`, so no desktop window opens): after the normal sign-in, only the admin UID gets a session — any other account is signed out at once and refused with "Esta entrada é só para o administrador do C_A OS." The device-revocation and punishment checks run before the admin gate, so a revoked device or a suspended admin account is still refused first; the admin status is shown once at the start of the session. Admin mode never bypasses safety mode: it starts with safety mode off, and turning safety mode on during the session blocks the admin commands until it is turned off again.

Premium and profile: premium is earned, not bought — one verified linked account (USC or Pixlet) gives Premium Starter, both give Premium, and the admin (Miguel, Premium Plus) can grant any tier with `admin premium grant`. The tier is computed the same way in the OS (`caoatrevido_os/admin.py: compute_premium_tier`), on the site (`../site/premium.js: computeTier`) and in the Firestore rules (`computedTier()`); an active Pixlet premium does not count towards the C_A tier. Every account has a profile (`users/{uid}/profile/main`: display name 1–30 characters, bio up to 200, accent color, tier, and the @nick the site assigns — generated from the display name, unique in the `nicks/{nick}` registry, and how people find each other instead of by UID): Starter gets the profile (name + bio); Premium and Premium Plus also get an accent color (one of 8 fixed colors, shared by the OS and the site — see `caoatrevido_os/themes.py` and `../site/premium.js`), a colored name with a ★ Premium badge in terminal chat and the friends list (terminal and site), and the `ppt` rock-paper-scissors game in the terminal (`ppt <pedra|papel|tesoura>`, session score, hidden from help and tab completion for everyone else). Edit the profile on the site (account page, Profile section), in the installable app, with `perfil` in the terminal (`perfil`, `perfil nome <nome>`, `perfil bio <texto>`, `perfil cor <cor>`, `perfil nick <nick>`), or in desktop Settings (accent color, Premium/Plus only). Any signed-in user can read a profile; only the owner writes it, and the Firestore rules (`validProfile()`) refuse a tier that does not match the writer's real tier, so nobody can write themselves a fake premium tier. The current rules revision must be published by Miguel in the Firebase Console — until then, profile writes and nick claims are refused and everything stays on the default accent.

Access log: every successful Firebase sign-in writes one entry to the user's own Firestore access log (`users/{uid}/accessLog`) — when, from which device, with which method, never a password, token or code. The owner sees their own log on the account page of the site (`../site/conta.html`); the admin sees any user's log with `admin accesslog <uid>`. Failed sign-ins cannot reach Firestore (there is no session yet), so they are recorded locally in SQLite on that computer, with the email attempted and the reason only; the admin lists them with `accesslog`. A device revoked on the site also ends a running session: the OS re-checks its own device record every 5 minutes and on every cloud sync, and signs out immediately when the server says the device is revoked (a server that cannot be reached never ends a session on its own).

Auto-lock: after 15 minutes without terminal input the session locks and asks for the local account password to continue — never the Firebase password. `lock` locks immediately; `lock timeout <minutos>` shows or changes the timeout (0–480 minutes; 0 disables it), stored locally in `app_state`. The timer pauses while an install, update or sync the user started is running, and restarts after every command. In the window the lock is a fullscreen overlay; in `--terminal` mode the prompt appears in the terminal. The lock never fires at the login prompt, in tests, or without a local account to unlock with.

Login approval (2FA via the site): on the account page of the site (`../site/conta.html`), in the notification centre, each user can turn on login approval for their own account. When it is on, every OS sign-in waits up to 5 minutes for the owner to approve it there (device name and time shown, Aprovar/Recusar buttons, recent decisions listed); a denial, timeout or cancel refuses the session at once and signs out. The setting lives in `users/{uid}/settings/security` (`loginApproval` bool) and the requests in `users/{uid}/loginApprovals/{requestId}` (random id, device id + name, timestamp, status pending/approved/denied); only the owner reads or writes them — not even the admin can approve or switch off another user's approval. If the user loses access to their site session, recovery is turning approval off from another signed-in site session, or deleting `users/{uid}/settings/security` in the Firebase Console. Until the new Firestore rules are published the OS cannot read the setting, so it signs in without approval and says so in a warning line. There are no TOTP codes and no authenticator app in this flow.

Hack warnings and punishments: a signed-in user sends a hack warning from the C_A Shield tab on the site (`../site/conta.html`) — what happened (10–1000 characters) and, optionally, the UID of the account it is about (empty means their own account). Warnings live in the Realtime Database (`hackWarnings/{pushId}`: `uid`, `targetUid`, `message`, `email`, `createdAt`) and only the admin reads all of them (admin section of the account page, or `admin warnings`). Warnings written before the migration stay in Firestore under the reporter's own area (`users/{uid}/hackWarnings/{warningId}`) and are not shown in the new views. Punishments live in one record per user (`punishments/{uid}`: `type`, `reason` 3–500 characters, `issuedBy`, `issuedAt`, `active`; no expiry) and only the admin writes them. `warn` is a formal warning the user sees at login and on the account page and blocks nothing; `suspend` refuses OS sign-in with the reason shown until lifted; `ban` is a suspension plus revoking every device of the account and removing its premium grant. The OS enforces a suspension at login and re-checks the punishment record every 5 minutes and on every cloud sync, so a punishment applied mid-session ends it at the next check (a server that cannot be reached never ends a session on its own). The reason is always shown to the punished account. The site shows the notice but cannot block Firebase Auth sign-in itself — the OS is the gate. A wrongly punished user reports it with a hack warning, which is the channel to the admin today; only the admin can lift a punishment (`admin unpunish <uid>` deletes the record).

Per-account language: each account has a default language, Portuguese (`pt`) or English (`en`), stored in `users/{uid}/settings/preferences` (`language`, `updatedAt`) and readable/writable only by the owner — not even the admin. Portuguese is the default when the setting was never written. The setting follows the account: change it on the account page of the site (next to the notification centre), with `language` / `language pt` / `language en` in the terminal, or in the desktop Settings app, and the other surfaces follow — the OS reads it at every sign-in and every cloud sync (and `language` without arguments re-reads it), the site reads it when the session starts. Changing it is allowed in safety mode: it only writes the signed-in user's own preference and never runs anything or touches another account. Translated so far: the site navigation and account page, the terminal sign-in flow (prompts after sign-in, login-approval and lock messages, the `language` command itself) and the desktop (Start menu, taskbar, notification hub, settings, lock overlay). The sign-in prompts before the account is known are still Portuguese, and everything not yet translated stays in Portuguese — the OS strings live in `caoatrevido_os/languages.py` and the site strings in `site/lang.js`, one source of truth per codebase, with a test enforcing that every key exists in both languages. Until the new Firestore rules are published the setting cannot be read or written, so every surface stays in Portuguese and nothing blocks.

The updater verifies downloaded application files against GitHub tree hashes and preserves local data, Firebase configuration, admin settings, and browser profile data. Update failures are recorded in the supervisor summary; the terminal is restarted even if an update fails. Internet access and public repositories are required. The Windows `C_A_OS.bat` launcher starts the Tkinter window without leaving a console window open. The app does not disable operating-system security shortcuts.

## Firebase Cloud Sync

The repository includes `firebase_config.json`, the public Firebase web-app configuration required for sign-in and cloud sync on fresh downloads. It contains a client API key, not an administrative credential or service-account key. Do not put private keys or service-account credentials in this file. The desktop reuses the authenticated C_A OS session; Firebase Analytics and Cloud Storage are not used.

The desktop app set is a Python/Tkinter reimplementation inspired by the MIROBOTS apps (calculator, text editor, CodePode, settings, and games): [MCAI14/MIROBOTS](https://github.com/MCAI14/MIROBOTS), licensed under MIT. This desktop does not run host shutdown/restart commands.

In the Firebase Console for `pixelcloudarchive`:

1. Enable **Authentication > Sign-in method > Email/Password**.
2. Create the default **Cloud Firestore** database.
3. Publish rules that restrict sync data per user (each user can only read and write their own documents):

```text
rules_version = '2';
service cloud.firestore {
	match /databases/{database}/documents {
		match /users/{userId}/sync/{documentId} {
			allow read, write: if request.auth != null && request.auth.uid == userId;
		}
		match /users/{userId}/devices/{deviceId} {
			allow read, write: if request.auth != null && request.auth.uid == userId;
		}
	}
}
```

The full draft rules, including the devices subcollection, linked
accounts and the admin-only premium records, are in
`../site/firestore.rules` (draft only, not deployed).

### No activation document

There is no activation-token document any more: the app does not read or write `systemConfig/accessKeys`, and no token file or provisioning command exists. If your Firebase project still has that old document from the previous version, it is dead data — the OS and the site never touch it. Delete it in the Firebase Console (**Firestore Database > Data > systemConfig > accessKeys > Delete document**) to remove the plaintext tokens from your project. See `SECURITY.md` for the exact steps. Once signed in, `implode true` uploads the workspace snapshot.

Firebase passwords are managed by Firebase Authentication and never saved in the local SQLite database. The Firebase ID token stays in memory until logout or session end.

The sync document is `users/{Firebase UID}/sync/state`. The sync snapshot contains up to 200 UTF-8 `.txt` files from `data/workspace/` (including nested folders) and up to 500 command/output history entries; no local account records or password hashes are uploaded. Saving a note in `bbEditor` uploads the text snapshot when online; `implode true` uploads it manually. `cloud.refresh` overwrites matching remote `.txt` paths and restores history, but leaves extra local files untouched. Uploads larger than 700 KiB are rejected. Firebase API keys identify the client app and are not secret; access control is enforced by Authentication and Firestore Security Rules.

## Website

The `../site/` folder (at the repository root) is the C_A Shield
website: static pages (no build step, no npm) where you sign in with
the same Firebase account and see your account (email, UID, account
created date, last sign-in), change your password, manage your
devices, and link your USC and Pixlet accounts for Premium. The site
never shows passwords. Full instructions are in `../site/README.md`;
the short version:

```sh
cd ../site
python3 -m http.server 8000
# open http://localhost:8000
```

`../site/firebase-config.js` is committed on purpose: it carries the
same public Firebase web identifiers already published in this
folder's `firebase_config.json`, and Netlify needs the file in the
repository to deploy caoos.netlify.app. Never put passwords or tokens
in the site. `../site/firestore.rules` is a draft only — it is **not
deployed**. The site is hosted on Netlify (publish directory `site/`,
no build command); the Netlify instructions are in `../site/README.md`.

**C_A Shield, end to end:** on Firebase login the OS generates a
per-device ID once (stored locally, never regenerated) and registers
the device in Firestore under `users/{uid}/devices/{deviceId}` with
its name, last seen time, activation state and OS version. The site
lists those devices; from there you can rename, revoke or remove one.
A revoked device cannot sign in again until it is un-revoked on the
site, even if its local database says it is activated. Activation is
per-device: a stolen account password alone does not help if the device
is revoked. Registration is best-effort — if Firestore is unreachable,
login still continues and a short message is shown.

## How to check the security yourself

Don't take the protections on trust — run the checks:

```sh
# the self-check: 10 local checks, PASS/FAIL each, no network needed
python3 -m caoatrevido_os.security_audit

# the full test suite, including the attacker tests in tests/test_security.py
python3 -m unittest discover -s tests -v
```

The self-check attacks the real code: it tries a revoked device, a
local database with the activated flag flipped to 1, a changed device
ID, 5 wrong passwords in a row, a weak registration password, and the
site files and Firestore rules. `SECURITY.md` explains what is
protected, what is not (for example, someone with full admin access to
the computer), and what to do if you are hacked again.

## Tests

macOS:

```sh
python3 -m unittest discover -s tests -v
```

Windows:

```powershell
python -m unittest discover -s tests -v
```
