"""Shared standalone Tkinter runtime for C_A OS App Store packages."""

import ast
import calendar
import json
import math
import operator
import platform
import random
import sys
import tkinter as tk
import time
import webbrowser
from datetime import date
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from typing import List, Optional


APP_NAMES = {
    "codepode": "CodePode",
    "calculator": "Calculadora científica",
    "games": "Jogos offline",
    "calendar": "Calendário",
    "tasks": "Lista de tarefas",
    "timer": "Temporizador",
    "stopwatch": "Cronómetro",
    "converter": "Conversor de unidades",
    "colors": "Paleta de cores",
    "text_stats": "Estatísticas de texto",
    "random": "Números aleatórios",
    "system": "Informação do sistema",
    "images": "Visualizador de imagens",
    "pomodoro": "Pomodoro",
    "paixel": "PAixel AI",
}
MOJANGLES = "Mojangles v2"


class CAAStoreApp:
    def __init__(self, app_id):
        if app_id not in APP_NAMES:
            raise ValueError("ID de app desconhecido: " + app_id)
        self.app_id = app_id
        self.name = APP_NAMES[app_id]
        self.data_dir = Path.cwd()
        self.root = tk.Tk()
        self.root.title(self.name + " — C_A OS")
        self.root.geometry("760x540")
        self.root.minsize(520, 360)
        self.root.configure(bg="#142443")
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        self.style = ttk.Style(self.root)
        self.style.configure("TButton", font=(MOJANGLES, 10))
        self.style.configure("TLabel", font=(MOJANGLES, 10))
        self.style.configure("TEntry", font=(MOJANGLES, 10))
        self.style.configure("TCombobox", font=(MOJANGLES, 10))
        self.header = tk.Frame(self.root, bg="#101b31", height=48)
        self.header.pack(fill=tk.X)
        self.header.pack_propagate(False)
        tk.Label(
            self.header,
            text=self.name,
            bg="#101b31",
            fg="#f4f7ff",
            font=(MOJANGLES, 14, "bold"),
        ).pack(side=tk.LEFT, padx=14)
        tk.Button(
            self.header,
            text="Fechar",
            command=self.root.destroy,
            bg="#101b31",
            fg="#f4f7ff",
            activebackground="#9e2938",
            relief=tk.FLAT,
            font=(MOJANGLES, 9),
        ).pack(side=tk.RIGHT, padx=8)
        self.body = tk.Frame(self.root, bg="#142443", padx=16, pady=14)
        self.body.pack(fill=tk.BOTH, expand=True)
        self._build_app()

    def _label(self, text, parent=None):
        return tk.Label(
            parent or self.body,
            text=text,
            bg="#142443",
            fg="#f4f7ff",
            anchor="w",
            justify=tk.LEFT,
            font=(MOJANGLES, 10),
        )

    def _button(self, parent, text, command):
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg="#3478f6",
            fg="white",
            activebackground="#4a89ff",
            relief=tk.FLAT,
            padx=10,
            pady=6,
            font=(MOJANGLES, 9),
        )
        return button

    def _build_app(self):
        builders = {
            "codepode": self._codepode,
            "calculator": self._calculator,
            "games": self._games,
            "calendar": self._calendar,
            "tasks": self._tasks,
            "timer": lambda: self._timer(300, "Temporizador"),
            "stopwatch": self._stopwatch,
            "converter": self._converter,
            "colors": self._colors,
            "text_stats": self._text_stats,
            "random": self._random_numbers,
            "system": self._system_info,
            "images": self._images,
            "pomodoro": lambda: self._timer(25 * 60, "Pomodoro"),
            "paixel": self._paixel,
        }
        builders[self.app_id]()

    def _codepode(self):
        toolbar = tk.Frame(self.body, bg="#142443")
        toolbar.pack(fill=tk.X)
        self.editor_path = None
        self._button(toolbar, "Abrir", self._editor_open).pack(side=tk.LEFT, padx=(0, 6))
        self._button(toolbar, "Guardar", self._editor_save).pack(side=tk.LEFT)
        self.editor = tk.Text(
            self.body,
            bg="#0d1930",
            fg="#f4f7ff",
            insertbackground="white",
            wrap=tk.NONE,
            font=(MOJANGLES, 11),
            undo=True,
        )
        self.editor.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

    def _editor_open(self):
        selected = filedialog.askopenfilename(
            initialdir=str(self.data_dir),
            filetypes=(("Ficheiros de texto", "*.txt *.py *.md *.json"), ("Todos", "*")),
        )
        if not selected:
            return
        path = Path(selected).resolve()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            messagebox.showerror("CodePode", "Não foi possível abrir o ficheiro: " + str(error))
            return
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", text)
        self.editor_path = path

    def _editor_save(self):
        path = self.editor_path
        if path is None:
            selected = filedialog.asksaveasfilename(
                initialdir=str(self.data_dir),
                defaultextension=".txt",
                filetypes=(("Ficheiros de texto", "*.txt"), ("Todos", "*")),
            )
            if not selected:
                return
            path = Path(selected).resolve()
        try:
            path.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        except OSError as error:
            messagebox.showerror("CodePode", "Não foi possível guardar: " + str(error))
            return
        self.editor_path = path

    def _calculator(self):
        expression = tk.StringVar()
        tk.Entry(
            self.body,
            textvariable=expression,
            justify=tk.RIGHT,
            font=(MOJANGLES, 24),
            bg="#0d1930",
            fg="white",
            insertbackground="white",
        ).pack(fill=tk.X, ipady=12, pady=(20, 10))
        result = self._label("Insere uma expressão aritmética.")
        result.pack(fill=tk.X, pady=8)

        def calculate(_event=None):
            try:
                result.configure(text=str(self._safe_expression(expression.get())))
            except (SyntaxError, ValueError, ArithmeticError, OverflowError) as error:
                result.configure(text="Expressão inválida: " + str(error))

        self._button(self.body, "Calcular", calculate).pack(anchor="e")
        self.root.bind("<Return>", calculate)

    @classmethod
    def _safe_expression(cls, text):
        operators = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
            ast.UAdd: operator.pos,
            ast.USub: operator.neg,
        }

        def visit(node):
            if isinstance(node, ast.Expression):
                return visit(node.body)
            if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
                return node.value
            if isinstance(node, ast.BinOp) and type(node.op) in operators:
                left, right = visit(node.left), visit(node.right)
                if isinstance(node.op, ast.Pow) and abs(right) > 100:
                    raise ValueError("Expoente demasiado grande.")
                value = operators[type(node.op)](left, right)
                if not math.isfinite(value) or abs(value) > 1e100:
                    raise ValueError("Resultado fora dos limites.")
                return value
            if isinstance(node, ast.UnaryOp) and type(node.op) in operators:
                return operators[type(node.op)](visit(node.operand))
            raise ValueError("Só são permitidas operações aritméticas.")

        if len(text) > 200:
            raise ValueError("Expressão demasiado longa.")
        return visit(ast.parse(text, mode="eval"))

    def _games(self):
        tk.Label(
            self.body,
            text="Adivinha o número entre 1 e 100",
            bg="#142443",
            fg="#f4f7ff",
            font=(MOJANGLES, 14, "bold"),
        ).pack(anchor="w", pady=(5, 10))
        target = random.randint(1, 100)
        answer = tk.StringVar()
        tk.Entry(self.body, textvariable=answer, font=(MOJANGLES, 13)).pack(anchor="w")
        status = self._label("Escolhe um número.")
        status.pack(anchor="w", pady=8)

        def guess():
            try:
                value = int(answer.get())
                if not 1 <= value <= 100:
                    raise ValueError
            except ValueError:
                status.configure(text="Insere um inteiro entre 1 e 100.")
                return
            if value == target:
                status.configure(text="Acertaste! Clica para jogar novamente.")
            elif value < target:
                status.configure(text="Mais alto.")
            else:
                status.configure(text="Mais baixo.")

        self._button(self.body, "Tentar", guess).pack(anchor="w", pady=5)

    def _calendar(self):
        today = date.today()
        year, month = today.year, today.month
        tk.Label(
            self.body,
            text=calendar.month_name[month] + " " + str(year),
            bg="#142443",
            fg="#f4f7ff",
            font=(MOJANGLES, 18, "bold"),
        ).pack(pady=12)
        frame = tk.Frame(self.body, bg="#142443")
        frame.pack()
        for column, day in enumerate(("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")):
            self._label(day, frame).grid(row=0, column=column, padx=8, pady=5)
        for row, week in enumerate(calendar.monthcalendar(year, month), start=1):
            for column, value in enumerate(week):
                if value:
                    self._label(str(value), frame).grid(
                        row=row, column=column, padx=8, pady=5
                    )

    def _tasks(self):
        path = self.data_dir / "tasks.json"
        try:
            tasks = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(tasks, list) or not all(isinstance(item, str) for item in tasks):
                messagebox.showerror(
                    "Tarefas",
                    "O ficheiro de tarefas existe, mas tem um formato inválido.",
                )
                return
        except FileNotFoundError:
            tasks = []
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror(
                "Tarefas",
                "Não foi possível ler as tarefas: " + str(error),
            )
            return
        entry = tk.Entry(self.body, font=(MOJANGLES, 10))
        entry.pack(fill=tk.X, pady=(0, 8))
        listing = tk.Listbox(
            self.body,
            bg="#0d1930",
            fg="#f4f7ff",
            selectbackground="#3478f6",
            font=(MOJANGLES, 10),
        )
        listing.pack(fill=tk.BOTH, expand=True)
        for task in tasks:
            listing.insert(tk.END, task)

        def save():
            try:
                path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError as error:
                messagebox.showerror("Tarefas", "Falha ao guardar: " + str(error))

        def add():
            value = entry.get().strip()
            if not value:
                return
            tasks.append(value)
            listing.insert(tk.END, value)
            entry.delete(0, tk.END)
            save()

        def remove():
            selection = listing.curselection()
            if not selection:
                return
            index = selection[0]
            listing.delete(index)
            tasks.pop(index)
            save()

        controls = tk.Frame(self.body, bg="#142443")
        controls.pack(fill=tk.X, pady=8)
        self._button(controls, "Adicionar", add).pack(side=tk.LEFT, padx=(0, 6))
        self._button(controls, "Remover selecionada", remove).pack(side=tk.LEFT)

    def _timer(self, seconds, title):
        remaining = [seconds]
        running = [False]
        display = tk.StringVar()
        label = tk.Label(
            self.body,
            textvariable=display,
            bg="#142443",
            fg="#f4f7ff",
            font=(MOJANGLES, 40, "bold"),
        )
        label.pack(expand=True)

        def update():
            minutes, secs = divmod(max(remaining[0], 0), 60)
            display.set("%02d:%02d" % (minutes, secs))

        def tick():
            if not running[0]:
                return
            remaining[0] -= 1
            update()
            if remaining[0] <= 0:
                running[0] = False
                messagebox.showinfo(title, title + " terminado.")
            else:
                self.root.after(1000, tick)

        def toggle():
            running[0] = not running[0]
            if running[0]:
                tick()

        controls = tk.Frame(self.body, bg="#142443")
        controls.pack(pady=10)
        self._button(controls, "Iniciar / Pausar", toggle).pack(side=tk.LEFT, padx=4)
        self._button(
            controls,
            "Repor",
            lambda: (running.__setitem__(0, False), remaining.__setitem__(0, seconds), update()),
        ).pack(side=tk.LEFT, padx=4)
        update()

    def _stopwatch(self):
        elapsed: List[float] = [0.0]
        started: List[Optional[float]] = [None]
        label_var = tk.StringVar(value="00:00.0")
        tk.Label(
            self.body,
            textvariable=label_var,
            bg="#142443",
            fg="#f4f7ff",
            font=(MOJANGLES, 42, "bold"),
        ).pack(expand=True)

        def tick():
            if started[0] is not None:
                elapsed_now = elapsed[0] + time.monotonic() - started[0]
                minutes = int(elapsed_now // 60)
                seconds = elapsed_now % 60
                label_var.set("%02d:%04.1f" % (minutes, seconds))
                self.root.after(100, tick)

        def toggle():
            if started[0] is None:
                started[0] = time.monotonic()
                tick()
            else:
                elapsed[0] += time.monotonic() - started[0]
                started[0] = None

        controls = tk.Frame(self.body, bg="#142443")
        controls.pack(pady=12)
        self._button(controls, "Iniciar / Parar", toggle).pack(side=tk.LEFT, padx=4)
        self._button(
            controls,
            "Repor",
            lambda: (elapsed.__setitem__(0, 0), started.__setitem__(0, None), label_var.set("00:00.0")),
        ).pack(side=tk.LEFT, padx=4)

    def _converter(self):
        units = {
            "metros": 1.0,
            "quilómetros": 1000.0,
            "centímetros": 0.01,
            "milhas": 1609.344,
            "pés": 0.3048,
            "quilogramas": 1.0,
            "gramas": 0.001,
            "libras": 0.45359237,
        }
        value = tk.StringVar(value="1")
        source = tk.StringVar(value="metros")
        target = tk.StringVar(value="quilómetros")
        for label, variable in (("Valor", value), ("De", source), ("Para", target)):
            self._label(label).pack(anchor="w", pady=(6, 2))
            if label == "Valor":
                tk.Entry(self.body, textvariable=variable).pack(fill=tk.X)
            else:
                ttk.Combobox(
                    self.body,
                    textvariable=variable,
                    values=list(units),
                    state="readonly",
                ).pack(fill=tk.X)
        result = self._label("")
        result.pack(anchor="w", pady=12)

        def convert():
            try:
                converted = float(value.get()) * units[source.get()] / units[target.get()]
                result.configure(text="Resultado: " + format(converted, ".8g"))
            except (ValueError, ZeroDivisionError) as error:
                result.configure(text="Valor inválido: " + str(error))

        self._button(self.body, "Converter", convert).pack(anchor="w")

    def _colors(self):
        selected = tk.StringVar(value="#3478f6")
        preview = tk.Label(
            self.body,
            text="#3478f6",
            bg="#3478f6",
            fg="white",
            font=(MOJANGLES, 22, "bold"),
            width=24,
            height=8,
        )
        preview.pack(expand=True, pady=15)

        def choose():
            _, color = colorchooser.askcolor(selected.get(), parent=self.root)
            if color:
                selected.set(color)
                preview.configure(text=color, bg=color)

        self._button(self.body, "Escolher cor", choose).pack()

    def _text_stats(self):
        text = tk.Text(
            self.body,
            bg="#0d1930",
            fg="#f4f7ff",
            insertbackground="white",
            font=(MOJANGLES, 10),
            wrap=tk.WORD,
        )
        text.pack(fill=tk.BOTH, expand=True)
        result = self._label("Escreve ou cola texto para analisar.")
        result.pack(fill=tk.X, pady=8)

        def analyze():
            value = text.get("1.0", "end-1c")
            words = value.split()
            result.configure(
                text="Caracteres: %d | Palavras: %d | Linhas: %d"
                % (len(value), len(words), len(value.splitlines()))
            )

        self._button(self.body, "Analisar", analyze).pack(anchor="e")

    def _random_numbers(self):
        start = tk.StringVar(value="1")
        end = tk.StringVar(value="100")
        amount = tk.StringVar(value="1")
        for label, value in (("Mínimo", start), ("Máximo", end), ("Quantidade", amount)):
            self._label(label).pack(anchor="w", pady=(8, 2))
            tk.Entry(self.body, textvariable=value).pack(fill=tk.X)
        result = self._label("")
        result.pack(fill=tk.X, pady=12)

        def generate():
            try:
                low, high, count = int(start.get()), int(end.get()), int(amount.get())
                if low > high or not 1 <= count <= 100:
                    raise ValueError("Intervalo inválido ou quantidade fora de 1-100.")
                result.configure(
                    text=", ".join(str(random.randint(low, high)) for _ in range(count))
                )
            except ValueError as error:
                result.configure(text="Valores inválidos: " + str(error))

        self._button(self.body, "Gerar", generate).pack(anchor="w")

    def _system_info(self):
        details = (
            ("Sistema", platform.platform()),
            ("Python", sys.version.split()[0]),
            ("Arquitetura", platform.machine()),
            ("Diretório de dados", str(self.data_dir)),
        )
        for label, value in details:
            self._label(label + ": " + value).pack(fill=tk.X, pady=7)

    def _images(self):
        preview = self._label("Escolhe uma imagem para a pré-visualizar.")
        preview.pack(fill=tk.BOTH, expand=True, pady=10)
        self.image_preview: Optional[tk.PhotoImage] = None

        def open_image():
            selected = filedialog.askopenfilename(
                initialdir=str(self.data_dir),
                filetypes=(("Imagens", "*.png *.gif *.ppm *.pgm"), ("Todos", "*")),
            )
            if not selected:
                return
            try:
                image = tk.PhotoImage(file=selected)
            except tk.TclError as error:
                messagebox.showerror("Imagens", "Não foi possível abrir: " + str(error))
                return
            preview.configure(image=image, text="")
            self.image_preview = image

        self._button(self.body, "Abrir imagem", open_image).pack(anchor="w")

    def _paixel(self):
        self._label(
            "Abre o chat oficial da PAixel no navegador. Nenhuma pergunta será "
            "enviada automaticamente."
        ).pack(fill=tk.X, pady=(20, 12))
        def open_paixel():
            opened = webbrowser.open_new_tab(
                "https://pixlet.netlify.app/pixelapps/aplica%C3%A7%C3%B5espremium/"
                "paixel/html-ai-project/"
            )
            if not opened:
                messagebox.showerror(
                    "PAixel AI",
                    "Não foi possível abrir o navegador predefinido.",
                )

        self._button(
            self.body,
            "Abrir PAixel",
            open_paixel,
        ).pack(anchor="w")

    def run(self):
        self.root.mainloop()


def run_app(app_id):
    CAAStoreApp(app_id).run()
