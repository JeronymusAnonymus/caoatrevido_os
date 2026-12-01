import argparse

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
        "--key-count", type=int, default=12,
        help="shared activation-token count (must be 12)",
    )
    arguments = parser.parse_args()
    if arguments.provision_access_keys:
        TerminalApp().provision_global_access_keys(arguments.key_count)
    elif arguments.terminal:
        TerminalApp().run()
    else:
        from caoatrevido_os.tk_terminal import TkTerminal

        TkTerminal().run()