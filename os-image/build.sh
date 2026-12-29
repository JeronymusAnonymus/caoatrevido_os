#!/bin/bash
# Constrói a ISO arrancável do C_A OS (fase 1 — terminal).
#
# Base: Debian 13 (trixie) minimal via debootstrap + live-boot.
# A máquina arranca direto para o terminal do C_A OS (autologin tty1).
# BIOS e UEFI (grub-mkrescue híbrido).
#
# Uso:  sudo ./build.sh
# Requisitos (Debian/Ubuntu): debootstrap squashfs-tools grub-pc-bin
#   grub-efi-amd64-bin xorriso mtools
# Saída: out/cao-os-0.1-amd64.iso  (nunca entra no git)
set -euo pipefail
# Erro visivel nas anotacoes do GitHub Actions (o tail do log corta
# e a ISO #7 so mostrou a instalacao do mingw, sem a causa):
trap 'echo "::error::build.sh falhou na linha $LINENO: $BASH_COMMAND"' ERR
umask 022

cd "$(dirname "$0")"
SUITE="${SUITE:-trixie}"
MIRROR="${MIRROR:-http://deb.debian.org/debian}"
ARCH=amd64
# BUILD_DIR pode apontar para fora do repo se o filesystem da home
# não permitir chown (ex.: BUILD_DIR=/opt/cao-build ./build.sh).
BUILD="${BUILD_DIR:-$PWD/build}"
ROOTFS="$BUILD/rootfs"
ISODIR="$BUILD/iso"
OUT="$PWD/out"
ISO="$OUT/cao-os-0.1-amd64.iso"
REPO_OS="$(cd ../cao_atrevido_os && pwd)"

if [ "$(id -u)" -ne 0 ]; then
    echo "Erro: corre com sudo (debootstrap/chroot precisam de root)." >&2
    exit 1
fi
for tool in debootstrap mksquashfs grub-mkimage xorriso mformat mcopy mmd; do
    command -v "$tool" >/dev/null || {
        echo "Erro: falta '$tool'. Instala: debootstrap squashfs-tools grub-pc-bin grub-efi-amd64-bin xorriso mtools" >&2
        exit 1
    }
done

mkdir -p "$BUILD" "$OUT"

# 1) Sistema base Debian minimal ------------------------------------------
if [ ! -e "$ROOTFS/.cao-debootstrap-done" ]; then
    rm -rf "$ROOTFS"
    debootstrap --arch="$ARCH" --variant=minbase "$SUITE" "$ROOTFS" "$MIRROR"
    touch "$ROOTFS/.cao-debootstrap-done"
fi

# 2) Código do C_A OS ------------------------------------------------------
# O terminal guarda dados em <código>/data, por isso /opt/cao-os
# pertence ao utilizador cao (o chroot-setup faz o chown).
rm -rf "$ROOTFS/opt/cao-os"
mkdir -p "$ROOTFS/opt/cao-os"
cp "$REPO_OS/main.py" "$REPO_OS/firebase_config.json" "$REPO_OS/admin_email.txt" \
   "$REPO_OS/bootlogo.png" "$ROOTFS/opt/cao-os/"
cp -r "$REPO_OS/caoatrevido_os" "$REPO_OS/assets" "$ROOTFS/opt/cao-os/"
find "$ROOTFS/opt/cao-os" -name __pycache__ -type d -prune -exec rm -rf {} +

