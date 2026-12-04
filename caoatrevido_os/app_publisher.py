"""Validation and transport for packages published to the public App Store."""

import base64
import json
import stat
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Dict

from .app_store import (
    MAX_APP_FILE_BYTES,
    MAX_APP_FILES,
    MAX_METADATA_BYTES,
    AppStoreError,
    AppStoreManager,
    is_valid_app_id,
)


MAX_PUBLISH_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_PUBLISH_PACKAGE_BYTES = 20 * 1024 * 1024
MAX_GITHUB_RESPONSE_BYTES = 10 * 1024 * 1024
GITHUB_REPOSITORY = "JeronymusAnonymus/ca-os-appstore"
GITHUB_BRANCH = "main"


class AppPublisherError(Exception):
    """Raised when an app package cannot be validated or published."""


@dataclass(frozen=True)
class AppPackage:
    app_id: str
    name: str
    version: str
    manifest: bytes
    files: Dict[str, bytes]


def load_app_package(archive_path: Path) -> AppPackage:
    archive_path = Path(archive_path)
    try:
        if archive_path.stat().st_size > MAX_PUBLISH_ARCHIVE_BYTES:
            raise AppPublisherError("O ZIP excede o limite de 25 MiB.")
        archive = zipfile.ZipFile(archive_path)
    except AppPublisherError:
        raise
    except (OSError, zipfile.BadZipFile) as error:
        raise AppPublisherError("Não foi possível ler o ZIP selecionado.") from error

    with archive:
        files: Dict[str, bytes] = {}
        package_id = ""
        total_size = 0
        file_count = 0
        for info in archive.infolist():
            path = info.filename
            if "\\" in path or ":" in path:
                raise AppPublisherError("O ZIP contém um caminho não seguro.")
            relative = PurePosixPath(path.rstrip("/"))
            if (
                relative.is_absolute()
                or not relative.parts
                or any(part in {"", ".", ".."} for part in relative.parts)
                or relative.as_posix() != path.rstrip("/")
            ):
                raise AppPublisherError(
                    "O ZIP tem de conter apenas apps/<id>/ e os ficheiros dessa app."
                )
            if info.is_dir() and relative.parts == ("apps",):
                continue
            if (
                len(relative.parts) < 2
                or relative.parts[0] != "apps"
                or not is_valid_app_id(relative.parts[1])
            ):
                raise AppPublisherError(
                    "O ZIP tem de conter apenas apps/<id>/ e os ficheiros dessa app."
                )
            current_id = relative.parts[1]
            if package_id and current_id != package_id:
                raise AppPublisherError("O ZIP só pode conter uma aplicação.")
            package_id = current_id
            if info.is_dir():
                continue
            if stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK:
                raise AppPublisherError("O ZIP não pode conter ligações simbólicas.")
            file_count += 1
            if file_count > MAX_APP_FILES + 1:
                raise AppPublisherError("O ZIP contém demasiados ficheiros.")
            if path in files:
                raise AppPublisherError("O ZIP contém caminhos duplicados.")
            expected_limit = (
                MAX_METADATA_BYTES
                if relative.parts[2:] == ("manifest.json",)
                else MAX_APP_FILE_BYTES
            )
            if info.file_size < 0 or info.file_size > expected_limit:
                raise AppPublisherError("Um ficheiro do ZIP excede o limite permitido.")
            try:
                with archive.open(info) as member:
                    content = member.read(expected_limit + 1)
            except (
                OSError,
                RuntimeError,
                NotImplementedError,
                zipfile.BadZipFile,
                zlib.error,
            ) as error:
                raise AppPublisherError(
                    "Não foi possível descomprimir um ficheiro do ZIP."
                ) from error
            if len(content) != info.file_size or len(content) > expected_limit:
                raise AppPublisherError("Um ficheiro do ZIP tem um tamanho inválido.")
            total_size += len(content)
            if total_size > MAX_PUBLISH_PACKAGE_BYTES:
                raise AppPublisherError("A app descomprimida excede 20 MiB.")
            files[path] = content

    manifest_path = "apps/" + package_id + "/manifest.json"
    manifest = files.get(manifest_path)
    if not package_id or manifest is None:
        raise AppPublisherError(
            "O ZIP tem de incluir apps/<id>/manifest.json."
        )
    try:
        app = AppStoreManager._catalog_entry_from_manifest(package_id, manifest)
    except AppStoreError as error:
        raise AppPublisherError("Manifesto inválido: " + str(error)) from error

    prefix = "apps/" + package_id + "/"
    package_files = {
        path[len(prefix) :]: content
        for path, content in files.items()
        if path.startswith(prefix) and path != manifest_path
    }
    if len(package_files) != len(files) - 1:
        raise AppPublisherError("O ZIP contém ficheiros fora da pasta da app.")
    try:
        manifest_value = json.loads(manifest.decode("utf-8"))
    except (UnicodeError, ValueError) as error:
        raise AppPublisherError("O manifesto não contém JSON válido.") from error
    declared_files = manifest_value.get("files")
    if not isinstance(declared_files, list):
        raise AppPublisherError("O manifesto tem de incluir uma lista files.")
    if set(package_files) != set(declared_files):
        raise AppPublisherError(
            "Os ficheiros do ZIP têm de corresponder exatamente à lista files do manifesto."
        )
    return AppPackage(
        package_id,
        app.name,
        AppStoreManager._manifest_text(manifest_value.get("version"), "version"),
        manifest,
        package_files,
    )


