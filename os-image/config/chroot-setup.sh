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
# Adiar a geracao do initramfs durante o apt: o trigger a meio da
# instalacao (tema Plymouth ainda a montar) matava o build da ISO
# (runs 23 e 27 dez, exit 100). Gera-se uma so vez no fim, com tudo
# instalado. O ficheiro e removido antes do update-initramfs final.
mkdir -p /etc/initramfs-tools
printf 'update_initramfs=no\n' > /etc/initramfs-tools/update-initramfs.conf
apt-get update
# shellcheck disable=SC2046
if ! apt-get install -y --no-install-recommends -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold $(grep -v '^#' /tmp/packages.txt | grep -v '^$'); then
    echo "ERRO apt install: a tentar dpkg --configure -a + apt -f"
    dpkg --configure -a || true
    apt-get install -f -y --no-install-recommends -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold
    # shellcheck disable=SC2046
    apt-get install -y --no-install-recommends -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold $(grep -v '^#' /tmp/packages.txt | grep -v '^$')
fi
apt-get clean

# --- Pixlet-Go nativo (27.12.48, sem Python) ----------------------------
# Compila o navegador C++/Qt6 do Miguel a partir do fonte do overlay
# e instala o binario; depois remove as ferramentas de compilacao
# (runtime Qt fica, marcado manual). Falha = aviso, build continua
# e o cao-pixlet-go compila na primeira abertura.
if [ -f /usr/local/share/pixlet-go/native/CMakeLists.txt ]; then
    if cmake -S /usr/local/share/pixlet-go/native -B /tmp/pixlet-build \
            -DCMAKE_BUILD_TYPE=Release && \
       cmake --build /tmp/pixlet-build -j"$(nproc 2>/dev/null || echo 2)"; then
        mkdir -p /usr/local/lib/pixlet-go
        install -m 755 /tmp/pixlet-build/Pixlet-Go /usr/local/lib/pixlet-go/Pixlet-Go
        echo "Pixlet-Go nativo compilado e instalado."
    else
        echo "AVISO: Pixlet-Go nativo nao compilou no build da ISO." >&2
    fi
    rm -rf /tmp/pixlet-build
    apt-mark manual libqt6webenginewidgets6 libqt6webenginecore6 \
        libqt6widgets6 libqt6gui6 libqt6core6 2>/dev/null || true
    apt-get purge -y cmake g++ qt6-webengine-dev >/dev/null 2>&1 || true
    apt-get autoremove -y >/dev/null 2>&1 || true
    apt-get clean
fi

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
# 27.9: wallpaper alternativo The inspiration (cao do Miguel)
python3 /tmp/make-inspiration-wallpaper.py /usr/share/cao/inspiration-wallpaper.png
chmod 644 /usr/share/cao/inspiration-wallpaper.png
# Fase 17: icones exclusivos C_A OS (PNG gerados, nao commitados):
# um por app/categoria/tipo de ficheiro + manifest.json. Tambem no
# tema hicolor (cao-<id>) para apps de terceiros os poderem usar.
python3 /tmp/make-icons.py /usr/share/cao/icons
chmod 644 /usr/share/cao/icons/*.png /usr/share/cao/icons/manifest.json
mkdir -p /usr/share/icons/hicolor/256x256/apps
for icon in /usr/share/cao/icons/*.png; do
    cp "$icon" "/usr/share/icons/hicolor/256x256/apps/cao-$(basename "$icon")"
done
chmod 644 /usr/share/icons/hicolor/256x256/apps/cao-*.png

# --- Google Chrome (built-in, pedido do Miguel) -------------------------
# .deb oficial da Google descarregado no build. Software proprietário
# da Google (licença própria), ao contrário do resto Debian — dito
# no README. Se o download falhar, build continua sem Chrome.
# Chromium (Debian) built-in; Google Chrome .deb como alternativa.
apt-get install -y --no-install-recommends -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold chromium || \
    echo "AVISO: Chromium nao instalado (rede/build)." >&2
if apt-get install -y --no-install-recommends -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold wget >/dev/null 2>&1 && \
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
# 27.12.44: versao real do VERSION.json (build.sh copia p/ /tmp),
# nunca presa em 0.1. Fallback honesto se o ficheiro faltar.
CAO_VER=$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' /tmp/VERSION.json 2>/dev/null | head -1)
CAO_BUILD=$(sed -n 's/.*"build": *\([0-9]*\).*/\1/p' /tmp/VERSION.json 2>/dev/null | head -1)
[ -n "$CAO_VER" ] || CAO_VER="0.1"
[ -n "$CAO_BUILD" ] || CAO_BUILD="0"
rm -f /etc/os-release
cat > /etc/os-release <<EOF
PRETTY_NAME="C_A OS $CAO_VER (baseado em Debian GNU/Linux 13)"
NAME="C_A OS"
VERSION_ID="$CAO_VER"
VERSION="$CAO_VER (build $CAO_BUILD)"
ID=cao-os
ID_LIKE=debian
BUILD_ID="$CAO_BUILD"
HOME_URL="https://jeronymusanonymus.github.io/caoatrevido_os/"
SUPPORT_URL="https://jeronymusanonymus.github.io/caoatrevido_os/atualizacoes.html"
EOF
cat > /etc/lsb-release <<EOF
DISTRIB_ID=C_A OS
DISTRIB_RELEASE=$CAO_VER
DISTRIB_DESCRIPTION="C_A OS $CAO_VER"
EOF
printf 'VERSION=%s\nBUILD=%s\nCHANNEL=stable\n' "$CAO_VER" "$CAO_BUILD" > /etc/cao-os-release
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
sed -i 's/^# en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen
sed -i 's/^# en_GB.UTF-8 UTF-8/en_GB.UTF-8 UTF-8/' /etc/locale.gen
locale-gen pt_PT.UTF-8 en_US.UTF-8 en_GB.UTF-8
update-locale LANG=pt_PT.UTF-8

