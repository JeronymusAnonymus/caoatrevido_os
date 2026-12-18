"""Verified downloads and isolated runtimes for optional C_A OS apps."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import venv
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Optional, Set, cast

from .updater import git_blob_sha


APP_STORE_REPOSITORY = "JeronymusAnonymus/ca-os-appstore"
APP_STORE_BRANCH = "main"
APP_STORE_API = "https://api.github.com/repos/" + APP_STORE_REPOSITORY
APP_STORE_RAW = "https://raw.githubusercontent.com/" + APP_STORE_REPOSITORY
REQUEST_TIMEOUT_SECONDS = 20
MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_APP_FILE_BYTES = 10 * 1024 * 1024
MAX_APP_TOTAL_BYTES = 30 * 1024 * 1024
MAX_APP_FILES = 50
SHARED_RUNTIME_PATH = "runtime/caos_app_runtime.py"
SHARED_RUNTIME_FILENAME = "caos_app_runtime.py"
DEPENDENCY_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9_.-]*(?:[<>=!~]=?[A-Za-z0-9][A-Za-z0-9_.-]*)?$"
)
APP_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
WINDOWS_RESERVED_NAMES = {
    "aux",
    "con",
    "nul",
    "prn",
    *(f"com{number}" for number in range(1, 10)),
    *(f"lpt{number}" for number in range(1, 10)),
}


def is_valid_app_id(value: str) -> bool:
    return (
        APP_ID_PATTERN.fullmatch(value) is not None
        and value not in WINDOWS_RESERVED_NAMES
    )


@dataclass(frozen=True)
class StoreApp:
    app_id: str
    name: str
    description: str


STORE_CATALOG = (
    StoreApp("codepode", "CodePode", "Editor de texto e código do C_A OS."),
    StoreApp("calculator", "Calculadora científica", "Calculadora para o desktop."),
    StoreApp("games", "Jogos offline", "Jogos locais sem ligação à Internet."),
    StoreApp("calendar", "Calendário", "Calendário mensal para o desktop."),
    StoreApp("tasks", "Lista de tarefas", "Gestor local de tarefas."),
    StoreApp("timer", "Temporizador", "Contagem decrescente."),
    StoreApp("stopwatch", "Cronómetro", "Cronómetro com controlos."),
    StoreApp("converter", "Conversor de unidades", "Conversão de unidades comuns."),
    StoreApp("colors", "Paleta de cores", "Escolha e visualização de cores."),
    StoreApp("text_stats", "Estatísticas de texto", "Análise local de texto."),
    StoreApp("random", "Números aleatórios", "Geração local de números aleatórios."),
    StoreApp("system", "Informação do sistema", "Resumo das informações do sistema."),
    StoreApp("images", "Visualizador de imagens", "Visualização de imagens locais."),
    StoreApp("pomodoro", "Pomodoro", "Temporizador de foco."),
    StoreApp("paixel", "PAixel AI", "Atalho para o chat web oficial da PAixel."),
    StoreApp("memory", "Jogo da memória", "Jogo de pares de cartas."),
    StoreApp(
        "passwords",
        "Gerador de palavras-passe",
        "Geração local de palavras-passe fortes.",
    ),
    StoreApp("morse", "Código Morse", "Tradução entre texto e código Morse."),
    StoreApp("snake", "Cobra", "Jogo da cobra offline."),    StoreApp("notas_rapidas", "Notas rápidas", "Notas curtas guardadas localmente."),
    StoreApp("lista_compras", "Lista de compras", "Lista de compras guardada localmente."),
    StoreApp("habitos", "Hábitos", "Regista hábitos diários e sequências."),
    StoreApp("diario", "Diário", "Diário pessoal guardado localmente."),
    StoreApp("despesas", "Despesas", "Regista despesas e vê o total."),
    StoreApp("orcamento", "Orçamento mensal", "Planeia o orçamento do mês."),
    StoreApp("moedas", "Conversor de moedas", "Converte moedas com taxas offline indicativas."),
    StoreApp("bases", "Bases numéricas", "Converte entre binário, octal, decimal e hexadecimal."),
    StoreApp("binario", "Texto binário", "Texto para binário e vice-versa."),
    StoreApp("romano", "Números romanos", "Converte números romanos e árabes."),
    StoreApp("percentagens", "Percentagens", "Cálculos rápidos de percentagens."),
    StoreApp("regra_tres", "Regra de três", "Resolve regras de três simples."),
    StoreApp("imc", "IMC", "Calcula o índice de massa corporal."),
    StoreApp("idade", "Idade exata", "Idade exata em anos, meses e dias."),
    StoreApp("datas", "Diferença de datas", "Dias entre duas datas."),
    StoreApp("fuso", "Fusos horários", "Hora em várias cidades (offsets fixos)."),
    StoreApp("uuid", "Gerador UUID", "Gera identificadores UUID v4."),
    StoreApp("nomes", "Gerador de nomes", "Nomes aleatórios para personagens e projetos."),
    StoreApp("dados", "Dados", "Lança dados de vários tamanhos."),
    StoreApp("cara_coroa", "Cara ou coroa", "Lança uma moeda."),
    StoreApp("roleta", "Roleta de escolhas", "Escolhe uma opção da tua lista."),
    StoreApp("frase_passe", "Frase-passe", "Gera frases-passe fáceis de memorizar."),
    StoreApp("json_format", "JSON formatador", "Formata e valida JSON."),
    StoreApp("regex", "Regex tester", "Testa expressões regulares em texto."),
    StoreApp("markdown", "Markdown", "Pré-visualização simples de Markdown."),
    StoreApp("maiusculas", "Maiúsculas e minúsculas", "Transforma o caso do texto."),
    StoreApp("inverter", "Inverter texto", "Inverte texto e palavras."),
    StoreApp("lorem", "Lorem ipsum", "Texto de exemplo em português."),
    StoreApp("hash_texto", "Hash de texto", "MD5, SHA-1 e SHA-256 de um texto."),
    StoreApp("base64", "Base64", "Codifica e descodifica Base64."),
    StoreApp("codigo_barras", "Código de barras", "Gera códigos de barras Code 39."),
    StoreApp("ip_local", "IP local", "Endereço IP e nome da máquina na rede local."),
    StoreApp("disco", "Espaço em disco", "Espaço livre e usado no disco."),
    StoreApp("agua", "Água por dia", "Quantidade de água recomendada por dia."),
    StoreApp("tabuada", "Tabuada", "Pratica a tabuada."),
    StoreApp("flashcards", "Flashcards", "Cartões de estudo guardados localmente."),
    StoreApp("quiz_mat", "Quiz de matemática", "Perguntas rápidas de matemática."),
    StoreApp("capitais", "Capitais do mundo", "Quiz de capitais de países."),
    StoreApp("forca", "Jogo da forca", "Adivinha a palavra letra a letra."),
    StoreApp("adivinha", "Adivinha o número", "Adivinha o número secreto."),
    StoreApp("reacao", "Teste de reação", "Mede o teu tempo de reação."),
    StoreApp("campo_minado", "Campo minado", "Evita as minas e limpa o campo."),
    StoreApp("grelha2048", "2048", "Junta números iguais até ao 2048."),
    StoreApp("sudoku", "Sudoku", "Sudoku gerado com verificação."),
    StoreApp("desenho", "Desenho", "Tela de desenho livre."),
    StoreApp("piano", "Piano", "Piano de uma oitava com som."),
    StoreApp("metronomo", "Metrónomo", "Metrónomo com BPM ajustável."),
    StoreApp("nether_coords", "Coordenadas Nether", "Converte coordenadas Overworld e Nether."),
    StoreApp("encantamentos", "Encantamentos Minecraft", "Guia offline de encantamentos."),
    StoreApp("receitas_mc", "Receitas Minecraft", "Guia offline de receitas de crafting."),
    StoreApp("gorjeta", "Gorjeta e divisão", "Calcula gorjeta e divide a conta por pessoas."),
    StoreApp("desconto", "Desconto", "Preço final depois de um desconto."),
    StoreApp("combustivel", "Combustível", "Custo e consumo de uma viagem de carro."),
    StoreApp("velocidade", "Velocidade e ritmo", "Converte km/h, m/s e ritmo por km."),
    StoreApp("temperatura", "Temperatura", "Converte Celsius, Fahrenheit e Kelvin."),
    StoreApp("geometria", "Geometria", "Área e perímetro de retângulo e círculo."),
    StoreApp("pitagoras", "Pitágoras", "Hipotenusa e catetos de um triângulo retângulo."),
    StoreApp("equacao2", "Equação quadrática", "Raízes de ax²+bx+c=0."),
    StoreApp("media_notas", "Média de notas", "Média simples e ponderada de notas."),
    StoreApp("primos", "Números primos", "Testa primalidade e encontra o primo seguinte."),
    StoreApp("fatorial", "Fatorial", "Fatorial e combinações de um número."),
    StoreApp("mdc_mmc", "MDC e MMC", "Máximo divisor comum e mínimo múltiplo comum."),
    StoreApp("fracoes", "Frações", "Simplifica frações e mostra o decimal."),
    StoreApp("tempo_viagem", "Tempo de viagem", "Tempo estimado por distância e velocidade."),
    StoreApp("calorias", "Calorias diárias", "Estimativa de calorias diárias (indicativa)."),
    StoreApp("sono", "Ciclos de sono", "Horas de deitar para acordar em ciclos de 90 min."),
    StoreApp("bateria", "Tempo de carga", "Estimativa do tempo para carregar uma bateria."),
    StoreApp("conversor_tempo", "Conversor de tempo", "Segundos, minutos, horas e dias."),
    StoreApp("silabas", "Contador de sílabas", "Estimativa de sílabas de uma palavra ou frase."),
    StoreApp("quiz_bandeiras", "Quiz de bandeiras", "Adivinha o país pelas cores da bandeira."),
)
STORE_APP_BY_ID = {app.app_id: app for app in STORE_CATALOG}


class AppStoreError(Exception):
    """Raised when an app package cannot be verified, installed, or launched."""


@dataclass(frozen=True)
class InstalledApp:
    app_id: str
    name: str
    version: str
    commit: str
    entrypoint: str


class AppStoreManager:
    def __init__(self, install_root: Path) -> None:
        self.install_root = Path(install_root).resolve()
        self.metadata_path = self.install_root / "installed.json"
        self._running_processes: List[subprocess.Popen[bytes]] = []

    @staticmethod
    def _fetch_bytes(url: str, limit: int) -> bytes:
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "C-A-OS-App-Store",
            },
        )
        try:
            with urllib.request.urlopen(
                request, timeout=REQUEST_TIMEOUT_SECONDS
            ) as response:
                body = response.read(limit + 1)
        except urllib.error.HTTPError as error:
            raise AppStoreError(
                "O repositório App Store respondeu com HTTP "
                + str(error.code)
                + "."
            ) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise AppStoreError(
                "Não foi possível consultar o repositório App Store: " + str(error)
            ) from error
        if len(body) > limit:
            raise AppStoreError("A resposta do App Store excede o limite permitido.")
        return body

    @classmethod
    def _fetch_json(cls, url: str) -> Dict[str, Any]:
        try:
            value = json.loads(cls._fetch_bytes(url, MAX_METADATA_BYTES).decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise AppStoreError("O App Store devolveu JSON inválido.") from error
        if not isinstance(value, dict):
            raise AppStoreError("O App Store devolveu um formato de dados inesperado.")
        return cast(Dict[str, Any], value)

    def _latest_commit(self) -> str:
        info = self._fetch_json(
            APP_STORE_API + "/commits/" + urllib.parse.quote(APP_STORE_BRANCH)
        )
        commit = info.get("sha")
        if not isinstance(commit, str) or re.fullmatch(r"[0-9a-fA-F]{40}", commit) is None:
            raise AppStoreError("O App Store não devolveu um SHA de commit válido.")
        return commit.lower()

    def _tree(self, commit: str) -> Dict[str, Dict[str, Any]]:
        tree_info = self._fetch_json(
            APP_STORE_API
            + "/git/trees/"
            + commit
            + "?recursive=1"
        )
        if tree_info.get("truncated") is True:
            raise AppStoreError("A árvore de ficheiros do App Store está truncada.")
        values = tree_info.get("tree")
        if not isinstance(values, list):
            raise AppStoreError("O App Store não devolveu a árvore de ficheiros.")
        entries: Dict[str, Dict[str, Any]] = {}
        for value in cast(List[Any], values):
            if isinstance(value, dict) and isinstance(value.get("path"), str):
                entries[cast(str, value["path"])] = cast(Dict[str, Any], value)
        return entries

    def published_catalog(self) -> Dict[str, StoreApp]:
        commit = self._latest_commit()
        tree = self._tree(commit)
        if SHARED_RUNTIME_PATH not in tree:
            raise AppStoreError(
                "O repositório App Store ainda não publicou o runtime partilhado."
            )
        catalog: Dict[str, StoreApp] = {}
        for repository_path, entry in tree.items():
            match = re.fullmatch(r"apps/([^/]+)/manifest\.json", repository_path)
            if match is None:
                continue
            app_id = match.group(1)
            if not is_valid_app_id(app_id):
                continue
            manifest_bytes = self._download_verified(
                commit,
                repository_path,
                entry,
                MAX_METADATA_BYTES,
            )
            catalog[app_id] = self._catalog_entry_from_manifest(
                app_id, manifest_bytes
            )
        return catalog

    def published_apps(self) -> Set[str]:
        return set(self.published_catalog())

    @classmethod
    def _catalog_entry_from_manifest(
        cls, app_id: str, manifest_bytes: bytes
    ) -> StoreApp:
        try:
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise AppStoreError(
                "O manifesto da aplicação " + app_id + " não contém JSON válido."
            ) from error
        if not isinstance(manifest, dict) or manifest.get("id") != app_id:
            raise AppStoreError(
                "O manifesto da aplicação " + app_id + " tem um ID inválido."
            )
        version = cls._manifest_text(manifest.get("version"), "version")
        entrypoint = cls._safe_relative_path(manifest.get("entrypoint"))
        if not entrypoint.endswith(".py"):
            raise AppStoreError(
                "O entrypoint da aplicação tem de ser um ficheiro Python."
            )
        file_values = manifest.get("files")
        if (
            not isinstance(file_values, list)
            or not file_values
            or len(file_values) > MAX_APP_FILES
        ):
            raise AppStoreError(
                "O manifesto tem de declarar uma lista válida de ficheiros."
            )
        files = [cls._safe_relative_path(path) for path in file_values]
        if (
            len(set(files)) != len(files)
            or entrypoint not in files
            or "manifest.json" in files
            or SHARED_RUNTIME_FILENAME in files
        ):
            raise AppStoreError(
                "O manifesto contém ficheiros repetidos ou nomes reservados."
            )
        cls._requirements_for_manifest(cast(Dict[str, Any], manifest))

        fallback = STORE_APP_BY_ID.get(
            app_id,
            StoreApp(app_id, app_id.replace("_", " ").title(), "Aplicação da App Store."),
        )
        name = cls._optional_manifest_text(
            manifest.get("name"), fallback.name, "name", 80
        )
        description = cls._optional_manifest_text(
            manifest.get("description"), fallback.description, "description", 500
        )
        return StoreApp(app_id, name, description)

    @staticmethod
    def _optional_manifest_text(
        value: object, fallback: str, key: str, maximum_length: int
    ) -> str:
        if value is None:
            return fallback
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > maximum_length
            or any(not character.isprintable() for character in value)
        ):
            raise AppStoreError("O manifesto contém um campo inválido: " + key + ".")
        return value.strip()

    @staticmethod
    def _safe_relative_path(value: object) -> str:
        if (
            not isinstance(value, str)
            or not value
            or len(value) > 240
            or "\\" in value
            or ":" in value
        ):
            raise AppStoreError("O manifesto contém um caminho inválido.")
        path = PurePosixPath(value)
        if (
            path.is_absolute()
            or any(part in {"", ".", ".."} for part in path.parts)
            or path.as_posix() != value
            or any(
                not part.isprintable()
                or part.endswith((" ", "."))
                or part.split(".", 1)[0].casefold() in WINDOWS_RESERVED_NAMES
                or any(character in '<>:"|?*' for character in part)
                for part in path.parts
            )
        ):
            raise AppStoreError("O manifesto contém um caminho não seguro: " + value)
        return value

    @staticmethod
    def _manifest_text(value: object, key: str) -> str:
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value.strip()) > 80
            or any(not character.isprintable() for character in value)
        ):
            raise AppStoreError("O manifesto não contém o campo válido " + key + ".")
        return value.strip()

    def install(
        self,
        app_id: str,
        output_fn: Optional[Callable[[str], None]] = None,
    ) -> InstalledApp:
        if not is_valid_app_id(app_id):
            raise AppStoreError("O ID da aplicação não é válido.")

        commit = self._latest_commit()
        current = self.installed_apps().get(app_id)
        if current is not None and current.commit == commit:
            return current
        tree = self._tree(commit)
        app_prefix = "apps/" + app_id + "/"
        manifest_path = app_prefix + "manifest.json"
        manifest_entry = tree.get(manifest_path)
        if manifest_entry is None:
            raise AppStoreError(
                "A aplicação ainda não foi publicada no repositório App Store."
            )

        manifest_bytes = self._download_verified(
            commit,
            manifest_path,
            manifest_entry,
            MAX_METADATA_BYTES,
        )
        try:
            manifest_value = json.loads(manifest_bytes.decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise AppStoreError("O manifesto da aplicação não contém JSON válido.") from error
        if not isinstance(manifest_value, dict):
            raise AppStoreError("O manifesto da aplicação tem um formato inválido.")
        manifest = cast(Dict[str, Any], manifest_value)
        app = self._catalog_entry_from_manifest(app_id, manifest_bytes)
        version = self._manifest_text(manifest.get("version"), "version")
        entrypoint = self._safe_relative_path(manifest.get("entrypoint"))
        if not entrypoint.endswith(".py"):
            raise AppStoreError("O entrypoint da aplicação tem de ser um ficheiro Python.")
        file_values = manifest.get("files")
        if not isinstance(file_values, list) or not file_values:
            raise AppStoreError("O manifesto tem de declarar a lista de ficheiros.")
        if len(file_values) > MAX_APP_FILES:
            raise AppStoreError("O pacote excede o limite de ficheiros.")
        files = [self._safe_relative_path(path) for path in file_values]
        if len(set(files)) != len(files) or entrypoint not in files:
            raise AppStoreError("O manifesto contém ficheiros repetidos ou sem entrypoint.")
        if "manifest.json" in files or SHARED_RUNTIME_FILENAME in files:
            raise AppStoreError(
                "A lista de ficheiros contém um nome reservado pelo instalador."
            )

        dependencies = self._requirements_for_manifest(manifest)
        package_files = {"manifest.json": manifest_bytes}
        total_size = len(manifest_bytes)
        for relative_path in files:
            repository_path = app_prefix + relative_path
            entry = tree.get(repository_path)
            if entry is None:
                raise AppStoreError("Ficheiro em falta no repositório: " + relative_path)
            content = self._download_verified(commit, repository_path, entry)
            total_size += len(content)
            if total_size > MAX_APP_TOTAL_BYTES:
                raise AppStoreError("O pacote excede o limite total de tamanho.")
            package_files[relative_path] = content
        runtime_entry = tree.get(SHARED_RUNTIME_PATH)
        if runtime_entry is None:
            raise AppStoreError(
                "O repositório App Store ainda não publicou o runtime partilhado."
            )
        runtime = self._download_verified(commit, SHARED_RUNTIME_PATH, runtime_entry)
        total_size += len(runtime)
        if total_size > MAX_APP_TOTAL_BYTES:
            raise AppStoreError("O pacote excede o limite total de tamanho.")
        package_files[SHARED_RUNTIME_FILENAME] = runtime

        self.install_root.mkdir(parents=True, exist_ok=True)
        app_root = self.install_root / app.app_id
        app_root.mkdir(parents=True, exist_ok=True)
        version_root = app_root / commit
        source_root = version_root / "source"
        environment_root = version_root / "venv"
        if version_root.exists():
            raise AppStoreError(
                "Já existe uma instalação incompleta desta versão. "
                "Remove apenas a pasta desta app e tenta novamente."
            )
        version_root.mkdir(parents=True)
        try:
            with tempfile.TemporaryDirectory(
                prefix=".install-", dir=str(app_root)
            ) as temporary_directory:
                stage = Path(temporary_directory)
                staged_source = stage / "source"
                for relative_path, content in package_files.items():
                    target = staged_source.joinpath(*PurePosixPath(relative_path).parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(content)
                os.replace(str(staged_source), str(source_root))
            self._prepare_environment(
                environment_root,
                dependencies,
                output_fn,
            )
            installed = InstalledApp(app_id, app.name, version, commit, entrypoint)
            metadata = self._read_metadata()
            metadata[app_id] = {
                "name": installed.name,
                "version": installed.version,
                "commit": installed.commit,
                "entrypoint": installed.entrypoint,
            }
            self._write_metadata(metadata)
        except (AppStoreError, OSError) as error:
            shutil.rmtree(version_root)
            if isinstance(error, AppStoreError):
                raise
            raise AppStoreError(
                "Não foi possível concluir a instalação da app: " + str(error)
            ) from error
        if output_fn is not None:
            output_fn(app.name + " " + version + " foi instalado.")
        return installed

    @staticmethod
    def _requirements_for_manifest(manifest: Dict[str, Any]) -> List[str]:
        values = manifest.get("dependencies", [])
        if not isinstance(values, list):
            raise AppStoreError("O campo dependencies tem de ser uma lista.")
        dependencies: List[str] = []
        for value in values:
            if (
                not isinstance(value, str)
                or DEPENDENCY_PATTERN.fullmatch(value.strip()) is None
            ):
                raise AppStoreError(
                    "Dependência inválida: use apenas nomes e versões do PyPI."
                )
            dependencies.append(value.strip())
        return dependencies

    @staticmethod
    def _download_verified(
        commit: str,
        repository_path: str,
        entry: Dict[str, Any],
        limit: int = MAX_APP_FILE_BYTES,
    ) -> bytes:
        sha = entry.get("sha")
        size = entry.get("size")
        if (
            entry.get("type") != "blob"
            or entry.get("mode") != "100644"
            or not isinstance(sha, str)
            or re.fullmatch(r"[0-9a-fA-F]{40}", sha) is None
            or             isinstance(size, bool)
            or not isinstance(size, int)
            or size < 0
            or size > limit
        ):
            raise AppStoreError("Entrada de ficheiro inválida: " + repository_path)
        encoded_path = urllib.parse.quote(repository_path, safe="/")
        url = APP_STORE_RAW + "/" + commit + "/" + encoded_path
        content = AppStoreManager._fetch_bytes(url, limit)
        if len(content) != size or git_blob_sha(content) != sha:
            raise AppStoreError(
                "A verificação do hash Git falhou para " + repository_path + "."
            )
        return content

    @staticmethod
    def _prepare_environment(
        environment_root: Path,
        dependencies: List[str],
        output_fn: Optional[Callable[[str], None]],
    ) -> None:
        python_path = (
            environment_root / "Scripts" / "python.exe"
            if os.name == "nt"
            else environment_root / "bin" / "python"
        )
        if python_path.is_file():
            return
        try:
            venv.EnvBuilder(with_pip=True).create(str(environment_root))
        except (OSError, ValueError) as error:
            raise AppStoreError(
                "Não foi possível criar o ambiente isolado da app: " + str(error)
            ) from error
        if not dependencies:
            return
        if output_fn is not None:
            output_fn("A instalar dependências Python no ambiente isolado...")
        try:
            result = subprocess.run(
                [
                    str(python_path),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    *dependencies,
                ],
                capture_output=True,
                text=True,
                timeout=600,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise AppStoreError(
                "Não foi possível instalar as dependências da app: " + str(error)
            ) from error
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise AppStoreError(
                "Falha ao instalar dependências da app."
                + ((" " + detail[-2000:]) if detail else "")
            )

    def _read_metadata(self) -> Dict[str, Dict[str, str]]:
        try:
            value = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, UnicodeError, ValueError) as error:
            raise AppStoreError("O registo local da App Store está inválido.") from error
        if not isinstance(value, dict):
            raise AppStoreError("O registo local da App Store está inválido.")
        installed: Dict[str, Dict[str, str]] = {}
        for app_id, item in value.items():
            if not is_valid_app_id(app_id) or not isinstance(item, dict):
                continue
            commit = item.get("commit")
            entrypoint = item.get("entrypoint")
            version = item.get("version")
            name = item.get("name")
            if (
                not isinstance(commit, str)
                or re.fullmatch(r"[0-9a-f]{40}", commit) is None
                or not isinstance(entrypoint, str)
                or not isinstance(version, str)
                or not isinstance(name, str)
            ):
                continue
            installed[app_id] = {
                "name": name,
                "version": version,
                "commit": commit,
                "entrypoint": entrypoint,
            }
        return installed

    def uninstall(self, app_id: str) -> InstalledApp:
        """Remove an installed store app from this computer.

        Deletes the app's folder (all installed versions, plus
        its local data folder) and its entry in installed.json,
        and returns the removed app's details. Raises
        AppStoreError when the app is not installed, or when the
        files cannot be removed (for example while the app is
        still running). Removing the app does not touch the
        cloud: the caller also removes the installed-app record
        (see TerminalApp) so the site stops showing it as added.
        """
        if not is_valid_app_id(app_id):
            raise AppStoreError("O ID da aplicação não é válido.")
        installed = self.installed_apps().get(app_id)
        if installed is None:
            # A half-broken install (metadata without the files)
            # can still be cleared: rebuild the details from the
            # metadata instead of refusing.
            metadata = self._read_metadata().get(app_id)
            if metadata is None:
                raise AppStoreError("A aplicação ainda não está instalada.")
            installed = InstalledApp(
                app_id,
                metadata["name"],
                metadata["version"],
                metadata["commit"],
                metadata["entrypoint"],
            )
        app_root = self.install_root / app_id
        try:
            if app_root.exists():
                shutil.rmtree(app_root)
            metadata = self._read_metadata()
            metadata.pop(app_id, None)
            self._write_metadata(metadata)
        except OSError as error:
            raise AppStoreError(
                "Não foi possível desinstalar " + installed.name + ": "
                + str(error)
            ) from error
        return installed

    def installed_apps(self) -> Dict[str, InstalledApp]:
        installed: Dict[str, InstalledApp] = {}
        for app_id, metadata in self._read_metadata().items():
            app_root = self.install_root / app_id / metadata["commit"]
            entrypoint = self._safe_relative_path(metadata["entrypoint"])
            source = app_root / "source"
            python_path = (
                app_root / "venv" / "Scripts" / "python.exe"
                if os.name == "nt"
                else app_root / "venv" / "bin" / "python"
            )
            if (
                source.joinpath(*PurePosixPath(entrypoint).parts).is_file()
                and python_path.is_file()
            ):
                installed[app_id] = InstalledApp(
                    app_id,
                    metadata["name"],
                    metadata["version"],
                    metadata["commit"],
                    entrypoint,
                )
        return installed

    def launch(self, app_id: str) -> subprocess.Popen[bytes]:
        app = self.installed_apps().get(app_id)
        if app is None:
            raise AppStoreError("A aplicação ainda não está instalada.")
        app_root = self.install_root / app.app_id / app.commit
        source_root = app_root / "source"
        entrypoint = source_root.joinpath(*PurePosixPath(app.entrypoint).parts)
        python_path = (
            app_root / "venv" / "Scripts" / "python.exe"
            if os.name == "nt"
            else app_root / "venv" / "bin" / "python"
        )
        data_root = self.install_root / app.app_id / "data"
        data_root.mkdir(parents=True, exist_ok=True)
        try:
            process = subprocess.Popen(
                [str(python_path), str(entrypoint)],
                cwd=str(data_root),
                shell=False,
            )
        except (OSError, ValueError) as error:
            raise AppStoreError(
                "Não foi possível iniciar " + app.name + ": " + str(error)
            ) from error
        self._running_processes.append(process)
        return process

    def terminate_running_apps(self) -> int:
        running = [
            process for process in self._running_processes if process.poll() is None
        ]
        failures: List[str] = []
        for process in running:
            try:
                process.terminate()
            except OSError as error:
                if process.poll() is None:
                    failures.append(str(error))
                continue
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                    process.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired) as error:
                    failures.append(str(error))

        self._running_processes = [
            process
            for process in self._running_processes
            if process.poll() is None
        ]
        if failures:
            raise AppStoreError(
                "Não foi possível encerrar todas as apps da App Store: "
                + "; ".join(failures)
            )
        return len(running)

    def _write_metadata(self, metadata: Dict[str, Dict[str, str]]) -> None:
        self.install_root.mkdir(parents=True, exist_ok=True)
        temporary_path = self.metadata_path.with_suffix(".tmp")
        try:
            temporary_path.write_text(
                json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            os.replace(str(temporary_path), str(self.metadata_path))
        except OSError as error:
            raise AppStoreError(
                "Não foi possível guardar o catálogo de apps instaladas: "
                + str(error)
            ) from error
