#!/bin/sh
# Constrói o repositório APT do C_A OS em site/apt/ (flat repo).
# Uso: apt-src/build-apt-repo.sh <pasta-do-C_A-Launcher> [versao-os]
# Pacotes: ca-launcher (janela nativa + motor) e ca-os (meta: adiciona
# este repositório às fontes APT e depende do ca-launcher; NÃO instala
# o sistema operativo inteiro — isso continua a ser a ISO).
#
# Versão do Launcher: FIXADA em CA_LAUNCHER_REF (por defeito v3.1.0, a
# release publicada). O workflow faz checkout do main do Launcher, que
# pode ter código ainda não lançado (ex.: 3.1.1); se a pasta recebida
# não for a versão fixada, este script descarrega o tarball do tag
# fixado do GitHub. Nunca empacota uma versão diferente em silêncio:
# ou é a fixada, ou falha. CA_LAUNCHER_NO_FETCH=1 proíbe o download
# (testes offline) e faz falhar em caso de divergência.
#
# Assinatura: só assina se CA_APT_GPG_PRIVATE_KEY estiver definida
# (secret do GitHub Actions, chave gerada pelo Miguel e nunca
# commitada). Sem ela, o repo sai NÃO assinado e as instruções dizem
# trusted=yes honestamente. Com ela, gera InRelease + Release.gpg +
# ca-os-archive-keyring.gpg e as instruções passam a signed-by.
set -eu
LAUNCHER_DIR="${1:?falta a pasta do C_A-Launcher}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/site/apt"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"

LAUNCHER_REF="${CA_LAUNCHER_REF:-v3.1.0}"
EXPECTED_VERSION="$(printf '%s' "$LAUNCHER_REF" | sed 's/^v//')"
APT_URL="https://jeronymusanonymus.github.io/caoatrevido_os/apt"

launcher_version_of() {
  python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['version'])" \
    "$1/package.json" 2>/dev/null || true
}

FOUND_VERSION="$(launcher_version_of "$LAUNCHER_DIR")"
if [ "$FOUND_VERSION" != "$EXPECTED_VERSION" ]; then
  if [ "${CA_LAUNCHER_NO_FETCH:-0}" = "1" ]; then
    echo "ERRO: Launcher em $LAUNCHER_DIR e' ${FOUND_VERSION:-desconhecido}, esperado $EXPECTED_VERSION ($LAUNCHER_REF) e CA_LAUNCHER_NO_FETCH=1." >&2
    exit 1
  fi
  echo "Launcher recebido e' ${FOUND_VERSION:-desconhecido}; a descarregar a release fixada $LAUNCHER_REF..."
  TARBALL="$WORK/launcher.tar.gz"
  URL="https://github.com/JeronymusAnonymus/C_A-Launcher/archive/refs/tags/$LAUNCHER_REF.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$URL" -o "$TARBALL"
  else
    wget -q "$URL" -O "$TARBALL"
  fi
  mkdir -p "$WORK/launcher-src"
  tar -xzf "$TARBALL" -C "$WORK/launcher-src" --strip-components=1
  LAUNCHER_DIR="$WORK/launcher-src"
  FOUND_VERSION="$(launcher_version_of "$LAUNCHER_DIR")"
fi
if [ "$FOUND_VERSION" != "$EXPECTED_VERSION" ]; then
  echo "ERRO: versao do Launcher ($FOUND_VERSION) != fixada ($EXPECTED_VERSION). Nada empacotado." >&2
  exit 1
fi
LAUNCHER_VERSION="$FOUND_VERSION"

OS_VERSION="${2:-}"
if [ -z "$OS_VERSION" ]; then
  OS_VERSION="$(python3 -c "import json;print(json.load(open('$ROOT/os-image/VERSION.json'))['version'])" 2>/dev/null || echo 27.12.54)"
fi

SIGNED=0
if [ -n "${CA_APT_GPG_PRIVATE_KEY:-}" ]; then
  SIGNED=1
fi

