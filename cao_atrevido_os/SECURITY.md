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
  locally after the server has seen it.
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
  treated as premium. Linked USC / Pixlet accounts are verified by
  signing in to those accounts inside the site — but the rules can
  only check the shape of a link, not prove the second sign-in
  happened, so a link is a displayed claim and never the thing that
  enforces premium.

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
  not revoke Firebase ID tokens themselves: a device that is already
  signed in keeps its Firebase session until it expires or the user
  signs out. Revocation blocks the *next* sign-in, it does not kick
  out an already-running session. (There is no Admin SDK in this
  project, and adding one would need a server or a paid Firebase
  plan.)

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
