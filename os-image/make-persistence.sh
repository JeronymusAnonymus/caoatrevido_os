#!/bin/bash
# Cria a partição/imagem de persistência do C_A OS.
#
# Com persistência, os dados locais do C_A (contas, registo Shield,
# definições), os ficheiros em /home/cao e as redes Wi-Fi guardadas
# sobrevivem a reinícios. Sem ela, a sessão live é limpa em cada
# arranque (comportamento da fase 1, continua a funcionar).
#
# Uso:
#   sudo ./make-persistence.sh /dev/sdX     # pen USB já com a ISO
#                                           # gravada: cria a partição
#                                           # "persistence" no espaço
#                                           # livre restante da pen
#   sudo ./make-persistence.sh --imagem persistencia.img 2G
#                                           # ficheiro-imagem (VM/testes)
#
# Layout da pen depois disto:
#   partição 1+2  ISO híbrida do C_A OS (só leitura)
#   partição 3    ext4, etiqueta "persistence", com persistence.conf
set -euo pipefail
cd "$(dirname "$0")"
CONF=config/persistence.conf

write_conf() {  # $1 = dispositivo/partição ext4 já formatado
    local mnt
    mnt=$(mktemp -d)
    mount "$1" "$mnt"
    cp "$CONF" "$mnt/persistence.conf"
    umount "$mnt"
    rmdir "$mnt"
}

if [ "${1:-}" = "--imagem" ]; then
    IMG="${2:?uso: --imagem ficheiro.img tamanho}"
    SIZE="${3:-2G}"
    [ "$(id -u)" -eq 0 ] || { echo "Corre com sudo." >&2; exit 1; }
    truncate -s "$SIZE" "$IMG"
    mkfs.ext4 -q -L persistence "$IMG"
    # Sem loop mount: debugfs escreve o ficheiro diretamente.
    debugfs -w -R "write $CONF persistence.conf" "$IMG" 2>/dev/null
    echo "Imagem de persistência pronta: $IMG ($SIZE)"
    echo "QEMU: -drive file=$IMG,format=raw,if=virtio"
    exit 0
fi

DEV="${1:?uso: sudo ./make-persistence.sh /dev/sdX}"
[ "$(id -u)" -eq 0 ] || { echo "Corre com sudo." >&2; exit 1; }
[ -b "$DEV" ] || { echo "Erro: $DEV não é um dispositivo de bloco." >&2; exit 1; }
case "$DEV" in
    /dev/sda|/dev/nvme0n1|/dev/mmcblk0)
        echo "Erro: $DEV parece ser o disco principal. Recuso." >&2; exit 1 ;;
esac
command -v sfdisk >/dev/null || {
    echo "Falta o sfdisk: sudo apt install fdisk" >&2; exit 1; }

echo "Dispositivo: $DEV"
lsblk "$DEV" || true
echo
echo "Isto cria uma partição ext4 'persistence' no espaço livre de $DEV."
echo "A ISO do C_A OS já lá gravada não é tocada, mas confirma que é a pen certa."
printf "Escreve SIM para continuar: "
read -r ANSWER
[ "$ANSWER" = "SIM" ] || { echo "Cancelado."; exit 1; }

# Partição nova no espaço livre no fim do disco (a ISO híbrida
# ocupa o início; o resto da pen está livre).
echo ',,L' | sfdisk --append "$DEV" >/dev/null
partprobe "$DEV" 2>/dev/null || true
sleep 1
# Última partição do dispositivo (sdX3, mmcblk0p3, nvme0n1p3...).
PART=$(lsblk -lnpo NAME "$DEV" | tail -1)
[ "$PART" != "$DEV" ] || { echo "Erro: não encontrei a partição nova." >&2; exit 1; }
mkfs.ext4 -q -L persistence "$PART"
write_conf "$PART"
echo
echo "Persistência pronta em $PART (etiqueta 'persistence')."
echo "Arranca o C_A OS pela pen: os dados passam a sobreviver a reinícios."
