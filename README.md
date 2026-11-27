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

The first run asks you to create a local account. Password input is hidden, and the password is stored as a salted PBKDF2 hash. The SQLite database, command history, notes, and local backups stay inside `data/` in this project folder. Firebase sign-in is a separate, optional account.

## Commands

- `help`, `logout`, `off`
- `osaccess normal` or `osaccess safety-mode`
- `winaccess editor`, `winaccess browser`, `winaccess files`
- `browse https://example.com`, `files`, `bbEditor`
- `load <game>`, `PAixel <question>`, `USCinfo <topic>`, `SOS`
- `uimode`, `update_check`, `.lunar.client.files`, `.minecraft.files`
- `cloud.register email@example.com`, `cloud.login email@example.com`, `cloud.logout`
- `implode false` creates a local SQLite backup; `implode true` uploads the cloud snapshot.
- `cloud.refresh` downloads and restores the cloud snapshot.

`files` lists the local C_A workspace. `bbEditor` accepts lines until `.save` or `.cancel`. `uimode` toggles ANSI prompt color. `browse` opens only an `http://` or `https://` address in the default browser. `winaccess` maps to built-in C_A terminal features and never executes arbitrary OS commands. `off` closes C_A OS; it does not shut down the computer.

The game, AI, information, and update commands are offline placeholders. Automatic startup is not included in this terminal-only version because it needs an interactive terminal for login and commands.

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

The Firestore document is `users/{Firebase UID}/sync/state`. It contains only the C_A note and up to 500 command/output history entries; it never includes local account records, salts, or password hashes. `cloud.refresh` replaces the current local note and command history with that snapshot. Uploads larger than 700 KiB are rejected. Firebase API keys identify the client app and are not secret; access control is enforced by Authentication and Firestore Security Rules.

## Tests

macOS:

```sh
python3 -m unittest discover -s tests -v
```

Windows:

```powershell
py -m unittest discover -s tests -v
```
