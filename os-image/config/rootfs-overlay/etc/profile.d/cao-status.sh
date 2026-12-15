# Estado do sistema, mostrado uma vez no login da consola.
if [ -f /etc/cao-installed ]; then
    echo "Sistema: INSTALADO no disco (não é sessão live)."
fi
if grep -q ' /run/live/persistence/' /proc/mounts 2>/dev/null; then
    echo "Persistência: ATIVA (dados e redes Wi-Fi sobrevivem a reinícios)."
elif grep -qw persistence /proc/cmdline 2>/dev/null; then
    echo "Persistência: sem partição 'persistence' — sessão limpa neste arranque."
    echo "  (cria uma com make-persistence.sh; ver README da imagem)"
fi
