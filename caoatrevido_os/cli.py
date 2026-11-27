"""Interactive terminal application built only with the Python standard library."""

import getpass
import json
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .commands import CommandEngine, CommandResult
from .firebase_client import FirebaseClient, FirebaseError
from .games import GAME_CATALOG, start_game, submit_game_answer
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
        firebase_client: Optional[FirebaseClient] = None,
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
        self.firebase_client = firebase_client
        self.firebase_error: Optional[str] = None
        self.current_user_email = ""
        if self.firebase_client is None:
            try:
                self.firebase_client = FirebaseClient(
                    self.project_root / "firebase_config.json"
                )
            except FirebaseError as error:
                self.firebase_error = str(error)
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
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return None
        while True:
            mode = self.input_fn("Firebase: [1] entrar  [2] criar conta: ").strip() or "1"
            if mode not in {"1", "2"}:
                self.output_fn("Escolhe 1 para entrar ou 2 para criar uma conta.")
                continue
            email = self.input_fn("Email: ").strip()
            password = self.password_fn("Palavra-passe Firebase: ")
            if mode == "2":
                confirmation = self.password_fn("Confirma a palavra-passe: ")
                if password != confirmation:
                    self.output_fn("As palavras-passe não coincidem.")
                    continue
            try:
                self.current_user_email = self.authenticate_firebase(
                    email, password, register=mode == "2"
                )
            except FirebaseError as error:
                self.output_fn("Firebase: " + str(error))
                continue
            self.output_fn("Sessão Firebase iniciada para " + self.current_user_email + ".")
            return self.firebase_client.local_id

    def authenticate_firebase(self, email: str, password: str, register: bool = False) -> str:
        if self.firebase_client is None:
            raise FirebaseError(self.firebase_error or "Configuração Firebase indisponível.")
        if register:
            self.firebase_client.register(email, password)
        else:
            self.firebase_client.login(email, password)
        if not self.firebase_client.local_id:
            self.firebase_client.logout()
            raise FirebaseError("Firebase Authentication não devolveu o UID da conta.")
        self.current_user_email = self.firebase_client.email or email
        return self.firebase_client.local_id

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
            if not self.perform_action(result, username):
                self.firebase_logout()
                return False
            if result.action == "logout":
                self.firebase_logout()
                self.output_fn("")
                return True

    def _prompt(self, username: str) -> str:
        prompt = "C_A:" + (self.current_user_email or username) + "> "
        if self.color_enabled:
            return "\033[32m" + prompt + "\033[0m"
        return prompt

    def perform_action(self, result: CommandResult, username: str) -> bool:
        action = result.action or ""
        if action == "shutdown":
            return False
        if action.startswith("cloud_login:") or action.startswith("cloud_register:"):
            self._cloud_authenticate(action)
        elif action == "cloud_logout":
            self.firebase_logout()
            self.output_fn("Sessão Firebase encerrada.")
        elif action == "cloud_backup":
            self._cloud_backup(username)
        elif action == "cloud_restore":
            self._cloud_restore(username)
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
        elif action == "game_menu":
            self.output_fn("Jogos locais:")
            for game in GAME_CATALOG:
                self.output_fn("  " + game.slug + "  " + game.title + " - " + game.description)
            self.output_fn("Use load <nome> para iniciar um jogo.")
        elif action.startswith("load_game:"):
            self._play_text_game(action.split(":", 1)[1])
        elif action == "toggle_ui":
            self.color_enabled = not self.color_enabled
            state = "ativadas" if self.color_enabled else "desativadas"
            self.output_fn("Cores ANSI " + state + ".")
        return True

    def firebase_logout(self) -> None:
        if self.firebase_client is not None:
            self.firebase_client.logout()

    def _cloud_authenticate(self, action: str) -> None:
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return
        operation, email = action.split(":", 1)
        password = self.password_fn("Senha Firebase para " + email + ": ")
        if not password:
            self.output_fn("Autenticação Firebase cancelada.")
            return
        try:
            self.authenticate_firebase(
                email, password, register=operation == "cloud_register"
            )
        except FirebaseError as error:
            self.output_fn("Firebase: " + str(error))
            return
        self.output_fn("Firebase ligado como " + (self.firebase_client.email or email) + ".")

    def _cloud_backup(self, username: str) -> None:
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return
        if not self.firebase_client.is_authenticated:
            self.output_fn("Faça cloud.login email@example.com primeiro.")
            return
        note_path = self.workspace_path / "nota.txt"
        try:
            note = note_path.read_text(encoding="utf-8") if note_path.exists() else ""
            history = [
                {"command": command, "output": output}
                for command, output in self.store.get_history(username, limit=500)
            ]
            snapshot = {"version": 1, "note": note, "history": history}
            snapshot_size = len(json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
            if snapshot_size > 700 * 1024:
                raise FirebaseError("Snapshot excede o limite seguro de 700 KiB do Firestore.")
            self.firebase_client.upload_snapshot(snapshot)
        except (FirebaseError, OSError, UnicodeError) as error:
            self.output_fn("Falha no backup Firebase: " + str(error))
            return
        self.output_fn("Nota e histórico enviados ao Firestore para a conta Firebase autenticada.")

    def _cloud_restore(self, username: str) -> None:
        if self.firebase_client is None:
            self.output_fn(self.firebase_error or "Configuração Firebase indisponível.")
            return
        if not self.firebase_client.is_authenticated:
            self.output_fn("Faça cloud.login email@example.com primeiro.")
            return
        try:
            snapshot = self.firebase_client.download_snapshot()
            if snapshot is None:
                self.output_fn("Não há snapshot Firestore para esta conta Firebase.")
                return
            if snapshot.get("version") != 1:
                raise FirebaseError("Versão de snapshot incompatível.")
            note = snapshot.get("note", "")
            raw_history = snapshot.get("history", [])
            if not isinstance(note, str) or not isinstance(raw_history, list):
                raise FirebaseError("Formato de snapshot remoto inválido.")
            history = []
            for entry in raw_history:
                if not isinstance(entry, dict):
                    raise FirebaseError("Formato de histórico remoto inválido.")
                command = entry.get("command")
                output = entry.get("output")
                if not isinstance(command, str) or not isinstance(output, str):
                    raise FirebaseError("Formato de histórico remoto inválido.")
                history.append((command, output))
            (self.workspace_path / "nota.txt").write_text(note, encoding="utf-8")
            self.store.replace_history(username, history)
        except (FirebaseError, OSError, UnicodeError) as error:
            self.output_fn("Falha ao restaurar do Firebase: " + str(error))
            return
        self.output_fn("Nota e histórico restaurados do Firestore.")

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

    def _play_text_game(self, slug: str) -> None:
        state = start_game(slug)
        if slug == "guess":
            self.output_fn("Adivinha o número entre 1 e 20. Escreve q para voltar.")
        else:
            self.output_fn("Conta relâmpago. Resolve a soma; escreve q para voltar.")
        while True:
            if slug == "guess":
                answer = self.input_fn("guess> ")
            else:
                answer = self.input_fn(
                    "math> " + str(state.left) + " + " + str(state.right) + " = "
                )
            if answer.strip().lower() in {"q", "quit", "exit"}:
                self.output_fn("Regressaste ao terminal.")
                return
            message, finished = submit_game_answer(state, answer)
            self.output_fn(message)
            if finished:
                return