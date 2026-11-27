import argparse
import sys

from caoatrevido_os.cli import TerminalApp


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="C_A OS local kiosk")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--terminal", action="store_true", help="use the simple line-by-line terminal"
    )
    modes.add_argument(
        "--provision-access-keys",
        action="store_true",
        help="generate and provision shared Firestore access keys as operator",
    )
    parser.add_argument(
        "--key-count", type=int, default=10,
        help="number of shared access keys to provision (1-10; default: 10)",
    )
    arguments = parser.parse_args()
    if arguments.provision_access_keys:
        TerminalApp().provision_global_access_keys(arguments.key_count)
    elif arguments.terminal:
        TerminalApp().run()
    elif not sys.stdin.isatty() or not sys.stdout.isatty():
        print("C_A OS fullscreen precisa de um terminal interativo. Usa --terminal para o modo simples.")
    else:
        try:
            from caoatrevido_os.terminal_ui import CursesTerminal
        except ImportError:
            print("Este Python não inclui curses; a iniciar o modo de terminal simples.")
            TerminalApp().run()
        else:
            CursesTerminal().run()