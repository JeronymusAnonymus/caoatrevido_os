"""GitHub main-branch update checks and safe application-file updates."""

import hashlib
import io
import json
import os
import stat
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, cast


GITHUB_API = "https://api.github.com/repos/JeronymusAnonymus/caoatrevido_os"
REQUEST_TIMEOUT_SECONDS = 15
MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
ROOT_UPDATE_FILES = {
    "main.py",
    "C_A_OS.bat",
    "C_A_OS.command",
    "RUN_THIS_FIRST.bat",
    "RUN_THIS_FIRST.ps1",
    "requirements.txt",
    "bootlogo.png",
}

# The OS lives in this folder of the repository (the site lives in
# site/ at the repo root). GitHub tree and zipball paths carry this
# prefix; local paths managed here are relative to it.
OS_FOLDER = "cao_atrevido_os"


def git_blob_sha(content: bytes) -> str:
    header = ("blob %d\0" % len(content)).encode("ascii")
    return hashlib.sha1(header + content).hexdigest()


class UpdateError(Exception):
    """Raised when an update cannot be verified or installed."""


@dataclass(frozen=True)
class UpdateInfo:
    commit: str
    files: Dict[str, str]
    changed_files: List[str]

    @property
    def available(self) -> bool:
        return bool(self.changed_files)


