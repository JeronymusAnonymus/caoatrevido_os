# caoatrevido_os

The C_A OS repository, from the C_A Studios.

## Layout

- **`cao_atrevido_os/` — the OS.** The Python Tkinter desktop
  simulation: `main.py`, the `caoatrevido_os/` package, `tests/`,
  `firebase_config.json`, `SECURITY.md` and the OS `README.md`.
  Everything about running, testing and checking the OS is in
  `cao_atrevido_os/README.md`; start there.
- **`site/` — the website.** The C_A Shield site (account, devices,
  linked accounts, Premium), published to
  https://caoos.netlify.app. Static pages, no build step. See
  `site/README.md`.

`netlify.toml` at the root deploys `site/` to Netlify on every push
to `main`. `firebase.json` and `functions/` hold an old Firebase
Functions draft that is not used and must not be deployed.
