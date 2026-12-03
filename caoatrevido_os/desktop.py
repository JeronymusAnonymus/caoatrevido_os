"""Tkinter desktop shell for Cão Atrevido OS."""

import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path, PurePosixPath
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict, List, Optional, Tuple, cast

from .calculator import evaluate_expression
from .cli import TerminalApp
from .games import GAME_CATALOG, GameState, start_game, submit_game_answer
from .pixlet_go import PixletGoError


class DesktopShell:
    TEXT_FILE_EXTENSIONS = frozenset(
        {".txt", ".py", ".md", ".json", ".html", ".css", ".js", ".toml", ".ini", ".bat", ".sh"}
    )
    BACKGROUND = "#0b1730"
    PANEL = "#142443"
    TASKBAR = "#101b31"
    ACCENT = "#3478f6"
    TEXT = "#f4f7ff"
    MUTED = "#b8c5dd"

    def __init__(
        self,
        root: tk.Tk,
        backend: TerminalApp,
        on_terminal: Callable[[], None],
        on_shutdown: Callable[[], None],
    ) -> None:
        self.root = root
        self.backend = backend
        self.on_terminal = on_terminal
        self.on_shutdown = on_shutdown
        self.workspace: Path = backend.workspace_path.resolve()
        self.file_folder: Path = self.workspace
        self.file_entries: List[Path] = []
        self.app_window: Optional[tk.Frame] = None
        self.game_state: Optional[GameState] = None
        self.settings_path = backend.data_path / "desktop_settings.json"
        self.desktop_settings = self._load_desktop_settings()
        self.wallpaper_image: Optional[object] = None
        self.wallpaper_item: Optional[int] = None
        self.wallpaper_render_job: Optional[str] = None
        self.explorer_icon: Optional[object] = None
        self.explorer_button: Optional[tk.Button] = None
        self.wallpaper_status: Optional[tk.StringVar] = None

        self.frame = tk.Frame(root, bg=self.BACKGROUND)
        self.frame.pack(fill=tk.BOTH, expand=True)

        self.desktop_area = tk.Frame(self.frame, bg=self.BACKGROUND)
        self.desktop_area.pack(fill=tk.BOTH, expand=True)
        self.wallpaper_canvas = tk.Canvas(
            self.desktop_area,
            bg=self.BACKGROUND,
            highlightthickness=0,
            borderwidth=0,
        )
        self.wallpaper_canvas.place(relwidth=1, relheight=1)
        self.wallpaper_canvas.bind("<Configure>", self._center_wallpaper)
        self._restore_wallpaper()
        self._restore_explorer_icon()
        self._build_desktop()
        self._build_taskbar()
        self._build_start_menu()
        self._update_clock()

    def _load_desktop_settings(self) -> Dict[str, str]:
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            self.backend.output_fn("Definições do ambiente de trabalho: " + str(error))
            return {}
        if not isinstance(data, dict):
            self.backend.output_fn("Definições do ambiente de trabalho inválidas; serão repostas.")
            return {}
        data = cast(Dict[str, object], data)
        settings: Dict[str, str] = {}
        for key in ("wallpaper", "explorer_icon"):
            value = data.get(key)
            if isinstance(value, str):
                settings[key] = value
        return settings

    def _save_desktop_settings(self) -> bool:
        temporary_path = self.settings_path.with_suffix(".tmp")
        try:
            self.settings_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.write_text(
                json.dumps(self.desktop_settings, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(temporary_path, self.settings_path)
        except (OSError, TypeError, ValueError) as error:
            messagebox.showerror(
                "Definições",
                "Não foi possível guardar as preferências: " + str(error),
                parent=self.root,
            )
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
            return False
        return True

    def _restore_wallpaper(self) -> None:
        if not self.desktop_settings.get("wallpaper"):
            return
        try:
            self._render_wallpaper()
        except (OSError, tk.TclError, ValueError) as error:
            self.backend.output_fn("Wallpaper guardado indisponível: " + str(error))
            self.desktop_settings.pop("wallpaper", None)

    def _center_wallpaper(self, _event: Optional[tk.Event] = None) -> None:
        if not self.desktop_settings.get("wallpaper"):
            return
        if self.wallpaper_render_job is not None:
            self.root.after_cancel(self.wallpaper_render_job)
        self.wallpaper_render_job = self.root.after_idle(self._render_wallpaper_safely)

    def _render_wallpaper_safely(self) -> None:
        self.wallpaper_render_job = None
        try:
            self._render_wallpaper()
        except (OSError, tk.TclError, ValueError) as error:
            self.backend.output_fn("Wallpaper indisponível: " + str(error))

    def _create_wallpaper_image(
        self,
        path: str,
        width: int,
        height: int,
    ) -> Tuple[object, str, Tuple[int, int]]:
        try:
            from PIL import Image, ImageOps, ImageTk
        except ImportError:
            if Path(path).suffix.lower() in {".jpg", ".jpeg", ".webp", ".tif", ".tiff"}:
                raise tk.TclError(
                    "Este formato de wallpaper requer Pillow. Usa RUN_THIS_FIRST "
                    "ou instala as dependências indicadas em requirements.txt."
                )
            photo = tk.PhotoImage(master=self.root, file=path)
            return photo, tk.CENTER, (width // 2, height // 2)

        with Image.open(path) as source:
            fitted = ImageOps.fit(
                source.convert("RGB"),
                (width, height),
                method=Image.Resampling.LANCZOS,
            )
        return ImageTk.PhotoImage(fitted, master=self.root), tk.NW, (0, 0)

    def _render_wallpaper(self) -> None:
        path = self.desktop_settings.get("wallpaper")
        width = self.wallpaper_canvas.winfo_width()
        height = self.wallpaper_canvas.winfo_height()
        if not path or width < 2 or height < 2:
            return
        image, anchor, position = self._create_wallpaper_image(path, width, height)
        self.wallpaper_image = image
        if self.wallpaper_item is None:
            self.wallpaper_item = self.wallpaper_canvas.create_image(
                position[0],
                position[1],
                image=str(image),
                anchor=anchor,
            )
        else:
            self.wallpaper_canvas.itemconfigure(
                self.wallpaper_item,
                image=str(image),
            )
            self.wallpaper_canvas.coords(
                self.wallpaper_item,
                position[0],
                position[1],
            )

    def _default_explorer_icon_path(self) -> Path:
        return self.backend.project_root / "icons" / "File explorer ca_os icon.png"

    def _load_explorer_icon(self, path: Path) -> object:
        try:
            from PIL import Image, ImageTk
        except ImportError:
            image = tk.PhotoImage(master=self.root, file=str(path))
            maximum_size = 160
            factor = max(
                1,
                (max(image.width(), image.height()) + maximum_size - 1)
                // maximum_size,
            )
            return image.subsample(factor, factor)
        with Image.open(path) as source:
            image = source.convert("RGBA")
            image.thumbnail((160, 120), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(image, master=self.root)

    def _restore_explorer_icon(self) -> None:
        configured_path = self.desktop_settings.get("explorer_icon")
        icon_path = (
            Path(configured_path)
            if configured_path
            else self._default_explorer_icon_path()
        )
        try:
            self.explorer_icon = self._load_explorer_icon(icon_path)
        except (OSError, tk.TclError) as error:
            self.backend.output_fn("Ícone do Explorador indisponível: " + str(error))
            self.desktop_settings.pop("explorer_icon", None)
            if configured_path:
                try:
                    self.explorer_icon = self._load_explorer_icon(
                        self._default_explorer_icon_path()
                    )
                except (OSError, tk.TclError) as default_error:
                    self.backend.output_fn(
                        "Ícone predefinido indisponível: " + str(default_error)
                    )

    def _choose_wallpaper(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Escolher wallpaper",
            filetypes=(
                (
                    "Imagens",
                    "*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff *.ppm *.pgm",
                ),
                ("Todos os ficheiros", "*.*"),
            ),
        )
        if not selected:
            return
        try:
            image, anchor, position = self._create_wallpaper_image(
                selected,
                max(2, self.wallpaper_canvas.winfo_width()),
                max(2, self.wallpaper_canvas.winfo_height()),
            )
        except (OSError, tk.TclError, ValueError) as error:
            messagebox.showerror(
                "Wallpaper",
                "Não foi possível abrir esta imagem.\n" + str(error),
                parent=self.root,
            )
            return
        previous_value = self.desktop_settings.get("wallpaper")
        self.desktop_settings["wallpaper"] = str(Path(selected).resolve())
        if not self._save_desktop_settings():
            if previous_value is None:
                self.desktop_settings.pop("wallpaper", None)
            else:
                self.desktop_settings["wallpaper"] = previous_value
            return
        if self.wallpaper_status is not None:
            self.wallpaper_status.set("Wallpaper: " + Path(selected).name)
        self.wallpaper_image = image
        if self.wallpaper_item is None:
            self.wallpaper_item = self.wallpaper_canvas.create_image(
                position[0],
                position[1],
                image=str(image),
                anchor=anchor,
            )
        else:
            self.wallpaper_canvas.itemconfigure(
                self.wallpaper_item,
                image=str(image),
            )
            self.wallpaper_canvas.coords(
                self.wallpaper_item,
                position[0],
                position[1],
            )

    def _remove_wallpaper(self) -> None:
        previous_value = self.desktop_settings.pop("wallpaper", None)
        if not self._save_desktop_settings():
            if previous_value is not None:
                self.desktop_settings["wallpaper"] = previous_value
            return
        if self.wallpaper_render_job is not None:
            self.root.after_cancel(self.wallpaper_render_job)
            self.wallpaper_render_job = None
        if self.wallpaper_item is not None:
            self.wallpaper_canvas.delete(self.wallpaper_item)
            self.wallpaper_item = None
        self.wallpaper_image = None
        if self.wallpaper_status is not None:
            self.wallpaper_status.set("Wallpaper predefinido.")

    def _choose_explorer_icon(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Escolher ícone do Explorador",
            filetypes=(("Imagens PNG, JPEG ou GIF", "*.png *.jpg *.jpeg *.gif"),),
        )
        if not selected:
            return
        try:
            icon = self._load_explorer_icon(Path(selected))
        except (OSError, tk.TclError) as error:
            messagebox.showerror(
                "Ícone",
                "Não foi possível abrir o ícone PNG/GIF.\n" + str(error),
                parent=self.root,
            )
            return
        previous_value = self.desktop_settings.get("explorer_icon")
        self.desktop_settings["explorer_icon"] = str(Path(selected).resolve())
        if not self._save_desktop_settings():
            if previous_value is None:
                self.desktop_settings.pop("explorer_icon", None)
            else:
                self.desktop_settings["explorer_icon"] = previous_value
            return
        self.explorer_icon = icon
        if self.explorer_button is not None:
            self.explorer_button.configure(image=str(icon))
        if self.wallpaper_status is not None:
            self.wallpaper_status.set("Ícone do Explorador: " + Path(selected).name)

    def _reset_explorer_icon(self) -> None:
        previous_value = self.desktop_settings.pop("explorer_icon", None)
        if not self._save_desktop_settings():
            if previous_value is not None:
                self.desktop_settings["explorer_icon"] = previous_value
            return
        self.explorer_icon = None
        self._restore_explorer_icon()
        if self.explorer_button is not None:
            self.explorer_button.configure(
                image=str(self.explorer_icon) if self.explorer_icon else "",
            )
        if self.wallpaper_status is not None:
            self.wallpaper_status.set("Ícone predefinido do Explorador.")

    def _run_external_program(self) -> None:
        if sys.platform != "win32":
            messagebox.showinfo(
                "Executar programa",
                "A escolha de aplicações externas só está disponível no Windows.",
                parent=self.root,
            )
            return
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Escolher aplicação Windows",
            filetypes=(("Aplicações Windows", "*.exe"),),
        )
        if not selected:
            return
        program = Path(selected)
        if program.suffix.lower() != ".exe" or not program.is_file():
            messagebox.showerror(
                "Executar programa",
                "Escolhe um ficheiro .exe existente.",
                parent=self.root,
            )
            return
        try:
            subprocess.Popen(
                [str(program.resolve())],
                cwd=str(program.resolve().parent),
                shell=False,
            )
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Executar programa",
                "Não foi possível iniciar a aplicação: " + str(error),
                parent=self.root,
            )

    def _open_pixlet_go(self) -> None:
        self._close_start_menu()
        self.backend.output_fn("A iniciar Pixlet-Go...")
        worker = threading.Thread(target=self._launch_pixlet_go, daemon=True)
        worker.start()

    def _launch_pixlet_go(self) -> None:
        try:
            self.backend.open_pixlet_go()
        except PixletGoError as error:
            self.root.after(0, self._show_pixlet_go_error, str(error))

    def _show_pixlet_go_error(self, error: str) -> None:
        if self.root.winfo_exists():
            messagebox.showerror(
                "Pixlet-Go",
                "Não foi possível abrir o browser:\n" + error,
                parent=self.root,
            )

    def destroy(self) -> None:
        self.frame.destroy()

    def _build_desktop(self) -> None:
        icons = tk.Frame(self.desktop_area, bg=self.BACKGROUND)
        icons.pack(side=tk.LEFT, anchor="nw", padx=18, pady=20)
        for label, command in (
            ("Este PC\nFicheiros", self._open_files),
            ("Notas\nbbEditor", self._open_notes),
            ("Pixlet-Go\nBrowser", self._open_pixlet_go),
            ("CodePode\nEditor", self._open_codepode),
            ("Calculadora\nCientífica", self._open_calculator),
            ("Jogos\nOffline", self._open_games),
            ("Terminal\nC_A OS", self.on_terminal),
            ("Definições\nSistema", self._open_settings),
        ):
            button = tk.Button(
                icons,
                text=label,
                command=command,
                width=13,
                height=4,
                bg=self.PANEL,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                justify=tk.CENTER,
                wraplength=100,
                font=("Segoe UI", 10),
            )
            if label == "Este PC\nFicheiros" and self.explorer_icon is not None:
                button.configure(
                    image=str(self.explorer_icon),
                    compound=tk.TOP,
                    width=0,
                    height=0,
                    padx=8,
                    pady=8,
                    wraplength=180,
                )
            if label == "Este PC\nFicheiros":
                self.explorer_button = button
            button.pack(anchor="nw", pady=5)

        welcome = tk.Frame(self.desktop_area, bg=self.BACKGROUND)
        welcome.pack(expand=True)
        tk.Label(
            welcome,
            text="CÃO ATREVIDO",
            bg=self.BACKGROUND,
            fg=self.TEXT,
            font=("Segoe UI", 28, "bold"),
        ).pack()
        tk.Label(
            welcome,
            text="OS",
            bg=self.BACKGROUND,
            fg=self.ACCENT,
            font=("Segoe UI", 42, "bold"),
        ).pack()
        tk.Label(
            welcome,
            text="Abre uma aplicação no ambiente de trabalho ou no menu Iniciar.",
            bg=self.BACKGROUND,
            fg=self.MUTED,
            font=("Segoe UI", 11),
        ).pack(pady=(8, 0))

    def _build_taskbar(self) -> None:
        taskbar = tk.Frame(self.frame, bg=self.TASKBAR, height=48)
        taskbar.pack(side=tk.BOTTOM, fill=tk.X)
        taskbar.pack_propagate(False)
        tk.Button(
            taskbar,
            text="Iniciar",
            command=self._toggle_start_menu,
            bg=self.ACCENT,
            fg=self.TEXT,
            activebackground="#4a89ff",
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            padx=14,
            font=("Segoe UI", 10, "bold"),
        ).pack(side=tk.LEFT, padx=(10, 5), pady=7)
        tk.Button(
            taskbar,
            text="Terminal",
            command=self.on_terminal,
            bg=self.TASKBAR,
            fg=self.TEXT,
            activebackground=self.PANEL,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            padx=12,
            font=("Segoe UI", 10),
        ).pack(side=tk.LEFT, padx=4, pady=7)

        client = self.backend.firebase_client
        if client is not None and client.is_authenticated:
            identity = self.backend.current_user_email or "Firebase ligado"
        else:
            identity = "Modo offline"
        tk.Label(
            taskbar,
            text=identity,
            bg=self.TASKBAR,
            fg=self.MUTED,
            font=("Segoe UI", 9),
        ).pack(side=tk.RIGHT, padx=14)
        self.clock_label = tk.Label(
            taskbar,
            text="",
            bg=self.TASKBAR,
            fg=self.TEXT,
            font=("Segoe UI", 9),
            justify=tk.RIGHT,
        )
        self.clock_label.pack(side=tk.RIGHT, padx=14)

    def _build_start_menu(self) -> None:
        self.start_menu = tk.Frame(
            self.frame,
            bg=self.PANEL,
            highlightbackground="#304466",
            highlightthickness=1,
        )
        tk.Label(
            self.start_menu,
            text="Cão Atrevido OS",
            bg=self.PANEL,
            fg=self.TEXT,
            anchor="w",
            font=("Segoe UI", 13, "bold"),
        ).pack(fill=tk.X, padx=14, pady=(12, 8))
        for label, command in (
            ("Ficheiros", self._open_files),
            ("Notas", self._open_notes),
            ("Pixlet-Go Browser", self._open_pixlet_go),
            ("CodePode", self._open_codepode),
            ("Calculadora", self._open_calculator),
            ("Jogos offline", self._open_games),
            ("Definições", self._open_settings),
            ("Terminal C_A OS", self.on_terminal),
            ("Executar programa...", self._run_external_program),
        ):
            tk.Button(
                self.start_menu,
                text=label,
                command=command,
                bg=self.PANEL,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                anchor="w",
                padx=14,
                font=("Segoe UI", 10),
            ).pack(fill=tk.X, padx=6, pady=2)
        tk.Button(
            self.start_menu,
            text="Desligar",
            command=self.on_shutdown,
            bg=self.PANEL,
            fg=self.TEXT,
            activebackground="#9e2938",
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            anchor="w",
            padx=14,
            font=("Segoe UI", 10),
        ).pack(fill=tk.X, padx=6, pady=(8, 10))

    def _toggle_start_menu(self) -> None:
        if self.start_menu.winfo_ismapped():
            self.start_menu.place_forget()
        else:
            self.start_menu.place(
                relx=0,
                rely=1,
                x=10,
                y=-54,
                width=230,
                height=390,
                anchor="sw",
            )
            self.start_menu.lift()

    def _update_clock(self) -> None:
        if not self.frame.winfo_exists():
            return
        self.clock_label.configure(text=datetime.now().strftime("%H:%M\n%d/%m/%Y"))
        self.root.after(1000, self._update_clock)

    def _close_start_menu(self) -> None:
        self.start_menu.place_forget()

    def _close_app(self) -> None:
        self._close_start_menu()
        if self.app_window is not None:
            self.app_window.destroy()
            self.app_window = None

    def _show_app(self, title: str) -> tk.Frame:
        self._close_app()
        self.app_window = tk.Frame(
            self.desktop_area,
            bg=self.PANEL,
            highlightbackground="#526686",
            highlightthickness=1,
        )
        self.app_window.place(
            relx=0.12, rely=0.08, relwidth=0.76, relheight=0.82
        )
        titlebar = tk.Frame(self.app_window, bg=self.TASKBAR, height=42)
        titlebar.pack(fill=tk.X)
        titlebar.pack_propagate(False)
        tk.Label(
            titlebar,
            text=title,
            bg=self.TASKBAR,
            fg=self.TEXT,
            anchor="w",
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT, fill=tk.Y, padx=12)
        tk.Button(
            titlebar,
            text="Fechar",
            command=self._close_app,
            bg=self.TASKBAR,
            fg=self.TEXT,
            activebackground="#9e2938",
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            padx=12,
        ).pack(side=tk.RIGHT, fill=tk.Y)
        return tk.Frame(self.app_window, bg=self.PANEL, padx=14, pady=12)

    def _open_files(self) -> None:
        self._close_start_menu()
        body = self._show_app("Explorador de ficheiros")
        body.pack(fill=tk.BOTH, expand=True)
        toolbar = tk.Frame(body, bg=self.PANEL)
        toolbar.pack(fill=tk.X)
        self.file_path_label: tk.Label = tk.Label(
            toolbar,
            text="",
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        )
        self.file_path_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(
            toolbar,
            text="Subir",
            command=self._go_up,
            bg=self.TASKBAR,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=12,
        ).pack(side=tk.RIGHT, padx=4)
        tk.Button(
            toolbar,
            text="Abrir",
            command=self._open_selected_file,
            bg=self.TASKBAR,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=12,
        ).pack(side=tk.RIGHT, padx=4)
        self.file_list: tk.Listbox = tk.Listbox(
            body,
            bg="#0d1930",
            fg=self.TEXT,
            selectbackground=self.ACCENT,
            relief=tk.FLAT,
            font=("Segoe UI", 11),
        )
        self.file_list.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        self.file_list.bind("<Double-Button-1>", self._open_selected_file)
        self._refresh_files()

    def _refresh_files(self) -> None:
        folder = self.file_folder.resolve()
        if folder != self.workspace and self.workspace not in folder.parents:
            self.file_folder = self.workspace
        else:
            self.file_folder = folder
        self.file_path_label.configure(
            text=str(self.file_folder.relative_to(self.workspace) or ".")
        )
        self.file_list.delete(0, tk.END)
        self.file_entries = []
        try:
            entries = sorted(
                self.file_folder.iterdir(),
                key=lambda entry: (not entry.is_dir(), entry.name.lower()),
            )
        except OSError as error:
            self.file_path_label.configure(text="Não foi possível ler a pasta: " + str(error))
            return
        for entry in entries:
            try:
                resolved = entry.resolve()
                if self.workspace not in resolved.parents:
                    continue
                if entry.is_dir():
                    label = "[Pasta] " + entry.name
                elif entry.is_file() and entry.suffix.lower() in self.TEXT_FILE_EXTENSIONS:
                    label = "[Texto] " + entry.name
                else:
                    continue
            except OSError:
                continue
            self.file_entries.append(entry)
            self.file_list.insert(tk.END, label)

    def _go_up(self) -> None:
        if self.file_folder != self.workspace:
            self.file_folder = self.file_folder.parent
        self._refresh_files()

    def _open_selected_file(self, _event: Optional[tk.Event] = None) -> None:
        selection = cast(Tuple[int, ...], self.file_list.curselection())
        if not selection:
            return
        target = self.file_entries[selection[0]]
        if target.is_dir():
            self.file_folder = target
            self._refresh_files()
        elif target.suffix.lower() == ".txt":
            self._open_notes(target)
        else:
            self._open_codepode()
            self._open_code_file(target)

    def _open_notes(self, path: Optional[Path] = None) -> None:
        self._close_start_menu()
        body = self._show_app("Notas")
        body.pack(fill=tk.BOTH, expand=True)
        relative_name = "nota.txt"
        content = ""
        self.note_status = tk.StringVar(value="As alterações são guardadas localmente.")
        if path is not None:
            try:
                resolved = path.resolve()
                if self.workspace not in resolved.parents or resolved.suffix.lower() != ".txt":
                    raise ValueError("Só é possível editar ficheiros .txt da workspace.")
                relative_name = resolved.relative_to(self.workspace).as_posix()
                content = resolved.read_text(encoding="utf-8")
            except (OSError, UnicodeError, ValueError) as error:
                self.note_status.set("Não foi possível abrir o ficheiro: " + str(error))
        self.note_name = tk.StringVar(value=relative_name)
        tk.Label(
            body,
            text="Ficheiro .txt dentro da workspace:",
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X)
        tk.Entry(
            body,
            textvariable=self.note_name,
            bg="#0d1930",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
        ).pack(fill=tk.X, pady=(4, 8), ipady=5)
        self.note_editor = tk.Text(
            body,
            bg="#0d1930",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            wrap=tk.WORD,
            relief=tk.FLAT,
            font=("Consolas", 11),
        )
        self.note_editor.pack(fill=tk.BOTH, expand=True)
        self.note_editor.insert("1.0", content)
        footer = tk.Frame(body, bg=self.PANEL)
        footer.pack(fill=tk.X, pady=(8, 0))
        tk.Label(
            footer,
            textvariable=self.note_status,
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(
            footer,
            text="Guardar",
            command=self._save_note,
            bg=self.ACCENT,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=16,
        ).pack(side=tk.RIGHT)

    def _save_note(self) -> None:
        name = self.note_name.get().strip().replace("\\", "/")
        relative = PurePosixPath(name)
        if (
            not name
            or relative.is_absolute()
            or ".." in relative.parts
            or any(":" in part for part in relative.parts)
            or relative.suffix.lower() != ".txt"
        ):
            self.note_status.set("Usa um caminho .txt relativo dentro da workspace.")
            return
        target = (self.workspace / Path(*relative.parts)).resolve()
        if self.workspace not in target.parents:
            self.note_status.set("O ficheiro tem de ficar dentro da workspace.")
            return
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(self.note_editor.get("1.0", "end-1c"), encoding="utf-8")
        except (OSError, UnicodeError) as error:
            self.note_status.set("Falha ao guardar: " + str(error))
            return
        self.note_status.set("Guardado localmente em " + relative.as_posix())

    def _open_calculator(self) -> None:
        self._close_start_menu()
        body = self._show_app("Calculadora científica")
        body.pack(fill=tk.BOTH, expand=True)
        display = tk.Entry(
            body,
            bg="#0d1930",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            justify=tk.RIGHT,
            relief=tk.FLAT,
            font=("Consolas", 20),
        )
        display.pack(fill=tk.X, ipady=10, pady=(0, 8))
        history = tk.Listbox(
            body,
            height=4,
            bg="#0d1930",
            fg=self.MUTED,
            relief=tk.FLAT,
            font=("Consolas", 10),
        )
        history.pack(fill=tk.X, pady=(0, 8))
        status = tk.StringVar(value="Expressões matemáticas seguras; sem execução de código.")
        tk.Label(
            body,
            textvariable=status,
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 5))

        def append(value: str) -> None:
            display.insert(tk.END, value)
            display.focus_set()

        def calculate(_event: Optional[tk.Event] = None) -> str:
            expression = display.get().strip()
            try:
                result = evaluate_expression(expression)
            except (ArithmeticError, TypeError, ValueError) as error:
                status.set("Erro: " + str(error))
                return "break"
            history.insert(0, expression + " = " + str(result))
            display.delete(0, tk.END)
            display.insert(0, str(result))
            status.set("Calculado.")
            return "break"

        buttons = (
            ("7", "8", "9", "/", "sqrt("),
            ("4", "5", "6", "*", "pi"),
            ("1", "2", "3", "-", "e"),
            ("0", ".", "(", ")", "+"),
            ("sin(", "cos(", "tan(", "asin(", "acos("),
            ("atan(", "log(", "ln(", "exp(", "sqrt("),
            ("abs(", "round(", "pow(", "deg(", "rad("),
            ("^", "C", "=", "Fechar", ""),
        )
        for row_values in buttons:
            row = tk.Frame(body, bg=self.PANEL)
            row.pack(fill=tk.X, pady=2)
            for value in row_values:
                if not value:
                    continue
                if value == "=":
                    command = calculate
                elif value == "C":
                    command = lambda: display.delete(0, tk.END)
                elif value == "Fechar":
                    command = self._close_app
                else:
                    command = lambda item=value: append(item)
                tk.Button(
                    row,
                    text=value,
                    command=command,
                    bg=self.TASKBAR,
                    fg=self.TEXT,
                    activebackground=self.ACCENT,
                    activeforeground=self.TEXT,
                    relief=tk.FLAT,
                    font=("Segoe UI", 10),
                ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        display.bind("<Return>", calculate)
        display.focus_set()

    def _open_games(self) -> None:
        self._close_start_menu()
        body = self._show_app("Jogos")
        body.pack(fill=tk.BOTH, expand=True)
        selector = tk.Frame(body, bg=self.PANEL)
        selector.pack(fill=tk.X, pady=(0, 12))
        tk.Label(
            selector,
            text="Jogos offline",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w", pady=(0, 8))
        for game in GAME_CATALOG:
            tk.Button(
                selector,
                text=game.title + " — " + game.description,
                command=lambda slug=game.slug: self._start_desktop_game(slug),
                bg=self.TASKBAR,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                anchor="w",
                padx=10,
                pady=8,
            ).pack(fill=tk.X, pady=2)
        tk.Label(
            selector,
            text="O modo multijogador online ainda não está implementado.",
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X, pady=(8, 0))

        self.game_prompt = tk.StringVar(value="Escolhe um jogo.")
        tk.Label(
            body,
            textvariable=self.game_prompt,
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 13),
        ).pack(anchor="w", pady=6)
        self.game_entry = tk.Entry(
            body,
            bg="#0d1930",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            font=("Consolas", 14),
        )
        self.game_entry.pack(fill=tk.X, pady=6)
        self.game_entry.bind("<Return>", self._submit_desktop_game)
        self.game_status = tk.StringVar(value="")
        tk.Label(
            body,
            textvariable=self.game_status,
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X, pady=5)
        self.game_submit = tk.Button(
            body,
            text="Responder",
            command=self._submit_desktop_game,
            bg=self.ACCENT,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=16,
        )
        self.game_submit.pack(anchor="e", pady=5)

    def _start_desktop_game(self, slug: str) -> None:
        self.game_state = start_game(slug)
        self.game_entry.configure(state=tk.NORMAL)
        self.game_entry.delete(0, tk.END)
        self.game_status.set("")
        self.game_prompt.set(
            "Escolhe um número entre 1 e 20."
            if slug == "guess"
            else str(self.game_state.left) + " + " + str(self.game_state.right) + " = ?"
        )
        self.game_submit.configure(text="Responder", command=self._submit_desktop_game)
        self.game_entry.focus_set()

    def _submit_desktop_game(
        self, _event: Optional[tk.Event] = None
    ) -> str:
        if self.game_state is None:
            self.game_status.set("Escolhe primeiro um jogo.")
            return "break"
        message, finished = submit_game_answer(
            self.game_state, self.game_entry.get()
        )
        self.game_status.set(message)
        self.game_entry.delete(0, tk.END)
        if self.game_state.slug == "math" and not finished:
            self.game_prompt.set(
                str(self.game_state.left) + " + " + str(self.game_state.right) + " = ?"
            )
        if finished:
            self.game_entry.configure(state=tk.DISABLED)
            completed_slug = self.game_state.slug
            self.game_submit.configure(
                text="Jogar outra vez",
                command=lambda: self._start_desktop_game(completed_slug),
            )
        return "break"

    def _open_codepode(self) -> None:
        self._close_start_menu()
        body = self._show_app("CodePode")
        body.pack(fill=tk.BOTH, expand=True)
        self.code_tabs: Dict[str, Tuple[Optional[Path], tk.Text]] = {}
        self.code_file_entries: List[Path] = []

        toolbar = tk.Frame(body, bg=self.PANEL)
        toolbar.pack(fill=tk.X)
        self.code_path = tk.StringVar(value="novo.py")
        tk.Entry(
            toolbar,
            textvariable=self.code_path,
            bg="#0d1930",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        for label, command in (
            ("Novo", self._new_code_tab),
            ("Guardar", self._save_code_tab),
            ("Fechar separador", self._close_code_tab),
        ):
            tk.Button(
                toolbar,
                text=label,
                command=command,
                bg=self.TASKBAR,
                fg=self.TEXT,
                relief=tk.FLAT,
                padx=8,
            ).pack(side=tk.LEFT, padx=3)

        content = tk.Frame(body, bg=self.PANEL)
        content.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self.code_file_list: tk.Listbox = tk.Listbox(
            content,
            width=28,
            bg="#0d1930",
            fg=self.TEXT,
            selectbackground=self.ACCENT,
            relief=tk.FLAT,
            font=("Consolas", 9),
        )
        self.code_file_list.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        self.code_file_list.bind("<Double-Button-1>", self._open_selected_code_file)
        self.code_notebook: ttk.Notebook = ttk.Notebook(content)
        self.code_notebook.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.code_notebook.bind("<<NotebookTabChanged>>", self._sync_code_path)
        self.code_status = tk.StringVar(
            value="CodePode edita ficheiros de texto da workspace; não executa código."
        )
        tk.Label(
            body,
            textvariable=self.code_status,
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X, pady=(6, 0))
        self._refresh_code_files()
        self._new_code_tab()

    def _refresh_code_files(self) -> None:
        self.code_file_list.delete(0, tk.END)
        self.code_file_entries = []
        try:
            for path in sorted(self.workspace.rglob("*"), key=lambda item: item.as_posix().lower()):
                if len(self.code_file_entries) >= 300:
                    break
                if not path.is_file() or path.suffix.lower() not in self.TEXT_FILE_EXTENSIONS:
                    continue
                resolved = path.resolve()
                if self.workspace not in resolved.parents or resolved.stat().st_size > 1024 * 1024:
                    continue
                self.code_file_entries.append(resolved)
                self.code_file_list.insert(
                    tk.END, resolved.relative_to(self.workspace).as_posix()
                )
        except OSError as error:
            self.code_status.set("Não foi possível listar ficheiros: " + str(error))

    def _open_selected_code_file(self, _event: Optional[tk.Event] = None) -> None:
        selection = cast(Tuple[int, ...], self.code_file_list.curselection())
        if selection:
            self._open_code_file(self.code_file_entries[selection[0]])

    def _open_code_file(self, path: Path) -> None:
        resolved = path.resolve()
        if self.workspace not in resolved.parents:
            self.code_status.set("O ficheiro tem de estar dentro da workspace.")
            return
        for tab_id, (tab_path, _text) in self.code_tabs.items():
            if tab_path == resolved:
                self.code_notebook.select(tab_id)
                return
        try:
            if resolved.stat().st_size > 1024 * 1024:
                self.code_status.set("O ficheiro excede o limite de 1 MiB.")
                return
            content = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            self.code_status.set("Não foi possível abrir o ficheiro: " + str(error))
            return
        self._add_code_tab(resolved, content)

    def _new_code_tab(self) -> None:
        self._add_code_tab(None, "")

    def _add_code_tab(self, path: Optional[Path], content: str) -> None:
        frame = tk.Frame(self.code_notebook, bg="#0d1930")
        text = tk.Text(
            frame,
            bg="#0d1930",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            wrap=tk.NONE,
            relief=tk.FLAT,
            font=("Consolas", 11),
        )
        text.pack(fill=tk.BOTH, expand=True)
        text.insert("1.0", content)
        tab_id = str(frame)
        self.code_tabs[tab_id] = (path, text)
        title = path.name if path is not None else "novo.py"
        self.code_notebook.add(frame, text=title)
        self.code_notebook.select(frame)
        self.code_path.set(
            path.relative_to(self.workspace).as_posix() if path is not None else title
        )
        text.focus_set()

    def _sync_code_path(self, _event: Optional[tk.Event] = None) -> None:
        tab_id = str(self.code_notebook.select())
        tab = self.code_tabs.get(tab_id)
        if tab is not None:
            path, _text = tab
            text = str(self.code_notebook.tab(tab_id, "text"))
            self.code_path.set(
                path.relative_to(self.workspace).as_posix()
                if path is not None
                else str(text)
            )

    def _save_code_tab(self) -> None:
        tab_id = str(self.code_notebook.select())
        tab = self.code_tabs.get(tab_id)
        if tab is None:
            return
        _old_path, text = tab
        name = self.code_path.get().strip().replace("\\", "/")
        relative = PurePosixPath(name)
        if (
            not name
            or relative.is_absolute()
            or ".." in relative.parts
            or any(":" in part for part in relative.parts)
            or relative.suffix.lower() not in self.TEXT_FILE_EXTENSIONS
        ):
            self.code_status.set("Usa um caminho relativo e uma extensão de texto suportada.")
            return
        target = (self.workspace / Path(*relative.parts)).resolve()
        if self.workspace not in target.parents:
            self.code_status.set("O ficheiro tem de ficar dentro da workspace.")
            return
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text.get("1.0", "end-1c"), encoding="utf-8")
        except (OSError, UnicodeError) as error:
            self.code_status.set("Falha ao guardar: " + str(error))
            return
        self.code_tabs[tab_id] = (target, text)
        self.code_notebook.tab(tab_id, text=target.name)
        self.code_path.set(target.relative_to(self.workspace).as_posix())
        self.code_status.set("Guardado em " + self.code_path.get())
        self._refresh_code_files()

    def _close_code_tab(self) -> None:
        tab_id = str(self.code_notebook.select())
        if not tab_id:
            return
        self.code_notebook.forget(tab_id)
        self.code_tabs.pop(tab_id, None)

    def _open_settings(self) -> None:
        self._close_start_menu()
        body = self._show_app("Definições")
        body.pack(fill=tk.BOTH, expand=True)
        client = self.backend.firebase_client
        connected = client is not None and client.is_authenticated
        account = self.backend.current_user_email or self.backend.current_user_id or "local"
        rows = (
            ("Sistema", "Cão Atrevido OS"),
            ("Utilizador", account),
            ("Firebase", "Ligado" if connected else "Modo offline"),
            ("Ficheiros", str(self.workspace)),
            ("Sincronização", "Usa implode true no terminal para enviar um snapshot."),
        )
        for label, value in rows:
            row = tk.Frame(body, bg=self.PANEL)
            row.pack(fill=tk.X, pady=8)
            tk.Label(
                row,
                text=label,
                bg=self.PANEL,
                fg=self.MUTED,
                width=16,
                anchor="w",
                font=("Segoe UI", 10, "bold"),
            ).pack(side=tk.LEFT)
            tk.Label(
                row,
                text=value,
                bg=self.PANEL,
                fg=self.TEXT,
                anchor="w",
                justify=tk.LEFT,
                wraplength=520,
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            body,
            text="Personalização",
            bg=self.PANEL,
            fg=self.TEXT,
            anchor="w",
            font=("Segoe UI", 12, "bold"),
        ).pack(fill=tk.X, pady=(16, 5))
        wallpaper_path = self.desktop_settings.get("wallpaper")
        explorer_path = self.desktop_settings.get("explorer_icon")
        current_customization: List[str] = []
        if wallpaper_path:
            current_customization.append("Wallpaper: " + Path(wallpaper_path).name)
        if explorer_path:
            current_customization.append("Ícone do Explorador: " + Path(explorer_path).name)
        self.wallpaper_status = tk.StringVar(
            value=" | ".join(current_customization) or "A usar o visual predefinido."
        )
        tk.Label(
            body,
            textvariable=self.wallpaper_status,
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
            wraplength=520,
        ).pack(fill=tk.X, pady=(0, 8))
        customize = tk.Frame(body, bg=self.PANEL)
        customize.pack(fill=tk.X)
        for label, command in (
            ("Escolher wallpaper", self._choose_wallpaper),
            ("Remover wallpaper", self._remove_wallpaper),
            ("Mudar ícone Explorer", self._choose_explorer_icon),
            ("Repor ícone", self._reset_explorer_icon),
        ):
            tk.Button(
                customize,
                text=label,
                command=command,
                bg=self.TASKBAR,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                padx=8,
                pady=6,
            ).pack(side=tk.LEFT, padx=(0, 6), pady=2)