# --- Utilizador ----------------------------------------------------------
# Sessão live: autologin na consola, sudo sem palavra-passe.
# Palavra-passe do utilizador: cao (documentada; é uma imagem live).
id cao >/dev/null 2>&1 || useradd -m -s /bin/bash -G sudo,video,input,render,audio cao
echo "cao:cao" | chpasswd
chown -R root:root /etc/sudoers.d /etc/systemd/system/cao-wifi-autoconnect.service \
    /etc/systemd/system/cao-persistence-fix.service /usr/local/bin/cao /usr/local/bin/cao-wifi /usr/local/bin/cao-instalar /usr/local/bin/cao-desktop /usr/local/bin/cao-shell /usr/local/bin/cao-loja /usr/local/bin/cao-lunar /usr/local/bin/cao-tlauncher /usr/local/bin/cao-tools /usr/local/bin/cao-update /usr/local/bin/cao-gravar /usr/local/bin/cao-antivirus /usr/local/bin/cao-autobuild /usr/local/bin/cao-jogos /usr/local/bin/cao-imprimir /usr/local/bin/cao-scanner /usr/local/bin/cao-backup /usr/local/bin/cao-clipboard /usr/local/bin/cao-foco /usr/local/bin/cao-bluetooth /usr/local/bin/cao-ecra /usr/local/bin/cao-acessibilidade /usr/local/bin/cao-parental /usr/local/bin/cao-captura /usr/local/bin/cao-firewall /usr/local/bin/cao-vpn /usr/local/bin/cao-disco /usr/local/bin/cao-bateria /usr/local/bin/cao-partilha /usr/local/bin/cao-ocr /usr/local/bin/cao-voz /usr/local/bin/cao-calendario /usr/local/bin/cao-notas /usr/local/bin/cao-terminal /usr/local/bin/cao-touchpad /usr/local/bin/cao-tempo /usr/local/bin/cao-monitor /usr/local/bin/cao-pdf /usr/local/bin/cao-arquivos /usr/local/bin/cao-fontes /usr/local/bin/cao-arranque /usr/local/bin/cao-musica /usr/local/bin/cao-imagem /usr/local/bin/cao-cofre /usr/local/bin/cao-pomodoro /usr/local/bin/cao-video /usr/local/bin/cao-livro /usr/local/bin/cao-calculadora /usr/local/bin/cao-conversor /usr/local/bin/cao-codigo /usr/local/bin/cao-git /usr/local/bin/cao-markdown /usr/local/bin/cao-qr
chmod 0440 /etc/sudoers.d/cao
mkdir -p /opt/cao-os/data
chown -R cao:cao /home/cao /opt/cao-os

