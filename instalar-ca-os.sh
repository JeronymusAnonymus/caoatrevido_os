#!/bin/sh
# Instalar C_A OS — instalador leve para Linux e macOS.
# Descarrega a ISO oficial, verifica o SHA-256 e guia a criacao da pen
# passo a passo (Rufus no Windows; balenaEtcher/Ventoy no Linux/Mac).
# Nao escreve em nenhum disco e nao pede sudo/password.
set -eu

ISO_NOME="cao-os-0.1-amd64.iso"
ISO_URL="https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/cao-os-0.1-amd64.iso"
SHA_URL="https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/SHA256SUMS.txt"
RUFUS_URL="https://rufus.ie/"

DESTINO=""
SO_GUIA=0
SO_DESCARREGAR=0
SEM_PAUSAS=0

uso() {
  cat <<'EOF'
Instalar C_A OS (Linux/macOS)

Uso:
  sh instalar-ca-os.sh                 descarrega, verifica e mostra o guia
  sh instalar-ca-os.sh --so-descarregar
  sh instalar-ca-os.sh --guia          so mostra o passo a passo
  sh instalar-ca-os.sh --destino PASTA
  sh instalar-ca-os.sh --sem-pausas
  sh instalar-ca-os.sh --ajuda

O script nao grava a pen nem apaga discos. A gravacao e feita por ti,
passo a passo, no Rufus (Windows) ou balenaEtcher/Ventoy (Linux/Mac).
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --ajuda|-h|--help) uso; exit 0 ;;
    --guia) SO_GUIA=1 ;;
    --so-descarregar) SO_DESCARREGAR=1 ;;
    --sem-pausas) SEM_PAUSAS=1 ;;
    --destino)
      shift
      [ $# -gt 0 ] || { echo "Falta a pasta depois de --destino." >&2; exit 2; }
      DESTINO="$1"
      ;;
    *) echo "Opcao desconhecida: $1" >&2; uso >&2; exit 2 ;;
  esac
  shift
done

if [ -z "$DESTINO" ]; then
  if [ -d "$HOME/Downloads" ]; then
    DESTINO="$HOME/Downloads/C_A-OS"
  else
    DESTINO="$HOME/C_A-OS"
  fi
fi
ISO_PATH="$DESTINO/$ISO_NOME"

pausa() {
  [ "$SEM_PAUSAS" -eq 1 ] && return 0
  [ -t 0 ] || return 0
  printf '\nPrime Enter para continuar... '
  # shellcheck disable=SC2034
  read -r _resposta || true
}

sha256_de() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print tolower($1)}'
  else
    echo "Nao encontrei sha256sum nem shasum para verificar a ISO." >&2
    return 1
  fi
}

descarregar() {
  url="$1"
  saida="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -L --fail --progress-bar -o "$saida" "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$saida" "$url"
  else
    echo "Precisas de curl ou wget instalado." >&2
    return 1
  fi
}

hash_esperado() {
  sums="$1"
  awk -v nome="$ISO_NOME" '
    {
      ficheiro=$2
      sub(/^\*/, "", ficheiro)
      if (ficheiro == nome) { print tolower($1); exit }
    }' "$sums"
}

preparar_iso() {
  mkdir -p "$DESTINO"
  tmp_sums="$DESTINO/SHA256SUMS.txt.tmp"
  sums="$DESTINO/SHA256SUMS.txt"
  parcial="$ISO_PATH.part"

  echo "C_A OS — instalador leve"
  echo "Destino: $DESTINO"
  echo "A obter a lista oficial de SHA-256..."
  descarregar "$SHA_URL" "$tmp_sums"
  mv "$tmp_sums" "$sums"
  esperado="$(hash_esperado "$sums")"
  if [ -z "$esperado" ]; then
    echo "O SHA256SUMS.txt oficial nao traz hash para $ISO_NOME." >&2
    echo "Nao vou usar uma ISO sem verificacao." >&2
    exit 1
  fi

  if [ -f "$ISO_PATH" ]; then
    echo "Ja existe uma ISO. A verificar o SHA-256..."
    atual="$(sha256_de "$ISO_PATH")"
    if [ "$atual" = "$esperado" ]; then
      echo "OK: a ISO que ja tinhas esta completa e verificada."
      return 0
    fi
    echo "A ISO existente nao confere. Vou descarregar outra vez;"
    echo "a antiga so e substituida depois de a nova passar na verificacao."
  fi

  echo "A descarregar a ISO oficial (cerca de 1,5 GB)..."
  echo "$ISO_URL"
  rm -f "$parcial"
  descarregar "$ISO_URL" "$parcial"

  echo "A verificar o SHA-256 da ISO descarregada..."
  atual="$(sha256_de "$parcial")"
  if [ "$atual" != "$esperado" ]; then
    mv "$parcial" "$ISO_PATH.invalida"
    echo "ERRO: SHA-256 nao coincide." >&2
    echo "Esperado: $esperado" >&2
    echo "Obtido:   $atual" >&2
    echo "Guardei o ficheiro como $ISO_PATH.invalida — nao o uses." >&2
    exit 1
  fi

  mv "$parcial" "$ISO_PATH"
  echo "OK: ISO descarregada e verificada."
  echo "ISO: $ISO_PATH"
  echo "SHA-256: $atual"
  echo "Nota honesta: a ISO da Release pode ser mais antiga que a versao"
  echo "mais recente do C_A OS. Depois de instalar, abre Definicoes >"
  echo "C_A Update para trazer a versao nova."
}

