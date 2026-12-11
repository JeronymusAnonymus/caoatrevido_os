"""Install, update, and launch the Pixlet-Go browser in an isolated environment."""

import hashlib
import json
import os
import re
import subprocess
import sys
import sysconfig
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Optional, cast

from .updater import git_blob_sha


GITHUB_API = "https://api.github.com/repos/MCAI14/Pixlet-Go"
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 20
MANAGED_FILES = (
    "qt_browser.py",
    "media_compat.py",
    "firebase_sync.py",
    "requirements.txt",
)


class PixletGoError(Exception):
    """Raised when the Pixlet-Go app cannot be checked, installed, or launched."""


@dataclass(frozen=True)
class PixletGoUpdate:
    commit: str
    available: bool


class PixletGoUpdater:
    def __init__(self, install_root: Path) -> None:
        self.install_root = Path(install_root).resolve()
        self.source_dir = self.install_root / "source"
        self.venv_dir = self.install_root / "venv"
        self.metadata_path = self.install_root / "installed.json"

    @property
    def python_executable(self) -> Path:
        if sysconfig.get_platform().startswith("win"):
            return self.venv_dir / "Scripts" / "python.exe"
        return self.venv_dir / "bin" / "python"

    @staticmethod
    def _fetch_bytes(url: str) -> bytes:
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "C-A-OS-Pixlet-Go",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=REQUEST_TIMEOUT_SECONDS
            ) as response:
                data = response.read(MAX_DOWNLOAD_BYTES + 1)
        except urllib.error.HTTPError as error:
            raise PixletGoError(
                "GitHub devolveu HTTP " + str(error.code) + " ao consultar o Pixlet-Go."
            ) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise PixletGoError(
                "Não foi possível ligar ao GitHub para consultar o Pixlet-Go: "
                + str(error)
            ) from error
        if len(data) > MAX_DOWNLOAD_BYTES:
            raise PixletGoError("O ficheiro do Pixlet-Go excede o limite de tamanho.")
        return data

    @classmethod
    def _fetch_json(cls, url: str) -> Dict[str, Any]:
        try:
            value = json.loads(cls._fetch_bytes(url).decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise PixletGoError("O GitHub devolveu JSON inválido para o Pixlet-Go.") from error
        if not isinstance(value, dict):
            raise PixletGoError("O GitHub devolveu um formato de resposta inesperado.")
        return cast(Dict[str, Any], value)

    @staticmethod
    def _valid_commit(value: object) -> bool:
        return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{40}", value) is not None

    def _read_metadata(self) -> Dict[str, Any]:
        try:
            value = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (UnicodeError, ValueError) as error:
            raise PixletGoError("O registo local da instalação Pixlet-Go está inválido.") from error
        if not isinstance(value, dict):
            raise PixletGoError("O registo local da instalação Pixlet-Go está inválido.")
        return cast(Dict[str, Any], value)

    def is_installed(self) -> bool:
        metadata = self._read_metadata()
        return (
            self._valid_commit(metadata.get("commit"))
            and self.source_dir.joinpath("qt_browser.py").is_file()
            and self.python_executable.is_file()
        )

    def check(self) -> PixletGoUpdate:
        commit_info = self._fetch_json(GITHUB_API + "/commits/main")
        commit = commit_info.get("sha")
        if not self._valid_commit(commit):
            raise PixletGoError("O GitHub não devolveu um SHA de commit válido.")
        commit = cast(str, commit).lower()
        metadata = self._read_metadata()
        available = not self.is_installed() or metadata.get("commit") != commit
        return PixletGoUpdate(commit, available)

    def install(
        self,
        update: PixletGoUpdate,
        output_fn: Optional[Callable[[str], None]] = None,
    ) -> int:
        if not self._valid_commit(update.commit):
            raise PixletGoError("O SHA de atualização do Pixlet-Go é inválido.")
        self.install_root.mkdir(parents=True, exist_ok=True)
        tree_info = self._fetch_json(
            GITHUB_API + "/git/trees/" + update.commit + "?recursive=1"
        )
        if tree_info.get("truncated") is True:
            raise PixletGoError("A árvore de ficheiros Pixlet-Go está truncada.")
        tree = tree_info.get("tree")
        if not isinstance(tree, list):
            raise PixletGoError("O GitHub não devolveu a árvore de ficheiros Pixlet-Go.")

        entries: Dict[str, Dict[str, Any]] = {}
        for value in cast(List[Any], tree):
            if not isinstance(value, dict):
                continue
            entry = cast(Dict[str, Any], value)
            path = entry.get("path")
            if isinstance(path, str) and path in MANAGED_FILES:
                entries[path] = entry

        if any(path not in entries for path in MANAGED_FILES):
            raise PixletGoError(
                "A branch main não contém todos os ficheiros necessários ao browser."
            )

        contents: Dict[str, bytes] = {}
        for path in MANAGED_FILES:
            entry = entries[path]
            sha = entry.get("sha")
            if (
                entry.get("type") != "blob"
                or entry.get("mode") != "100644"
                or not isinstance(sha, str)
                or re.fullmatch(r"[0-9a-fA-F]{40}", sha) is None
            ):
                raise PixletGoError("Entrada inválida na árvore Pixlet-Go: " + path)
            safe_path = PurePosixPath(path)
            if (
                safe_path.is_absolute()
                or "\\" in path
                or any(part in {"", ".", ".."} for part in safe_path.parts)
            ):
                raise PixletGoError("O GitHub devolveu um caminho não seguro: " + path)
            url = (
                "https://raw.githubusercontent.com/MCAI14/Pixlet-Go/"
                + update.commit
                + "/"
                + path
            )
            content = self._fetch_bytes(url)
            if git_blob_sha(content) != sha:
                raise PixletGoError(
                    "O hash GitHub não corresponde ao ficheiro Pixlet-Go: " + path
                )
            contents[path] = content

        stage_parent = self.install_root
        with tempfile.TemporaryDirectory(
            prefix=".pixlet-stage-", dir=str(stage_parent)
        ) as temporary_directory:
            stage = Path(temporary_directory)
            for path, content in contents.items():
                staged_path = stage.joinpath(*PurePosixPath(path).parts)
                staged_path.parent.mkdir(parents=True, exist_ok=True)
                staged_path.write_bytes(content)

            self.source_dir.mkdir(parents=True, exist_ok=True)
            for path in MANAGED_FILES:
                staged_path = stage.joinpath(*PurePosixPath(path).parts)
                target_path = self.source_dir.joinpath(*PurePosixPath(path).parts)
                os.replace(str(staged_path), str(target_path))

        requirements_hash = hashlib.sha256(contents["requirements.txt"]).hexdigest()
        self._prepare_environment(requirements_hash, output_fn)
        self._write_metadata(update.commit, requirements_hash)
        return len(contents)

    def _prepare_environment(
        self,
        requirements_hash: str,
        output_fn: Optional[Callable[[str], None]],
    ) -> None:
        if not self.python_executable.is_file():
            if output_fn is not None:
                output_fn("A criar um ambiente Python isolado para o Pixlet-Go...")
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "venv", str(self.venv_dir)],
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                raise PixletGoError(
                    "Não foi possível criar o ambiente Python do Pixlet-Go: "
                    + str(error)
                ) from error
            if result.returncode != 0:
                detail = (result.stderr or result.stdout).strip()
                raise PixletGoError(
                    "Falha ao criar o ambiente Python do Pixlet-Go."
                    + ((" " + detail[-2000:]) if detail else "")
                )

        metadata = self._read_metadata()
        if metadata.get("requirements_sha256") == requirements_hash:
            return
        if output_fn is not None:
            output_fn("A instalar dependências isoladas do Pixlet-Go; pode demorar...")
        try:
            result = subprocess.run(
                [
                    str(self.python_executable),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "-r",
                    str(self.source_dir / "requirements.txt"),
                ],
                cwd=str(self.source_dir),
                capture_output=True,
                text=True,
                timeout=1800,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PixletGoError(
                "Não foi possível instalar as dependências do Pixlet-Go: "
                + str(error)
            ) from error
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise PixletGoError(
                "Falha ao instalar as dependências do Pixlet-Go."
                + ((" " + detail[-4000:]) if detail else "")
            )

    def _write_metadata(self, commit: str, requirements_hash: str) -> None:
        temporary_path = self.metadata_path.with_suffix(".tmp")
        try:
            temporary_path.write_text(
                json.dumps(
                    {
                        "commit": commit,
                        "requirements_sha256": requirements_hash,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            os.replace(str(temporary_path), str(self.metadata_path))
        except (OSError, TypeError, ValueError) as error:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
            raise PixletGoError(
                "Não foi possível guardar a versão instalada do Pixlet-Go: "
                + str(error)
            ) from error

    def launch(self) -> subprocess.Popen:
        if not self.is_installed():
            raise PixletGoError(
                "O Pixlet-Go ainda não está instalado. Usa pixlet-go para o preparar."
            )
        arguments = [
            str(self.python_executable),
            str(self.source_dir / "qt_browser.py"),
        ]
        options: Dict[str, Any] = {"cwd": str(self.source_dir)}
        if os.name == "nt":
            options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            return subprocess.Popen(arguments, **options)
        except (OSError, ValueError) as error:
            raise PixletGoError(
                "Não foi possível iniciar o Pixlet-Go: " + str(error)
            ) from error
