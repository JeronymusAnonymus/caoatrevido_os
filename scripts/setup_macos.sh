#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ "$(uname -s)" != "Darwin" ]; then
    printf '%s\n' 'Este setup é apenas para macOS.' >&2
    exit 1
fi
if ! command -v brew >/dev/null 2>&1; then
    printf '%s\n' 'Instale o Homebrew antes: https://brew.sh' >&2
    exit 1
fi

brew install python-tk@3.13
BREW_PYTHON="$(brew --prefix python@3.13)/bin/python3.13"
if [ ! -x "$BREW_PYTHON" ]; then
    printf 'Não encontrei o Python do Homebrew em %s\n' "$BREW_PYTHON" >&2
    exit 1
fi

VENV="$PROJECT_ROOT/.venv-macos"
if [ ! -x "$VENV/bin/python" ]; then
    "$BREW_PYTHON" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install -r "$PROJECT_ROOT/requirements.txt"
"$VENV/bin/python" -c 'import tkinter, ttkbootstrap; print("Tkinter e ttkbootstrap prontos")'
printf '\nSetup concluído. Inicie com:\n  %s\n' "$VENV/bin/python $PROJECT_ROOT/main.py"