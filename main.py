import argparse
import sys

from caoatrevido_os.cli import TerminalApp


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="C_A OS local kiosk")
    parser.add_argument(
        "--terminal", action="store_true", help="use the simple line-by-line terminal"
    )
    arguments = parser.parse_args()
    if arguments.terminal:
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