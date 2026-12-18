#!/bin/bash
# C_A OS i386 - Edicao Browser (v86): ISO pequena com desktop grafico, 32 bits.
# Kernel Debian bookworm 686-pae (trixie ja nao tem kernel i386) + busybox
# estatico (trixie) + isolinux. ISO El Torito via xorriso (boot-info-table
# correto; o make_iso.py manual nao arrancava no SeaBIOS/v86).
# Saida: out/cao-os-i386.iso (+ SHA256SUMS.txt)
set -euo pipefail
cd "$(dirname "$0")"
WORK="${WORK:-$PWD/.work}"; OUT="${OUT:-$PWD/out}"; mkdir -p "$OUT" "$WORK/debs" "$WORK/x"
BASE=https://deb.debian.org/debian
DEBS="pool/main/l/linux-signed-i386/linux-image-6.1.0-47-686-pae_6.1.170-3_i386.deb
pool/main/b/busybox/busybox-static_1.37.0-6+b9_i386.deb
pool/main/s/syslinux/isolinux_6.04~git20190206.bf6db5b4+dfsg1-3.1_all.deb
pool/main/s/syslinux/syslinux-common_6.04~git20190206.bf6db5b4+dfsg1-3.1_all.deb"
for d in $DEBS; do
  f="$WORK/debs/$(basename "$d")"
  [ -s "$f" ] || curl -fL -o "$f" "$BASE/$d"
  dpkg-deb --fsys-tarfile "$f" | tar -x -C "$WORK/x" ./boot ./usr/bin/busybox ./usr/lib/ISOLINUX ./usr/lib/syslinux/modules/bios/ldlinux.c32 2>/dev/null || true
done
# initramfs: busybox + init C_A
R="$WORK/rootfs"; rm -rf "$R"; mkdir -p "$R"/{bin,sbin,proc,sys,dev,etc,root,tmp}
cp "$WORK/x/usr/bin/busybox" "$R/bin/busybox"; chmod +x "$R/bin/busybox"
for a in sh ls cat echo clear mount hostname uname free awk setsid cttyhack sleep vi ps df clear poweroff reboot mkdir rm cp mv grep head tail wc date id env; do
  ln -sf busybox "$R/bin/$a"; done
cp init "$R/init"; chmod +x "$R/init"
# desktop grafico freestanding (framebuffer), sem libc
gcc -m32 -nostdlib -static -ffreestanding -fno-stack-protector -Os -s -o "$R/bin/desktop" desktop.c
chmod +x "$R/bin/desktop"
cp motd ajuda "$R/etc/"; cp profile "$R/etc/profile"; cp profile "$R/root/.profile"
echo "C_A OS i386 (Edicao Browser)" > "$R/etc/os-release"
python3 mkinitrd.py "$R" "$WORK/initrd.gz"
# ISO tree (nomes 8.3)
I="$WORK/iso"; rm -rf "$I"; mkdir -p "$I/isolinux"
cp "$WORK/x/usr/lib/ISOLINUX/isolinux.bin" "$I/isolinux/"
cp "$WORK/x/usr/lib/syslinux/modules/bios/ldlinux.c32" "$I/isolinux/"
cp "$WORK"/x/boot/vmlinuz-* "$I/vmlinuz"
cp "$WORK/initrd.gz" "$I/initrd.gz"
cat > "$I/isolinux/isolinux.cfg" <<'CFG'
DEFAULT cao
PROMPT 0
TIMEOUT 10
LABEL cao
  KERNEL /vmlinuz
  APPEND initrd=/initrd.gz console=tty0 console=ttyS0,115200 quiet vga=788
CFG
if command -v xorriso >/dev/null 2>&1; then
  xorriso -as mkisofs -o "$OUT/cao-os-i386.iso" \
    -b isolinux/isolinux.bin -c isolinux/boot.cat \
    -no-emul-boot -boot-load-size 4 -boot-info-table \
    -J -R -V "C_A OS I386" "$I"
elif python3 -c "import pycdlib" 2>/dev/null; then
  python3 make_iso_pycdlib.py "$OUT/cao-os-i386.iso" "$I"
else
  echo "AVISO: sem xorriso nem pycdlib, a usar make_iso.py (pode nao arrancar)" >&2
  python3 make_iso.py "$OUT/cao-os-i386.iso" "$I"
fi
(cd "$OUT" && sha256sum cao-os-i386.iso > SHA256SUMS.txt && ls -lh cao-os-i386.iso && cat SHA256SUMS.txt)
