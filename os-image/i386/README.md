# C_A OS i386 — Edição Browser (v86)

ISO pequena de terminal, 32 bits, para arrancar na página VM do site
(v86/WebAssembly no browser do utilizador). **6,7 MiB.**

- Kernel Linux 6.1.0-47-686-pae (Debian bookworm; o trixie já não publica
  kernel i386) + busybox estático 1.37 (trixie) + isolinux.
- Terminal C_A: banner "Hey!", comandos `ajuda`, `versao`, `sobre`, `apps`
  e shell busybox completo. Sem rede, sem disco persistente, sem gráfico —
  para o OS completo usa a ISO amd64.
- Build sem root e sem xorriso: `bash build-i386.sh` descarrega os .deb
  fixados do Debian, monta o initramfs (`mkinitrd.py`) e escreve a ISO
  El Torito (`make_iso.py`). Saída em `out/cao-os-i386.iso`.
- Alojamento: asset `cao-os-i386.iso` da release `i386-v1` no GitHub;
  a página VM arranca-a por streaming (botão "Arrancar C_A OS i386").
