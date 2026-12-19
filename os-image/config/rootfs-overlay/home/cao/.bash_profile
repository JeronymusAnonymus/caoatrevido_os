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
                plymouth quit 2>/dev/null || true
                cao
            else
                # Fase 41: bootlogo fica no ecra ate ao grafico;
                # nada de echo por cima do splash.
                if ! cao-desktop >/tmp/cao-desktop.log 2>&1; then
                    plymouth quit 2>/dev/null || true
                    echo "O ambiente gráfico não arrancou; a abrir o terminal do C_A OS."
                    echo "(registo: /tmp/cao-desktop.log)"
                    cao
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
