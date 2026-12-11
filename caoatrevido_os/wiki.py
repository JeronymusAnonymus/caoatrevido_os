"""C_A OS error references and the interactive wiki index."""

from dataclasses import dataclass
from typing import Dict, Optional


ERROR_TOKEN_DOCUMENT_MISSING = "CAO26x00001"
ERROR_FIRESTORE_PERMISSION_DENIED = "CAO26x00002"
ERROR_TOKEN_STRING_FORMAT = "CAO26x00003"
ERROR_TOKENS_MISMATCH = "CAO26x00005"
ERROR_TOKEN_INPUT = "CAO26x00006"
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
}


@dataclass(frozen=True)
class ErrorPage:
    title: str
    cause: str
    solution: str


ERROR_PAGES: Dict[str, ErrorPage] = {
    ERROR_TOKEN_DOCUMENT_MISSING: ErrorPage(
        "Documento de tokens não encontrado",
        "O documento systemConfig/accessKeys não existe, está noutro projeto "
        "Firestore ou não tem o campo tokens.",
        "Confirma o projectId, a base Firestore (default), a coleção systemConfig, "
        "o documento accessKeys e o campo tokens do tipo string com 12 linhas.",
    ),
    ERROR_FIRESTORE_PERMISSION_DENIED: ErrorPage(
        "Acesso Firestore recusado",
        "As regras Firestore não permitem ao utilizador autenticado ler a string de tokens.",
        "Permite leitura autenticada em systemConfig/accessKeys e publica as regras.",
    ),
    ERROR_TOKEN_STRING_FORMAT: ErrorPage(
        "Formato da string de tokens inválido",
        "O campo tokens não contém 12 tokens válidos, um por linha.",
        "Coloca no campo tokens uma string com exatamente 12 tokens, pela ordem "
        "correta e sem numeração.",
    ),
    ERROR_TOKENS_MISMATCH: ErrorPage(
        "Tokens de ativação não correspondem",
        "Um token está incorreto, os tokens foram introduzidos fora de ordem ou "
        "a string guardada no Firebase pertence a outro conjunto.",
        "Confirma os 12 tokens pela ordem original e verifica se o campo tokens "
        "contém exatamente os mesmos valores.",
    ),
    ERROR_TOKEN_INPUT: ErrorPage(
        "Entrada de tokens inválida",
        "A ativação exige exatamente 12 tokens com pelo menos 12 caracteres cada.",
        "Introduz os 12 tokens completos, sem deixar campos vazios.",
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


def format_error(error_id: str, message: str) -> str:
    return "Erro " + error_id + ": " + message


def render_wiki(page_id: Optional[str] = None) -> str:
    if not page_id:
        lines = ["C_A OS Wiki — guias e erros:"]
        lines.append("Guias:")
        lines.extend(
            "  " + slug + " — " + article[0]
            for slug, article in GUIDE_PAGES.items()
        )
        lines.append("Erros:")
        lines.extend(
            error_id + " — " + page.title
            for error_id, page in ERROR_PAGES.items()
        )
        lines.append("Consulta erros com: wiki <ID>; consulta guias com: wiki <guia>")
        return "\n".join(lines)

    requested_id = page_id.strip().casefold()
    guide = GUIDE_PAGES.get(requested_id)
    if guide is not None:
        title, content = guide
        return "Wiki — " + title + "\n" + content

    canonical_id = next(
        (
            error_id
            for error_id in ERROR_PAGES
            if error_id.casefold() == requested_id
        ),
        None,
    )
    if canonical_id is None:
        return format_error(
            ERROR_WIKI_PAGE_NOT_FOUND,
            "Página desconhecida: " + page_id + ". Escreve wiki para listar guias e IDs.",
        )
    page = ERROR_PAGES[canonical_id]
    return "\n".join(
        [
            canonical_id + " — " + page.title,
            "Causa: " + page.cause,
            "Como resolver: " + page.solution,
        ]
    )
