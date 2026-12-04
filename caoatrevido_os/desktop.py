"""Tkinter desktop shell for Cão Atrevido OS."""

import calendar
import json
import os
import platform
import random
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import time
import webbrowser
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import Callable, Dict, List, Optional, Tuple, cast

from .calculator import evaluate_expression
from .app_store import (
    STORE_APP_BY_ID,
    STORE_CATALOG,
    AppStoreError,
    InstalledApp,
    StoreApp,
)
from .app_publisher import AppPublisherError, load_app_package, publish_app_package
from .cli import TerminalApp
from .games import GAME_CATALOG, GameState, start_game, submit_game_answer
from .file_formats import (
    CAOFIDENCIAL_EXTENSION,
    CAONOTE_EXTENSION,
    CAOURL_EXTENSION,
    MAX_CONFIDENTIAL_FILE_BYTES,
    ConfidentialFileError,
    decrypt_confidential_text,
    encrypt_confidential_text,
    parse_caourl,
)
from .pixlet_go import PixletGoError


MOJANGLES_FONT = "Mojangles v2"


def configure_mojangles(root: tk.Misc) -> bool:
    for name in (
        "TkDefaultFont",
        "TkTextFont",
        "TkFixedFont",
        "TkMenuFont",
        "TkHeadingFont",
        "TkCaptionFont",
        "TkSmallCaptionFont",
        "TkIconFont",
        "TkTooltipFont",
    ):
        try:
            tkfont.nametofont(name, root=root).configure(family=MOJANGLES_FONT)
        except tk.TclError:
            continue
    ttk.Style(root).configure(".", font=(MOJANGLES_FONT, 10))
    try:
        return MOJANGLES_FONT.casefold() in {
            family.casefold() for family in tkfont.families(root)
        }
    except tk.TclError:
        return False


APP_CATALOG = (
    ("files", "Ficheiros", "Ficheiros\nExplorador", "_open_files"),
    ("notes", "Notas", "Notas\nbbEditor", "_open_notes"),
    ("pixlet", "Pixlet-Go Browser", "Pixlet-Go\nBrowser", "_open_pixlet_go"),
    ("codepode", "CodePode", "CodePode\nEditor", "_open_codepode"),
    ("calculator", "Calculadora", "Calculadora\nCientífica", "_open_calculator"),
    ("games", "Jogos offline", "Jogos\nOffline", "_open_games"),
    ("terminal", "Terminal C_A OS", "Terminal\nC_A OS", "_open_terminal"),
    ("settings", "Definições", "Definições\nSistema", "_open_settings"),
    ("calendar", "Calendário", "Calendário", "_open_calendar"),
    ("tasks", "Lista de tarefas", "Lista de\nTarefas", "_open_tasks"),
    ("timer", "Temporizador", "Temporizador", "_open_timer"),
    ("stopwatch", "Cronómetro", "Cronómetro", "_open_stopwatch"),
    ("converter", "Conversor de unidades", "Conversor\nde unidades", "_open_converter"),
    ("colors", "Paleta de cores", "Paleta\nde cores", "_open_colors"),
    ("text_stats", "Estatísticas de texto", "Estatísticas\nde texto", "_open_text_stats"),
    ("random", "Números aleatórios", "Números\naleatórios", "_open_random"),
    ("system", "Informação do sistema", "Info do\nsistema", "_open_system_info"),
    ("images", "Visualizador de imagens", "Visualizador\nde imagens", "_open_image_viewer"),
    ("pomodoro", "Pomodoro", "Foco\nPomodoro", "_open_pomodoro"),
    ("paixel", "PAixel AI", "PAixel\nAI", "_open_paixel"),
    ("app_store", "App Store", "App Store\nAplicações", "_open_app_store"),
    (
        "app_publisher",
        "Publicar aplicação",
        "Publicar\naplicação",
        "_open_app_publisher",
    ),
)


