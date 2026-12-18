# C_A OS i386 — Edição Browser (v86)

ISO pequena com **desktop gráfico**, 32 bits, para arrancar na página VM
(v86/WebAssembly no browser do utilizador). **~6,8 MiB.**

- Kernel Linux 6.1.0-47-686-pae (Debian bookworm; o trixie já não publica
  kernel i386) + busybox estático 1.37 (trixie) + isolinux.
- **Desktop gráfico** (`desktop.c`, freestanding sem libc, framebuffer
  VESA 800x600 via `vga=788`): barra superior com relógio, relógio grande,
  dock com 6 apps (Terminal, Ficheiros, Notas, Relógio, Ajuda, Sobre),
  setas escolhem, Enter abre janela, Esc fecha, Q sai para o terminal.
  Arranca sozinho se `/dev/fb0` existir; no terminal, comando `grafico`.
- Terminal C_A: banner "Hey!", comandos `ajuda`, `versao`, `sobre`, `apps`,
  `grafico` e shell busybox completo. Sem rede nem disco persistente —
  para o OS completo usa a ISO amd64.
- Build sem root (precisa gcc -m32): `bash build-i386.sh` descarrega os .deb fixados do
  Debian, monta o initramfs (`mkinitrd.py`) e escreve a ISO El Torito
  com xorriso (`-boot-info-table`) ou, sem xorriso, pycdlib
  (`make_iso_pycdlib.py`); a ISO do `make_iso.py` manual não arrancava
  no SeaBIOS/v86 — "Could not read from CDROM". Saída em
  `out/cao-os-i386.iso`. Arranque provado em QEMU i386 e no v86 (node).
- Alojamento: a release `i386-v1` no GitHub não serve para a página VM
  (sem CORS para outros sites: "failed to fetch"), por isso a ISO vai
  embutida no site em base64 por partes (`site/vm-iso/parte-*.txt`,
  mesma origem) e o botão "Arrancar C_A OS i386" monta-a no browser.
  Ao reconstruir a ISO, regenerar as partes. A release continua como
  download direto do ficheiro.
