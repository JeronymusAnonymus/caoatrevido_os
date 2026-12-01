"""Tkinter window for the C_A OS interactive terminal."""

import queue
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext
from typing import Callable, Optional

from .cli import TerminalApp


class TkTerminal:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("C_A OS")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg="black")
        self.root.protocol("WM_DELETE_WINDOW", self._request_exit)
        self.root.bind("<Alt-F4>", self._on_alt_f4)
        self.root.bind_all("<F11>", self._block_fullscreen_toggle)

        self.responses: "queue.Queue[Optional[str]]" = queue.Queue()
        self.closing = False
        self.prompt_active = False
        self.prompt_hidden = False
        self.backend = TerminalApp(
            input_fn=self._read_input,
            password_fn=self._read_password,
            output_fn=self._write_output,
        )
        self.backend.color_enabled = False

        header = tk.Frame(self.root, bg="black", padx=12, pady=8)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="C_A OS  |  DOS MODE",
            bg="black",
            fg="#00ff00",
            font=("Consolas", 11),
        ).pack(side=tk.LEFT)
        tk.Label(
            header,
            text="F11 bloqueado",
            bg="black",
            fg="#808080",
            font=("Consolas", 10),
        ).pack(side=tk.LEFT, padx=12)
        tk.Button(
            header,
            text="Sair",
            command=self._request_exit,
            bg="black",
            fg="#c0c0c0",
            activebackground="black",
            activeforeground="white",
            relief=tk.FLAT,
            font=("Consolas", 10),
        ).pack(side=tk.RIGHT)

        self.output = scrolledtext.ScrolledText(
            self.root,
            bg="black",
            fg="#c0c0c0",
            insertbackground="#c0c0c0",
            font=("Consolas", 12),
            wrap=tk.WORD,
            state=tk.DISABLED,
            borderwidth=0,
            padx=12,
            pady=8,
        )
        self.output.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        prompt_frame = tk.Frame(self.root, bg="black", padx=12, pady=8)
        prompt_frame.pack(fill=tk.X, padx=4, pady=(0, 8))
        self.prompt_label = tk.Label(
            prompt_frame,
            text="A iniciar…",
            bg="black",
            fg="#00ff00",
            font=("Consolas", 12),
            anchor=tk.W,
        )
        self.prompt_label.pack(side=tk.LEFT)
        self.entry = tk.Entry(
            prompt_frame,
            bg="black",
            fg="#c0c0c0",
            insertbackground="#c0c0c0",
            font=("Consolas", 12),
            relief=tk.FLAT,
            state=tk.DISABLED,
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 8))
        self.entry.bind("<Return>", self._submit_input)
        tk.Button(
            prompt_frame,
            text="Enter",
            command=self._submit_input,
            bg="black",
            fg="#c0c0c0",
            activebackground="black",
            activeforeground="white",
            relief=tk.FLAT,
            font=("Consolas", 10),
        ).pack(side=tk.RIGHT)

        self._append_output("C_A OS DOS shell. Type help for available commands.")

    def run(self) -> None:
        self.root.after(50, self._start_backend)
        self.root.mainloop()

    def _start_backend(self) -> None:
        worker = threading.Thread(target=self._run_backend, daemon=True)
        worker.start()

    def _run_backend(self) -> None:
        try:
            self.backend.run()
        finally:
            self._schedule_on_ui(self._backend_finished)

    def _backend_finished(self) -> None:
        self.prompt_active = False
        self.entry.configure(state=tk.DISABLED, show="")
        self.prompt_label.configure(text="Sessão terminada.")
        if self.backend.current_user_id and not self.closing:
            self.root.destroy()

    def _read_input(self, prompt: str) -> str:
        return self._read_prompt(prompt, hidden=False)

    def _read_password(self, prompt: str) -> str:
        return self._read_prompt(prompt, hidden=True)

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
        if prompt.startswith("C_A:"):
            prompt = "C_A:\\>"
        self.prompt_label.configure(text=prompt)
        self.entry.configure(state=tk.NORMAL, show="*" if hidden else "")
        self.entry.delete(0, tk.END)
        self.prompt_hidden = hidden
        self.prompt_active = True
        self.entry.focus_set()

    def _submit_input(self, _event: Optional[tk.Event] = None) -> str:
        if not self.prompt_active or self.closing:
            return "break"
        value = self.entry.get()
        if not self.prompt_hidden:
            self._append_output(self.prompt_label.cget("text") + value)
        self.entry.delete(0, tk.END)
        self.entry.configure(state=tk.DISABLED, show="")
        self.prompt_active = False
        self.responses.put(value)
        return "break"

    def _write_output(self, text: str) -> None:
        self._schedule_on_ui(self._append_output, text)

    def _append_output(self, text: str) -> None:
        if self.closing:
            return
        self.output.configure(state=tk.NORMAL)
        self.output.insert(tk.END, text + "\n")
        self.output.see(tk.END)
        self.output.configure(state=tk.DISABLED)

    def _request_exit(self) -> None:
        if self.closing:
            return
        if messagebox.askyesno(
            "Sair do C_A OS",
            "Queres fechar a aplicação?",
            parent=self.root,
        ):
            self.closing = True
            self.responses.put(None)
            self.root.destroy()

    def _on_alt_f4(self, _event: tk.Event) -> str:
        self._request_exit()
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