rm -f "$OUT"/*.deb "$OUT/Packages" "$OUT/Packages.gz" "$OUT/Release" \
  "$OUT/InRelease" "$OUT/Release.gpg" \
  "$OUT/ca-os-archive-keyring.gpg" "$OUT/ca-os-archive-keyring.asc"

# --- ca-launcher ---
PKG="$WORK/ca-launcher"
mkdir -p "$PKG/DEBIAN" "$PKG/usr/bin" "$PKG/usr/lib/ca-launcher" \
  "$PKG/usr/share/applications" \
  "$PKG/usr/share/icons/hicolor/scalable/apps"
cat > "$PKG/DEBIAN/control" <<EOF
Package: ca-launcher
Version: $LAUNCHER_VERSION
Section: games
Priority: optional
Architecture: all
Maintainer: C_A Studios
Depends: python3, python3-tk, ca-certificates
Recommends: openjdk-21-jre
Description: C_A Launcher - Minecraft launcher by C_A Studios
 Native desktop application (its own window, no HTML, no browser),
 in Portuguese and English. Offline accounts, official Mojang
 versions with SHA1 verification, Fabric, Turbo FPS optimisation on
 by default, Hub C_A, servers, mods with automatic error resolution,
 datapacks and C_A points. Microsoft sign-in only in the official
 launcher. On first use it downloads the official Bun runtime
 (SHA-256 verified). Java 21 is needed to play.
 Aplicacao nativa de desktop (janela propria, sem HTML e sem
 browser), em portugues e ingles. Contas offline, versoes oficiais
 Mojang com verificacao SHA1, Fabric, otimizacao Turbo FPS por
 defeito, Hub C_A, servidores, mods, datapacks e pontos C_A.
EOF
install -m 755 "$ROOT/apt-src/ca-launcher" "$PKG/usr/bin/ca-launcher"
# Módulos do motor: todos os que launcher.ts importa têm de ir no
# pacote, senão o Bun falha ao arrancar. Os python-win-*.ts são o
# Python+Tkinter embutido do Windows (12 MB) e nunca são usados no
# Linux (a janela usa o python3-tk do sistema, nas Depends): vão
# como stubs vazios com o mesmo export, para o import resolver.
for mod in gui.py launcher.ts ca-hud-jar.ts ca-hud-jar-263.ts \
           ca-hud-jar-264.ts ca-datapack-totem.ts; do
  if [ ! -f "$LAUNCHER_DIR/native/$mod" ]; then
    echo "ERRO: falta native/$mod no Launcher $LAUNCHER_VERSION." >&2
    exit 1
  fi
  install -m 644 "$LAUNCHER_DIR/native/$mod" "$PKG/usr/lib/ca-launcher/$mod"
done
for n in 1 2 3 4; do
  cat > "$PKG/usr/lib/ca-launcher/python-win-$n.ts" <<EOF
// Linux APT package stub: the embedded Windows Python is not shipped
// here; the window uses the system python3-tk (see Depends).
export const PY_WIN_B64_$n = "";
EOF
done
# Guarda: nenhum import relativo do motor pode ficar por resolver.
for imp in $(sed -n 's/.*from "\.\/\([^"]*\)".*/\1/p' \
             "$PKG/usr/lib/ca-launcher/launcher.ts" | sort -u); do
  if [ ! -f "$PKG/usr/lib/ca-launcher/$imp" ]; then
    echo "ERRO: launcher.ts importa ./$imp mas nao vai no pacote." >&2
    exit 1
  fi
done
if [ -f "$LAUNCHER_DIR/site/icon.svg" ]; then
  install -m 644 "$LAUNCHER_DIR/site/icon.svg" \
    "$PKG/usr/share/icons/hicolor/scalable/apps/ca-launcher.svg"
elif [ -f "$ROOT/site/app/icons/icon.svg" ]; then
  install -m 644 "$ROOT/site/app/icons/icon.svg" \
    "$PKG/usr/share/icons/hicolor/scalable/apps/ca-launcher.svg"
fi
cat > "$PKG/usr/share/applications/ca-launcher.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=C_A Launcher
Comment=Minecraft launcher by C_A Studios / Launcher de Minecraft da C_A Studios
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
Depends: ca-launcher (>= $LAUNCHER_VERSION)
Description: C_A OS - APT repository and C_A applications
 Adds the C_A OS APT repository to the system sources and installs
 the C_A applications available via APT (ca-launcher $LAUNCHER_VERSION).
 It does not install the whole operating system: for that use the
 C_A OS ISO on the Download page.
 Adiciona o repositorio APT do C_A OS as fontes do sistema e
 instala as aplicacoes C_A disponiveis por APT. Nao instala o
 sistema operativo inteiro: para isso usa a ISO do C_A OS.
EOF
if [ "$SIGNED" = "1" ]; then
  echo "deb [signed-by=/usr/share/keyrings/ca-os-archive-keyring.gpg] $APT_URL ./" \
    > "$PKG/etc/apt/sources.list.d/ca-os.list"
else
  echo "deb [trusted=yes] $APT_URL ./" \
    > "$PKG/etc/apt/sources.list.d/ca-os.list"
fi
cat > "$PKG/usr/bin/ca-os" <<EOF
#!/bin/sh
echo "C_A OS $OS_VERSION (pacote APT) - aplicacoes C_A instaladas por APT."
echo "Launcher: ca-launcher $LAUNCHER_VERSION   Atualizar: sudo apt update && sudo apt upgrade"
echo "O sistema operativo completo instala-se pela ISO (pagina Descarregar)."
EOF
chmod 755 "$PKG/DEBIAN" "$PKG/usr/bin/ca-os"