class GitHubUpdater:
    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()

    @staticmethod
    def _fetch_bytes(url: str) -> bytes:
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "C-A-OS-Updater",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=REQUEST_TIMEOUT_SECONDS
            ) as response:
                data = response.read(MAX_DOWNLOAD_BYTES + 1)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise UpdateError(
                    "GitHub devolveu 404. Confirma que o repositório está público."
                ) from error
            raise UpdateError(
                "GitHub devolveu HTTP " + str(error.code) + "."
            ) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise UpdateError(
                "Não foi possível ligar ao GitHub: " + str(error)
            ) from error
        if len(data) > MAX_DOWNLOAD_BYTES:
            raise UpdateError("O pacote de atualização excede o limite de tamanho.")
        return data

    @classmethod
    def _fetch_json(cls, url: str) -> Dict[str, Any]:
        try:
            value = json.loads(cls._fetch_bytes(url).decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise UpdateError("O GitHub devolveu uma resposta JSON inválida.") from error
        if not isinstance(value, dict):
            raise UpdateError("O GitHub devolveu um formato de resposta inesperado.")
        return cast(Dict[str, Any], value)

    @staticmethod
    def _strip_os_folder(path: str) -> Optional[str]:
        """Repo-tree path -> path relative to the OS folder, or None.

        Only files under cao_atrevido_os/ belong to the OS update: the
        site (site/) and repo-root files (netlify.toml, AGENTS.md) are
        never managed by the updater.
        """
        prefix = OS_FOLDER + "/"
        if not path.startswith(prefix):
            return None
        stripped = path[len(prefix):]
        return stripped or None

    @staticmethod
    def _is_managed_file(path: str) -> bool:
        if path in ROOT_UPDATE_FILES:
            return True
        if "\\" in path:
            return False
        parts = PurePosixPath(path).parts
        return (
            all(part not in {"", ".", ".."} for part in parts)
            and (
                path.startswith("icons/")
                or path.startswith("assets/fonts/")
                or (
                    path.startswith("caoatrevido_os/")
                    and "__pycache__" not in parts
                    and not path.endswith((".pyc", ".pyo"))
                )
            )
        )

    def _run_git(self, arguments: List[str]) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                ["git"] + arguments,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise UpdateError("Não foi possível executar o Git: " + str(error)) from error

    def _has_git_checkout(self) -> bool:
        # In a git clone the .git directory is at the repo root, which
        # is the parent of the OS folder; a bare OS-folder download
        # has no .git at all and updates via the zipball instead.
        return (self.project_root / ".git").exists() or (
            self.project_root.parent / ".git"
        ).exists()

    def _local_git_commit(self) -> Optional[str]:
        if not self._has_git_checkout():
            return None
        result = self._run_git(["rev-parse", "HEAD"])
        if result.returncode != 0:
            raise UpdateError("Não foi possível identificar o commit local do Git.")
        return result.stdout.strip()

    def check(self) -> UpdateInfo:
        commit_info = self._fetch_json(GITHUB_API + "/commits/main")
        commit = commit_info.get("sha")
        if not isinstance(commit, str) or len(commit) != 40:
            raise UpdateError("O GitHub não devolveu um SHA de commit válido.")
        if any(character not in "0123456789abcdef" for character in commit.lower()):
            raise UpdateError("O GitHub devolveu um SHA de commit inválido.")
        if self._local_git_commit() == commit:
            return UpdateInfo(commit, {}, [])

        tree_info = self._fetch_json(
            GITHUB_API + "/git/trees/" + commit + "?recursive=1"
        )
        if tree_info.get("truncated") is True:
            raise UpdateError("A árvore do repositório GitHub está truncada.")
        entries_value = tree_info.get("tree")
        if not isinstance(entries_value, list):
            raise UpdateError("O GitHub não devolveu a árvore de ficheiros.")
        entries = cast(List[Any], entries_value)

        files: Dict[str, str] = {}
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            entry = cast(Dict[str, Any], entry)
            path = entry.get("path")
            if not isinstance(path, str):
                continue
            # GitHub tree paths are repo-relative (cao_atrevido_os/...);
            # managed files are relative to the OS folder.
            path = self._strip_os_folder(path)
            if path is None or not self._is_managed_file(path):
                continue
            if entry.get("type") != "blob" or entry.get("mode") not in {
                "100644",
                "100755",
            }:
                raise UpdateError("Ficheiro de aplicação não suportado: " + path)
            sha = entry.get("sha")
            if not isinstance(sha, str) or len(sha) != 40:
                raise UpdateError("Hash GitHub inválido para " + path + ".")
            files[path] = sha
        if not files:
            raise UpdateError("Não foram encontrados ficheiros da aplicação no GitHub.")

        changed_files: List[str] = []
        for relative_path, expected_sha in files.items():
            local_path = self.project_root.joinpath(
                *PurePosixPath(relative_path).parts
            )
            try:
                if local_path.is_symlink() or not local_path.is_file():
                    changed_files.append(relative_path)
                    continue
                local_sha = git_blob_sha(local_path.read_bytes())
            except OSError as error:
                raise UpdateError(
                    "Não foi possível verificar " + relative_path + ": " + str(error)
                ) from error
            if local_sha != expected_sha:
                changed_files.append(relative_path)
        return UpdateInfo(commit, files, sorted(changed_files))

    def install(self, update: UpdateInfo) -> int:
        if not update.available:
            return 0
        if self._has_git_checkout():
            return self._install_git_update(update)
        archive_data = self._fetch_bytes(
            GITHUB_API + "/zipball/" + update.commit
        )
        try:
            archive = zipfile.ZipFile(io.BytesIO(archive_data))
        except (OSError, zipfile.BadZipFile) as error:
            raise UpdateError("O arquivo de atualização do GitHub está inválido.") from error

        staged: Dict[str, bytes] = {}
        expected_paths = set(update.changed_files)
        total_size = 0
        try:
            with archive:
                for entry in archive.infolist():
                    if entry.is_dir():
                        continue
                    if "\\" in entry.filename:
                        raise UpdateError("O arquivo contém um caminho não seguro.")
                    parts = PurePosixPath(entry.filename).parts
                    if (
                        len(parts) < 2
                        or any(part in {"", ".", ".."} for part in parts)
                        or PurePosixPath(entry.filename).is_absolute()
                    ):
                        raise UpdateError("O arquivo contém um caminho não seguro.")
                    relative_path = PurePosixPath(*parts[1:]).as_posix()
                    # Zipball paths are repo-relative; strip the OS
                    # folder prefix (entries outside it are not ours).
                    relative_path = self._strip_os_folder(relative_path)
                    if relative_path is None:
                        continue
                    if relative_path not in expected_paths:
                        continue
                    mode = entry.external_attr >> 16
                    if stat.S_ISLNK(mode):
                        raise UpdateError("O arquivo contém um link simbólico não permitido.")
                    if entry.file_size > MAX_DOWNLOAD_BYTES:
                        raise UpdateError("Um ficheiro da atualização é demasiado grande.")
                    total_size += entry.file_size
                    if total_size > MAX_DOWNLOAD_BYTES:
                        raise UpdateError("O conteúdo da atualização é demasiado grande.")
                    content = archive.read(entry)
                    if git_blob_sha(content) != update.files[relative_path]:
                        raise UpdateError(
                            "A verificação de integridade falhou para "
                            + relative_path
                            + "."
                        )
                    staged[relative_path] = content
        except (OSError, RuntimeError, zipfile.BadZipFile) as error:
            raise UpdateError("Não foi possível ler o pacote de atualização.") from error

        missing_paths = expected_paths.difference(staged)
        if missing_paths:
            raise UpdateError(
                "Faltam ficheiros no pacote: " + ", ".join(sorted(missing_paths))
            )
        self._replace_files(staged)
        return len(staged)

    def _install_git_update(self, update: UpdateInfo) -> int:
        status = self._run_git(["status", "--porcelain", "--untracked-files=normal"])
        if status.returncode != 0:
            raise UpdateError("Não foi possível verificar alterações locais no Git.")
        if status.stdout.strip():
            raise UpdateError(
                "A cópia Git tem alterações locais. Guarda-as ou faz commit antes "
                "de atualizar, para não perder trabalho."
            )

        remote_url = (
            "https://github.com/JeronymusAnonymus/caoatrevido_os.git"
        )
        fetch = self._run_git(["fetch", "--quiet", remote_url, "main"])
        if fetch.returncode != 0:
            raise UpdateError(
                "Não foi possível descarregar a branch main do GitHub: "
                + fetch.stderr.strip()
            )
        fetched_commit = self._run_git(["rev-parse", "FETCH_HEAD"])
        if fetched_commit.returncode != 0:
            raise UpdateError("O Git não conseguiu identificar a atualização.")
        target_commit = fetched_commit.stdout.strip()
        if target_commit != update.commit:
            raise UpdateError(
                "A branch main mudou durante a verificação. Executa update_check novamente."
            )

        current_commit = self._run_git(["rev-parse", "HEAD"])
        if current_commit.returncode != 0:
            raise UpdateError("Não foi possível identificar o commit local do Git.")
        if current_commit.stdout.strip() == target_commit:
            return 0
        is_fast_forward = self._run_git(
            ["merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD"]
        )
        if is_fast_forward.returncode != 0:
            raise UpdateError(
                "A cópia local não pode ser atualizada em segurança por fast-forward."
            )
        changed_files = self._run_git(
            ["diff", "--name-only", "HEAD", "FETCH_HEAD"]
        )
        if changed_files.returncode != 0:
            raise UpdateError("Não foi possível listar os ficheiros da atualização.")
        merge = self._run_git(["merge", "--ff-only", "FETCH_HEAD"])
        if merge.returncode != 0:
            raise UpdateError(
                "O Git não conseguiu aplicar a atualização: " + merge.stderr.strip()
            )
        return len([line for line in changed_files.stdout.splitlines() if line])

    def _replace_files(self, files: Dict[str, bytes]) -> None:
        root = self.project_root.resolve()
        backups: Dict[str, Optional[bytes]] = {}
        destinations: Dict[str, Path] = {}
        for relative_path in files:
            parts = PurePosixPath(relative_path).parts
            if not self._is_managed_file(relative_path):
                raise UpdateError("Atualização fora dos ficheiros permitidos.")
            destination = root.joinpath(*parts)
            current = root
            for part in parts:
                current = current / part
                if current.is_symlink():
                    raise UpdateError(
                        "Não será substituído um caminho simbólico: " + relative_path
                    )
            try:
                destination.resolve().relative_to(root)
                backups[relative_path] = (
                    destination.read_bytes() if destination.is_file() else None
                )
            except (OSError, ValueError) as error:
                raise UpdateError(
                    "Caminho local inválido para " + relative_path + "."
                ) from error
            destinations[relative_path] = destination

        replaced: List[str] = []
        try:
            for relative_path, content in files.items():
                destination = destinations[relative_path]
                destination.parent.mkdir(parents=True, exist_ok=True)
                descriptor, temporary_name = tempfile.mkstemp(
                    prefix=".cao-update-", dir=str(destination.parent)
                )
                try:
                    with os.fdopen(descriptor, "wb") as temporary_file:
                        temporary_file.write(content)
                    os.replace(temporary_name, str(destination))
                finally:
                    if os.path.exists(temporary_name):
                        os.unlink(temporary_name)
                replaced.append(relative_path)
        except OSError as error:
            rollback_errors: List[str] = []
            for relative_path in reversed(replaced):
                destination = destinations[relative_path]
                previous_content = backups[relative_path]
                try:
                    if previous_content is None:
                        destination.unlink(missing_ok=True)
                    else:
                        descriptor, temporary_name = tempfile.mkstemp(
                            prefix=".cao-rollback-", dir=str(destination.parent)
                        )
                        with os.fdopen(descriptor, "wb") as temporary_file:
                            temporary_file.write(previous_content)
                        os.replace(temporary_name, str(destination))
                except OSError:
                    rollback_errors.append(relative_path)
            message = "A atualização falhou ao escrever ficheiros: " + str(error)
            if rollback_errors:
                message += " A reposição falhou para: " + ", ".join(rollback_errors)
            raise UpdateError(message) from error
