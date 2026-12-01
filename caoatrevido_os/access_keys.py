"""Hashing for paper-backed C_A OS activation tokens."""

import hashlib
import hmac
import re
import secrets
from pathlib import Path
from typing import Any, Dict, List, Sequence, cast

from .wiki import ERROR_TOKEN_INPUT, format_error


ACCESS_TOKEN_COUNT = 12
MIN_ACCESS_KEY_LENGTH = 12
PBKDF2_ITERATIONS = 180_000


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

    if any(len(value) < MIN_ACCESS_KEY_LENGTH for value in values):
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "Cada token do ficheiro precisa de ter pelo menos "
                + str(MIN_ACCESS_KEY_LENGTH)
                + " caracteres.",
            )
        )
    return values


def hash_access_keys(values: Sequence[str]) -> Dict[str, Any]:
    if len(values) != ACCESS_TOKEN_COUNT:
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "Configura exatamente 12 tokens de ativação.",
            )
        )
    if any(len(value) < MIN_ACCESS_KEY_LENGTH for value in values):
        raise ValueError(
            format_error(
                ERROR_TOKEN_INPUT,
                "Cada token de ativação precisa de pelo menos "
                + str(MIN_ACCESS_KEY_LENGTH)
                + " caracteres.",
            )
        )

    hashed_keys: List[Dict[str, str]] = []
    for value in values:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", value.encode("utf-8"), salt, PBKDF2_ITERATIONS
        )
        hashed_keys.append({"salt": salt.hex(), "digest": digest.hex()})
    return {
        "version": 1,
        "iterations": PBKDF2_ITERATIONS,
        "keys": hashed_keys,
    }


def verify_access_keys(values: Sequence[str], stored: Dict[str, Any]) -> bool:
    if len(values) != ACCESS_TOKEN_COUNT or stored.get("version") != 1:
        return False
    iterations = stored.get("iterations")
    records_value: Any = stored.get("keys")
    if not isinstance(iterations, int) or not 100_000 <= iterations <= 600_000:
        return False
    if not isinstance(records_value, list):
        return False
    records = cast(List[Any], records_value)
    if len(records) != len(values):
        return False

    for value, record in zip(values, records):
        if not isinstance(record, dict):
            return False
        record_data = cast(Dict[str, Any], record)
        salt_text = record_data.get("salt")
        digest_text = record_data.get("digest")
        if not isinstance(salt_text, str) or not isinstance(digest_text, str):
            return False
        try:
            salt = bytes.fromhex(salt_text)
            expected = bytes.fromhex(digest_text)
        except ValueError:
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", value.encode("utf-8"), salt, iterations
        )
        if not hmac.compare_digest(candidate, expected):
            return False
    return True