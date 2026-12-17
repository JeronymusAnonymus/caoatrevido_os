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

# --- Wallpaper predefinido (gerado, nao commitado) -----------------------
# O PNG nao entra no git (publicacao snapshot e so texto): compoe-se
# aqui com PIL a partir de config/make-wallpaper.py (skin em base64).
mkdir -p /usr/share/cao
python3 /tmp/make-wallpaper.py /usr/share/cao/wallpaper.png
chmod 644 /usr/share/cao/wallpaper.png
# Wallpaper do ecrã de bloqueio: imagem do Miguel (torre C_A Studios),
# JPEG em base64 em config/make-lock-wallpaper.py, gerado aqui.
python3 /tmp/make-lock-wallpaper.py /usr/share/cao/lock-wallpaper.png
chmod 644 /usr/share/cao/lock-wallpaper.png

# --- Google Chrome (built-in, pedido do Miguel) -------------------------
# .deb oficial da Google descarregado no build. Software proprietário
# da Google (licença própria), ao contrário do resto Debian — dito
# no README. Se o download falhar, build continua sem Chrome.
# Chromium (Debian) built-in; Google Chrome .deb como alternativa.
apt-get install -y --no-install-recommends chromium || \
    echo "AVISO: Chromium nao instalado (rede/build)." >&2
if apt-get install -y --no-install-recommends wget >/dev/null 2>&1 && \
   wget -q -O /tmp/google-chrome.deb \
     https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb && \
   apt-get install -y /tmp/google-chrome.deb; then
    echo "Google Chrome instalado."
    update-alternatives --install /usr/bin/x-www-browser x-www-browser \
        /usr/bin/google-chrome-stable 200 2>/dev/null || true
    update-alternatives --set x-www-browser /usr/bin/google-chrome-stable 2>/dev/null || true
else
    echo "AVISO: Google Chrome nao instalado (download falhou)." >&2
fi
rm -f /tmp/google-chrome.deb
rm -rf /var/lib/apt/lists/*

# --- Identidade ----------------------------------------------------------
cat > /etc/os-release <<'EOF'
PRETTY_NAME="C_A OS 0.1 (baseado em Debian GNU/Linux 13)"
NAME="C_A OS"
VERSION_ID="0.1"
VERSION="0.1 (grafico)"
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
id cao >/dev/null 2>&1 || useradd -m -s /bin/bash -G sudo,video,input,render,audio cao
echo "cao:cao" | chpasswd
chown -R root:root /etc/sudoers.d /etc/systemd/system/cao-wifi-autoconnect.service \
    /etc/systemd/system/cao-persistence-fix.service /usr/local/bin/cao /usr/local/bin/cao-wifi /usr/local/bin/cao-instalar /usr/local/bin/cao-desktop /usr/local/bin/cao-shell /usr/local/bin/cao-loja /usr/local/bin/cao-lunar /usr/local/bin/cao-update /usr/local/bin/cao-gravar /usr/local/bin/cao-antivirus /usr/local/bin/cao-autobuild
chmod 0440 /etc/sudoers.d/cao
mkdir -p /opt/cao-os/data
chown -R cao:cao /home/cao /opt/cao-os

# --- Rede (DHCP por cabo e Wi-Fi; cao-wifi para ligar) -------------------
systemctl enable systemd-networkd systemd-resolved cao-wifi-autoconnect.service cao-persistence-fix.service
# Som (fase 5): PipeWire por utilizador em todas as sessões.
systemctl --global enable pipewire.service wireplumber.service pipewire-pulse.service 2>/dev/null || true
# ClamAV: freshclam automático falha sem rede/assinaturas na live e
# polui o arranque com serviços falhados; atualizar manualmente com
# rede: sudo freshclam. O clamscan continua disponível.
systemctl disable clamav-freshclam.service clamav-freshclam-once.service 2>/dev/null || true
chmod +x /etc/initramfs-tools/hooks/zz-cao-crypt-pt /usr/local/bin/cao-gravar /usr/local/bin/cao-antivirus /usr/local/bin/cao-autobuild /usr/local/bin/cao /usr/local/bin/cao-wifi /usr/local/bin/cao-instalar /usr/local/bin/cao-desktop /usr/local/bin/cao-shell /usr/local/bin/cao-loja /usr/local/bin/cao-lunar /usr/local/bin/cao-update /home/cao/.xinitrc
# Utilizador existente (rootfs reutilizado): garantir grupos gráficos.
usermod -aG sudo,video,input,render,audio cao 2>/dev/null || true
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