# 3) Overlay de configuração ----------------------------------------------
cp -a --no-preserve=ownership --remove-destination config/rootfs-overlay/. "$ROOTFS/"
# Overlay copiado como root: / /usr /etc nunca podem ficar do
# utilizador do runner (uid 1001, avisos ufw e postinsts a falhar).
chown 0:0 "$ROOTFS" "$ROOTFS/usr" "$ROOTFS/etc" "$ROOTFS/var" "$ROOTFS/home" 2>/dev/null || true
# Tema Plymouth completo ANTES do apt: o overlay ja poe Theme=cao,
# mas sem bootlogo.png o trigger do initramfs a meio do apt gera
# com o tema incompleto e o build morre (runs ISO 23 e 27 dez).
mkdir -p "$ROOTFS/usr/share/plymouth/themes/cao"
cp "$REPO_OS/bootlogo.png" "$ROOTFS/usr/share/plymouth/themes/cao/bootlogo.png"
chmod 644 "$ROOTFS/usr/share/plymouth/themes/cao/bootlogo.png"
test -s "$ROOTFS/usr/share/plymouth/themes/cao/bootlogo.png"
# Fase 40: todos os cao* executaveis, sem lista fixa.
chmod +x "$ROOTFS/etc/initramfs-tools/hooks/zz-cao-crypt-pt" "$ROOTFS"/usr/local/bin/cao "$ROOTFS"/usr/local/bin/cao-* "$ROOTFS/home/cao/.xinitrc"

# 4) Configuração dentro do chroot -----------------------------------------
cp config/packages.txt "$ROOTFS/tmp/packages.txt"
cp config/chroot-setup.sh "$ROOTFS/tmp/chroot-setup.sh"
cp VERSION.json "$ROOTFS/tmp/VERSION.json"
cp config/make-wallpaper.py "$ROOTFS/tmp/make-wallpaper.py"
cp config/make-lock-wallpaper.py "$ROOTFS/tmp/make-lock-wallpaper.py"
cp config/make-inspiration-wallpaper.py "$ROOTFS/tmp/make-inspiration-wallpaper.py"
cp config/make-icons.py "$ROOTFS/tmp/make-icons.py"
cp /etc/resolv.conf "$ROOTFS/etc/resolv.conf.build" 2>/dev/null || true
# Montagens para o chroot. Em VMs restritas o bind de /dev e o sysfs
# podem falhar: usa-se tmpfs + bind dos dispositivos essenciais.
mount -t proc proc "$ROOTFS/proc"
mount -t sysfs sys "$ROOTFS/sys" 2>/dev/null || true
mount -t tmpfs tmpfs "$ROOTFS/dev"
mkdir -p "$ROOTFS/dev/pts" "$ROOTFS/dev/shm"
mount -t devpts devpts "$ROOTFS/dev/pts" -o ptmxmode=666
ln -sf pts/ptmx "$ROOTFS/dev/ptmx"
for dev in null zero full random urandom tty console; do
    touch "$ROOTFS/dev/$dev"
    mount --bind "/dev/$dev" "$ROOTFS/dev/$dev"
done
cleanup_mounts() {
    umount -R "$ROOTFS/dev" 2>/dev/null || true
    umount "$ROOTFS/sys" 2>/dev/null || true
    umount "$ROOTFS/proc" 2>/dev/null || true
}
trap cleanup_mounts EXIT
# Impedir arranque de serviços durante a instalação no chroot.
printf '#!/bin/sh\nexit 101\n' > "$ROOTFS/usr/sbin/policy-rc.d"
chmod +x "$ROOTFS/usr/sbin/policy-rc.d"
# DNS dentro do chroot durante o apt (o symlink final é posto no setup).
rm -f "$ROOTFS/etc/resolv.conf"
cp /etc/resolv.conf "$ROOTFS/etc/resolv.conf" 2>/dev/null || echo "nameserver 1.1.1.1" > "$ROOTFS/etc/resolv.conf"
# Se a máquina de build usa proxy (http_proxy), o apt no chroot herda
# a variável; garantir que o nome do proxy resolve lá dentro. As
# credenciais nunca são escritas em ficheiros da imagem.
if [ -n "${http_proxy:-}" ]; then
    proxy_host=$(echo "$http_proxy" | sed -E 's|^[a-z]+://([^@/]*@)?([^:/]+).*|\2|')
    getent hosts "$proxy_host" >> "$ROOTFS/etc/hosts" 2>/dev/null || true
