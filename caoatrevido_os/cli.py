"""Interactive terminal application built only with the Python standard library."""

import getpass
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .commands import CommandEngine, CommandResult
from .storage import LocalStore


class TerminalApp:
    def __init__(
        self,
        project_root: Optional[Path] = None,
        store: Optional[LocalStore] = None,
        input_fn: Optional[Callable[[str], str]] = None,
        password_fn: Optional[Callable[[str], str]] = None,
        output_fn: Optional[Callable[[str], None]] = None,
        browser_open: Optional[Callable[..., bool]] = None,
    ) -> None:
        self.project_root = (
            Path(project_root).resolve()
            if project_root is not None
            else Path(__file__).resolve().parents[1]
        )
        self.data_path = self.project_root / "data"
        self.workspace_path = self.data_path / "workspace"
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        self.store = store or LocalStore(self.data_path / "caoatrevido.db")
        self.engine = CommandEngine()
        self.input_fn = input_fn or input
        self.password_fn = password_fn or getpass.getpass
        self.output_fn = output_fn or print
        self.browser_open = browser_open or webbrowser.open_new_tab
        self.safe_mode = False
        self.color_enabled = True

    def run(self) -> None:
        self.output_fn("C_A OS 0.1 | terminal local | biblioteca padrão do Python")
        try:
            while True:
                username = self._login()
                if username is None:
                    return
                if not self._session(username):
                    return
        except (EOFError, KeyboardInterrupt):
            self.output_fn("Sessão encerrada.")

    def _login(self) -> Optional[str]:
        if not self.store.has_accounts():
            self.output_fn("Primeiro acesso: crie uma conta local.")
            while True:
                username = self.input_fn("Usuário: ").strip()
                password = self.password_fn("Senha (mínimo 8 caracteres): ")
                confirmation = self.password_fn("Confirme a senha: ")
                if password != confirmation:
                    self.output_fn("As senhas não coincidem.")
                    continue
                try:
                    self.store.create_account(username, password)
                except ValueError as error:
                    self.output_fn(str(error))
                    continue
                self.output_fn("Conta criada. Bem-vindo, " + username + ".")
                return username

        while True:
            username = self.input_fn("Usuário: ").strip()
            password = self.password_fn("Senha: ")
            if self.store.verify_account(username, password):
                self.output_fn("Bem-vindo, " + username + ".")
                return username
            self.output_fn("Usuário ou senha incorretos.")

    def _session(self, username: str) -> bool:
        self.safe_mode = False
        self.output_fn("Digite help para ver os comandos disponíveis.")
        while True:
            command = self.input_fn(self._prompt(username))
            if not command.strip():
                continue
            result = self.engine.execute(command, safe_mode=self.safe_mode)
            if result.output:
                self.output_fn(result.output)
            if result.safe_mode is not None:
                self.safe_mode = result.safe_mode

            self.store.add_history(username, command, result.output)
            if not self._perform_action(result):
                return False
            if result.action == "logout":
                self.output_fn("")
                return True

    def _prompt(self, username: str) -> str:
        prompt = "C_A:" + username + "> "
        if self.color_enabled:
            return "\033[32m" + prompt + "\033[0m"
        return prompt

    def _perform_action(self, result: CommandResult) -> bool:
        action = result.action or ""
        if action == "shutdown":
            return False
        if action.startswith("browse:"):
            try:
                opened = self.browser_open(action[len("browse:"):])
            except (webbrowser.Error, OSError):
                opened = False
            if not opened:
                self.output_fn("Não foi possível abrir o navegador padrão.")
        elif action in {"files", "open:files"}:
            self._list_files(self.workspace_path)
        elif action in {"editor", "open:editor"}:
            self._edit_note()
        elif action == "open:browser":
            self.output_fn("Use browse https://endereco.example para abrir um endereço.")
        elif action.startswith("list:"):
            self._list_app_files(action.split(":", 1)[1])
        elif action == "backup":
            self._create_backup()
        elif action == "toggle_ui":
            self.color_enabled = not self.color_enabled
            state = "ativadas" if self.color_enabled else "desativadas"
            self.output_fn("Cores ANSI " + state + ".")
        return True

    def _list_files(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        entries = sorted(folder.iterdir(), key=lambda item: (item.is_file(), item.name.lower()))
        if not entries:
            self.output_fn("(pasta vazia)")
            return
        for entry in entries:
            kind = "arquivo" if entry.is_file() else "pasta"
            self.output_fn(kind + "  " + entry.name)

    def _list_app_files(self, area: str) -> None:
        folder = self.data_path / "apps" / area
        folder.mkdir(parents=True, exist_ok=True)
        self.output_fn("Arquivos locais de " + area + ":")
        self._list_files(folder)

    def _edit_note(self) -> None:
        path = self.workspace_path / "nota.txt"
        self.output_fn("bbEditor local: digite .save para salvar ou .cancel para sair.")
        self.output_fn("O texto digitado substituirá a nota atual.")
        lines = []
        while True:
            line = self.input_fn("| ")
            if line == ".save":
                path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                self.output_fn("Nota salva em data/workspace/nota.txt.")
                return
            if line == ".cancel":
                self.output_fn("Edição cancelada.")
                return
            lines.append(line)

    def _create_backup(self) -> None:
        destination = self.data_path / "backups" / (
            "caoatrevido-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db"
        )
        try:
            self.store.create_backup(destination)
        except OSError as error:
            self.output_fn("Falha ao criar backup: " + str(error))
            return
        relative_path = destination.relative_to(self.project_root)
        self.output_fn("Backup local salvo em " + str(relative_path))