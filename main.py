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
        help="provision the shared Firestore access-key hashes as operator",
    )
    arguments = parser.parse_args()
    if arguments.provision_access_keys:
        TerminalApp().provision_global_access_keys()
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