def publish_app_package(package: AppPackage, token: str) -> Dict[str, str]:
    token = token.strip()
    if not token or any(character.isspace() for character in token):
        raise AppPublisherError("Introduz um token GitHub válido.")

    repository_path = "/repos/" + GITHUB_REPOSITORY

    def request(method: str, path: str, payload: object = None) -> Dict[str, object]:
        data = (
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if payload is not None
            else None
        )
        github_request = urllib.request.Request(
            "https://api.github.com" + path,
            data=data,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": "Bearer " + token,
                "X-GitHub-Api-Version": "2022-11-28",
                **(
                    {"Content-Type": "application/json; charset=utf-8"}
                    if data is not None
                    else {}
                ),
            },
            method=method,
        )
        try:
            with urllib.request.urlopen(github_request, timeout=30) as response:
                body = response.read(MAX_GITHUB_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as error:
            if error.code in {401, 403, 404}:
                message = (
                    "O GitHub recusou o acesso; confirma o token e a permissão "
                    "Contents: Read and write para o repositório."
                )
            elif error.code == 422:
                message = (
                    "A branch mudou ou rejeitou a publicação; atualiza a App Store "
                    "e tenta novamente."
                )
            else:
                message = "O GitHub respondeu com HTTP " + str(error.code) + "."
            error.close()
            raise AppPublisherError(message) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise AppPublisherError(
                "Não foi possível contactar o GitHub: " + str(error)
            ) from error
        if len(body) > MAX_GITHUB_RESPONSE_BYTES:
            raise AppPublisherError("A resposta do GitHub excede o limite permitido.")
        try:
            value = json.loads(body.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise AppPublisherError("O GitHub devolveu uma resposta inválida.") from error
        if not isinstance(value, dict):
            raise AppPublisherError("O GitHub devolveu um formato inesperado.")
        return value

    def required_sha(value: object, description: str) -> str:
        if not isinstance(value, str) or len(value) != 40 or any(
            character not in "0123456789abcdefABCDEF" for character in value
        ):
            raise AppPublisherError("O GitHub devolveu " + description + " inválido.")
        return value

    branch = urllib.parse.quote(GITHUB_BRANCH, safe="")
    reference = request(
        "GET",
        repository_path + "/git/ref/heads/" + branch,
    )
    parent_sha = required_sha(
        reference.get("object", {}).get("sha")
        if isinstance(reference.get("object"), dict)
        else None,
        "uma referência",
    )
    parent = request("GET", repository_path + "/git/commits/" + parent_sha)
    base_tree = required_sha(
        parent.get("tree", {}).get("sha")
        if isinstance(parent.get("tree"), dict)
        else None,
        "uma árvore",
    )
    old_tree = request(
        "GET",
        repository_path + "/git/trees/" + base_tree + "?recursive=1",
    )
    old_entries = old_tree.get("tree")
    if old_tree.get("truncated") is True or not isinstance(old_entries, list):
        raise AppPublisherError("Não foi possível verificar os ficheiros atuais.")

    prefix = "apps/" + package.app_id + "/"
    package_files = {"manifest.json": package.manifest, **package.files}
    new_paths = {prefix + path for path in package_files}
    tree_entries = [
        {
            "path": entry["path"],
            "mode": "100644",
            "type": "blob",
            "sha": None,
        }
        for entry in old_entries
        if isinstance(entry, dict)
        and isinstance(entry.get("path"), str)
        and entry["path"].startswith(prefix)
        and entry.get("type") == "blob"
        and entry["path"] not in new_paths
    ]

    for path, content in sorted(package_files.items()):
        blob = request(
            "POST",
            repository_path + "/git/blobs",
            {
                "content": base64.b64encode(content).decode("ascii"),
                "encoding": "base64",
            },
        )
        blob_sha = required_sha(blob.get("sha"), "un blob")
        tree_entries.append(
            {
                "path": prefix + path,
                "mode": "100644",
                "type": "blob",
                "sha": blob_sha,
            }
        )

    tree = request(
        "POST",
        repository_path + "/git/trees",
        {"base_tree": base_tree, "tree": tree_entries},
    )
    tree_sha = required_sha(tree.get("sha"), "uma árvore")
    commit = request(
        "POST",
        repository_path + "/git/commits",
        {
            "message": "Publish app "
            + package.app_id
            + " v"
            + package.version,
            "tree": tree_sha,
            "parents": [parent_sha],
        },
    )
    commit_sha = required_sha(commit.get("sha"), "um commit")
    request(
        "PATCH",
        repository_path + "/git/refs/heads/" + branch,
        {"sha": commit_sha, "force": False},
    )
    return {
        "appId": package.app_id,
        "version": package.version,
        "commit": commit_sha,
    }
