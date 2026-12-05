"""Validation helpers for C_A OS-specific file formats."""

import os
from urllib.parse import urlparse

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


CAONOTE_EXTENSION = ".caonote"
CAOURL_EXTENSION = ".caourl"
CAOFIDENCIAL_EXTENSION = ".caofidencial"
CONFIDENTIAL_MAGIC = b"CAOSEC\x01"
CONFIDENTIAL_SALT_BYTES = 16
CONFIDENTIAL_NONCE_BYTES = 12
CONFIDENTIAL_TAG_BYTES = 16
MIN_CONFIDENTIAL_PASSWORD_LENGTH = 12
MAX_CONFIDENTIAL_CONTENT_BYTES = 10 * 1024 * 1024
MAX_CONFIDENTIAL_FILE_BYTES = (
    len(CONFIDENTIAL_MAGIC)
    + CONFIDENTIAL_SALT_BYTES
    + CONFIDENTIAL_NONCE_BYTES
    + CONFIDENTIAL_TAG_BYTES
    + MAX_CONFIDENTIAL_CONTENT_BYTES
)


class ConfidentialFileError(ValueError):
    """Raised when confidential file data or its password is invalid."""


def parse_caourl(contents: str) -> str:
    """Return a safe HTTP(S) URL from a .caourl text file."""
    url = contents.strip()
    if (
        not url
        or len(url) > 2048
        or any(character.isspace() or not character.isprintable() for character in url)
    ):
        raise ValueError("O ficheiro .caourl deve conter um único URL válido.")

    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("O ficheiro .caourl contém um URL inválido.") from error

    if (
        parsed.scheme.casefold() not in {"http", "https"}
        or not parsed.netloc
        or not hostname
        or port == 0
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError(
            "Por segurança, .caourl aceita apenas URLs HTTP ou HTTPS sem credenciais."
        )
    return url


def _derive_confidential_key(password: str, salt: bytes) -> bytes:
    if len(password) < MIN_CONFIDENTIAL_PASSWORD_LENGTH:
        raise ConfidentialFileError(
            "A palavra-passe tem de ter pelo menos "
            + str(MIN_CONFIDENTIAL_PASSWORD_LENGTH)
            + " caracteres."
        )
    return Scrypt(
        salt=salt,
        length=32,
        n=2**15,
        r=8,
        p=1,
    ).derive(password.encode("utf-8"))


def encrypt_confidential_text(contents: str, password: str) -> bytes:
    plaintext = contents.encode("utf-8")
    if len(plaintext) > MAX_CONFIDENTIAL_CONTENT_BYTES:
        raise ConfidentialFileError("O texto excede o limite de 10 MiB.")

    salt = os.urandom(CONFIDENTIAL_SALT_BYTES)
    nonce = os.urandom(CONFIDENTIAL_NONCE_BYTES)
    key = _derive_confidential_key(password, salt)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, CONFIDENTIAL_MAGIC)
    return CONFIDENTIAL_MAGIC + salt + nonce + ciphertext


def decrypt_confidential_text(contents: bytes, password: str) -> str:
    header_size = (
        len(CONFIDENTIAL_MAGIC)
        + CONFIDENTIAL_SALT_BYTES
        + CONFIDENTIAL_NONCE_BYTES
    )
    if (
        len(contents) < header_size + CONFIDENTIAL_TAG_BYTES
        or len(contents) > MAX_CONFIDENTIAL_FILE_BYTES
        or not contents.startswith(CONFIDENTIAL_MAGIC)
    ):
        raise ConfidentialFileError("O ficheiro .caofidencial é inválido ou está danificado.")

    salt_start = len(CONFIDENTIAL_MAGIC)
    nonce_start = salt_start + CONFIDENTIAL_SALT_BYTES
    ciphertext_start = nonce_start + CONFIDENTIAL_NONCE_BYTES
    salt = contents[salt_start:nonce_start]
    nonce = contents[nonce_start:ciphertext_start]
    key = _derive_confidential_key(password, salt)
    try:
        plaintext = AESGCM(key).decrypt(
            nonce,
            contents[ciphertext_start:],
            CONFIDENTIAL_MAGIC,
        )
    except InvalidTag as error:
        raise ConfidentialFileError(
            "Palavra-passe incorreta ou ficheiro confidencial danificado."
        ) from error

    try:
        return plaintext.decode("utf-8")
    except UnicodeError as error:
        raise ConfidentialFileError(
            "O ficheiro confidencial não contém texto UTF-8 válido."
        ) from error
