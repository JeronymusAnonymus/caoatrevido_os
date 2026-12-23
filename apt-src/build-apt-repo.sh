#!/bin/sh
# Constrói o repositório APT do C_A OS em site/apt/ (flat repo).
# Uso: apt-src/build-apt-repo.sh <pasta-do-C_A-Launcher> [versao-os]
# Pacotes: ca-launcher (janela nativa + motor) e ca-os (meta: adiciona
# este repositório às fontes APT e depende do ca-launcher; NÃO instala
# o sistema operativo inteiro — isso continua a ser a ISO).
set -eu
LAUNCHER_DIR="${1:?falta a pasta do C_A-Launcher}"
OS_VERSION="${2:-27.12.23}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/site/apt"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"
rm -f "$OUT"/*.deb "$OUT/Packages" "$OUT/Packages.gz" "$OUT/Release"

LAUNCHER_VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$LAUNCHER_DIR/native/gui.py" | head -1)"
[ -n "$LAUNCHER_VERSION" ] || LAUNCHER_VERSION="2.0.0"

# --- ca-launcher ---
PKG="$WORK/ca-launcher"
mkdir -p "$PKG/DEBIAN" "$PKG/usr/bin" "$PKG/usr/lib/ca-launcher" \
  "$PKG/usr/share/applications"
cat > "$PKG/DEBIAN/control" <<EOF
Package: ca-launcher
Version: $LAUNCHER_VERSION
Section: games
Priority: optional
Architecture: all
Maintainer: C_A Studios
Depends: python3, python3-tk, ca-certificates
Recommends: openjdk-21-jre
Description: C_A Launcher - launcher de Minecraft da C_A Studios
 Aplicacao nativa de desktop (janela propria, botoes pequenos, sem
 HTML e sem browser). Contas offline, versoes oficiais Mojang com
 verificacao SHA1, Fabric, otimizacao por defeito, servidores e
 mods. Login Microsoft so no launcher oficial. Na primeira
 utilizacao descarrega o runtime Bun oficial (SHA-256 verificado).
 Precisa de Java 21 para jogar.
EOF
install -m 755 "$ROOT/apt-src/ca-launcher" "$PKG/usr/bin/ca-launcher"
install -m 644 "$LAUNCHER_DIR/native/gui.py" "$PKG/usr/lib/ca-launcher/gui.py"
install -m 644 "$LAUNCHER_DIR/native/launcher.ts" "$PKG/usr/lib/ca-launcher/launcher.ts"
install -m 644 "$LAUNCHER_DIR/native/ca-hud-jar.ts" "$PKG/usr/lib/ca-launcher/ca-hud-jar.ts"
cat > "$PKG/usr/share/applications/ca-launcher.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=C_A Launcher
Comment=Launcher de Minecraft da C_A Studios
Exec=ca-launcher
Icon=ca-launcher
Terminal=false
Categories=Game;
EOF
chmod 755 "$PKG/DEBIAN"
dpkg-deb --root-owner-group --build "$PKG" \
  "$OUT/ca-launcher_${LAUNCHER_VERSION}_all.deb" >/dev/null

# --- ca-os (meta + fonte APT) ---
PKG="$WORK/ca-os"
mkdir -p "$PKG/DEBIAN" "$PKG/etc/apt/sources.list.d" "$PKG/usr/bin"
cat > "$PKG/DEBIAN/control" <<EOF
Package: ca-os
Version: $OS_VERSION
Section: metapackages
Priority: optional
Architecture: all
Maintainer: C_A Studios
Depends: ca-launcher
Description: C_A OS - repositorio APT e aplicacoes C_A
 Adiciona o repositorio APT do C_A OS as fontes do sistema e
 instala as aplicacoes C_A disponiveis por APT (ca-launcher).
 Nao instala o sistema operativo inteiro: para isso usa a ISO
 do C_A OS na pagina Descarregar.
EOF
cat > "$PKG/etc/apt/sources.list.d/ca-os.list" <<'EOF'
deb [trusted=yes] https://jeronymusanonymus.github.io/caoatrevido_os/apt ./
EOF
cat > "$PKG/usr/bin/ca-os" <<'EOF'
#!/bin/sh
echo "C_A OS (pacote APT) - aplicacoes C_A instaladas por APT."
echo "Launcher: ca-launcher   Atualizar: sudo apt update && sudo apt upgrade"
echo "O sistema operativo completo instala-se pela ISO (pagina Descarregar)."
EOF
chmod 755 "$PKG/DEBIAN" "$PKG/usr/bin/ca-os"
dpkg-deb --root-owner-group --build "$PKG" \
  "$OUT/ca-os_${OS_VERSION}_all.deb" >/dev/null

# --- índices do repositório flat ---
cd "$OUT"
apt-ftparchive packages . > Packages
gzip -9 -k -f Packages
apt-ftparchive \
  -o APT::FTPArchive::Release::Origin="C_A Studios" \
  -o APT::FTPArchive::Release::Label="C_A OS" \
  -o APT::FTPArchive::Release::Suite="stable" \
  -o APT::FTPArchive::Release::Codename="cao" \
  -o APT::FTPArchive::Release::Architectures="all amd64" \
  -o APT::FTPArchive::Release::Components="main" \
  -o APT::FTPArchive::Release::Description="Repositorio APT do C_A OS e do C_A Launcher" \
  release . > Release
echo "Repo APT construido em $OUT:"
ls -la "$OUT"