# --- Rede (DHCP por cabo e Wi-Fi; cao-wifi para ligar) -------------------
systemctl enable systemd-networkd systemd-resolved cao-wifi-autoconnect.service cao-persistence-fix.service
# Fase 14: CUPS para impressoras (cao-imprimir); avahi p/ descoberta rede.
systemctl enable cups.service avahi-daemon.service 2>/dev/null || true
usermod -aG lpadmin cao 2>/dev/null || true
# Fase 15: SANE p/ scanners (cao-scanner); grupo scanner p/ USB.
usermod -aG scanner cao 2>/dev/null || true
# Fase 18: Bluetooth (cao-bluetooth/bluez) + ecra/luz noturna
# (cao-ecra/xrandr, ja em x11-xserver-utils).
systemctl enable bluetooth.service 2>/dev/null || true
usermod -aG bluetooth cao 2>/dev/null || true
# Fase 19: lupa/leitor (espeak-ng opcional) + parental + editor
# de captura: so CLIs do overlay + Pillow/X11 ja na imagem.
# Fase 23: tempo Open-Meteo opcional (cao-tempo, rede so a pedido,
# local manual) + monitor /proc (cao-monitor) + loja atualizacoes:
# stdlib/ca-certificates ja na imagem, nenhum servico novo.
# Fase 24: PDF (cao-pdf, poppler-utils+qpdf), arquivos zip/tar
# (cao-arquivos, stdlib), fontes (cao-fontes, fontconfig) e apps
# de arranque XDG (cao-arranque, corre no .xinitrc da sessao).
# Fase 25: musica local (cao-musica/ffplay), imagens
# (cao-imagem/Pillow), cofre encriptado (cao-cofre/
# cryptography) e pomodoro/habitos (cao-pomodoro, stdlib).
# Fase 29: jogos pequenos (cao-minijogos, stdlib) +
# pagina Sobre polida. Sem servico novo.
# Fase 28: desenho (cao-desenho/Pillow), mapa mental
# (cao-mapamental), cartoes (cao-cartoes) e tradutor
# offline (cao-tradutor), tudo local/stdlib.
# Fase 27: codigo (cao-codigo, regex), Git local (cao-git/git),
# Markdown (cao-markdown) e QR (cao-qr proprio + zbarimg).
# Fase 26: video local (cao-video/ffplay), livros txt/epub
# (cao-livro, stdlib), calculadora avancada/grafica
# (cao-calculadora, stdlib) e conversor unidades/moeda
# offline (cao-conversor, stdlib). Nenhum servico novo.
# Fase 21: partilha local (HTTP+PIN, stdlib) + OCR
# tesseract por/eng + notas de voz (ffmpeg/arecord).
# Nenhum servico novo: a partilha so corre quando o
# utilizador a comeca, e para sozinha ao fim do tempo.
# Fase 20: firewall ufw + VPN WireGuard + disco + bateria.
# O servico ufw fica ativo para repor regras SE o utilizador
# ligar a firewall (cao-firewall ligar); nao filtra nada sozinho
# nem liga a firewall por omissao.
systemctl enable ufw.service 2>/dev/null || true
# Fase 36: firewall fechada por defeito no arranque (uma vez).
systemctl enable cao-seguranca.service 2>/dev/null || true
systemctl enable cao-boot-watchdog.service 2>/dev/null || true
# Fase 37/41: tema Plymouth C_A (bootlogo no meio + uma linha
# no canto inferior direito, incl. palavra-passe LUKS).
mkdir -p /usr/share/plymouth/themes/cao /etc/plymouth
# Fase 43: sem bootlogo.png o script Plymouth morre e nao ha
# splash nenhum (provado na ISO release em QEMU: tema sem a
# imagem). Falhar o build em vez de esconder com || true.
cp /opt/cao-os/bootlogo.png /usr/share/plymouth/themes/cao/bootlogo.png
chmod 644 /usr/share/plymouth/themes/cao/bootlogo.png \
    /usr/share/plymouth/themes/cao/cao.plymouth \
    /usr/share/plymouth/themes/cao/cao.script
