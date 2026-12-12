# C_A Shield — threat model

C_A OS is a desktop app written in Python, not a real operating system.
Its protections are made as hard as we can make them in a desktop app —
they are **not inviolable or unbreakable**, and nothing in this file
claims they are. This page says what is protected, what is not, and
what to do if you are hacked again.

## What C_A Shield protects against

- **Stolen account password.** Signing in also needs the device: on
  Firebase login the OS checks the device record in Firestore
  (`users/{uid}/devices/{deviceId}`). If that device was revoked on
  the website, the session is refused and the Firebase session is
  logged out. A password alone is not enough.
- **Revoked device.** Revoke a device on the site and it cannot sign
  in again until it is un-revoked there. A device that was revoked
  once also refuses offline, because the revoked flag is cached
  locally after the server has seen it. A revocation also ends a
  session that is already running: the OS re-checks its own device
  record every 5 minutes and on every cloud sync, and signs out
  immediately when the server says the device is revoked.
- **Sign-ins leave a trace.** Every successful Firebase sign-in
  writes one entry to the user's own Firestore access log
  (`users/{uid}/accessLog`): when, from which device, with which
  method — never a password, token or code. The owner sees their
  own log on the account page; the admin sees any user's log with
  `admin accesslog <uid>`. Failed sign-ins never reach Firestore
  (there is no session yet): they stay in a local SQLite log on
  that computer, with only the email attempted and the reason,
  visible only to the admin with `accesslog`. The draft rules say
  who may read or write each log; until they are published, the
  Firestore log is not enforced.
- **Auto-lock.** After 15 minutes without terminal input the
  session locks and asks for the LOCAL account password to
  continue — never the Firebase password. `lock` locks at once;
  `lock timeout <minutos>` changes the timeout (0–480 minutes,
  0 disables it). The timer pauses while an install, update or
  sync the user started is running, and restarts after every
  command, so a long operation is never interrupted. The lock
  does not sign out of Firebase: it only asks for the local
  password. It never fires at the login prompt, in tests, or
  before a session has a local account to unlock with.
- **Login approval (2FA via the site).** Each user can turn on
  login approval on the account page: every OS sign-in then
  waits up to 5 minutes for the owner to approve it in the
  notification centre (device name and time shown), and a denial
  or timeout refuses the session at once. There are no codes and
  no authenticator app. The setting and the requests live under
  the user's own Firestore area and only the owner reads or
  writes them — not even the admin can approve or switch off
  another user's approval. Honest limits: approval needs the
  site reachable; a request that is never answered expires and
  the login fails; if the user loses access to their site
  session they cannot approve (recovery: turn approval off from
  another signed-in site session, or delete
  `users/{uid}/settings/security` in the Firebase Console). And
  until the new Firestore rules are published, the OS cannot
  read the setting, so it signs in without approval — with a
  warning line. The raw Firebase ID token is still not revoked
  by any of this (see the revocation limit above).
- **Hack warnings and punishments.** A signed-in user can send a
  hack warning from the C_A Shield tab on the site (what happened,
  10–1000 characters, plus the UID of the account it is about, or
  empty for their own account); the warning is stored in the
  Realtime Database (`hackWarnings/{pushId}`) and only the admin
  sees all warnings (`admin warnings` in the OS or the remote
  terminal, or the admin section of the account page). Warnings
  written before the migration stay in Firestore under the
  reporter's own area (`users/{uid}/hackWarnings`) and are not
  shown in the new views. The
  admin can punish an account with `admin punish <uid>
  <warn|suspend|ban> <reason>`: `warn` is a formal warning the
  user sees at login and on the account page and blocks nothing;
  `suspend` refuses OS sign-in with the reason shown until the
  admin lifts it (`admin unpunish <uid>`); `ban` is a suspension
  plus revoking every device of the account and removing its
  premium grant. Punishments never expire and the reason is always
  shown to the punished account — never secret. The OS enforces a
  suspension at login and re-checks the punishment record every
  5 minutes and on every cloud sync, so a punishment applied
  mid-session ends it at the next check. Honest limits: the site
  shows the notice but cannot block Firebase Auth sign-in itself
  — the OS is the gate; a punishment that cannot be read (server
  unreachable, or the new rules not published yet) fails open and
  the session continues; and the admin is the only person who can
  lift a punishment — a wrongly punished user reports it with a
  hack warning, which is the channel to the admin today.
- **Tampering with the local database.** Activation is
  server-authoritative: the local SQLite `activated=1` flag is only a
  copy of the server's device record. Editing the local database to
  flip that flag does **not** activate a device by itself — the
  server record decides, and a revoked record refuses the sign-in
  regardless of the local flag. Deleting or changing the stored device
  ID registers a *new* device, visible on the site, that does not
  inherit the old device's activation. There is no token gate to
  bypass any more: the 12-token system was removed entirely.
