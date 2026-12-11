import argparse

from caoatrevido_os.cli import TerminalApp


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="C_A OS local kiosk")
    parser.add_argument(
        "--terminal", action="store_true", help="use the simple line-by-line terminal"
    )
    arguments = parser.parse_args()
    if arguments.terminal:
        TerminalApp(wiki_auto_refresh=True).run()
    else:
        from caoatrevido_os.tk_terminal import TkTerminal

        TkTerminal(wiki_auto_refresh=True).run()
