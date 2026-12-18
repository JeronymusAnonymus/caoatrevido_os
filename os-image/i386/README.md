# C_A OS i386 — Edição Browser (v86)

ISO pequena de terminal, 32 bits, para arrancar na página VM do site
(v86/WebAssembly no browser do utilizador). **6,7 MiB.**

- Kernel Linux 6.1.0-47-686-pae (Debian bookworm; o trixie já não publica
  kernel i386) + busybox estático 1.37 (trixie) + isolinux.
- Terminal C_A: banner "Hey!", comandos `ajuda`, `versao`, `sobre`, `apps`
  e shell busybox completo. Sem rede, sem disco persistente, sem gráfico —
  para o OS completo usa a ISO amd64.
- Build sem root: `bash build-i386.sh` descarrega os .deb fixados do
  Debian, monta o initramfs (`mkinitrd.py`) e escreve a ISO El Torito
  com xorriso (`-boot-info-table`; a ISO do `make_iso.py` manual não
  arrancava no SeaBIOS/v86 — "Could not read from CDROM"). Saída em
  `out/cao-os-i386.iso`. Arranque provado em QEMU i386 e no v86 (node).
- Alojamento: a release `i386-v1` no GitHub não serve para a página VM
  (sem CORS para outros sites: "failed to fetch"), por isso a ISO vai
  embutida no site em base64 por partes (`site/vm-iso/parte-*.txt`,
  mesma origem) e o botão "Arrancar C_A OS i386" monta-a no browser.
  Ao reconstruir a ISO, regenerar as partes. A release continua como
  download direto do ficheiro.