- **Brute-force Firebase login.** After 5 failed Firebase sign-ins in
  one app session, the login prompt stops offering immediate retries
  and tells the user to wait and try again later. The lockout also
  applies to a fresh login attempt in the same session.
- **Weak passwords.** Firebase accounts can only be created with a
  password of at least 12 characters, confirmed. Local accounts still
  need at least 8 characters.
- **Another user reading your devices.** The draft Firestore rules in
  `../site/firestore.rules` only allow a user to read and write their
  own `users/{userId}/devices` — nobody can list or revoke another
  user's devices, even if they know the other user's UID.
- **Premium that nobody can grant themselves.** Premium lives only in
  `premium/{uid}` records, which the draft rules let only the admin
  (Miguel's C_A account, the highest elevation, Premium Plus) write.
  A premium flag written in your own `users/{uid}` document is never
  treated as premium. The tier itself (Starter / Premium / Plus)
  is computed the same way in the OS, on the site and in the rules
  (`computedTier()`): an admin grant, or 1 / 2 verified linked
  accounts (USC / Pixlet). Linked accounts are verified by signing
  in to those accounts inside the site — but the rules can only
  check the shape of a link record, not prove the second sign-in
  happened, so the link-based part of the tier rests on the site's
  sign-in flow, while grants stay admin-only. The perks are
  cosmetic (profile, accent color, badge) plus a terminal game;
  no security decision depends on the tier.

## What it does NOT protect against

- **Someone with full admin or physical access to the computer.**
  They can read the local database, copy the device ID, read the
  source code, or replace the app itself. No desktop app can stop
  its own administrator; the protections above assume the attacker
  does not control the computer the OS runs on.
- **The Firebase project owner, or a compromised Firebase project.**
  The project owner (and anyone with the Firebase Console) can read
  your Firestore data, change the rules, and revoke or un-revoke
  devices.
  If the Firebase project itself is compromised, revoke from there
  first (see below).
- **A device that was never seen revoked, while offline.** If a
  device was revoked on the site but has never been online since, and
  its local cache does not know about the revocation, an offline
  session can still start. This is a known limitation: the OS cannot
  ask the server while it is offline.
- **The old token document, if it is still in your Firebase
  project.** The 12-token system was removed from the code, but the
  old document `systemConfig/accessKeys` still exists in Firestore
  until you delete it — and it still contains the 12 tokens in
  plaintext. The OS and the site never read or write it any more,
  so deleting it breaks nothing. Delete it in the Firebase Console:
  **Firestore Database > Data > systemConfig > accessKeys > Delete
  document** (and delete the `systemConfig` collection afterwards if
  it becomes empty). Do this as soon as you can; until then, anyone
  who could already read that document still has the old tokens,
  but they are useless now — there is no code left that accepts them.
- **Session revocation via the Admin SDK.** The site and the OS do
  not revoke Firebase ID tokens themselves: the raw token of a
  device that is already signed in stays valid until it expires
  (there is no Admin SDK in this project, and adding one would
  need a server or a paid Firebase plan). What the OS does do:
  after login it re-checks its own device record every 5 minutes
  and on every cloud sync, and if the server says `revoked=true`
  it signs out immediately and returns to the login screen. So a
  revocation ends a running OS session within minutes — but the
  token itself is not invalidated server-side, and a session that
  never talks to the server again (offline) keeps running until
  its token expires.
- **The Realtime Database, until it is enabled and its rules are
  published.** Multiplayer and terminal chat use the Firebase
  Realtime Database, which is a different database from Firestore
  and is NOT enabled in this project yet — the database does not
  exist, so both features report that it is not configured and
  nothing else happens. When you enable it (Firebase Console >
  Realtime Database), publish the draft rules in
  `site/realtime-database.rules.json` before anyone plays: until
  then, the default rules would let any signed-in user read and
  write the whole database. Even with the draft rules, anyone
  signed in who knows a game session code can read that session
  and join it — the code is the invitation, not a password — and
  the general chat channel is readable by every signed-in user.

## Verify it yourself

```sh
python3 -m caoatrevido_os.security_audit
python3 -m unittest discover -s tests -v
```

The self-check runs the attacks above against the local code and
prints PASS/FAIL per check. The adversarial tests live in
`tests/test_security.py` and the static site checks in
`tests/test_site.py`.

## If you are hacked again

1. **Revoke the device on the site** (`../site/` — Devices tab). That
   blocks its next sign-in.
2. **Change the Firebase password** — on the site (Account tab, with
   re-authentication) or in the Firebase Console.
3. **Delete the old token document** if you have not already:
   in the Firebase Console, **Firestore Database > Data >
   systemConfig > accessKeys > Delete document**. The tokens in it
   are dead — no code accepts them any more — but there is no reason
   to leave plaintext secrets in your project.
4. **Check the Devices tab** for devices you do not recognise — a
   changed device ID shows up as a new device, which is how you spot
   it.
5. If the Firebase project itself looks compromised, change the
   project owner's password and review the Firebase Console (Auth
   users and Firestore rules) before trusting the OS again.
