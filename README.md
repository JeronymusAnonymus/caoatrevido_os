# C_A OS

A free, bootable Linux operating system by **C_A Studios**
(Cao_Atrevido), honestly based on **Debian 13**.

- **Downloadable ISO: 27.12.63 build 132** (the update channel may be newer; after installing, C_A Update brings you current) —
  ISO designed to boot with **Secure Boot on** (Microsoft-signed shim +
  Debian-signed GRUB). **Beta: real-PC USB boot still being tested —
  testers wanted.**
- **Full English translation (27.12.53):** website/app auto-detect
  browser language (non-Portuguese → English, PT/EN selector on every
  page) and the OS desktop speaks English (Settings → Time & language).
- **Website / download:** https://jeronymusanonymus.github.io/caoatrevido_os/
- **ISO:** https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/cao-os-0.1-amd64.iso
- **C_A Launcher** (Minecraft, 3.1.0 + HUD 1.7.0):
  https://github.com/JeronymusAnonymus/C_A-Launcher

## Layout

- **`os-image/` — the Linux OS.** ISO build recipe, rootfs overlay
  (desktop shell, `cao-*` commands, installer, updater) and
  `VERSION.json`. The ISO itself is built by GitHub Actions and
  published to the `iso-latest` release; it is not in this repo.
- **`site/` — the website and web app** (account, C_A Shield,
  Mensagens, store, wiki, download), published to GitHub Pages.
- **`cao_atrevido_os/` — archived.** The old Python Tkinter desktop
  simulation, archived on 18 Dec 2026 in favour of the real Linux
  OS. Kept for history; not the current system.
- **`kernel/` — C_A Kernel 0.2**, an experimental custom kernel
  beside Debian (proven in QEMU; Debian remains the default).

Every update, old ones included, is documented on the site
(`site/atualizacoes.html` / `site/updates.json`) and in the OS
(Definições → C_A Update).

## Licence and code signing

MIT licence (see `LICENSE`). Windows binaries are currently
unsigned; free signing via SignPath Foundation is in progress —
see `CODE-SIGNING-POLICY.md` and `signing/`. Verify downloads
with the `SHA256SUMS.txt` published with every release.
