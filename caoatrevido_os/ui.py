"""Tkinter interface for the C_A OS desktop shell."""

import sys
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox
import tkinter as tk
from tkinter import ttk

import ttkbootstrap as ttkb

from .commands import CommandEngine, CommandResult
from .storage import LocalStore


class CAOSApp:
    def __init__(self) -> None:
        self.root_path = Path(__file__).resolve().parents[1]
        self.data_path = self.root_path / "data"
        self.workspace_path = self.data_path / "workspace"
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        self.store = LocalStore(self.data_path / "caoatrevido.db")
        self.engine = CommandEngine()
        self.root = ttkb.Window(themename="darkly")
        self.root.title("C_A OS | C_A Studios")
        self.root.geometry("1120x740")
        self.root.minsize(820, 560)
        self.root.configure(bg="#10191d")
        self.username = ""
        self.safe_mode = False
        self.high_contrast = False
        self.command_history = []
        self.history_cursor = 0
        self.output = None
        self.command_entry = None
        self.mode_label = None
        self.show_auth()

    def run(self) -> None:
        self.root.mainloop()

    def _clear_window(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()

    def show_auth(self) -> None:
        self._clear_window()
        first_run = not self.store.has_accounts()
        surface = ttkb.Frame(self.root, padding=36)
        surface.pack(fill="both", expand=True)
        surface.columnconfigure(0, weight=1)
        surface.columnconfigure(1, weight=1)

        identity = ttkb.Frame(surface, padding=(18, 30))
        identity.grid(row=0, column=0, sticky="nsew", padx=(0, 30))
        ttkb.Label(
            identity, text="C_A", font=("TkDefaultFont", 52, "bold"),
            bootstyle="success",
        ).pack(anchor="w")
        ttkb.Label(
            identity, text="OPERATING SHELL  /  0.1", font=("TkFixedFont", 10),
            bootstyle="info",
        ).pack(anchor="w", pady=(4, 34))
        ttkb.Label(
            identity, text="C_A Studios", font=("TkDefaultFont", 19, "bold")
        ).pack(anchor="w")
        ttkb.Label(
            identity,
            text="Um ambiente local para seus comandos, arquivos de trabalho e sessões.",
            wraplength=340,
            justify="left",
            font=("TkDefaultFont", 12),
            bootstyle="secondary",
        ).pack(anchor="w", pady=(10, 28))
        ttkb.Label(
            identity,
            text="A conta e a memória ficam nesta pasta. Este shell não altera a sessão do Windows.",
            wraplength=340,
            justify="left",
            bootstyle="secondary",
        ).pack(anchor="w")

        form = ttkb.Frame(surface, padding=28, bootstyle="secondary")
        form.grid(row=0, column=1, sticky="nsew", pady=24)
        form.columnconfigure(0, weight=1)
        title = "Criar conta local" if first_run else "Entrar"
        subtitle = "Configure o primeiro usuário." if first_run else "Acesse sua sessão C_A."
        ttkb.Label(form, text=title, font=("TkDefaultFont", 22, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttkb.Label(form, text=subtitle, bootstyle="secondary").grid(
            row=1, column=0, sticky="w", pady=(5, 24)
        )

        ttkb.Label(form, text="Usuário").grid(row=2, column=0, sticky="w", pady=(0, 6))
        username_entry = ttkb.Entry(form, font=("TkDefaultFont", 12))
        username_entry.grid(row=3, column=0, sticky="ew", ipady=7)
        ttkb.Label(form, text="Senha").grid(row=4, column=0, sticky="w", pady=(18, 6))
        password_entry = ttkb.Entry(form, show="•", font=("TkDefaultFont", 12))
        password_entry.grid(row=5, column=0, sticky="ew", ipady=7)

        confirm_entry = None
        next_row = 6
        if first_run:
            ttkb.Label(form, text="Confirmar senha").grid(
                row=6, column=0, sticky="w", pady=(18, 6)
            )
            confirm_entry = ttkb.Entry(form, show="•", font=("TkDefaultFont", 12))
            confirm_entry.grid(row=7, column=0, sticky="ew", ipady=7)
            next_row = 8

        status = ttkb.Label(form, text="", bootstyle="danger", wraplength=340)
        status.grid(row=next_row, column=0, sticky="w", pady=(14, 0))

        def submit(event=None):
            username = username_entry.get().strip()
            password = password_entry.get()
            try:
                if first_run:
                    if confirm_entry is None or password != confirm_entry.get():
                        raise ValueError("As senhas não coincidem.")
                    self.store.create_account(username, password)
                elif not self.store.verify_account(username, password):
                    raise ValueError("Usuário ou senha incorretos.")
            except ValueError as error:
                status.configure(text=str(error))
                password_entry.delete(0, "end")
                if confirm_entry is not None:
                    confirm_entry.delete(0, "end")
                return
            self.username = username
            self.safe_mode = False
            self.show_terminal()

        button_text = "Criar conta" if first_run else "Entrar"
        ttkb.Button(
            form, text=button_text, command=submit, bootstyle="success"
        ).grid(row=next_row + 1, column=0, sticky="ew", pady=(18, 0), ipady=6)
        password_entry.bind("<Return>", submit)
        if confirm_entry is not None:
            confirm_entry.bind("<Return>", submit)
        username_entry.focus_set()

    def show_terminal(self) -> None:
        self._clear_window()
        self.command_history = [command for command, _ in self.store.get_history(self.username)]
        self.history_cursor = len(self.command_history)

        topbar = ttkb.Frame(self.root, padding=(20, 12), bootstyle="secondary")
        topbar.pack(fill="x")
        ttkb.Label(
            topbar, text="C_A  /  TERMINAL", font=("TkFixedFont", 13, "bold"),
            bootstyle="success",
        ).pack(side="left")
        self.mode_label = ttkb.Label(topbar, text="NORMAL", bootstyle="info")
        self.mode_label.pack(side="left", padx=(22, 0))
        ttkb.Label(topbar, text=self.username, bootstyle="secondary").pack(
            side="right", padx=(18, 0)
        )
        ttkb.Button(
            topbar, text="Sair", command=self.logout, bootstyle="secondary-outline"
        ).pack(side="right")

        body = ttkb.Frame(self.root, padding=(18, 16, 18, 18))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        sidebar = ttkb.Frame(body, padding=(4, 4, 18, 4))
        sidebar.grid(row=0, column=0, sticky="nsw")
        ttkb.Label(sidebar, text="ATALHOS", font=("TkFixedFont", 9), bootstyle="secondary").pack(
            anchor="w", pady=(3, 10)
        )
        for label, command in (
            ("Ajuda", "help"),
            ("Arquivos", "files"),
            ("Editor", "bbEditor"),
            ("Diagnóstico", "SOS"),
            ("Modo seguro", "osaccess safety-mode"),
        ):
            ttkb.Button(
                sidebar, text=label, command=lambda value=command: self.submit_command(value),
                bootstyle="secondary-outline", width=17,
            ).pack(anchor="w", fill="x", pady=4)
        ttkb.Label(
            sidebar,
            text="MEMÓRIA LOCAL\n" + str(self.data_path.relative_to(self.root_path)),
            bootstyle="secondary",
            justify="left",
            wraplength=160,
        ).pack(anchor="w", side="bottom", pady=(20, 4))

        terminal = ttkb.Frame(body)
        terminal.grid(row=0, column=1, sticky="nsew")
        terminal.rowconfigure(0, weight=1)
        terminal.columnconfigure(0, weight=1)
        self.output = tk.Text(
            terminal,
            wrap="word",
            undo=False,
            padx=18,
            pady=16,
            relief="flat",
            borderwidth=0,
            background="#0b1215",
            foreground="#d7e4df",
            insertbackground="#b6ee70",
            font=("TkFixedFont", 11),
            state="disabled",
        )
        scrollbar = ttkb.Scrollbar(terminal, orient="vertical", command=self.output.yview)
        self.output.configure(yscrollcommand=scrollbar.set)
        self.output.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.output.tag_configure("prompt", foreground="#b6ee70")
        self.output.tag_configure("muted", foreground="#7f9690")
        self.output.tag_configure("error", foreground="#ff9a83")

        input_row = ttkb.Frame(terminal, padding=(0, 12, 0, 0))
        input_row.grid(row=1, column=0, columnspan=2, sticky="ew")
        input_row.columnconfigure(0, weight=1)
        self.command_entry = ttkb.Entry(input_row, font=("TkFixedFont", 11))
        self.command_entry.grid(row=0, column=0, sticky="ew", ipady=8)
        ttkb.Button(
            input_row, text="Executar", command=self.submit_from_entry, bootstyle="success"
        ).grid(row=0, column=1, padx=(10, 0), ipady=5)
        self.command_entry.bind("<Return>", self.submit_from_entry)
        self.command_entry.bind("<Up>", self.history_up)
        self.command_entry.bind("<Down>", self.history_down)

        self._write_output("C_A OS 0.1  |  Sessão local iniciada para " + self.username, "muted")
        self._write_output("Digite help para ver os comandos disponíveis.")
        self._write_output("")
        history = self.store.get_history(self.username, limit=8)
        if history:
            self._write_output("Sessões recentes", "muted")
            for command, output in history:
                self._write_output("C_A:\\> " + command, "prompt")
                self._write_output(output)
            self._write_output("")
        self.command_entry.focus_set()

    def _write_output(self, text: str, tag: str = "") -> None:
        if self.output is None:
            return
        self.output.configure(state="normal")
        self.output.insert("end", text + "\n", tag)
        self.output.see("end")
        self.output.configure(state="disabled")

    def submit_from_entry(self, event=None) -> None:
        if self.command_entry is not None:
            command = self.command_entry.get()
            self.command_entry.delete(0, "end")
            self.submit_command(command)

    def submit_command(self, command: str) -> None:
        command = command.strip()
        if not command:
            return
        self._write_output("C_A:\\> " + command, "prompt")
        result = self.engine.execute(command, safe_mode=self.safe_mode)
        if result.output:
            tag = "error" if "bloqueado" in result.output or "negado" in result.output else ""
            self._write_output(result.output, tag)
        if result.safe_mode is not None:
            self.safe_mode = result.safe_mode
            if self.mode_label is not None:
                self.mode_label.configure(
                    text="SAFETY MODE" if self.safe_mode else "NORMAL",
                    bootstyle="warning" if self.safe_mode else "info",
                )
        self.store.add_history(self.username, command, result.output)
        self.command_history.append(command)
        self.history_cursor = len(self.command_history)
        self._perform_action(result)

    def _perform_action(self, result: CommandResult) -> None:
        action = result.action or ""
        if action == "logout":
            self.logout()
        elif action == "shutdown":
            self.root.destroy()
        elif action.startswith("browse:"):
            try:
                webbrowser.open_new_tab(action[len("browse:"):])
            except webbrowser.Error:
                self._write_output("Não foi possível abrir o navegador padrão.", "error")
        elif action == "files" or action == "open:files":
            self.open_files(self.workspace_path)
        elif action in {"editor", "open:editor"}:
            self.open_editor()
        elif action == "open:browser":
            self._write_output("Use browse https://endereco.example para abrir um endereço.", "muted")
        elif action.startswith("list:"):
            self.list_app_files(action.split(":", 1)[1])
        elif action == "backup":
            destination = self.data_path / "backups" / (
                "caoatrevido-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".db"
            )
            try:
                self.store.create_backup(destination)
                self._write_output("Backup local salvo em " + str(destination.relative_to(self.root_path)))
            except OSError as error:
                self._write_output("Falha ao criar backup: " + str(error), "error")
        elif action == "toggle_ui":
            self.high_contrast = not self.high_contrast
            self.output.configure(
                background="#000000" if self.high_contrast else "#0b1215",
                foreground="#ffffff" if self.high_contrast else "#d7e4df",
            )
            self._write_output("Alto contraste " + ("ativado." if self.high_contrast else "desativado."))

    def open_files(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        window = tk.Toplevel(self.root)
        window.title("Arquivos locais")
        window.geometry("620x420")
        window.transient(self.root)
        container = ttkb.Frame(window, padding=16)
        container.pack(fill="both", expand=True)
        ttkb.Label(container, text="ÁREA DE TRABALHO", font=("TkFixedFont", 10, "bold")).pack(
            anchor="w", pady=(0, 4)
        )
        ttkb.Label(container, text=str(folder), bootstyle="secondary").pack(anchor="w", pady=(0, 12))
        tree = ttk.Treeview(container, columns=("kind",), show="tree headings", height=12)
        tree.heading("#0", text="Nome")
        tree.heading("kind", text="Tipo")
        tree.column("#0", width=390)
        tree.column("kind", width=120, anchor="w")
        tree.pack(fill="both", expand=True)
        for path in sorted(folder.iterdir(), key=lambda item: (item.is_file(), item.name.lower())):
            tree.insert("", "end", text=path.name, values=("Arquivo" if path.is_file() else "Pasta",))

        def preview_file(event=None):
            selection = tree.selection()
            if not selection:
                return
            name = tree.item(selection[0], "text")
            path = (folder / name).resolve()
            if folder.resolve() not in path.parents or not path.is_file():
                return
            try:
                content = path.read_text(encoding="utf-8")[:12000]
            except (OSError, UnicodeError):
                messagebox.showinfo("Arquivo", "Este arquivo não pode ser visualizado como texto.", parent=window)
                return
            viewer = tk.Toplevel(window)
            viewer.title(path.name)
            viewer.geometry("700x480")
            text = tk.Text(viewer, wrap="word", padx=14, pady=14, font=("TkFixedFont", 10))
            text.pack(fill="both", expand=True)
            text.insert("1.0", content)
            text.configure(state="disabled")

        tree.bind("<Double-1>", preview_file)

    def list_app_files(self, area: str) -> None:
        folder = self.data_path / "apps" / area
        folder.mkdir(parents=True, exist_ok=True)
        entries = sorted(item.name for item in folder.iterdir())
        self._write_output("  " + ("\n  ".join(entries) if entries else "(vazio)"), "muted")

    def open_editor(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("bbEditor | C_A OS")
        window.geometry("760x520")
        window.transient(self.root)
        frame = ttkb.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        path = self.workspace_path / "nota.txt"
        editor = tk.Text(
            frame, wrap="word", undo=True, padx=14, pady=12,
            font=("TkFixedFont", 11), background="#0b1215", foreground="#d7e4df",
            insertbackground="#b6ee70",
        )
        editor.pack(fill="both", expand=True, pady=(0, 12))
        if path.exists():
            try:
                editor.insert("1.0", path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError):
                pass

        def save_note() -> None:
            try:
                path.write_text(editor.get("1.0", "end-1c"), encoding="utf-8")
                messagebox.showinfo("bbEditor", "Nota salva na área de trabalho local.", parent=window)
            except OSError as error:
                messagebox.showerror("bbEditor", "Não foi possível salvar: " + str(error), parent=window)

        ttkb.Button(frame, text="Salvar nota", command=save_note, bootstyle="success").pack(anchor="e")

    def logout(self) -> None:
        self.username = ""
        self.safe_mode = False
        self.output = None
        self.command_entry = None
        self.show_auth()

    def history_up(self, event=None):
        if self.command_entry is None or not self.command_history:
            return "break"
        self.history_cursor = max(0, self.history_cursor - 1)
        self._replace_entry(self.command_history[self.history_cursor])
        return "break"

    def history_down(self, event=None):
        if self.command_entry is None or not self.command_history:
            return "break"
        self.history_cursor = min(len(self.command_history), self.history_cursor + 1)
        value = self.command_history[self.history_cursor] if self.history_cursor < len(self.command_history) else ""
        self._replace_entry(value)
        return "break"

    def _replace_entry(self, value: str) -> None:
        self.command_entry.delete(0, "end")
        self.command_entry.insert(0, value)


def launch() -> None:
    if sys.version_info < (3, 9):
        raise RuntimeError("C_A OS requer Python 3.9 ou superior.")
    CAOSApp().run()