# --- índices do repositório flat ---
# O ca-os.deb é construído depois de sabermos a chave (se assinado,
# a keyring vai dentro dele); por isso: primeiro a chave, depois o
# pacote, e só no fim os índices.
if [ "$SIGNED" = "1" ]; then
  export GNUPGHOME="$WORK/gnupg"
  mkdir -p "$GNUPGHOME"
  chmod 700 "$GNUPGHOME"
  printf '%s' "$CA_APT_GPG_PRIVATE_KEY" | gpg --batch --import
  KEYID="$(gpg --list-secret-keys --with-colons | awk -F: '/^sec:/{print $5; exit}')"
  [ -n "$KEYID" ] || { echo "ERRO: chave GPG sem chave secreta utilizavel." >&2; exit 1; }
  gpg --batch --export "$KEYID" > "$OUT/ca-os-archive-keyring.gpg"
  gpg --batch --armor --export "$KEYID" > "$OUT/ca-os-archive-keyring.asc"
  mkdir -p "$PKG/usr/share/keyrings"
  install -m 644 "$OUT/ca-os-archive-keyring.gpg" \
    "$PKG/usr/share/keyrings/ca-os-archive-keyring.gpg"
  echo "Repo APT assinado com a chave $KEYID."
else
  echo "AVISO honesto: CA_APT_GPG_PRIVATE_KEY nao definida; repo APT sai NAO assinado (trusted=yes)."
fi
dpkg-deb --root-owner-group --build "$PKG" \
  "$OUT/ca-os_${OS_VERSION}_all.deb" >/dev/null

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
  -o APT::FTPArchive::Release::Description="C_A OS and C_A Launcher APT repository (ca-launcher $LAUNCHER_VERSION, ca-os $OS_VERSION)" \
  release . > Release
if [ "$SIGNED" = "1" ]; then
  gpg --batch --yes --clearsign -o InRelease Release
  gpg --batch --yes -abs -o Release.gpg Release
fi

# --- página de instruções (gerada com as versões reais) ---
if [ "$SIGNED" = "1" ]; then
  INSTALL_CMDS="sudo mkdir -p /usr/share/keyrings
curl -fsSL $APT_URL/ca-os-archive-keyring.gpg | sudo tee /usr/share/keyrings/ca-os-archive-keyring.gpg &gt;/dev/null
echo \"deb [signed-by=/usr/share/keyrings/ca-os-archive-keyring.gpg] $APT_URL ./\" | sudo tee /etc/apt/sources.list.d/ca-os.list
sudo apt update
sudo apt install ca-launcher"
  SIGN_NOTE_PT="O repositório é assinado com chave GPG própria da C_A Studios (signed-by); o apt verifica a assinatura e os hashes SHA-256."
  SIGN_NOTE_EN="The repository is signed with C_A Studios' own GPG key (signed-by); apt verifies the signature and the SHA-256 hashes."
else
  INSTALL_CMDS="echo \"deb [trusted=yes] $APT_URL ./\" | sudo tee /etc/apt/sources.list.d/ca-os.list
sudo apt update
sudo apt install ca-launcher"
  SIGN_NOTE_PT="Honesto: o repositório ainda não é assinado com chave GPG, por isso o trusted=yes; a ligação é HTTPS e o apt verifica os hashes SHA-256 dos pacotes no índice."
  SIGN_NOTE_EN="Honest note: the repository is not GPG-signed yet, hence trusted=yes; the connection is HTTPS and apt verifies the packages' SHA-256 hashes from the index."
fi
cat > "$OUT/index.html" <<EOF
<!doctype html><html lang="en"><head>
<link rel="icon" type="image/svg+xml" href="../app/icons/icon.svg"><meta charset="utf-8"><script src="../cao-lang.js"></script>
<title>C_A OS APT repository / Repositório APT do C_A OS</title></head><body>
<h1>C_A OS APT repository</h1>
<p>Install the C_A Launcher <strong>$LAUNCHER_VERSION</strong> (and the C_A apps) on Debian/Ubuntu/C_A OS:</p>
<pre>$INSTALL_CMDS</pre>
<p>Or everything at once: <code>sudo apt install ca-os</code> (ca-os $OS_VERSION adds this
repository to your sources and installs the Launcher; it does not install the whole
operating system — that is the ISO, on the Download page).</p>
<p>$SIGN_NOTE_EN</p>
<hr>
<h1>Repositório APT do C_A OS</h1>
<p>Instala o C_A Launcher <strong>$LAUNCHER_VERSION</strong> (e as apps C_A) em Debian/Ubuntu/C_A OS com os comandos acima.</p>
<p>Ou tudo de uma vez: <code>sudo apt install ca-os</code> (ca-os $OS_VERSION adiciona este
repositório às fontes e instala o Launcher; não instala o sistema
operativo inteiro — isso é a ISO, na página Descarregar).</p>
<p>$SIGN_NOTE_PT</p>
</body></html>
EOF

echo "Repo APT construido em $OUT (ca-launcher $LAUNCHER_VERSION, ca-os $OS_VERSION, assinado=$SIGNED):"
ls -la "$OUT"