fi
if ! chroot "$ROOTFS" /bin/sh /tmp/chroot-setup.sh > /tmp/cao-chroot.log 2>&1; then
    cat /tmp/cao-chroot.log
    echo "=== ERROS DO CHROOT (ultimas linhas com erro) ==="
    grep -iE '^(E:|dpkg:|.*error|.*failed|.*not found|.*unable)' /tmp/cao-chroot.log | tail -n 20 || true
    echo "=== FIM ERROS ==="
    exit 100
fi
cat /tmp/cao-chroot.log
rm -f "$ROOTFS/tmp/chroot-setup.sh" "$ROOTFS/tmp/VERSION.json" "$ROOTFS/tmp/make-wallpaper.py" \
      "$ROOTFS/tmp/make-lock-wallpaper.py" "$ROOTFS/tmp/make-inspiration-wallpaper.py" "$ROOTFS/tmp/make-icons.py" \
      "$ROOTFS/etc/resolv.conf.build" \
      "$ROOTFS/usr/sbin/policy-rc.d"
cleanup_mounts
trap - EXIT

# 4b) Normalizar permissões --------------------------------------------------
# Se a máquina de build tiver umask restritivo (ex.: 0007), diretórios
# como /etc e /usr ficam inacessíveis a utilizadores normais e nem a
# shell arranca ("no shell: Permission denied"). Repor leitura/execução
# pública, exceto segredos conhecidos.
chmod 755 "$ROOTFS" "$ROOTFS/etc" "$ROOTFS/usr" "$ROOTFS/var" "$ROOTFS/home" "$ROOTFS/opt"
find "$ROOTFS/etc" "$ROOTFS/usr" "$ROOTFS/var" "$ROOTFS/opt" \
    -type d -exec chmod a+rx {} +
find "$ROOTFS/etc" "$ROOTFS/usr/local" "$ROOTFS/usr/share/cao" -type f \
    ! -name shadow ! -name gshadow ! -path '*/ssl/private/*' \
    -exec chmod a+r {} +
chmod 640 "$ROOTFS/etc/shadow" "$ROOTFS/etc/gshadow" 2>/dev/null || true
chmod 750 "$ROOTFS/home/cao"

# 5) SquashFS + kernel/initrd ----------------------------------------------
rm -rf "$ISODIR"
mkdir -p "$ISODIR/live" "$ISODIR/boot/grub"
# Kernel mais recente (pode haver vários após atualizações no chroot).
KERNEL=$(ls -v "$ROOTFS"/boot/vmlinuz-* | tail -1)
cp "$KERNEL" "$ISODIR/live/vmlinuz"
cp "$ROOTFS/boot/initrd.img-${KERNEL##*vmlinuz-}" "$ISODIR/live/initrd.img"
rm -f "$ISODIR/live/filesystem.squashfs"
mksquashfs "$ROOTFS" "$ISODIR/live/filesystem.squashfs" \
    -comp zstd -e boot -e .cao-debootstrap-done -noappend -quiet

# 6) ISO híbrida BIOS+UEFI com Secure Boot --------------------------------
# O grub-mkrescue gera um GRUB EFI NAO assinado: com Secure Boot
# ligado (ex.: Lenovo IdeaPad Slim 3) o firmware rejeita a pen em
# silencio e arranca o Windows, sem erro nenhum. Correcao: cadeia
# assinada Debian - shim (assinado Microsoft, aceite pelo firmware)
# -> GRUB assinado Debian -> kernel Debian assinado. Os binarios vem
# dos pacotes shim-signed/grub-efi-amd64-signed dentro do rootfs.
cp config/grub.cfg "$ISODIR/boot/grub/grub.cfg"
SHIM="$ROOTFS/usr/lib/shim/shimx64.efi.signed"
GRUB_SIGNED="$ROOTFS/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed"
MM="$ROOTFS/usr/lib/shim/mmx64.efi.signed"
for f in "$SHIM" "$GRUB_SIGNED"; do
    if [ ! -s "$f" ]; then
        echo "Erro: binario EFI assinado em falta: $f" >&2
        ls -R "$ROOTFS/usr/lib/shim" "$ROOTFS/usr/lib/grub" 2>/dev/null | head -40 >&2
        exit 1
    fi
