# C_A OS App Store packages

This folder contains the optional desktop apps prepared for
`JeronymusAnonymus/ca-os-appstore`. It is staged inside the C_A OS repository
so the packages can be reviewed and copied when publishing the app-store repo.

## Publishing

Copy the contents of this folder to the root of the public app-store repository.
The resulting repository layout must be:

```text
apps/
  calculator/
    manifest.json
    main.py
  ...
runtime/
  caos_app_runtime.py
```

Keep the `runtime/` directory at repository root. The C_A OS installer downloads
that shared runtime alongside each app and verifies all files against the
selected Git commit's Git blob hashes.

## Package format

Each `apps/<id>/manifest.json` has:

- `id`: one of the catalog IDs below.
- `version`: display version string.
- `entrypoint`: relative Python entrypoint.
- `files`: all app-specific source files required at runtime.
- `dependencies`: optional PyPI package names with optional version constraints.

Apps run as separate Python processes, with a per-app virtual environment and
working directory under `data/apps/store/<id>/data`. The shared runtime currently
uses only Python's standard library and Tkinter.

## Prepared apps

`codepode`, `calculator`, `games`, `calendar`, `tasks`, `timer`, `stopwatch`,
`converter`, `colors`, `text_stats`, `random`, `system`, `images`, `pomodoro`,
and `paixel`.

The code runs with the signed-in desktop user's operating-system permissions.
A virtual environment separates Python dependencies; it is not a security
sandbox. Review package source before publishing or installing it.