test -s /usr/share/plymouth/themes/cao/bootlogo.png
printf '[Daemon]\nTheme=cao\nShowDelay=0\n' > /etc/plymouth/plymouthd.conf
plymouth-set-default-theme cao 2>/dev/null || true
update-initramfs -u 2>/dev/null || true
chmod +x /usr/local/bin/cao-seguranca 2>/dev/null || true
# Som (fase 5): PipeWire por utilizador em todas as sessões.
systemctl --global enable pipewire.service wireplumber.service pipewire-pulse.service 2>/dev/null || true
# ClamAV: freshclam automático falha sem rede/assinaturas na live e
# polui o arranque com serviços falhados; atualizar manualmente com
# rede: sudo freshclam. O clamscan continua disponível.
systemctl disable clamav-freshclam.service clamav-freshclam-once.service 2>/dev/null || true
chmod +x /usr/local/bin/cao-minijogos /usr/local/bin/cao-desenho /usr/local/bin/cao-mapamental /usr/local/bin/cao-cartoes /usr/local/bin/cao-tradutor /usr/local/bin/cao-codigo /usr/local/bin/cao-git /usr/local/bin/cao-markdown /usr/local/bin/cao-qr /usr/local/bin/cao-video /usr/local/bin/cao-livro /usr/local/bin/cao-calculadora /usr/local/bin/cao-conversor /usr/local/bin/cao-musica /usr/local/bin/cao-imagem /usr/local/bin/cao-cofre /usr/local/bin/cao-pomodoro /usr/local/bin/cao-pdf /usr/local/bin/cao-arquivos /usr/local/bin/cao-fontes /usr/local/bin/cao-arranque /usr/local/bin/cao-tempo /usr/local/bin/cao-monitor /usr/local/bin/cao-partilha /usr/local/bin/cao-ocr /usr/local/bin/cao-voz /usr/local/bin/cao-calendario /usr/local/bin/cao-notas /usr/local/bin/cao-terminal /usr/local/bin/cao-touchpad /usr/local/bin/cao-calendario /usr/local/bin/cao-notas /usr/local/bin/cao-terminal /usr/local/bin/cao-touchpad /usr/local/bin/cao-firewall /usr/local/bin/cao-vpn /usr/local/bin/cao-disco /usr/local/bin/cao-bateria /usr/local/bin/cao-acessibilidade /usr/local/bin/cao-parental /usr/local/bin/cao-captura /usr/local/bin/cao-bluetooth /usr/local/bin/cao-ecra /usr/local/bin/cao-jogos /usr/local/bin/cao-imprimir /usr/local/bin/cao-scanner /usr/local/bin/cao-backup /usr/local/bin/cao-clipboard /usr/local/bin/cao-foco /etc/initramfs-tools/hooks/zz-cao-crypt-pt /usr/local/bin/cao-gravar /usr/local/bin/cao-antivirus /usr/local/bin/cao-autobuild /usr/local/bin/cao /usr/local/bin/cao-wifi /usr/local/bin/cao-instalar /usr/local/bin/cao-desktop /usr/local/bin/cao-shell /usr/local/bin/cao-loja /usr/local/bin/cao-lunar /usr/local/bin/cao-tlauncher /usr/local/bin/cao-tools /usr/local/bin/cao-update /home/cao/.xinitrc
# Utilizador existente (rootfs reutilizado): garantir grupos gráficos.
usermod -aG sudo,video,input,render,audio cao 2>/dev/null || true
ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf

# --- Initramfs com live-boot ---------------------------------------------
# Regenerar DEPOIS de o live-boot estar instalado, para os hooks
# entrarem na initrd (sem isto a imagem não arranca como live).
# Remover o adiamento do apt: agora gera mesmo, uma so vez.
rm -f /etc/initramfs-tools/update-initramfs.conf
update-initramfs -u
test -s /boot/initrd.img-$(ls /lib/modules | sort -V | tail -1)

# --- Limpeza -------------------------------------------------------------
# machine-id vazio: o systemd gera um novo em cada arranque.
: > /etc/machine-id
rm -f /var/lib/dbus/machine-id
rm -rf /tmp/packages.txt /root/.cache

# Fase 40: TODOS os comandos cao* executaveis (sem lista fixa,
# comandos novos como cao-kapes/cao-utilizadores incluidos).
chmod +x /usr/local/bin/cao /usr/local/bin/cao-* 2>/dev/null || true
# Home principal privada (700): Kapês isolado dos outros users.
chmod 700 /home/cao 2>/dev/null || true