done
# Confirmar que tem tabela de assinatura PE (certificado), nao e um
# binario unsigned renomeado.
python3 - "$SHIM" "$GRUB_SIGNED" <<'PYEOF'
import struct, sys
for path in sys.argv[1:]:
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3c)[0]
    assert data[pe:pe+4] == b"PE\0\0", path
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dd = opt + (112 if magic == 0x20b else 96)
    cert_off, cert_size = struct.unpack_from("<II", data, dd + 4 * 8)
    if not (cert_off and cert_size):
        raise SystemExit(f"Erro: {path} sem assinatura PE (Secure Boot rejeitaria)")
    print(f"Secure Boot: {path.rsplit('/',1)[-1]} assinado ({cert_size} bytes de certificado)")
PYEOF
# Stub: o GRUB assinado tem prefixo /EFI/debian; este grub.cfg na ESP
# encontra a ISO/pen e passa para o grub.cfg principal.
cat > "$BUILD/efi-grub.cfg" <<'EOF'
search --no-floppy --file --set=root /live/vmlinuz
set prefix=($root)/boot/grub
configfile /boot/grub/grub.cfg
EOF
# Ficheiros EFI tambem no filesystem da ISO: o Rufus em modo ISO
# copia ficheiros para uma pen FAT e precisa de EFI/BOOT/BOOTX64.EFI.
mkdir -p "$ISODIR/EFI/BOOT" "$ISODIR/EFI/debian"
cp "$SHIM" "$ISODIR/EFI/BOOT/BOOTX64.EFI"
cp "$SHIM" "$ISODIR/EFI/debian/shimx64.efi"
cp "$GRUB_SIGNED" "$ISODIR/EFI/BOOT/grubx64.efi"
cp "$GRUB_SIGNED" "$ISODIR/EFI/debian/grubx64.efi"
cp "$BUILD/efi-grub.cfg" "$ISODIR/EFI/debian/grub.cfg"
cp "$BUILD/efi-grub.cfg" "$ISODIR/EFI/BOOT/grub.cfg"
if [ -s "$MM" ]; then
    cp "$MM" "$ISODIR/EFI/BOOT/mmx64.efi"
    cp "$MM" "$ISODIR/EFI/debian/mmx64.efi"
fi
# Imagem ESP (FAT) para El Torito UEFI + particao GPT na pen (DD).
EFI_IMG="$BUILD/efi.img"
rm -f "$EFI_IMG"
dd if=/dev/zero of="$EFI_IMG" bs=1M count=16 status=none
mformat -i "$EFI_IMG" -v CAO_EFI ::
mmd -i "$EFI_IMG" ::/EFI ::/EFI/BOOT ::/EFI/debian
mcopy -i "$EFI_IMG" "$SHIM" ::/EFI/BOOT/BOOTX64.EFI
mcopy -i "$EFI_IMG" "$SHIM" ::/EFI/debian/shimx64.efi
mcopy -i "$EFI_IMG" "$GRUB_SIGNED" ::/EFI/BOOT/grubx64.efi
mcopy -i "$EFI_IMG" "$GRUB_SIGNED" ::/EFI/debian/grubx64.efi
mcopy -i "$EFI_IMG" "$BUILD/efi-grub.cfg" ::/EFI/debian/grub.cfg
mcopy -i "$EFI_IMG" "$BUILD/efi-grub.cfg" ::/EFI/BOOT/grub.cfg
if [ -s "$MM" ]; then
    mcopy -i "$EFI_IMG" "$MM" ::/EFI/BOOT/mmx64.efi
    mcopy -i "$EFI_IMG" "$MM" ::/EFI/debian/mmx64.efi
