#!/bin/sh
# Corre DENTRO do chroot da imagem (chamado pelo build.sh).
# Configura identidade, utilizador, rede e arranque do C_A OS.
set -eu
export DEBIAN_FRONTEND=noninteractive

# --- Pacotes -------------------------------------------------------------
# non-free-firmware: firmware Wi-Fi proprietário redistribuível
# (Intel/Realtek/Atheros/Broadcom/MediaTek). Sem isto a maioria dos
# adaptadores Wi-Fi nem arranca.
cat > /etc/apt/sources.list <<EOF
deb http://deb.debian.org/debian trixie main contrib non-free-firmware
deb http://deb.debian.org/debian-security trixie-security main contrib non-free-firmware
EOF
apt-get update
# shellcheck disable=SC2046
apt-get install -y --no-install-recommends $(grep -v '^#' /tmp/packages.txt | grep -v '^$')
apt-get clean
rm -rf /var/lib/apt/lists/*

# --- Identidade ----------------------------------------------------------
cat > /etc/os-release <<'EOF'
PRETTY_NAME="C_A OS 0.1 (baseado em Debian GNU/Linux 13)"
NAME="C_A OS"
VERSION_ID="0.1"
VERSION="0.1 (terminal)"
ID=cao-os
ID_LIKE=debian
HOME_URL="https://caoos.netlify.app"
EOF
echo "cao-os" > /etc/hostname
cat > /etc/hosts <<'EOF'
127.0.0.1 localhost
127.0.1.1 cao-os
::1 localhost ip6-localhost ip6-loopback
EOF
ln -sf /usr/share/zoneinfo/Europe/Lisbon /etc/localtime
echo "Europe/Lisbon" > /etc/timezone

# --- Língua e teclado ----------------------------------------------------
sed -i 's/^# pt_PT.UTF-8 UTF-8/pt_PT.UTF-8 UTF-8/' /etc/locale.gen
locale-gen pt_PT.UTF-8
update-locale LANG=pt_PT.UTF-8

# --- Utilizador ----------------------------------------------------------
# Sessão live: autologin na consola, sudo sem palavra-passe.
# Palavra-passe do utilizador: cao (documentada; é uma imagem live).
id cao >/dev/null 2>&1 || useradd -m -s /bin/bash -G sudo cao
echo "cao:cao" | chpasswd
chown -R root:root /etc/sudoers.d /etc/systemd/system/cao-wifi-autoconnect.service \
    /etc/systemd/system/cao-persistence-fix.service /usr/local/bin/cao /usr/local/bin/cao-wifi /usr/local/bin/cao-instalar
chmod 0440 /etc/sudoers.d/cao
mkdir -p /opt/cao-os/data
chown -R cao:cao /home/cao /opt/cao-os

# --- Rede (DHCP por cabo e Wi-Fi; cao-wifi para ligar) -------------------
systemctl enable systemd-networkd systemd-resolved cao-wifi-autoconnect.service cao-persistence-fix.service
chmod +x /usr/local/bin/cao /usr/local/bin/cao-wifi /usr/local/bin/cao-instalar
ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf

# --- Initramfs com live-boot ---------------------------------------------
# Regenerar DEPOIS de o live-boot estar instalado, para os hooks
# entrarem na initrd (sem isto a imagem não arranca como live).
update-initramfs -u

# --- Limpeza -------------------------------------------------------------
# machine-id vazio: o systemd gera um novo em cada arranque.
: > /etc/machine-id
rm -f /var/lib/dbus/machine-id
rm -rf /tmp/packages.txt /root/.cache
