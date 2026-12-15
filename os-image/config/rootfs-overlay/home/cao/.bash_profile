# C_A OS: na consola principal (tty1 ou série), o terminal do C_A
# arranca sozinho. Ao sair dele cai-se na shell bash normal;
# "cao" volta a arrancá-lo. Noutros TTY fica só a shell.
if [ -z "$CAO_STARTED" ]; then
    case "$(tty)" in
        /dev/tty1|/dev/ttyS0)
            export CAO_STARTED=1
            cao
            echo
            echo "Saíste do terminal do C_A OS. Escreve 'cao' para voltar, ou usa a shell."
            ;;
    esac
fi
