# C_A OS: na consola principal o ambiente arranca sozinho.
# Modo gráfico (omissão, cao.mode=graphical no GRUB): sessão X com o
# desktop do C_A; se o X falhar, cai para o terminal do C_A.
# Modo terminal (cao.mode=terminal): direto ao terminal.
# Ao sair cai-se na shell bash; "cao" = terminal, "cao-desktop" = gráfico.
if [ -z "$CAO_STARTED" ]; then
    case "$(tty)" in
        /dev/tty1)
            export CAO_STARTED=1
            if grep -q 'cao.mode=terminal' /proc/cmdline 2>/dev/null; then
                sudo -n plymouth quit 2>/dev/null || plymouth quit 2>/dev/null || true
                cao
            elif grep -q 'cao.mode=recovery' /proc/cmdline 2>/dev/null; then
                sudo -n plymouth quit 2>/dev/null || plymouth quit 2>/dev/null || true
                cao-recuperar menu || cao
            else
                # Fase 41: bootlogo fica no ecra ate ao grafico. Fase 48 autocura: contador de falhas decide
                # normal / desktop seguro / menu de recuperacao.
                CAO_MODO=$(cao-recuperar inicio 2>/dev/null || echo normal)
                # 27.12.32: o contador de falhas NUNCA prende o arranque
                # na recuperacao. Antes, com 2+ falhas acumuladas (e
                # ninguem chamava "cao-recuperar sucesso"), todos os
                # arranques iam diretos ao menu/terminal e o desktop
                # nunca arrancava sozinho - era preciso ESC + terminal.
                # Agora tenta SEMPRE o desktop primeiro (seguro se ja
                # houve falhas); o menu so aparece se o grafico falhar
                # mesmo neste arranque. Sucesso limpa o contador.
                if [ "$CAO_MODO" = "normal" ]; then
                    cao-desktop >/tmp/cao-desktop.log 2>&1
                else
                    CAO_SAFE_DESKTOP=1 cao-desktop >/tmp/cao-desktop.log 2>&1
                fi
                if [ $? -ne 0 ]; then
                    sudo -n plymouth quit 2>/dev/null || plymouth quit 2>/dev/null || true
                    chvt 1 2>/dev/null || true
                    echo "O grafico nao arrancou nem em modo seguro."
                    cao-recuperar menu || cao
                fi
            fi
            echo
            echo "Saíste do C_A OS. 'cao-desktop' volta ao gráfico, 'cao' ao terminal, ou usa a shell."
            ;;
        /dev/ttyS0)
            export CAO_STARTED=1
            cao
            echo
            echo "Saíste do terminal do C_A OS. Escreve 'cao' para voltar, ou usa a shell."
            ;;
    esac
fi
