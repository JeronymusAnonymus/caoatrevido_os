"""C_A OS error references and the interactive wiki index.

The bundled pages below are the offline fallback for the shared wiki:
the same content lives in site/wiki.json, which the OS can fetch from
the site (see wiki_sync.py). The site and the OS show the same pages;
when the fetch works, the fetched pages replace these bundled ones.
The JSON in site/wiki.json is generated from bundled_wiki_payload()
below, so the two never drift apart.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

# Date the shared wiki was seeded (site/wiki.json and this fallback).
WIKI_SEED_DATE = "2026-12-11"

ERROR_FIRESTORE_PERMISSION_DENIED = "CAO26x00002"
ERROR_FIREBASE_CONFIG = "CAO26x00007"
ERROR_WIKI_PAGE_NOT_FOUND = "CAO26x00008"

GUIDE_PAGES = {
    "inicio": (
        "Primeiros passos",
        "Inicia sessão com Firebase ou escolhe o modo offline quando a configuração "
        "Firebase não estiver disponível. Escreve help para consultar os comandos. "
        "Depois do início de sessão, o ambiente de trabalho abre automaticamente "
        "e off fecha C_A OS.",
    ),
    "instalar": (
        "Instalar o C_A OS",
        "Descarrega só a pasta do sistema com o git: "
        "git clone --depth 1 --filter=blob:none --sparse "
        "https://github.com/JeronymusAnonymus/caoatrevido_os.git, entra com "
        "cd caoatrevido_os e corre git sparse-checkout set cao_atrevido_os. "
        "Se ainda não tens o git, instala-o primeiro (no Windows, com "
        "winget install --id Git.Git). O download traz só a pasta do "
        "sistema — o código do site não vem incluído. Depois entra na pasta "
        "do sistema com cd cao_atrevido_os. No Windows, corre o "
        "RUN_THIS_FIRST.bat: verifica o Python 3.9 ou superior, o pip e o "
        "Tkinter, atualiza o pip e instala o Pillow e o cryptography. "
        "Noutros sistemas, instala as dependências com "
        "python -m pip install -r requirements.txt. Depois arranca com "
        "python main.py, ou python main.py --terminal para o modo de terminal.",
    ),
    "terminal": (
        "Terminal e comandos",
        "Usa help [comando] para ver a sintaxe, history [1-100] para consultar "
        "comandos anteriores e clear (ou cls) para limpar o ecrã. browse aceita "
        "apenas endereços http:// e https://. winaccess executa comandos Windows "
        "com as permissões do utilizador atual e fica bloqueado no modo de segurança.",
    ),
    "modo-seguro": (
        "Modo de segurança",
        "Ativa com osaccess safety-mode. Este modo bloqueia comandos operacionais, "
        "incluindo execução de comandos, ficheiros, browser, jogos, sincronização, "
        "consultas de rede e atualizações. help, wiki, SOS, logout, off e osaccess "
        "continuam disponíveis. Usa osaccess para confirmar o estado e "
        "osaccess normal para desativar.",
    ),
    "pixlet-go": (
        "Browser Pixlet-Go",
        "O Pixlet-Go é instalado separadamente em data/apps/pixlet_go, com um "
        "ambiente Python isolado. O primeiro uso pode descarregar dependências "
        "grandes. Usa pixlet-go para abrir, pixlet-go update para atualizar apenas "
        "o browser, ou update_check para atualizar C_A OS e o Pixlet-Go. As "
        "atualizações da OS aparecem no Centro de notificações do desktop. Ao "
        "confirmar, o gestor separado aguarda o fecho da sessão e das apps C_A OS "
        "controladas, atualiza os ficheiros e inicia novamente o terminal com um "
        "resumo do processo. O browser continua a ser atualizado ao abri-lo ou "
        "com pixlet-go update. O código é obtido da branch "
        "main pública do MCAI14/Pixlet-Go e validado pelos hashes Git do GitHub.",
    ),
    "sincronizacao": (
        "Backups e sincronização",
        "implode false cria um backup local. implode true envia o snapshot para "
        "Firestore. cloud.refresh restaura o snapshot remoto. A sincronização "
        "requer uma sessão Firebase e as regras Firestore configuradas; no modo "
        "offline, só os recursos locais funcionam.",
    ),
    "terminal-admin": (
        "Terminal de admin",
        "O terminal de administração é só para o Miguel, o admin do C_A OS: "
        "a conta é reconhecida pelo UID Firebase, não pelo email. No OS, "
        "escreve admin para ver o estado (conta, dispositivo e premium), "
        "admin help para os comandos, admin premium grant <uid> "
        "<starter|premium|plus> para atribuir premium, admin premium revoke "
        "<uid> para remover e admin premium show <uid> para consultar; "
        "admin reports lista os reports da wiki, os mais recentes primeiro. "
        "No site, o terminal remoto está na página Terminal admin e usa a "
        "mesma linguagem de comandos com a sessão iniciada como admin. Os "
        "comandos de admin nunca correm comandos do sistema nem avaliam "
        "texto como código, e ficam bloqueados no modo de segurança. A "
        "aplicação do premium e a leitura dos reports continuam impostas "
        "pelas regras Firestore — o terminal não contorna nada.",
    ),
}

PAGE_TAGS = {
    "inicio": ["início", "conta", "primeiros passos"],
    "instalar": ["instalar", "download", "python", "pip"],
    "terminal": ["terminal", "comandos"],
    "modo-seguro": ["segurança", "modo de segurança"],
    "pixlet-go": ["pixlet-go", "browser"],
    "sincronizacao": ["sincronização", "backup", "nuvem"],
    "terminal-admin": ["admin", "terminal", "premium", "reports"],
    ERROR_FIRESTORE_PERMISSION_DENIED: ["erro", "firestore", "permissões"],
    ERROR_FIREBASE_CONFIG: ["erro", "firebase", "configuração"],
    ERROR_WIKI_PAGE_NOT_FOUND: ["erro", "wiki"],
}


@dataclass(frozen=True)
class ErrorPage:
    title: str
    cause: str
    solution: str


ERROR_PAGES: Dict[str, ErrorPage] = {
    ERROR_FIRESTORE_PERMISSION_DENIED: ErrorPage(
        "Acesso Firestore recusado",
        "As regras Firestore não permitem ao utilizador autenticado ler ou "
        "escrever os seus próprios dados.",
        "Confirma no Console do Firebase que as regras permitem a cada "
        "utilizador autenticado ler e escrever apenas os seus próprios "
        "documentos em users/{uid} e publica as regras.",
    ),
    ERROR_FIREBASE_CONFIG: ErrorPage(
        "Configuração Firebase inválida",
        "firebase_config.json está em falta, ilegível ou não contém apiKey e projectId.",
        "Confirma a configuração Firebase local e que o projectId corresponde ao "
        "projeto aberto no Console. Se quiseres usar apenas recursos locais, escolhe "
        "s para iniciar em modo offline; a sincronização fica indisponível.",
    ),
    ERROR_WIKI_PAGE_NOT_FOUND: ErrorPage(
        "Página wiki não encontrada",
        "O ID ou nome pedido não corresponde a uma página registada.",
        "Escreve wiki para listar as páginas e IDs disponíveis e volta a tentar.",
    ),
}


def _first_sentence(text: str) -> str:
    for end in (". ", ".\n"):
        cut = text.find(end)
        if cut != -1:
            return text[: cut + 1]
    return text


def bundled_pages() -> List[dict]:
    """The bundled wiki pages in the shared site/OS format.

    Each page has id, kind ("guia" or "erro"), title, summary, body,
    updated and tags — the same shape as site/wiki.json.
    """
    pages: List[dict] = []
    for page_id, (title, body) in GUIDE_PAGES.items():
        pages.append(
            {
                "id": page_id,
                "kind": "guia",
                "title": title,
                "summary": _first_sentence(body),
                "body": body,
                "updated": WIKI_SEED_DATE,
                "tags": list(PAGE_TAGS.get(page_id, [])),
            }
        )
    for error_id, page in ERROR_PAGES.items():
        pages.append(
            {
                "id": error_id,
                "kind": "erro",
                "title": page.title,
                "summary": page.cause,
                "body": "Causa: " + page.cause + "\nComo resolver: " + page.solution,
                "updated": WIKI_SEED_DATE,
                "tags": list(PAGE_TAGS.get(error_id, [])),
            }
        )
    return pages


def bundled_wiki_payload() -> dict:
    """The whole bundled wiki as the site/wiki.json payload."""
    return {
        "version": 1,
        "updated": WIKI_SEED_DATE,
        "pages": bundled_pages(),
    }


def format_error(error_id: str, message: str) -> str:
    return "Erro " + error_id + ": " + message


def render_wiki(page_id: Optional[str] = None, pages: Optional[List[dict]] = None) -> str:
    """Render the wiki index or one page.

    Pages come from the site sync when given (see wiki_sync.py);
    otherwise the bundled pages are used, so the wiki always works
    offline.
    """
    active = pages if pages is not None else bundled_pages()
    if not page_id:
        lines = ["C_A OS Wiki — guias e erros:"]
        lines.append("Guias:")
        lines.extend(
            "  " + page["id"] + " — " + page["title"]
            for page in active
            if page.get("kind") == "guia"
        )
        lines.append("Erros:")
        lines.extend(
            page["id"] + " — " + page["title"]
            for page in active
            if page.get("kind") == "erro"
        )
        lines.append("Consulta erros com: wiki <ID>; consulta guias com: wiki <guia>")
        return "\n".join(lines)

    requested_id = page_id.strip().casefold()
    page = next(
        (item for item in active if item["id"].casefold() == requested_id),
        None,
    )
    if page is None:
        return format_error(
            ERROR_WIKI_PAGE_NOT_FOUND,
            "Página desconhecida: " + page_id + ". Escreve wiki para listar guias e IDs.",
        )
    if page.get("kind") == "erro":
        return page["id"] + " — " + page["title"] + "\n" + page["body"]
    return "Wiki — " + page["title"] + "\n" + page["body"]