class DesktopShell:
    TEXT_FILE_EXTENSIONS = frozenset(
        {
            ".txt",
            ".py",
            ".md",
            ".json",
            ".html",
            ".css",
            ".js",
            ".toml",
            ".ini",
            ".bat",
            ".sh",
            CAONOTE_EXTENSION,
            CAOURL_EXTENSION,
        }
    )
    BACKGROUND = "#0b1730"
    PANEL = "#142443"
    TASKBAR = "#101b31"
    ACCENT = "#3478f6"
    TEXT = "#f4f7ff"
    MUTED = "#b8c5dd"
    INPUT = "#0d1930"
    HIGHLIGHT = "#304466"
    WINDOW_BORDER = "#526686"
    ACCENT_HOVER = "#4a89ff"

    def __init__(
        self,
        root: tk.Tk,
        backend: TerminalApp,
        on_terminal: Callable[[], None],
        on_shutdown: Callable[[], None],
        on_update: Optional[Callable[[], None]] = None,
    ) -> None:
        self.root = root
        self.backend = backend
        self.is_admin_account = backend._is_admin_account()
        configure_mojangles(root)
        self.on_terminal = on_terminal
        self.on_shutdown = on_shutdown
        self.on_update = on_update
        self.workspace: Path = backend.workspace_path.resolve()
        self.file_folder: Path = self.workspace
        self.file_entries: List[Path] = []
        self.app_window: Optional[tk.Frame] = None
        self.game_state: Optional[GameState] = None
        self.settings_path = backend.data_path / "desktop_settings.json"
        self.desktop_settings = self._load_desktop_settings()
        self._palette_values: Dict[str, str] = {}
        self._apply_palette()
        self.wallpaper_image: Optional[object] = None
        self.wallpaper_item: Optional[int] = None
        self.wallpaper_render_job: Optional[str] = None
        self.explorer_icon: Optional[object] = None
        self.explorer_button: Optional[tk.Button] = None
        self.wallpaper_status: Optional[tk.StringVar] = None
        self.taskbar: Optional[tk.Frame] = None
        self.start_search: Optional[tk.Entry] = None
        self.start_apps_frame: Optional[tk.Frame] = None
        self.taskbar_search: Optional[tk.Entry] = None
        self.timer_job: Optional[str] = None
        self.timer_remaining = 0
        self.timer_deadline = 0.0
        self.stopwatch_started = 0.0
        self.stopwatch_elapsed = 0.0
        self.tasks: List[Dict[str, object]] = []
        self.app_store_published: Optional[Dict[str, StoreApp]] = None
        self.app_store_status: Optional[tk.StringVar] = None
        self.app_store_list: Optional[tk.Frame] = None
        self.notification_button: Optional[tk.Button] = None
        self.notification_window: Optional[tk.Toplevel] = None
        self.notification_status: Optional[tk.StringVar] = None
        self.notification_update_button: Optional[tk.Button] = None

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
        self._apply_taskbar_layout()
        self._apply_icon_size()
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
        for key in (
            "wallpaper",
            "explorer_icon",
            "theme",
            "accent",
            "taskbar_position",
            "taskbar_size",
            "taskbar_alignment",
            "desktop_icon_size",
        ):
            value = data.get(key)
            if isinstance(value, str):
                settings[key] = value
        return settings

    @staticmethod
    def _is_hex_color(value: str) -> bool:
        return (
            len(value) == 7
            and value.startswith("#")
            and all(character in "0123456789abcdefABCDEF" for character in value[1:])
        )

    def _apply_palette(self) -> None:
        if self.desktop_settings.get("theme") == "light":
            palette = {
                "BACKGROUND": "#e9eef6",
                "PANEL": "#ffffff",
                "TASKBAR": "#d9e2f0",
                "TEXT": "#182338",
                "MUTED": "#53627a",
                "INPUT": "#f3f6fb",
                "HIGHLIGHT": "#b9c9df",
                "WINDOW_BORDER": "#9aabc2",
                "ACCENT_HOVER": "#4a89ff",
            }
        else:
            palette = {
                "BACKGROUND": "#0b1730",
                "PANEL": "#142443",
                "TASKBAR": "#101b31",
                "TEXT": "#f4f7ff",
                "MUTED": "#b8c5dd",
                "INPUT": "#0d1930",
                "HIGHLIGHT": "#304466",
                "WINDOW_BORDER": "#526686",
                "ACCENT_HOVER": "#4a89ff",
            }
        accent = self.desktop_settings.get("accent", self.ACCENT)
        if self._is_hex_color(accent):
            palette["ACCENT"] = accent
        else:
            palette["ACCENT"] = "#3478f6"
        previous = self._palette_values
        self._palette_values = palette
        for name, value in palette.items():
            setattr(self, name, value)
        if previous and hasattr(self, "frame"):
            replacements = {old: palette[name] for name, old in previous.items()}
            for widget in self._walk_widgets(self.frame):
                for option in (
                    "background",
                    "foreground",
                    "activebackground",
                    "activeforeground",
                    "insertbackground",
                    "selectbackground",
                    "highlightbackground",
                ):
                    try:
                        current = widget.cget(option)
                    except tk.TclError:
                        continue
                    if current in replacements:
                        try:
                            widget.configure(**{option: replacements[current]})
                        except tk.TclError:
                            pass

    @staticmethod
    def _walk_widgets(widget: tk.Widget) -> List[tk.Widget]:
        descendants = [widget]
        for child in widget.winfo_children():
            descendants.extend(DesktopShell._walk_widgets(child))
        return descendants

    def _save_preference(self, key: str, value: str) -> None:
        previous = self.desktop_settings.get(key)
        self.desktop_settings[key] = value
        if not self._save_desktop_settings():
            if previous is None:
                self.desktop_settings.pop(key, None)
            else:
                self.desktop_settings[key] = previous
            return
        self._apply_palette()
        self._apply_taskbar_layout()
        self._apply_icon_size()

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
            self.explorer_button.configure(
                image=str(icon),
                compound=tk.TOP,
                width=0,
                height=0,
                padx=8,
                pady=8,
                wraplength=180,
            )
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
                compound=tk.TOP if self.explorer_icon else tk.NONE,
                padx=8 if self.explorer_icon else 0,
                pady=8 if self.explorer_icon else 0,
                wraplength=180 if self.explorer_icon else 100,
            )
            self._apply_icon_size()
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

    def _open_paixel(self) -> None:
        self._close_start_menu()
        self.backend.open_paixel()

    def _open_app_store(self) -> None:
        self._close_start_menu()
        body = self._show_app("App Store")
        body.pack(fill=tk.BOTH, expand=True)
        self.app_store_status = tk.StringVar(
            value="A carregar o catálogo público..."
        )
        tk.Label(
            body,
            textvariable=self.app_store_status,
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
            justify=tk.LEFT,
            wraplength=680,
            font=("Mojangles v2", 10),
        ).pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            body,
            text=(
                "As apps instaladas aparecem no ambiente de trabalho e substituem "
                "a respetiva versão integrada. Até a publicação, a versão atual "
                "continua disponível. A instalação e o primeiro lançamento "
                "exigem confirmação."
            ),
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
            justify=tk.LEFT,
            wraplength=680,
            font=("Mojangles v2", 9),
        ).pack(fill=tk.X, pady=(0, 8))
        list_shell = tk.Frame(body, bg=self.PANEL)
        list_shell.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(list_shell, bg=self.PANEL, highlightthickness=0)
        scrollbar = tk.Scrollbar(list_shell, orient=tk.VERTICAL, command=canvas.yview)
        self.app_store_list = tk.Frame(canvas, bg=self.PANEL)
        app_list_window = canvas.create_window(
            (0, 0), window=self.app_store_list, anchor="nw"
        )
        self.app_store_list.bind(
            "<Configure>",
            lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(app_list_window, width=event.width),
        )
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._render_app_store_cards()
        worker = threading.Thread(target=self._load_app_store_listing, daemon=True)
        worker.start()

    def _open_app_publisher(self) -> None:
        self._close_start_menu()
        if not self.backend._is_admin_account():
            messagebox.showerror(
                "Publicar aplicação",
                "Esta ferramenta só está disponível para a conta admin.",
                parent=self.root,
            )
            return
        if self.backend.firebase_client is None:
            messagebox.showerror(
                "Publicar aplicação",
                "É necessária uma sessão Firebase autenticada.",
                parent=self.root,
            )
            return
        body = self._show_app("Publicar aplicação")
        body.pack(fill=tk.BOTH, expand=True)
        tk.Label(
            body,
            text=(
                "Escolhe um ZIP com a estrutura apps/<id>/manifest.json e os "
                "ficheiros declarados no manifesto. O código publicado ficará "
                "público e executará com as permissões de quem o instalar."
            ),
            bg=self.PANEL,
            fg=self.MUTED,
            justify=tk.LEFT,
            anchor="w",
            wraplength=680,
        ).pack(fill=tk.X, pady=(0, 10))
        self.app_publisher_status = tk.StringVar(
            value=(
                "O token GitHub será pedido em cada publicação e não será guardado."
            )
        )
        tk.Label(
            body,
            textvariable=self.app_publisher_status,
            bg=self.PANEL,
            fg=self.TEXT,
            justify=tk.LEFT,
            anchor="w",
            wraplength=680,
        ).pack(fill=tk.X, pady=8)
        tk.Button(
            body,
            text="Escolher ZIP e publicar",
            command=self._choose_app_package,
            bg=self.ACCENT,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=14,
            pady=8,
        ).pack(anchor="e", pady=8)

    def _choose_app_package(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Escolher pacote da App Store",
            filetypes=(("Pacotes ZIP", "*.zip"), ("Todos os ficheiros", "*.*")),
        )
        if not selected:
            return
        token = simpledialog.askstring(
            "Token GitHub",
            (
                "Introduz um token fine-grained com Contents: Read and write "
                "apenas para JeronymusAnonymus/ca-os-appstore.\n"
                "O token só será usado nesta publicação e não será guardado."
            ),
            show="*",
            parent=self.root,
        )
        if token is None:
            return
        if self.app_publisher_status is not None:
            self.app_publisher_status.set("A validar e publicar o pacote...")
        threading.Thread(
            target=self._publish_app_package,
            args=(Path(selected), token),
            daemon=True,
        ).start()

    def _publish_app_package(self, archive_path: Path, token: str) -> None:
        try:
            if not self.backend._is_admin_account():
                raise AppPublisherError("A sessão atual não é a conta admin.")
            package = load_app_package(archive_path)
            result = publish_app_package(package, token)
            app_id = result.get("appId")
            version = result.get("version")
            commit = result.get("commit")
            if (
                not isinstance(app_id, str)
                or not app_id
                or not isinstance(version, str)
                or not version
                or not isinstance(commit, str)
                or not commit
            ):
                raise AppPublisherError("O GitHub devolveu dados incompletos.")
            success = (
                "Publicada "
                + app_id
                + " "
                + version
                + " no commit "
                + commit[:7]
                + ". Reabre a App Store para atualizar o catálogo."
            )
            error = ""
        except AppPublisherError as publish_error:
            success = ""
            error = str(publish_error)
        try:
            self.root.after(
                0,
                self._finish_app_package_publish,
                success,
                error,
            )
        except tk.TclError:
            return

    def _finish_app_package_publish(self, success: str, error: str) -> None:
        if self.app_publisher_status is not None:
            self.app_publisher_status.set(error or success)
        if error:
            messagebox.showerror(
                "Publicar aplicação",
                error,
                parent=self.root,
            )

    def _load_app_store_listing(self) -> None:
        try:
            published = self.backend.app_store.published_catalog()
        except AppStoreError as error:
            self._schedule_app_store_callback(
                self._finish_app_store_listing, None, str(error)
            )
            return
        self._schedule_app_store_callback(
            self._finish_app_store_listing, published, ""
        )

    def _schedule_app_store_callback(
        self, callback: Callable[..., None], *arguments: object
    ) -> None:
        try:
            self.root.after(0, callback, *arguments)
        except tk.TclError:
            return

    def _finish_app_store_listing(
        self, published: Optional[Dict[str, StoreApp]], error: str
    ) -> None:
        if self.app_window is None or not self.app_window.winfo_exists():
            return
        self.app_store_published = published
        if self.app_store_status is not None:
            self.app_store_status.set(
                error or "Catálogo atualizado. O código das apps vem do repositório público."
            )
        self._render_app_store_cards()

    def _render_app_store_cards(self) -> None:
        if self.app_store_list is None or not self.app_store_list.winfo_exists():
            return
        for child in self.app_store_list.winfo_children():
            child.destroy()
        try:
            installed = self.backend.app_store.installed_apps()
        except AppStoreError as error:
            if self.app_store_status is not None:
                self.app_store_status.set(str(error))
            installed = {}

        catalog = {app.app_id: app for app in STORE_CATALOG}
        if self.app_store_published is not None:
            catalog.update(self.app_store_published)
        for app in sorted(catalog.values(), key=lambda entry: entry.app_id):
            row = tk.Frame(
                self.app_store_list,
                bg=self.INPUT,
                padx=10,
                pady=8,
            )
            row.pack(fill=tk.X, pady=3)
            text_frame = tk.Frame(row, bg=self.INPUT)
            text_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            tk.Label(
                text_frame,
                text=app.name,
                bg=self.INPUT,
                fg=self.TEXT,
                anchor="w",
                font=("Mojangles v2", 11, "bold"),
            ).pack(fill=tk.X)
            tk.Label(
                text_frame,
                text=app.description,
                bg=self.INPUT,
                fg=self.MUTED,
                anchor="w",
                justify=tk.LEFT,
                wraplength=430,
                font=("Mojangles v2", 9),
            ).pack(fill=tk.X, pady=(2, 0))

            controls = tk.Frame(row, bg=self.INPUT)
            controls.pack(side=tk.RIGHT, padx=(8, 0))
            installed_app = installed.get(app.app_id)
            published = self.app_store_published
            can_install = published is not None and app.app_id in published
            if installed_app is not None:
                tk.Button(
                    controls,
                    text="Abrir",
                    command=lambda target=app.app_id: self._launch_app(target),
                    bg=self.ACCENT,
                    fg=self.TEXT,
                    relief=tk.FLAT,
                    font=("Mojangles v2", 9),
                ).pack(fill=tk.X, pady=2)
            if can_install:
                install_text = "Atualizar" if installed_app is not None else "Instalar"
                tk.Button(
                    controls,
                    text=install_text,
                    command=lambda target=app.app_id: self._confirm_store_install(target),
                    bg=self.TASKBAR,
                    fg=self.TEXT,
                    relief=tk.FLAT,
                    font=("Mojangles v2", 9),
                ).pack(fill=tk.X, pady=2)
            elif installed_app is None:
                status_text = (
                    "A aguardar catálogo"
                    if published is None
                    else "A aguardar publicação"
                )
                tk.Label(
                    controls,
                    text=status_text,
                    bg=self.INPUT,
                    fg=self.MUTED,
                    font=("Mojangles v2", 8),
                ).pack(padx=4, pady=4)

    def _confirm_store_install(self, app_id: str) -> None:
        app = STORE_APP_BY_ID.get(app_id)
        if app is None and self.app_store_published is not None:
            app = self.app_store_published.get(app_id)
        if app is None:
            messagebox.showerror(
                "App Store",
                "Atualiza o catálogo antes de instalar esta aplicação.",
                parent=self.root,
            )
            return
        confirmed = messagebox.askyesno(
            "Instalar " + app.name,
            "Esta app vai descarregar e executar código Python do repositório "
            "público. As dependências ficam num ambiente virtual, mas isso não "
            "isola o código das permissões do teu utilizador. Instala apenas se "
            "confiares no conteúdo de "
            "github.com/" + "JeronymusAnonymus/ca-os-appstore"
            + ". Continuar?",
            parent=self.root,
        )
        if not confirmed:
            return
        if self.app_store_status is not None:
            self.app_store_status.set("A instalar " + app.name + "...")
        worker = threading.Thread(
            target=self._install_store_app,
            args=(app_id,),
            daemon=True,
        )
        worker.start()

    def _install_store_app(self, app_id: str) -> None:
        try:
            app = self.backend.app_store.install(app_id)
        except AppStoreError as error:
            self._schedule_app_store_callback(
                self._finish_store_install, app_id, None, str(error)
            )
            return
        self._schedule_app_store_callback(
            self._finish_store_install, app_id, app, ""
        )

    def _finish_store_install(
        self, app_id: str, app: Optional[InstalledApp], error: str
    ) -> None:
        if error:
            if self.app_store_status is not None:
                self.app_store_status.set(error)
            if self.app_window is not None and self.app_window.winfo_exists():
                messagebox.showerror("App Store", error, parent=self.root)
            return
        if app is None:
            return
        if self.app_store_status is not None:
            self.app_store_status.set(app.name + " " + app.version + " instalada.")
        self._refresh_desktop_icons()
        self._render_app_store_cards()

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
        if self.timer_job is not None:
            try:
                self.root.after_cancel(self.timer_job)
            except tk.TclError:
                pass
        self._close_notification_hub()
        self.frame.destroy()

    def _build_desktop(self) -> None:
        self.desktop_icons = tk.Frame(self.desktop_area, bg=self.BACKGROUND)
        self.desktop_icons.place(relx=0.02, rely=0.025, anchor="nw")
        self.desktop_buttons: List[tk.Button] = []
        for index, (_app_id, _name, label, _method) in enumerate(
            self._visible_app_entries()
        ):
            button = tk.Button(
                self.desktop_icons,
                text=label,
                command=lambda app_id=_app_id: self._launch_app(app_id),
                width=13,
                height=3,
                bg=self.PANEL,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                justify=tk.CENTER,
                wraplength=100,
                font=("Mojangles v2", 10),
            )
            if _app_id == "files" and self.explorer_icon is not None:
                button.configure(
                    image=str(self.explorer_icon),
                    compound=tk.TOP,
                    width=0,
                    height=0,
                    padx=8,
                    pady=8,
                    wraplength=180,
                )
            if _app_id == "files":
                self.explorer_button = button
            button.grid(row=index // 4, column=index % 4, padx=4, pady=4, sticky="n")
            self.desktop_buttons.append(button)

        self.welcome = tk.Frame(self.desktop_area, bg=self.BACKGROUND)
        self.welcome.place(relx=0.75, rely=0.68, anchor="center")
        tk.Label(
            self.welcome,
            text="CÃO ATREVIDO",
            bg=self.BACKGROUND,
            fg=self.TEXT,
            font=("Mojangles v2", 28, "bold"),
        ).pack()
        tk.Label(
            self.welcome,
            text="OS",
            bg=self.BACKGROUND,
            fg=self.ACCENT,
            font=("Mojangles v2", 42, "bold"),
        ).pack()
        tk.Label(
            self.welcome,
            text="Abre uma aplicação no ambiente de trabalho ou no menu Iniciar.",
            bg=self.BACKGROUND,
            fg=self.MUTED,
            font=("Mojangles v2", 11),
        ).pack(pady=(8, 0))

    def _build_taskbar(self) -> None:
        self.taskbar = tk.Frame(self.frame, bg=self.TASKBAR, height=54)
        self.taskbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.taskbar.pack_propagate(False)
        left = tk.Frame(self.taskbar, bg=self.TASKBAR)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(8, 0))
        tk.Button(
            left,
            text="CA  Iniciar",
            command=self._toggle_start_menu,
            bg=self.ACCENT,
            fg=self.TEXT,
            activebackground=self.ACCENT_HOVER,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            padx=12,
            font=("Mojangles v2", 10, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 7), pady=7)
        self.taskbar_search_var = tk.StringVar()
        self.taskbar_search = tk.Entry(
            left,
            textvariable=self.taskbar_search_var,
            width=18,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
            font=("Mojangles v2", 10),
        )
        self.taskbar_search.insert(0, "Pesquisar apps")
        self.taskbar_search.bind("<FocusIn>", self._clear_taskbar_placeholder)
        self.taskbar_search.bind("<Return>", self._launch_taskbar_search)
        self.taskbar_search.pack(side=tk.LEFT, ipady=6, padx=(0, 8), pady=7)

        self.taskbar_pins = tk.Frame(self.taskbar, bg=self.TASKBAR)
        for app_id, text in (
            ("files", "Ficheiros"),
            ("notes", "Notas"),
            ("app_store", "App Store"),
            ("terminal", "Terminal"),
        ):
            tk.Button(
                self.taskbar_pins,
                text=text,
                command=lambda target=app_id: self._launch_app(target),
                bg=self.TASKBAR,
                fg=self.TEXT,
                activebackground=self.PANEL,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                padx=8,
                font=("Mojangles v2", 9),
            ).pack(side=tk.LEFT, padx=2, pady=7)
        if self.desktop_settings.get("taskbar_alignment", "center") == "center":
            self.taskbar_pins.place(relx=0.55, rely=0.5, anchor="center")
        else:
            self.taskbar_pins.pack(side=tk.LEFT, fill=tk.Y)

        right = tk.Frame(self.taskbar, bg=self.TASKBAR)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 8))
        self.notification_button = tk.Button(
            right,
            text="Notificações (0)",
            command=self._open_notification_hub,
            bg=self.TASKBAR,
            fg=self.TEXT,
            activebackground=self.PANEL,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            padx=8,
            font=("Mojangles v2", 9),
        )
        self.notification_button.pack(side=tk.LEFT, padx=2, pady=7)
        tk.Button(
            right,
            text="Definições",
            command=self._open_settings,
            bg=self.TASKBAR,
            fg=self.TEXT,
            activebackground=self.PANEL,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            padx=8,
            font=("Mojangles v2", 9),
        ).pack(side=tk.LEFT, padx=2, pady=7)

        client = self.backend.firebase_client
        if client is not None and client.is_authenticated:
            identity = self.backend.current_user_email or "Firebase ligado"
        else:
            identity = "Modo offline"
        tk.Label(
            right,
            text=identity,
            bg=self.TASKBAR,
            fg=self.MUTED,
            font=("Mojangles v2", 9),
        ).pack(side=tk.LEFT, padx=8)
        self.clock_label = tk.Label(
            right,
            text="",
            bg=self.TASKBAR,
            fg=self.TEXT,
            font=("Mojangles v2", 9),
            justify=tk.RIGHT,
        )
        self.clock_label.pack(side=tk.LEFT, padx=8)
        self._refresh_notification_hub()

    def _open_notification_hub(self) -> None:
        if self.notification_window is not None:
            try:
                if self.notification_window.winfo_exists():
                    self.notification_window.lift()
                    self._refresh_notification_hub()
                    return
            except tk.TclError:
                pass

        window = tk.Toplevel(self.root)
        window.title("Centro de notificações")
        window.geometry("440x230")
        window.configure(bg=self.PANEL)
        self.notification_window = window
        self.notification_status = tk.StringVar()
        tk.Label(
            window,
            text="Centro de notificações",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Mojangles v2", 15, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 8))
        tk.Label(
            window,
            textvariable=self.notification_status,
            bg=self.PANEL,
            fg=self.MUTED,
            justify=tk.LEFT,
            wraplength=400,
            font=("Mojangles v2", 11),
        ).pack(fill=tk.X, padx=18, pady=8)
        controls = tk.Frame(window, bg=self.PANEL)
        controls.pack(fill=tk.X, padx=18, pady=(10, 16))
        self.notification_update_button = tk.Button(
            controls,
            text="Atualizar e reiniciar no terminal",
            command=self._request_os_update,
            bg=self.ACCENT,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=10,
            pady=6,
        )
        self.notification_update_button.pack(side=tk.LEFT)
        tk.Button(
            controls,
            text="Fechar",
            command=self._close_notification_hub,
            bg=self.TASKBAR,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=10,
            pady=6,
        ).pack(side=tk.RIGHT)
        window.protocol("WM_DELETE_WINDOW", self._close_notification_hub)
        self._refresh_notification_hub()

    def _close_notification_hub(self) -> None:
        window = self.notification_window
        self.notification_window = None
        self.notification_status = None
        self.notification_update_button = None
        if window is not None:
            try:
                window.destroy()
            except tk.TclError:
                pass

    def _refresh_notification_hub(self) -> None:
        available = self.backend.os_update_available
        if self.notification_button is not None:
            self.notification_button.configure(
                text="Notificações (" + ("1" if available else "0") + ")"
            )
        if self.notification_status is not None:
            if available and self.backend.os_update_commit:
                if self.backend.safe_mode:
                    status = (
                        "Está disponível uma atualização da C_A OS ("
                        + self.backend.os_update_commit[:7]
                        + "), mas o modo de segurança bloqueia atualizações. "
                        "Desativa-o com osaccess normal para continuar."
                    )
                else:
                    status = (
                        "Está disponível uma atualização da C_A OS ("
                        + self.backend.os_update_commit[:7]
                        + "). Ao continuar, o gestor fecha a instância atual e as "
                        "apps C_A OS controladas, atualiza os ficheiros e reinicia "
                        "o terminal."
                    )
            elif self.backend.os_update_error:
                status = (
                    "Não foi possível verificar atualizações: "
                    + self.backend.os_update_error
                )
            elif self.backend.os_update_check_completed:
                status = "Não há atualizações da C_A OS pendentes."
            else:
                status = "A verificar atualizações da C_A OS..."
            self.notification_status.set(status)
        if self.notification_update_button is not None:
            self.notification_update_button.configure(
                state=(
                    tk.NORMAL
                    if available and not self.backend.safe_mode
                    else tk.DISABLED
                )
            )

    def _request_os_update(self) -> None:
        if not self.backend.os_update_available:
            return
        if self.backend.safe_mode:
            messagebox.showwarning(
                "Modo de segurança",
                "Desativa o modo de segurança com osaccess normal antes de atualizar.",
                parent=self.root,
            )
            return
        confirmed = messagebox.askyesno(
            "Atualizar C_A OS",
            "A atualização fecha esta sessão e as apps C_A OS controladas. "
            "No final, será iniciado o terminal. Continuar?",
            parent=self.root,
        )
        if not confirmed:
            return
        if self.on_update is None:
            messagebox.showerror(
                "Atualizar C_A OS",
                "Não existe um gestor de atualização disponível.",
                parent=self.root,
            )
            return
        self.on_update()

    def _build_start_menu(self) -> None:
        self.start_menu = tk.Frame(
            self.frame,
            bg=self.PANEL,
            highlightbackground=self.HIGHLIGHT,
            highlightthickness=1,
        )
        tk.Label(
            self.start_menu,
            text="Cão Atrevido OS",
            bg=self.PANEL,
            fg=self.TEXT,
            anchor="w",
            font=("Mojangles v2", 13, "bold"),
        ).pack(fill=tk.X, padx=14, pady=(12, 8))
        tk.Button(
            self.start_menu,
            text="Pixlet-Go Browser",
            command=self._open_pixlet_go,
            bg=self.PANEL,
            fg=self.TEXT,
            activebackground=self.ACCENT,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            anchor="w",
            padx=14,
            font=("Mojangles v2", 10),
        ).pack(fill=tk.X, padx=6, pady=2)
        self.start_search_var = tk.StringVar()
        self.start_search = tk.Entry(
            self.start_menu,
            textvariable=self.start_search_var,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
        )
        self.start_search.insert(0, "Pesquisar aplicações...")
        self.start_search.bind("<FocusIn>", self._clear_start_placeholder)
        self.start_search.bind("<KeyRelease>", self._filter_start_apps)
        self.start_search.pack(fill=tk.X, padx=10, pady=7, ipady=5)
        app_area = tk.Frame(self.start_menu, bg=self.PANEL)
        app_area.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))
        app_canvas = tk.Canvas(
            app_area,
            bg=self.PANEL,
            highlightthickness=0,
            borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(app_area, orient=tk.VERTICAL, command=app_canvas.yview)
        app_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        app_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.start_apps_frame = tk.Frame(app_canvas, bg=self.PANEL)
        app_window = app_canvas.create_window(
            (0, 0), window=self.start_apps_frame, anchor="nw"
        )
        self.start_apps_frame.bind(
            "<Configure>",
            lambda _event: app_canvas.configure(
                scrollregion=app_canvas.bbox("all")
            ),
        )
        app_canvas.bind(
            "<Configure>",
            lambda event: app_canvas.itemconfigure(app_window, width=event.width),
        )
        self._populate_start_apps()
        tk.Button(
            self.start_menu,
            text="Executar programa...",
            command=self._run_external_program,
            bg=self.PANEL,
            fg=self.TEXT,
            activebackground=self.ACCENT,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            anchor="w",
            padx=14,
            font=("Mojangles v2", 10),
        ).pack(fill=tk.X, padx=6, pady=2)
        tk.Button(
            self.start_menu,
            text="Terminal C_A OS",
            command=self.on_terminal,
            bg=self.PANEL,
            fg=self.TEXT,
            activebackground=self.ACCENT,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            anchor="w",
            padx=14,
            font=("Mojangles v2", 10),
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
            font=("Mojangles v2", 10),
        ).pack(fill=tk.X, padx=6, pady=(4, 8))

    def _populate_start_apps(self, query: str = "") -> None:
        if self.start_apps_frame is None:
            return
        for child in self.start_apps_frame.winfo_children():
            child.destroy()
        normalized = query.strip().casefold()
        for app_id, name, _desktop_label, _method in self._visible_app_entries():
            if normalized and normalized not in name.casefold():
                continue
            tk.Button(
                self.start_apps_frame,
                text=name,
                command=lambda target=app_id: self._launch_app(target),
                bg=self.PANEL,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                anchor="w",
                padx=10,
                font=("Mojangles v2", 10),
            ).pack(fill=tk.X, pady=1)

    def _filter_start_apps(self, _event: Optional[tk.Event] = None) -> None:
        if self.start_search is None:
            return
        self._populate_start_apps(self.start_search.get())

    def _clear_start_placeholder(self, _event: Optional[tk.Event] = None) -> None:
        if self.start_search is not None and self.start_search.get() == "Pesquisar aplicações...":
            self.start_search.delete(0, tk.END)

    def _clear_taskbar_placeholder(self, _event: Optional[tk.Event] = None) -> None:
        if self.taskbar_search is not None and self.taskbar_search.get() == "Pesquisar apps":
            self.taskbar_search.delete(0, tk.END)

    def _launch_taskbar_search(self, _event: Optional[tk.Event] = None) -> str:
        if self.taskbar_search is None:
            return "break"
        query = self.taskbar_search.get().strip().casefold()
        matches = [
            item for item in self._visible_app_entries()
            if query in item[1].casefold()
        ]
        if len(matches) == 1:
            self._launch_app(matches[0][0])
        else:
            if not self.start_menu.winfo_ismapped():
                self._toggle_start_menu()
            if self.start_search is not None:
                self.start_search.delete(0, tk.END)
                self.start_search.insert(0, query)
            self._populate_start_apps(query)
        return "break"

    def _launch_app(self, app_id: str) -> None:
        for candidate, _name, _label, method_name in self._visible_app_entries():
            if candidate == app_id:
                if method_name == "_launch_store_app":
                    self._launch_store_app(candidate)
                    return
                cast(Callable[[], None], getattr(self, method_name))()
                return
        messagebox.showinfo(
            "App Store",
            "Instala esta aplicação através da App Store.",
            parent=self.root,
        )

    def _visible_app_entries(self) -> List[Tuple[str, str, str, str]]:
        try:
            installed = self.backend.app_store.installed_apps()
        except AppStoreError as error:
            self.backend.output_fn("App Store: " + str(error))
            installed = {}
        entries = [
            item for item in APP_CATALOG
            if (item[0] != "app_publisher" or getattr(self, "is_admin_account", False))
            and (item[0] not in installed or item[0] not in STORE_APP_BY_ID)
        ]
        for app_id, app in installed.items():
            if app_id in {entry[0] for entry in entries}:
                continue
            entries.append((app_id, app.name, app.name, "_launch_store_app"))
        return entries

    def _launch_store_app(self, app_id: str) -> None:
        try:
            self.backend.app_store.launch(app_id)
        except AppStoreError as error:
            messagebox.showerror("App Store", str(error), parent=self.root)

    def _refresh_desktop_icons(self) -> None:
        for child in self.desktop_icons.winfo_children():
            child.destroy()
        self.desktop_buttons = []
        self.explorer_button = None
        for index, (app_id, _name, label, _method) in enumerate(
            self._visible_app_entries()
        ):
            button = tk.Button(
                self.desktop_icons,
                text=label,
                command=lambda target=app_id: self._launch_app(target),
                width=13,
                height=3,
                bg=self.PANEL,
                fg=self.TEXT,
                activebackground=self.ACCENT,
                activeforeground=self.TEXT,
                relief=tk.FLAT,
                justify=tk.CENTER,
                wraplength=100,
                font=("Mojangles v2", 10),
            )
            if app_id == "files":
                self.explorer_button = button
                if self.explorer_icon is not None:
                    button.configure(
                        image=str(self.explorer_icon),
                        compound=tk.TOP,
                        width=0,
                        height=0,
                        padx=8,
                        pady=8,
                        wraplength=180,
                    )
            button.grid(row=index // 4, column=index % 4, padx=4, pady=4, sticky="n")
            self.desktop_buttons.append(button)
        self._apply_icon_size()
        self._populate_start_apps(
            self.start_search.get() if self.start_search is not None else ""
        )

    def _open_terminal(self) -> None:
        self._close_start_menu()
        self.on_terminal()

    def _apply_taskbar_layout(self) -> None:
        if self.taskbar is None:
            return
        size = self.desktop_settings.get("taskbar_size", "standard")
        height = {"compact": 42, "standard": 54, "large": 68}.get(size, 54)
        self.taskbar.configure(height=height)
        position = self.desktop_settings.get("taskbar_position", "bottom")
        self.taskbar.pack_forget()
        if position == "top":
            self.taskbar.pack(side=tk.TOP, fill=tk.X, before=self.desktop_area)
        else:
            self.taskbar.pack(side=tk.BOTTOM, fill=tk.X)
        if hasattr(self, "taskbar_pins"):
            alignment = self.desktop_settings.get("taskbar_alignment", "center")
            if alignment == "center":
                self.taskbar_pins.pack_forget()
                self.taskbar_pins.place(relx=0.55, rely=0.5, anchor="center")
            else:
                self.taskbar_pins.place_forget()
                self.taskbar_pins.pack(side=tk.LEFT, fill=tk.Y)

    def _apply_icon_size(self) -> None:
        if not hasattr(self, "desktop_buttons"):
            return
        size = self.desktop_settings.get("desktop_icon_size", "medium")
        width, height, font_size = {
            "small": (11, 2, 9),
            "medium": (13, 3, 10),
            "large": (15, 4, 11),
        }.get(size, (13, 3, 10))
        for app_id, button in zip(self._visible_app_entries(), self.desktop_buttons):
            if app_id[0] == "files" and self.explorer_icon is not None:
                button.configure(font=("Mojangles v2", font_size))
            else:
                button.configure(width=width, height=height, font=("Mojangles v2", font_size))

    def _toggle_start_menu(self) -> None:
        if self.start_menu.winfo_ismapped():
            self.start_menu.place_forget()
        else:
            height = min(620, max(420, self.root.winfo_screenheight() - 90))
            if self.desktop_settings.get("taskbar_position", "bottom") == "top":
                self.start_menu.place(
                    relx=0, rely=0, x=10, y=60, width=350, height=height, anchor="nw"
                )
            else:
                self.start_menu.place(
                    relx=0, rely=1, x=10, y=-60, width=350, height=height, anchor="sw"
                )
            self.start_menu.lift()

    def _update_clock(self) -> None:
        if not self.frame.winfo_exists():
            return
        self.clock_label.configure(text=datetime.now().strftime("%H:%M\n%d/%m/%Y"))
        self._refresh_notification_hub()
        self.root.after(1000, self._update_clock)

    def _close_start_menu(self) -> None:
        self.start_menu.place_forget()

    def _close_app(self) -> None:
        self._close_start_menu()
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        if self.app_window is not None:
            self.app_window.destroy()
            self.app_window = None

    def _show_app(self, title: str) -> tk.Frame:
        self._close_app()
        self.app_window = tk.Frame(
            self.desktop_area,
            bg=self.PANEL,
            highlightbackground=self.WINDOW_BORDER,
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
            font=("Mojangles v2", 11, "bold"),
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
            bg=self.INPUT,
            fg=self.TEXT,
            selectbackground=self.ACCENT,
            relief=tk.FLAT,
            font=("Mojangles v2", 11),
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
                elif (
                    entry.is_file()
                    and entry.suffix.lower() == CAOFIDENCIAL_EXTENSION
                ):
                    label = "[Confidencial C_A] " + entry.name
                elif (
                    entry.is_file()
                    and entry.suffix.lower() in self.TEXT_FILE_EXTENSIONS
                ):
                    suffix = entry.suffix.lower()
                    label = (
                        "[Nota C_A] "
                        if suffix == CAONOTE_EXTENSION
                        else "[Atalho C_A] "
                        if suffix == CAOURL_EXTENSION
                        else "[Texto] "
                    ) + entry.name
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
        elif target.suffix.lower() in {".txt", CAONOTE_EXTENSION}:
            self._open_notes(target)
        elif target.suffix.lower() == CAOURL_EXTENSION:
            self._open_caourl(target)
        elif target.suffix.lower() == CAOFIDENCIAL_EXTENSION:
            self._open_notes(target)
        else:
            self._open_codepode()
            self._open_code_file(target)

    def _open_caourl(self, path: Path) -> None:
        try:
            resolved = path.resolve()
            if (
                self.workspace not in resolved.parents
                or resolved.suffix.lower() != CAOURL_EXTENSION
            ):
                raise ValueError("Só é possível abrir atalhos .caourl da workspace.")
            if resolved.stat().st_size > 2048:
                raise ValueError("O ficheiro .caourl excede o limite de 2048 bytes.")
            url = parse_caourl(resolved.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror(
                "Atalho C_A", "Não foi possível abrir o ficheiro: " + str(error)
            )
            return

        try:
            opened = self.backend.browser_open(url)
        except (webbrowser.Error, OSError) as error:
            messagebox.showerror(
                "Atalho C_A", "Não foi possível abrir o navegador: " + str(error)
            )
            return
        if not opened:
            messagebox.showerror("Atalho C_A", "Não foi possível abrir o navegador padrão.")

    def _open_notes(self, path: Optional[Path] = None) -> None:
        relative_name = "nota.txt"
        content = ""
        is_confidential = False
        load_error = ""
        if path is not None:
            try:
                resolved = path.resolve()
                suffix = resolved.suffix.lower()
                is_confidential = suffix == CAOFIDENCIAL_EXTENSION
                if self.workspace not in resolved.parents or suffix not in {
                    ".txt",
                    CAONOTE_EXTENSION,
                    CAOFIDENCIAL_EXTENSION,
                }:
                    raise ValueError(
                        "Só é possível editar ficheiros suportados da workspace."
                    )
                relative_name = resolved.relative_to(self.workspace).as_posix()
                if is_confidential:
                    if resolved.stat().st_size > MAX_CONFIDENTIAL_FILE_BYTES:
                        raise ConfidentialFileError(
                            "O ficheiro confidencial excede o limite permitido."
                        )
                    password = simpledialog.askstring(
                        "Abrir ficheiro confidencial",
                        "Palavra-passe (mínimo 12 caracteres):",
                        show="*",
                        parent=self.root,
                    )
                    if password is None:
                        return
                    content = decrypt_confidential_text(
                        resolved.read_bytes(), password
                    )
                else:
                    content = resolved.read_text(encoding="utf-8")
            except (OSError, UnicodeError, ValueError) as error:
                if is_confidential:
                    messagebox.showerror(
                        "Ficheiro confidencial",
                        "Não foi possível abrir o ficheiro: " + str(error),
                        parent=self.root,
                    )
                    return
                load_error = "Não foi possível abrir o ficheiro: " + str(error)

        self._close_start_menu()
        body = self._show_app("Notas")
        body.pack(fill=tk.BOTH, expand=True)
        self.note_status = tk.StringVar(
            value=load_error or "As alterações são guardadas localmente."
        )
        self.note_requires_encryption = is_confidential
        self.note_name = tk.StringVar(value=relative_name)
        tk.Label(
            body,
            text="Ficheiro .txt, .caonote ou .caofidencial dentro da workspace:",
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X)
        tk.Entry(
            body,
            textvariable=self.note_name,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
        ).pack(fill=tk.X, pady=(4, 8), ipady=5)
        self.note_editor = tk.Text(
            body,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            wrap=tk.WORD,
            relief=tk.FLAT,
            font=("Mojangles v2", 11),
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
            or relative.suffix.lower()
            not in {".txt", CAONOTE_EXTENSION, CAOFIDENCIAL_EXTENSION}
        ):
            self.note_status.set(
                "Usa um caminho .txt, .caonote ou .caofidencial relativo à workspace."
            )
            return
        suffix = relative.suffix.lower()
        if self.note_requires_encryption and suffix != CAOFIDENCIAL_EXTENSION:
            self.note_status.set(
                "Um ficheiro confidencial só pode ser guardado como .caofidencial."
            )
            return
        target = (self.workspace / Path(*relative.parts)).resolve()
        if self.workspace not in target.parents:
            self.note_status.set("O ficheiro tem de ficar dentro da workspace.")
            return

        content = self.note_editor.get("1.0", "end-1c")
        encrypted_content: Optional[bytes] = None
        if suffix == CAOFIDENCIAL_EXTENSION:
            password = simpledialog.askstring(
                "Guardar ficheiro confidencial",
                "Define a palavra-passe (mínimo 12 caracteres):",
                show="*",
                parent=self.root,
            )
            if password is None:
                return
            confirmation = simpledialog.askstring(
                "Confirmar palavra-passe",
                "Repete a palavra-passe:",
                show="*",
                parent=self.root,
            )
            if confirmation is None:
                return
            if password != confirmation:
                self.note_status.set("As palavras-passe não coincidem.")
                return
            try:
                encrypted_content = encrypt_confidential_text(content, password)
            except ConfidentialFileError as error:
                self.note_status.set("Falha ao encriptar: " + str(error))
                return

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if suffix == CAOFIDENCIAL_EXTENSION:
                if encrypted_content is None:
                    self.note_status.set("Falha ao encriptar o ficheiro confidencial.")
                    return
                target.write_bytes(encrypted_content)
                self.note_requires_encryption = True
            else:
                target.write_text(content, encoding="utf-8")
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
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            justify=tk.RIGHT,
            relief=tk.FLAT,
            font=("Mojangles v2", 20),
        )
        display.pack(fill=tk.X, ipady=10, pady=(0, 8))
        history = tk.Listbox(
            body,
            height=4,
            bg=self.INPUT,
            fg=self.MUTED,
            relief=tk.FLAT,
            font=("Mojangles v2", 10),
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
                    font=("Mojangles v2", 10),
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
            font=("Mojangles v2", 15, "bold"),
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
            font=("Mojangles v2", 13),
        ).pack(anchor="w", pady=6)
        self.game_entry = tk.Entry(
            body,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            font=("Mojangles v2", 14),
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
            bg=self.INPUT,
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
            bg=self.INPUT,
            fg=self.TEXT,
            selectbackground=self.ACCENT,
            relief=tk.FLAT,
            font=("Mojangles v2", 9),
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
        frame = tk.Frame(self.code_notebook, bg=self.INPUT)
        text = tk.Text(
            frame,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            wrap=tk.NONE,
            relief=tk.FLAT,
            font=("Mojangles v2", 11),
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

    def _open_calendar(self) -> None:
        self._close_start_menu()
        body = self._show_app("Calendário")
        body.pack(fill=tk.BOTH, expand=True)
        current = [date.today().year, date.today().month]
        heading = tk.StringVar()
        tk.Button(
            body,
            text="‹",
            command=lambda: self._shift_calendar(current, -1, heading, grid),
            bg=self.TASKBAR,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=14,
        ).pack(side=tk.LEFT, anchor="n")
        tk.Label(
            body,
            textvariable=heading,
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Mojangles v2", 18, "bold"),
        ).pack(side=tk.TOP, pady=4)
        tk.Button(
            body,
            text="›",
            command=lambda: self._shift_calendar(current, 1, heading, grid),
            bg=self.TASKBAR,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=14,
        ).pack(side=tk.RIGHT, anchor="n")
        grid = tk.Frame(body, bg=self.PANEL)
        grid.pack(fill=tk.BOTH, expand=True, pady=12)
        self._render_calendar(current, heading, grid)

    def _shift_calendar(
        self,
        current: List[int],
        offset: int,
        heading: tk.StringVar,
        grid: tk.Frame,
    ) -> None:
        current[1] += offset
        if current[1] < 1:
            current[1] = 12
            current[0] -= 1
        elif current[1] > 12:
            current[1] = 1
            current[0] += 1
        self._render_calendar(current, heading, grid)

    def _render_calendar(
        self, current: List[int], heading: tk.StringVar, grid: tk.Frame
    ) -> None:
        for child in grid.winfo_children():
            child.destroy()
        month_names = (
            "janeiro", "fevereiro", "março", "abril", "maio", "junho",
            "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
        )
        heading.set(month_names[current[1] - 1].capitalize() + " " + str(current[0]))
        for column, weekday in enumerate(("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")):
            tk.Label(
                grid,
                text=weekday,
                bg=self.PANEL,
                fg=self.MUTED,
                font=("Mojangles v2", 10, "bold"),
            ).grid(row=0, column=column, sticky="nsew", padx=2, pady=4)
            grid.grid_columnconfigure(column, weight=1)
        for row, week in enumerate(calendar.monthcalendar(current[0], current[1]), start=1):
            for column, day in enumerate(week):
                is_today = (
                    day == date.today().day
                    and current[0] == date.today().year
                    and current[1] == date.today().month
                )
                tk.Label(
                    grid,
                    text=str(day) if day else "",
                    bg=self.ACCENT if is_today else self.INPUT,
                    fg=self.TEXT,
                    font=("Mojangles v2", 12),
                ).grid(row=row, column=column, sticky="nsew", padx=2, pady=2, ipady=8)
                grid.grid_rowconfigure(row, weight=1)

    def _load_tasks(self) -> None:
        path = self.backend.data_path / "desktop_tasks.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.tasks = []
            return
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            self.tasks = []
            self.backend.output_fn("Não foi possível carregar a lista de tarefas: " + str(error))
            return
        if not isinstance(data, list):
            self.tasks = []
            self.backend.output_fn("A lista de tarefas guardada tem um formato inválido.")
            return
        self.tasks = [
            {"text": item["text"], "done": item["done"]}
            for item in data
            if isinstance(item, dict)
            and isinstance(item.get("text"), str)
            and isinstance(item.get("done"), bool)
        ]

    def _save_tasks(self) -> bool:
        path = self.backend.data_path / "desktop_tasks.json"
        temporary = path.with_suffix(".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(
                json.dumps(self.tasks, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(temporary, path)
        except (OSError, TypeError, ValueError) as error:
            self.task_status.set("Não foi possível guardar: " + str(error))
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            return False
        return True

    def _open_tasks(self) -> None:
        self._close_start_menu()
        body = self._show_app("Lista de tarefas")
        body.pack(fill=tk.BOTH, expand=True)
        self._load_tasks()
        row = tk.Frame(body, bg=self.PANEL)
        row.pack(fill=tk.X)
        self.task_entry = tk.Entry(
            row,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
        )
        self.task_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7)
        self.task_entry.bind("<Return>", self._add_task)
        tk.Button(
            row,
            text="Adicionar",
            command=self._add_task,
            bg=self.ACCENT,
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=12,
        ).pack(side=tk.LEFT, padx=(6, 0))
        self.task_list = tk.Listbox(
            body,
            bg=self.INPUT,
            fg=self.TEXT,
            selectbackground=self.ACCENT,
            relief=tk.FLAT,
            font=("Mojangles v2", 11),
        )
        self.task_list.pack(fill=tk.BOTH, expand=True, pady=8)
        controls = tk.Frame(body, bg=self.PANEL)
        controls.pack(fill=tk.X)
        for label, command in (
            ("Concluir / reabrir", self._toggle_task),
            ("Remover", self._remove_task),
        ):
            tk.Button(
                controls,
                text=label,
                command=command,
                bg=self.TASKBAR,
                fg=self.TEXT,
                relief=tk.FLAT,
                padx=10,
            ).pack(side=tk.LEFT, padx=(0, 6))
        self.task_status = tk.StringVar(value="As tarefas ficam guardadas neste dispositivo.")
        tk.Label(
            body, textvariable=self.task_status, bg=self.PANEL, fg=self.MUTED, anchor="w"
        ).pack(fill=tk.X, pady=(8, 0))
        self._refresh_tasks()

    def _refresh_tasks(self) -> None:
        self.task_list.delete(0, tk.END)
        for item in self.tasks:
            prefix = "[x] " if item["done"] else "[ ] "
            self.task_list.insert(tk.END, prefix + str(item["text"]))

    def _add_task(self, _event: Optional[tk.Event] = None) -> str:
        text = self.task_entry.get().strip()
        if text:
            self.tasks.append({"text": text, "done": False})
            if self._save_tasks():
                self._refresh_tasks()
                self.task_entry.delete(0, tk.END)
                self.task_status.set("Tarefa adicionada.")
        return "break"

    def _selected_task_index(self) -> Optional[int]:
        selection = cast(Tuple[int, ...], self.task_list.curselection())
        return selection[0] if selection else None

    def _toggle_task(self) -> None:
        index = self._selected_task_index()
        if index is None:
            self.task_status.set("Seleciona primeiro uma tarefa.")
            return
        self.tasks[index]["done"] = not bool(self.tasks[index]["done"])
        if self._save_tasks():
            self._refresh_tasks()

    def _remove_task(self) -> None:
        index = self._selected_task_index()
        if index is None:
            self.task_status.set("Seleciona primeiro uma tarefa.")
            return
        del self.tasks[index]
        if self._save_tasks():
            self._refresh_tasks()

    def _open_timer(self) -> None:
        self._build_countdown("Temporizador", 5 * 60, "Temporizador terminado.")

    def _open_pomodoro(self) -> None:
        self._build_countdown("Pomodoro", 25 * 60, "Sessão de foco terminada.")

    def _build_countdown(self, title: str, initial_seconds: int, completion: str) -> None:
        self._close_start_menu()
        body = self._show_app(title)
        body.pack(fill=tk.BOTH, expand=True)
        self.timer_remaining = initial_seconds
        self.timer_completion = completion
        self.timer_label = tk.StringVar(value=self._format_duration(initial_seconds))
        tk.Label(
            body,
            textvariable=self.timer_label,
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Mojangles v2", 44, "bold"),
        ).pack(expand=True)
        controls = tk.Frame(body, bg=self.PANEL)
        controls.pack(fill=tk.X)
        tk.Label(controls, text="Minutos:", bg=self.PANEL, fg=self.MUTED).pack(
            side=tk.LEFT, padx=(0, 5)
        )
        self.timer_minutes = tk.Entry(
            controls,
            width=6,
            bg=self.INPUT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief=tk.FLAT,
        )
        self.timer_minutes.insert(0, str(initial_seconds // 60))
        self.timer_minutes.pack(side=tk.LEFT, ipady=5)
        self.timer_status = tk.StringVar(value="Define a duração e inicia.")
        tk.Label(
            body,
            textvariable=self.timer_status,
            bg=self.PANEL,
            fg=self.MUTED,
        ).pack(fill=tk.X, pady=8)
        buttons = tk.Frame(body, bg=self.PANEL)
        buttons.pack(fill=tk.X)
        for label, command in (
            ("Iniciar", self._start_countdown),
            ("Pausa 5 min", self._start_five_minute_break),
            ("Parar", self._stop_countdown),
        ):
            tk.Button(
                buttons,
                text=label,
                command=command,
                bg=self.TASKBAR,
                fg=self.TEXT,
                relief=tk.FLAT,
                padx=14,
                pady=8,
            ).pack(side=tk.LEFT, padx=(0, 6))

    @staticmethod
    def _format_duration(seconds: int) -> str:
        minutes, remaining = divmod(max(0, seconds), 60)
        return "%02d:%02d" % (minutes, remaining)

    def _start_countdown(self) -> None:
        try:
            minutes = int(self.timer_minutes.get())
            if not 1 <= minutes <= 24 * 60:
                raise ValueError("Usa um valor entre 1 e 1440 minutos.")
        except ValueError as error:
            self.timer_status.set("Duração inválida: " + str(error))
            return
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        self.timer_remaining = minutes * 60
        self.timer_deadline = time.monotonic() + self.timer_remaining
        self.timer_status.set("Temporizador em curso.")
        self._tick_countdown()

    def _start_five_minute_break(self) -> None:
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        self.timer_remaining = 5 * 60
        self.timer_deadline = time.monotonic() + self.timer_remaining
        self.timer_status.set("Pausa de 5 minutos em curso.")
        self._tick_countdown()

    def _stop_countdown(self) -> None:
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        self.timer_status.set("Temporizador parado.")

    def _tick_countdown(self) -> None:
        self.timer_job = None
        self.timer_remaining = max(0, int(self.timer_deadline - time.monotonic() + 0.999))
        self.timer_label.set(self._format_duration(self.timer_remaining))
        if self.timer_remaining == 0:
            self.timer_status.set(self.timer_completion)
            self.root.bell()
            return
        self.timer_job = self.root.after(250, self._tick_countdown)

    def _open_stopwatch(self) -> None:
        self._close_start_menu()
        body = self._show_app("Cronómetro")
        body.pack(fill=tk.BOTH, expand=True)
        self.stopwatch_elapsed = 0.0
        self.stopwatch_started = 0.0
        self.stopwatch_running = False
        self.stopwatch_label = tk.StringVar(value="00:00.0")
        tk.Label(
            body,
            textvariable=self.stopwatch_label,
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Mojangles v2", 44, "bold"),
        ).pack(expand=True)
        for label, command in (
            ("Iniciar / pausa", self._toggle_stopwatch),
            ("Repor", self._reset_stopwatch),
        ):
            tk.Button(
                body,
                text=label,
                command=command,
                bg=self.TASKBAR,
                fg=self.TEXT,
                relief=tk.FLAT,
                padx=14,
                pady=8,
            ).pack(side=tk.LEFT, padx=6, pady=12)

    def _toggle_stopwatch(self) -> None:
        if self.stopwatch_running:
            self.stopwatch_elapsed += time.monotonic() - self.stopwatch_started
            self.stopwatch_running = False
            if self.timer_job is not None:
                self.root.after_cancel(self.timer_job)
                self.timer_job = None
        else:
            self.stopwatch_started = time.monotonic()
            self.stopwatch_running = True
            self._tick_stopwatch()

    def _tick_stopwatch(self) -> None:
        elapsed = self.stopwatch_elapsed
        if self.stopwatch_running:
            elapsed += time.monotonic() - self.stopwatch_started
        minutes, remainder = divmod(elapsed, 60)
        self.stopwatch_label.set("%02d:%04.1f" % (int(minutes), remainder))
        if self.stopwatch_running:
            self.timer_job = self.root.after(100, self._tick_stopwatch)

    def _reset_stopwatch(self) -> None:
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None
        self.stopwatch_elapsed = 0.0
        self.stopwatch_running = False
        self.stopwatch_label.set("00:00.0")

    def _open_converter(self) -> None:
        self._close_start_menu()
        body = self._show_app("Conversor de unidades")
        body.pack(fill=tk.BOTH, expand=True)
        category = tk.StringVar(value="Comprimento")
        source_unit = tk.StringVar(value="m")
        target_unit = tk.StringVar(value="km")
        amount = tk.StringVar(value="1")
        result = tk.StringVar(value="")
        units = {
            "Comprimento": {"m": 1.0, "km": 1000.0, "cm": 0.01, "mm": 0.001},
            "Massa": {"kg": 1.0, "g": 0.001, "lb": 0.45359237},
        }
        row = tk.Frame(body, bg=self.PANEL)
        row.pack(fill=tk.X, pady=8)
        category_box = ttk.Combobox(
            row,
            textvariable=category,
            values=("Comprimento", "Massa", "Temperatura"),
            state="readonly",
            width=16,
        )
        category_box.pack(side=tk.LEFT, padx=(0, 6))
        amount_entry = tk.Entry(
            row, textvariable=amount, bg=self.INPUT, fg=self.TEXT,
            insertbackground=self.TEXT, relief=tk.FLAT, width=14
        )
        amount_entry.pack(side=tk.LEFT, ipady=6, padx=(0, 6))
        source_box = ttk.Combobox(row, textvariable=source_unit, state="readonly", width=8)
        source_box.pack(side=tk.LEFT, padx=4)
        tk.Label(row, text="para", bg=self.PANEL, fg=self.MUTED).pack(side=tk.LEFT)
        target_box = ttk.Combobox(row, textvariable=target_unit, state="readonly", width=8)
        target_box.pack(side=tk.LEFT, padx=4)
        status = tk.StringVar(value="Escolhe as unidades e converte.")
        tk.Label(
            body, textvariable=status, bg=self.PANEL, fg=self.TEXT, font=("Mojangles v2", 16)
        ).pack(anchor="w", pady=16)

        def update_units(_event: Optional[tk.Event] = None) -> None:
            available = (
                ("°C", "°F", "K")
                if category.get() == "Temperatura"
                else tuple(units.get(category.get(), {}))
            )
            source_box.configure(values=available)
            target_box.configure(values=available)
            source_unit.set(available[0])
            target_unit.set(available[1])

        def convert() -> None:
            try:
                value = float(amount.get())
                if category.get() == "Temperatura":
                    base = {
                        "°C": value,
                        "°F": (value - 32) * 5 / 9,
                        "K": value - 273.15,
                    }[source_unit.get()]
                    converted = {
                        "°C": base,
                        "°F": base * 9 / 5 + 32,
                        "K": base + 273.15,
                    }[target_unit.get()]
                else:
                    mapping = units[category.get()]
                    converted = value * mapping[source_unit.get()] / mapping[target_unit.get()]
                status.set("%s %s = %.6g %s" % (
                    amount.get(), source_unit.get(), converted, target_unit.get()
                ))
            except (ValueError, KeyError, ZeroDivisionError) as error:
                status.set("Não foi possível converter: " + str(error))

        category_box.bind("<<ComboboxSelected>>", update_units)
        update_units()
        tk.Button(
            body, text="Converter", command=convert, bg=self.ACCENT, fg=self.TEXT,
            relief=tk.FLAT, padx=16, pady=7
        ).pack(anchor="w", pady=8)

    def _open_colors(self) -> None:
        self._close_start_menu()
        body = self._show_app("Paleta de cores")
        body.pack(fill=tk.BOTH, expand=True)
        self.color_value = tk.StringVar(value=self.ACCENT)
        self.color_preview = tk.Label(
            body,
            textvariable=self.color_value,
            bg=self.ACCENT,
            fg=self.TEXT,
            font=("Mojangles v2", 24, "bold"),
            height=4,
        )
        self.color_preview.pack(fill=tk.X, pady=(0, 12))
        for label, command in (
            ("Escolher cor", self._choose_palette_color),
            ("Copiar HEX", self._copy_palette_color),
            ("Usar como cor do sistema", self._apply_palette_color),
        ):
            tk.Button(
                body, text=label, command=command, bg=self.TASKBAR, fg=self.TEXT,
                relief=tk.FLAT, padx=12, pady=7
            ).pack(anchor="w", pady=3)

    def _choose_palette_color(self) -> None:
        selected = colorchooser.askcolor(
            color=self.color_value.get(), parent=self.root, title="Escolher cor"
        )[1]
        if selected and self._is_hex_color(selected):
            self.color_value.set(selected)
            self.color_preview.configure(bg=selected)

    def _copy_palette_color(self) -> None:
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.color_value.get())
        except tk.TclError as error:
            messagebox.showerror("Paleta de cores", "Falha ao copiar: " + str(error), parent=self.root)

    def _apply_palette_color(self) -> None:
        self._save_preference("accent", self.color_value.get())

    def _open_text_stats(self) -> None:
        self._close_start_menu()
        body = self._show_app("Estatísticas de texto")
        body.pack(fill=tk.BOTH, expand=True)
        self.stats_text = tk.Text(
            body, bg=self.INPUT, fg=self.TEXT, insertbackground=self.TEXT,
            wrap=tk.WORD, relief=tk.FLAT, font=("Mojangles v2", 11)
        )
        self.stats_text.pack(fill=tk.BOTH, expand=True)
        self.stats_label = tk.StringVar(value="Escreve ou cola texto para analisar.")
        tk.Label(
            body, textvariable=self.stats_label, bg=self.PANEL, fg=self.MUTED, anchor="w"
        ).pack(fill=tk.X, pady=(8, 0))
        self.stats_text.bind("<KeyRelease>", self._update_text_stats)
        self._update_text_stats()

    def _update_text_stats(self, _event: Optional[tk.Event] = None) -> None:
        text = self.stats_text.get("1.0", "end-1c")
        words = text.split()
        self.stats_label.set(
            "%d caracteres · %d palavras · %d linhas · leitura ~%d min"
            % (len(text), len(words), len(text.splitlines()), (len(words) + 199) // 200)
        )

    def _open_random(self) -> None:
        self._close_start_menu()
        body = self._show_app("Números aleatórios")
        body.pack(fill=tk.BOTH, expand=True)
        lower = tk.StringVar(value="1")
        upper = tk.StringVar(value="100")
        count = tk.StringVar(value="1")
        row = tk.Frame(body, bg=self.PANEL)
        row.pack(fill=tk.X)
        for label, variable in (("De", lower), ("Até", upper), ("Quantidade", count)):
            tk.Label(row, text=label, bg=self.PANEL, fg=self.MUTED).pack(side=tk.LEFT, padx=4)
            tk.Entry(
                row, textvariable=variable, width=8, bg=self.INPUT, fg=self.TEXT,
                insertbackground=self.TEXT, relief=tk.FLAT
            ).pack(side=tk.LEFT, ipady=5, padx=(0, 8))
        output = tk.StringVar(value="Define o intervalo e a quantidade.")
        tk.Label(
            body, textvariable=output, bg=self.PANEL, fg=self.TEXT,
            font=("Mojangles v2", 16), wraplength=600, justify=tk.LEFT
        ).pack(fill=tk.BOTH, expand=True, anchor="w", pady=14)

        def generate() -> None:
            try:
                start, end, amount = int(lower.get()), int(upper.get()), int(count.get())
                if start > end or not 1 <= amount <= 100:
                    raise ValueError("O intervalo deve ser crescente e a quantidade entre 1 e 100.")
            except ValueError as error:
                output.set("Valores inválidos: " + str(error))
                return
            output.set(", ".join(str(random.randint(start, end)) for _ in range(amount)))

        tk.Button(
            body, text="Gerar", command=generate, bg=self.ACCENT, fg=self.TEXT,
            relief=tk.FLAT, padx=16, pady=7
        ).pack(anchor="w")

    def _open_system_info(self) -> None:
        self._close_start_menu()
        body = self._show_app("Informação do sistema")
        body.pack(fill=tk.BOTH, expand=True)
        client = self.backend.firebase_client
        rows = (
            ("Sistema", platform.platform()),
            ("Python", sys.version.split()[0]),
            ("Ecrã", "%d × %d" % (self.root.winfo_screenwidth(), self.root.winfo_screenheight())),
            ("Workspace", str(self.workspace)),
            ("Conta", self.backend.current_user_email or "Modo offline"),
            ("Apps instaladas", str(len(self._visible_app_entries()))),
        )
        for label, value in rows:
            tk.Label(
                body,
                text=label + ": " + value,
                bg=self.PANEL,
                fg=self.TEXT,
                anchor="w",
                justify=tk.LEFT,
                wraplength=650,
                font=("Mojangles v2", 11),
            ).pack(fill=tk.X, pady=5)
        tk.Label(
            body,
            text="Firebase: " + (
                "Ligado" if client is not None and client.is_authenticated else "Modo offline"
            ),
            bg=self.PANEL,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill=tk.X, pady=5)

    def _open_image_viewer(self) -> None:
        self._close_start_menu()
        body = self._show_app("Visualizador de imagens")
        body.pack(fill=tk.BOTH, expand=True)
        self.image_preview_label = tk.Label(
            body, text="Escolhe uma imagem para pré-visualizar.", bg=self.PANEL, fg=self.MUTED
        )
        self.image_preview_label.pack(fill=tk.BOTH, expand=True)
        tk.Button(
            body, text="Abrir imagem...", command=self._choose_viewed_image,
            bg=self.ACCENT, fg=self.TEXT, relief=tk.FLAT, padx=14, pady=7
        ).pack(anchor="w", pady=(8, 0))

    def _choose_viewed_image(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Abrir imagem",
            filetypes=(("Imagens", "*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff"),),
        )
        if not selected:
            return
        self.root.update_idletasks()
        try:
            image, _anchor, _position = self._create_wallpaper_image(
                selected,
                max(2, self.image_preview_label.winfo_width()),
                max(2, self.image_preview_label.winfo_height()),
            )
        except (OSError, tk.TclError, ValueError) as error:
            messagebox.showerror(
                "Visualizador de imagens",
                "Não foi possível abrir a imagem: " + str(error),
                parent=self.root,
            )
            return
        self.image_preview = image
        self.image_preview_label.configure(image=str(image), text="")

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
                font=("Mojangles v2", 10, "bold"),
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
            text="Personalização avançada",
            bg=self.PANEL,
            fg=self.TEXT,
            anchor="w",
            font=("Mojangles v2", 12, "bold"),
        ).pack(fill=tk.X, pady=(10, 5))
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
        controls = tk.Frame(body, bg=self.PANEL)
        controls.pack(fill=tk.X)
        self._add_preference_option(
            controls,
            "Tema",
            "theme",
            ("dark", "light"),
            {"dark": "Escuro", "light": "Claro"},
        )
        self._add_preference_option(
            controls,
            "Barra",
            "taskbar_position",
            ("bottom", "top"),
            {"bottom": "Em baixo", "top": "Em cima"},
        )
        self._add_preference_option(
            controls,
            "Tamanho da barra",
            "taskbar_size",
            ("compact", "standard", "large"),
            {"compact": "Compacta", "standard": "Normal", "large": "Grande"},
        )
        self._add_preference_option(
            controls,
            "Atalhos da barra",
            "taskbar_alignment",
            ("left", "center"),
            {"left": "À esquerda", "center": "Centrados"},
        )
        self._add_preference_option(
            controls,
            "Ícones do ambiente",
            "desktop_icon_size",
            ("small", "medium", "large"),
            {"small": "Pequenos", "medium": "Normais", "large": "Grandes"},
        )
        accent_row = tk.Frame(body, bg=self.PANEL)
        accent_row.pack(fill=tk.X, pady=(6, 2))
        tk.Label(
            accent_row, text="Cor de destaque", bg=self.PANEL, fg=self.MUTED, width=18, anchor="w"
        ).pack(side=tk.LEFT)
        tk.Button(
            accent_row,
            text=self.desktop_settings.get("accent", "#3478f6"),
            command=self._choose_system_accent,
            bg=self.ACCENT,
            fg=self.TEXT,
            activebackground=self.ACCENT_HOVER,
            relief=tk.FLAT,
            padx=14,
        ).pack(side=tk.LEFT)
        customize = tk.Frame(body, bg=self.PANEL)
        customize.pack(fill=tk.X, pady=(8, 0))
        for label, command in (
            ("Escolher wallpaper", self._choose_wallpaper),
            ("Remover wallpaper", self._remove_wallpaper),
            ("Mudar ícone Explorer", self._choose_explorer_icon),
            ("Repor ícone", self._reset_explorer_icon),
            ("Repor personalização", self._reset_visual_preferences),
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

    def _add_preference_option(
        self,
        parent: tk.Widget,
        label: str,
        key: str,
        values: Tuple[str, ...],
        display_names: Dict[str, str],
    ) -> None:
        row = tk.Frame(parent, bg=self.PANEL)
        row.pack(fill=tk.X, pady=2)
        tk.Label(
            row, text=label, bg=self.PANEL, fg=self.MUTED, width=18, anchor="w"
        ).pack(side=tk.LEFT)
        selected = self.desktop_settings.get(key, values[0])
        if selected not in values:
            selected = values[0]
        variable = tk.StringVar(value=display_names[selected])

        def update(value: str) -> None:
            variable.set(display_names[value])
            self._save_preference(key, value)

        menu = tk.OptionMenu(
            row,
            variable,
            *(display_names[value] for value in values),
        )
        menu.configure(
            bg=self.TASKBAR,
            fg=self.TEXT,
            activebackground=self.ACCENT,
            activeforeground=self.TEXT,
            relief=tk.FLAT,
            highlightthickness=0,
            width=14,
        )
        menu["menu"].configure(bg=self.PANEL, fg=self.TEXT)
        menu.pack(side=tk.LEFT)
        menu["menu"].delete(0, tk.END)
        for value in values:
            menu["menu"].add_command(
                label=display_names[value],
                command=lambda choice=value: update(choice),
            )

    def _choose_system_accent(self) -> None:
        selected = colorchooser.askcolor(
            color=self.ACCENT, parent=self.root, title="Cor de destaque"
        )[1]
        if selected and self._is_hex_color(selected):
            self._save_preference("accent", selected)
            self._open_settings()

    def _reset_visual_preferences(self) -> None:
        keys = (
            "theme",
            "accent",
            "taskbar_position",
            "taskbar_size",
            "taskbar_alignment",
            "desktop_icon_size",
        )
        previous = {key: self.desktop_settings[key] for key in keys if key in self.desktop_settings}
        for key in keys:
            self.desktop_settings.pop(key, None)
        if self._save_desktop_settings():
            self._apply_palette()
            self._apply_taskbar_layout()
            self._apply_icon_size()
            self._open_settings()
        else:
            self.desktop_settings.update(previous)
