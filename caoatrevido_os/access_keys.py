"""Loading and validating paper-backed C_A OS activation tokens."""

import hmac
import re
from pathlib import Path
from typing import List, Sequence

from .wiki import ERROR_TOKEN_INPUT, format_error


ACCESS_TOKEN_COUNT = 12
MIN_ACCESS_KEY_LENGTH = 12


def _validate_access_keys(values: Sequence[str]) -> List[str]:
    if len(values) != ACCESS_TOKEN_COUNT:
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "Configura exatamente 12 tokens de ativação.",
            )
        )
    if any(
        len(value) < MIN_ACCESS_KEY_LENGTH or "\n" in value or "\r" in value
        for value in values
    ):
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "Cada token de ativação precisa de pelo menos "
                + str(MIN_ACCESS_KEY_LENGTH)
                + " caracteres e ocupar uma só linha.",
            )
        )
    return list(values)


def serialize_access_keys(values: Sequence[str]) -> str:
    """Return the Firebase string format: one raw token per line."""
    return "\n".join(_validate_access_keys(values))


def parse_access_keys(value: str) -> List[str]:
    """Parse and validate the newline-delimited Firebase token string."""
    return _validate_access_keys([line.strip() for line in value.splitlines()])


def verify_access_keys(values: Sequence[str], stored: Sequence[str]) -> bool:
    try:
        entered = serialize_access_keys(values)
        expected = serialize_access_keys(stored)
    except ValueError:
        return False
    return hmac.compare_digest(entered, expected)


def load_access_keys_file(path: Path) -> List[str]:
    try:
        lines = [
            line.strip()
            for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
            if line.strip()
        ]
    except (OSError, UnicodeError) as error:
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "Não foi possível ler o ficheiro de tokens em UTF-8.",
            )
        ) from error

    if len(lines) != ACCESS_TOKEN_COUNT:
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "O ficheiro precisa de conter exatamente 12 tokens, um por linha.",
            )
        )

    numbered_lines = [
        re.fullmatch(r"(\d{1,2})\s*:\s*(\S.*)", line)
        for line in lines
    ]
    if any(numbered_lines) and not all(numbered_lines):
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "O ficheiro mistura linhas numeradas e tokens sem numeração.",
            )
        )

    if all(numbered_lines):
        values: List[str] = []
        for index, match in enumerate(numbered_lines, start=1):
            if match is None or int(match.group(1)) != index:
                raise ValueError(
                    format_error(
                        ERROR_TOKEN_INPUT,
                        "Os tokens numerados têm de estar pela ordem de 01 a 12.",
                    )
                )
            values.append(match.group(2).strip())
    else:
        values = lines

    return _validate_access_keys(values)