guia() {
  sistema="$(uname -s 2>/dev/null || echo desconhecido)"
  cat <<EOF

============================================================
PASSO A PASSO — por o C_A OS numa pen e arrancar o PC
============================================================

ANTES DE COMECAR
  - Faz copia de seguranca dos ficheiros importantes.
  - A pen USB (2 GB ou mais) vai ser APAGADA por completo.
  - Se o Windows usa BitLocker, guarda a chave de recuperacao.
  - A ISO e amd64: nao arranca em Mac Apple Silicon (M1/M2/...).
  - ISO a usar: $ISO_PATH
EOF
  pausa

  if [ "$sistema" = "Darwin" ] || [ "$sistema" = "Linux" ]; then
    cat <<'EOF'

1) GRAVAR A PEN (Linux/Mac)
   O Rufus e so para Windows. Neste sistema usa balenaEtcher ou Ventoy:
   a) Liga a pen USB e confirma o nome/tamanho dela.
   b) Abre o balenaEtcher (ou Ventoy) e escolhe "Flash from file".
   c) Seleciona a ISO indicada acima.
   d) Em "Select target", escolhe SO a pen USB — confirma modelo e
      tamanho para nao apagares outro disco.
   e) Carrega em "Flash", aceita o aviso de apagar a pen e espera
      ate dizer que terminou/validou. Nao retires a pen a meio.
EOF
  else
    cat <<EOF

1) GRAVAR A PEN COM O RUFUS (Windows)
   a) Descarrega o Rufus apenas do site oficial: $RUFUS_URL
   b) Liga a pen USB e abre o Rufus (aceita o pedido de administrador).
   c) Em "Device", escolhe SO a pen — confirma modelo e tamanho.
   d) Em "Boot selection", deixa "Disk or ISO image" e carrega SELECT.
   e) Escolhe a ISO: $ISO_PATH
   f) PC moderno UEFI: Partition scheme = GPT,
      Target system = UEFI (non CSM).
      PC antigo BIOS/Legacy: Partition scheme = MBR,
      Target system = BIOS (or UEFI-CSM).
   g) Deixa o resto como o Rufus sugere e carrega START.
   h) Se perguntar ISO Image ou DD Image, escolhe DD Image.
   i) Aceita o aviso de que a pen vai ser apagada e espera READY.
EOF
  fi
  pausa

  cat <<'EOF'

2) ARRANCAR PELA PEN
   a) Desliga o PC, mantem a pen ligada e volta a ligar.
   b) Carrega repetidamente a tecla do menu de arranque:
      Dell/Lenovo F12 · HP Esc ou F9 · Asus Esc ou F8 · Acer F12.
      Mac Intel: mantem Option (Alt) ao ligar e escolhe a pen.
   c) Escolhe a entrada USB/UEFI da pen.
   d) Secure Boot pode ficar ligado (ISO assinada via shim
      Debian/Microsoft). Se a pen abrir o Windows, escolhe a
      entrada UEFI da pen no menu de arranque.

3) TESTAR E INSTALAR
   a) Primeiro testa em modo live, sem instalar.
   b) Quando estiveres pronto, abre o instalador do C_A OS e segue
      as perguntas. Confirma sempre o disco pelo modelo/tamanho.
   c) Dual boot: escolhe o espaco livre/ao lado do sistema atual.
      Apagar tudo: so se tiveres a certeza e copia de seguranca.
   d) No fim, reinicia e retira a pen quando o PC o pedir.

4) DEPOIS DE INSTALAR
   Abre Definicoes > C_A Update e atualiza. A ISO pode trazer uma
   versao base mais antiga; o update traz a mais recente.
EOF
}

if [ "$SO_GUIA" -eq 1 ]; then
  guia
  exit 0
fi

preparar_iso
if [ "$SO_DESCARREGAR" -eq 1 ]; then
  echo "Pronto. Para veres o passo a passo: sh instalar-ca-os.sh --guia"
  exit 0
fi
guia
