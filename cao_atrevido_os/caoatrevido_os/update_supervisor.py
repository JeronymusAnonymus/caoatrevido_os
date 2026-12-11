"""Supervise C_A OS updates after the main application has exited."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from .pixlet_go import PixletGoError, PixletGoUpdater
from .updater import GitHubUpdater, UpdateError


def _wait_for_parent_exit() -> None:
    if sys.stdin is None:
        raise UpdateError(
            "O gestor não recebeu o sinal de encerramento da aplicação principal."
        )
    sys.stdin.buffer.read()


def _install_requirements(project_root: Path) -> str:
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-r",
                str(project_root / "requirements.txt"),
            ],
            cwd=str(project_root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "Dependências: falha (tempo limite ao instalar requirements.txt)."
    except OSError as error:
        return "Dependências: falha ao iniciar pip (" + str(error) + ")."
    if result.returncode:
        return (
            "Dependências: falha ao instalar requirements.txt "
            "(código " + str(result.returncode) + ")."
        )
    return "Dependências: requirements.txt instalado."


def _launch_terminal(project_root: Path) -> subprocess.Popen[bytes]:
    command = [sys.executable, str(project_root / "main.py"), "--terminal"]
    if os.name == "nt":
        return subprocess.Popen(
            command,
            cwd=str(project_root),
            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            shell=False,
        )

    try:
        terminal = open("/dev/tty", "r+")
    except OSError as error:
        emulator = shutil.which("x-terminal-emulator") or shutil.which("xterm")
        if emulator is None:
            raise OSError(
                "Não foi encontrado um terminal interativo para reiniciar a C_A OS."
            ) from error
        return subprocess.Popen(
            [emulator, "-e"] + command,
            cwd=str(project_root),
            shell=False,
        )
    with terminal:
        return subprocess.Popen(
            command,
            cwd=str(project_root),
            stdin=terminal,
            stdout=terminal,
            stderr=terminal,
            close_fds=True,
            shell=False,
        )


def _write_reports(project_root: Path, summary: str) -> Optional[str]:
    data_path = project_root / "data"
    summary_path = data_path / "update-summary.txt"
    history_path = data_path / "update-history.log"
    temporary_path: Optional[Path] = None
    try:
        data_path.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".update-summary-", dir=str(data_path)
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "w", encoding="utf-8") as temporary_file:
            temporary_file.write(summary + "\n")
        os.replace(temporary_path, summary_path)
        with history_path.open("a", encoding="utf-8") as history_file:
            history_file.write(summary + "\n\n")
    except OSError as error:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        return "Não foi possível guardar o relatório da atualização: " + str(error)
    return None


def run_update_supervisor(
    project_root: Path,
    wait_for_parent: bool = False,
    update_pixlet_go: bool = False,
    restart_terminal: bool = False,
) -> str:
    root = Path(project_root).resolve()
    if wait_for_parent:
        _wait_for_parent_exit()

    lines: List[str] = [
        "Resumo da atualização C_A OS — "
        + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    ]
    try:
        updater = GitHubUpdater(root)
        update = updater.check()
        if update.available:
            updated_count = updater.install(update)
            lines.append(
                "C_A OS: atualizado para "
                + update.commit[:7]
                + " ("
                + str(updated_count)
                + " ficheiros)."
            )
            lines.append(_install_requirements(root))
        else:
            lines.append("C_A OS: já estava atualizado (" + update.commit[:7] + ").")
    except UpdateError as error:
        lines.append("C_A OS: falha na atualização — " + str(error))

    if update_pixlet_go:
        browser_updater = PixletGoUpdater(root / "data" / "apps" / "pixlet_go")
        if not browser_updater.is_installed():
            lines.append("Pixlet-Go: não instalado; sem alterações.")
        else:
            try:
                browser_update = browser_updater.check()
                if browser_update.available:
                    updated_count = browser_updater.install(browser_update)
                    lines.append(
                        "Pixlet-Go: atualizado ("
                        + browser_update.commit[:7]
                        + "; "
                        + str(updated_count)
                        + " ficheiros)."
                    )
                else:
                    lines.append(
                        "Pixlet-Go: já estava atualizado ("
                        + browser_update.commit[:7]
                        + ")."
                    )
            except PixletGoError as error:
                lines.append("Pixlet-Go: falha na atualização — " + str(error))

    if restart_terminal:
        lines.append("Terminal: será iniciado automaticamente.")
    summary = "\n".join(lines)
    report_error = _write_reports(root, summary)
    if report_error:
        summary += "\n" + report_error

    if restart_terminal:
        try:
            _launch_terminal(root)
        except OSError as error:
            summary += "\nTerminal: não foi possível reiniciar — " + str(error)
            report_error = _write_reports(root, summary)
            if report_error:
                summary += "\n" + report_error

    if sys.stdout is not None:
        print(summary, flush=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="C_A OS update supervisor")
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--wait-for-parent", action="store_true")
    parser.add_argument("--update-pixlet-go", action="store_true")
    parser.add_argument("--restart-terminal", action="store_true")
    arguments = parser.parse_args()
    run_update_supervisor(
        arguments.project_root,
        wait_for_parent=arguments.wait_for_parent,
        update_pixlet_go=arguments.update_pixlet_go,
        restart_terminal=arguments.restart_terminal,
    )


if __name__ == "__main__":
    main()
