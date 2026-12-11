"""Tkinter fullscreen terminal for C_A OS."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable, Optional

from .cli import TerminalApp
from .desktop import DesktopShell, configure_mojangles


class TkTerminal:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.mojangles_available = configure_mojangles(self.root)
        self.root.title("C_A OS")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg="black")
        self.root.protocol("WM_DELETE_WINDOW", self._ignore_window_close)
        self.root.bind("<Alt-F4>", self._on_alt_f4)
        self.root.bind_all("<F11>", self._block_fullscreen_toggle)

        self.responses: "queue.Queue[Optional[str]]" = queue.Queue()
        self.access_key_file_responses: "queue.Queue[Optional[str]]" = queue.Queue()
        self.closing = False
        self.backend_done = False
        self.prompt_active = False
        self.prompt_hidden = False
        self.hidden_input = ""
        self.desktop: Optional[DesktopShell] = None
        self.boot_splash: Optional[tk.Frame] = None
        self.boot_image: Optional[tk.PhotoImage] = None
        self.backend = TerminalApp(
            input_fn=self._read_input,
            password_fn=self._read_password,
            output_fn=self._write_output,
            ui_action_fn=self._handle_ui_action,
            access_keys_file_fn=self._choose_access_keys_file,
            # Window-first startup: the desktop opens automatically after
            # login + activation, with no `start os` step.
            desktop_on_login=True,
        )
        self.backend.color_enabled = False

        self.terminal = tk.Text(
            self.root,
            bg="black",
            fg="white",
            insertbackground="white",
            font=("Mojangles v2", 14),
            wrap=tk.WORD,
            borderwidth=0,
            padx=8,
            pady=8,
            undo=False,
        )
        self.terminal.pack(expand=True, fill=tk.BOTH)
        self.terminal.bind("<KeyPress>", self._on_keypress)
        self.terminal.bind("<Button-1>", self._guard_click)

        self._append_output("C_A OS")
        if not self.mojangles_available:
            self._append_output(
                "A fonte Mojangles v2 não está instalada; instala-a no sistema para "
                "a apresentar corretamente."
            )
        self._append_output("Digite help para ver os comandos disponíveis.")

    def run(self) -> None:
        self.root.after(50, self._start_backend)
        self.root.after(150, self._start_update_check)
        self.root.mainloop()

    def _start_update_check(self) -> None:
        worker = threading.Thread(
            target=self.backend.notify_if_update_available,
            daemon=True,
        )
        worker.start()

    def _start_backend(self) -> None:
        worker = threading.Thread(target=self._run_backend, daemon=True)
        worker.start()

    def _run_backend(self) -> None:
        try:
            self.backend.run()
        finally:
            self._schedule_on_ui(self._backend_finished)

    def _backend_finished(self) -> None:
        self.backend_done = True
        self.prompt_active = False
        if self.backend.current_user_id and not self.closing:
            self.root.destroy()
        elif not self.closing:
            self._append_output("Escreva wiki [ID] para ajuda ou off para fechar.")
            self._show_prompt("C_A:local>", hidden=False)

    def _read_input(self, prompt: str) -> str:
        return self._read_prompt(prompt, hidden=False)

    def _read_password(self, prompt: str) -> str:
        return self._read_prompt(prompt, hidden=True)

    def _choose_access_keys_file(self) -> Optional[Path]:
        if self.closing:
            return None
        self._schedule_on_ui(self._show_access_keys_dialog)
        selected_file = self.access_key_file_responses.get()
        return Path(selected_file) if selected_file else None

    def _show_access_keys_dialog(self) -> None:
        selected_file = filedialog.askopenfilename(
            parent=self.root,
            title="Seleciona o ficheiro com os tokens de ativação",
            filetypes=(
                ("Ficheiros de tokens", "*.txt"),
                ("Todos os ficheiros", "*.*"),
            ),
        )
        self.access_key_file_responses.put(selected_file or None)

    def _read_prompt(self, prompt: str, hidden: bool) -> str:
        if self.closing:
            raise EOFError
        self._schedule_on_ui(self._show_prompt, prompt, hidden)
        response = self.responses.get()
        if response is None:
            raise EOFError
        return response

    def _show_prompt(self, prompt: str, hidden: bool) -> None:
        if self.closing:
            return
        display_prompt = ">> " if prompt.startswith("C_A:") else ">> " + prompt
        self.terminal.insert("end-1c", display_prompt)
        self.terminal.mark_set("input_start", "end-1c")
        self.terminal.mark_gravity("input_start", tk.LEFT)
        self.terminal.mark_set("insert", "end-1c")
        self.prompt_hidden = hidden
        self.hidden_input = ""
        self.prompt_active = True
        self.terminal.see("end")
        if self.desktop is None:
            self.terminal.focus_set()

    def _on_keypress(self, event: tk.Event) -> Optional[str]:
        if event.keysym == "Return":
            self._submit_input()
            return "break"
        if not self.prompt_active:
            return "break"

        is_control = isinstance(event.state, int) and bool(event.state & 0x4)
        if is_control and event.keysym.lower() == "v":
            self._paste_input()
            return "break"

        if self.prompt_hidden:
            self.terminal.mark_set("insert", "end-1c")
            if event.keysym == "BackSpace":
                if self.hidden_input:
                    self.hidden_input = self.hidden_input[:-1]
                    self.terminal.delete("end-2c", "end-1c")
            elif event.char and event.char.isprintable() and not is_control:
                self.hidden_input += event.char
                self.terminal.insert("end-1c", "*")
            return "break"

        if self.terminal.compare("insert", "<", "input_start"):
            self.terminal.tag_remove("sel", "1.0", "end")
            self.terminal.mark_set("insert", "end-1c")
        selection = self.terminal.tag_ranges("sel")
        if selection and self.terminal.compare(selection[0], "<", "input_start"):
            self.terminal.tag_remove("sel", "1.0", "end")
            self.terminal.mark_set("insert", "end-1c")
        if event.keysym == "BackSpace" and self.terminal.compare(
            "insert", "<=", "input_start"
        ):
            return "break"
        if event.keysym == "Left" and self.terminal.compare(
            "insert", "<=", "input_start"
        ):
            return "break"
        if event.keysym == "Delete" and self.terminal.compare(
            "insert", ">=", "end-1c"
        ):
            return "break"
        if event.keysym == "Home":
            self.terminal.mark_set("insert", "input_start")
            return "break"
        if event.keysym in {"Up", "Down"}:
            return "break"
        return None

    def _guard_click(self, event: tk.Event) -> Optional[str]:
        if self.prompt_active:
            index = self.terminal.index("@%d,%d" % (event.x, event.y))
            if self.terminal.compare(index, "<", "input_start"):
                self.terminal.mark_set("insert", "end-1c")
                return "break"
        return None

    def _paste_input(self) -> None:
        try:
            pasted = self.root.clipboard_get()
        except tk.TclError:
            messagebox.showwarning(
                "Colar",
                "Não foi possível ler o conteúdo da área de transferência.",
                parent=self.root,
            )
            return
        pasted = pasted.replace("\r", " ").replace("\n", " ")
        if self.prompt_hidden:
            self.terminal.mark_set("insert", "end-1c")
            self.hidden_input += pasted
            self.terminal.insert("end-1c", "*" * len(pasted))
            return
        selection = self.terminal.tag_ranges("sel")
        if selection and self.terminal.compare(selection[0], "<", "input_start"):
            self.terminal.tag_remove("sel", "1.0", "end")
            self.terminal.mark_set("insert", "end-1c")
        elif selection:
            self.terminal.delete(selection[0], selection[1])
        elif self.terminal.compare("insert", "<", "input_start"):
            self.terminal.mark_set("insert", "end-1c")
        self.terminal.insert("insert", pasted)

    def _submit_input(self) -> None:
        if not self.prompt_active or self.closing:
            return
        if self.prompt_hidden:
            value = self.hidden_input
        else:
            value = self.terminal.get("input_start", "end-1c")
        self.terminal.insert("end-1c", "\n")
        self.prompt_active = False
        self.prompt_hidden = False
        self.hidden_input = ""
        if self.backend_done:
            normalized = value.strip().lower()
            if normalized == "off":
                self.closing = True
                self.root.destroy()
            elif normalized == "wiki" or normalized.startswith("wiki "):
                self._append_output(self.backend.engine.execute(value).output)
                self._show_prompt("C_A:local>", hidden=False)
            else:
                self._append_output("Só wiki [ID] e off estão disponíveis.")
                self._show_prompt("C_A:local>", hidden=False)
            return
        self.responses.put(value)
        self.terminal.see("end")

    def _write_output(self, text: str) -> None:
        self._schedule_on_ui(self._append_output, text)

    def _handle_ui_action(self, action: str) -> None:
        if action == "open_desktop":
            self._schedule_on_ui(self._show_boot_splash)
        elif action == "clear_terminal":
            self._schedule_on_ui(self._clear_terminal)

    def _clear_terminal(self) -> None:
        if not self.closing:
            self.terminal.delete("1.0", "end")

    def _show_boot_splash(self) -> None:
        if self.closing or self.desktop is not None:
            return
        self.terminal.pack_forget()
        self.root.title("Cão Atrevido OS — Arranque")
        self.boot_splash = tk.Frame(self.root, bg="#080d18")
        self.boot_splash.pack(fill=tk.BOTH, expand=True)
        try:
            logo_path = self.backend.project_root / "bootlogo.png"
            self.boot_image = tk.PhotoImage(file=str(logo_path)).zoom(3, 3)
            tk.Label(
                self.boot_splash,
                image=self.boot_image,
                bg="#080d18",
            ).pack(expand=True, pady=(0, 18))
        except (OSError, tk.TclError) as error:
            self.boot_image = None
            tk.Label(
                self.boot_splash,
                text="Não foi possível carregar bootlogo.png: " + str(error),
                bg="#080d18",
                fg="white",
                font=("Mojangles v2", 12),
            ).pack(expand=True)
        tk.Label(
            self.boot_splash,
            text="CÃO ATREVIDO OS  |  A iniciar...",
            bg="#080d18",
            fg="#d7e3ff",
            font=("Mojangles v2", 12),
        ).pack(pady=(0, 32))
        self.root.after(1800, self._show_desktop)

    def _show_desktop(self) -> None:
        if self.closing or self.desktop is not None:
            return
        if self.boot_splash is not None:
            self.boot_splash.destroy()
            self.boot_splash = None
        self.boot_image = None
        self.root.title("Cão Atrevido OS")
        self.desktop = DesktopShell(
            self.root,
            self.backend,
            on_terminal=self._return_to_terminal,
            on_shutdown=self._shutdown_from_desktop,
            on_update=self._begin_update_from_desktop,
        )

    def _begin_update_from_desktop(self) -> None:
        if self.closing:
            return
        if not self.backend.start_update_supervisor():
            messagebox.showerror(
                "Atualizar C_A OS",
                "Não foi possível iniciar o gestor de atualização. "
                "Consulta o terminal para ver o erro.",
                parent=self.root,
            )
            return
        self._shutdown_from_desktop()

    def _return_to_terminal(self) -> None:
        if self.desktop is not None:
            self.desktop.destroy()
            self.desktop = None
        self.root.title("C_A OS")
        self.terminal.pack(expand=True, fill=tk.BOTH)
        if self.prompt_active:
            self.terminal.focus_set()

    def _shutdown_from_desktop(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.backend.firebase_logout()
        self.responses.put(None)
        self.root.destroy()

    def _append_output(self, text: str) -> None:
        if self.closing:
            return
        self.terminal.insert("end-1c", text + "\n")
        self.terminal.see("end")

    def _ignore_window_close(self) -> None:
        return

    def _on_alt_f4(self, _event: tk.Event) -> str:
        return "break"

    @staticmethod
    def _block_fullscreen_toggle(_event: tk.Event) -> str:
        return "break"

    def _schedule_on_ui(
        self, callback: Callable[..., None], *args: object
    ) -> None:
        if self.closing:
            return
        try:
            self.root.after(0, callback, *args)
        except tk.TclError:
            if not self.closing:
                raise
