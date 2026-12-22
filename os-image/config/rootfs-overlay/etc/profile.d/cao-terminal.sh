# Terminal Debian/Linux do C_A OS - explicito, em portugues (27.12).
# Prompt claro, ajuda, erros explicados. So shells interativas bash.
case "$-" in *i*) ;; *) return 0 2>/dev/null || exit 0 ;; esac
[ -n "$BASH_VERSION" ] || return 0 2>/dev/null || exit 0

# Prompt: [utilizador@C_A-OS pasta] $  (vermelho se o ultimo comando falhou)
__cao_prompt() {
    local estado=$?
    local cor='\[\033[01;32m\]'
    [ "$estado" -ne 0 ] && cor='\[\033[01;31m\]'
    PS1="${cor}[\u@C_A-OS \w]\[\033[00m\] \$ "
    [ "$estado" -ne 0 ] && echo "  (o comando anterior falhou com codigo $estado - escreve ajuda para veres comandos)"
}
PROMPT_COMMAND=__cao_prompt

ajuda() {
    cat <<'EOF'
=== Ajuda do terminal C_A OS (Debian/Linux) ===
Escreve um comando e prime Enter. Tab completa, setas dao historico.

C_A OS:
  cao                 terminal de texto do C_A OS
  cao-update          ver se ha update (nao instala)
  cao-update aplicar  instalar update (guarda o trabalho: reinicia!)
  cao-wifi            redes Wi-Fi    cao-seguranca barreiras
  cao-loja            loja de apps   cao-rapido  o que atrasa o arranque

Linux basico:
  ls                  listar ficheiros da pasta
  cd <pasta>          mudar de pasta      cd ..  voltar atras
  pwd                 onde estou          cat <ficheiro>  mostrar
  mkdir <nome>        criar pasta         rm <ficheiro>   apagar
  sudo <comando>      correr como administrador (pede password)
  exit                sair do terminal

Erros: se um comando nao existir, eu sugiro o parecido.
Detalhe de um comando: man <comando>   Ex: man ls
EOF
}

# Comando desconhecido: explicar em PT e sugerir o parecido.
command_not_found_handle() {
    echo "Erro: comando nao encontrado: $1" >&2
    local parecido
    parecido=$(compgen -c | sort -u | awk -v alvo="$1" '
        { d = length($0) - length(alvo); if (d < 0) d = -d
          if (substr($0,1,3) == substr(alvo,1,3) && d <= 3) { print; exit } }')
    [ -n "$parecido" ] && echo "Querias dizer: $parecido ?" >&2
    echo "Escreve ajuda para veres os comandos principais." >&2
    return 127
}

alias ll='ls -la'
alias ..='cd ..'

if [ -z "$CAO_TERMINAL_BANNER" ]; then
    export CAO_TERMINAL_BANNER=1
    echo "Terminal C_A OS (Debian/Linux) - escreve ajuda e prime Enter."
fi
