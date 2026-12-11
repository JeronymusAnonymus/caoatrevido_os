import argparse

from caoatrevido_os.cli import TerminalApp


def parse_args(argv=None):
    """Command-line flags for the OS entry point.

    --terminal starts the simple line-by-line terminal instead of
    the Tkinter window. --admin starts the OS directly in the
    terminal AND in admin mode: it implies --terminal (no desktop
    window ever opens) and, after a successful Firebase sign-in,
    only the admin UID gets in — anyone else is signed out at once
    and refused. The two flags together are accepted, not an error.
    """
    parser = argparse.ArgumentParser(description="C_A OS local kiosk")
    parser.add_argument(
        "--terminal", action="store_true", help="use the simple line-by-line terminal"
    )
    parser.add_argument(
        "--admin",
        action="store_true",
        help="admin-only terminal entry: sign-in required, UID-checked (implies --terminal)",
    )
    return parser.parse_args(argv)


def main(argv=None):
    arguments = parse_args(argv)
    if arguments.terminal or arguments.admin:
        TerminalApp(admin_mode=arguments.admin, wiki_auto_refresh=True).run()
    else:
        from caoatrevido_os.tk_terminal import TkTerminal

        TkTerminal(wiki_auto_refresh=True).run()


if __name__ == "__main__":
    main()