fi
cp "$EFI_IMG" "$ISODIR/boot/grub/efi.img"
# BIOS/Legacy: core GRUB i386-pc (sem assinatura, BIOS nao tem SB).
grub-mkimage -O i386-pc -o "$BUILD/core.img" -p /boot/grub \
    biosdisk iso9660 part_gpt part_msdos fat ext2 normal configfile \
    linux echo test keystatus search search_fs_file ls cat reboot halt sleep true
cat /usr/lib/grub/i386-pc/cdboot.img "$BUILD/core.img" > "$ISODIR/boot/grub/bios.img"

# 6b) setup.exe na raiz da ISO (preparacao dual-boot a partir do Windows)
# Quem monta a ISO no Windows encontra setup.exe + autorun.inf +
# README-SETUP.txt na raiz (PT/EN). Sao so ficheiros ISO9660: nao tocam
# na cadeia Secure Boot (shim/GRUB assinados) nem no El Torito acima.
# O binario nasce aqui do fonte (iso-setup/), nunca commitado. Se nao
# der para compilar, o build FALHA visivelmente - nunca uma ISO
# silenciosamente sem setup (opt-out explicito CAO_ISO_SEM_SETUP=1).
if [ "${CAO_ISO_SEM_SETUP:-0}" = "1" ]; then
    echo "AVISO: CAO_ISO_SEM_SETUP=1 - ISO SEM setup.exe (opt-out explicito)."
else
    SETUP_SRC="$(cd ../iso-setup && pwd)"
    if ! command -v x86_64-w64-mingw32-gcc >/dev/null; then
        echo "A instalar mingw-w64 para compilar o setup.exe da ISO..."
        apt-get update -qq && DEBIAN_FRONTEND=noninteractive \
            apt-get install -y -qq gcc-mingw-w64-x86-64 binutils-mingw-w64-x86-64
    fi
    bash "$SETUP_SRC/build-setup.sh" "$BUILD/iso-setup"
    cp "$BUILD/iso-setup/setup.exe" "$ISODIR/setup.exe"
    cp "$SETUP_SRC/autorun.inf" "$ISODIR/autorun.inf"
    cp "$SETUP_SRC/README-SETUP.txt" "$ISODIR/README-SETUP.txt"
    mkdir -p "$ISODIR/C_A-OS-Setup"
    cp ../instalador-sem-pen/Instalar-CA-OS.ps1 ../instalador-sem-pen/Instalar-CA-OS.bat \
       "$ISODIR/C_A-OS-Setup/"
    test -s "$ISODIR/setup.exe" && test -s "$ISODIR/C_A-OS-Setup/Instalar-CA-OS.ps1"
    echo "setup.exe na raiz da ISO: $(sha256sum "$ISODIR/setup.exe" | cut -c1-16)..."
fi

# Joliet: sem ele o Windows ve nomes ISO9660 truncados (8.3) e o
# setup.exe nao encontra C_A-OS-Setup\Instalar-CA-OS.ps1 na ISO
# montada. Nao toca no El Torito/Secure Boot/GPT abaixo.
echo "A gerar a ISO final com xorriso..."
xorriso -as mkisofs -iso-level 3 -full-iso9660-filenames \
    -J -joliet-long \
    -volid "CAO_OS_0_1" \
    -eltorito-boot boot/grub/bios.img -no-emul-boot -boot-load-size 4 \
    -boot-info-table --eltorito-catalog boot/grub/boot.cat \
    -eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot \
    -isohybrid-mbr /usr/lib/grub/i386-pc/boot_hybrid.img \
    -append_partition 2 0xef "$EFI_IMG" -appended_part_as_gpt \
    -output "$ISO" "$ISODIR"

echo
echo "ISO pronta: $ISO"
du -h "$ISO" | cut -f1
echo "Testar: qemu-system-x86_64 -m 2048 -cdrom $ISO -boot d"
