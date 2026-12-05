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
        "O ID pedido não corresponde a nenhuma página de erro registada.",
        "Escreve wiki para listar os IDs disponíveis e volta a tentar.",
    ),
}


def format_error(error_id: str, message: str) -> str:
    return "Erro " + error_id + ": " + message


def render_wiki(page_id: Optional[str] = None) -> str:
    if not page_id:
        lines = ["C_A OS Wiki — erros registados:"]
        lines.extend(
            error_id + " — " + page.title
            for error_id, page in ERROR_PAGES.items()
        )
        lines.append("Consulta uma página com: wiki <ID>")
        return "\n".join(lines)

    requested_id = page_id.strip().casefold()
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
            "ID desconhecido: " + page_id + ". Escreve wiki para listar os IDs.",
        )
    page = ERROR_PAGES[canonical_id]
    return "\n".join(
        [
            canonical_id + " — " + page.title,
            "Causa: " + page.cause,
            "Como resolver: " + page.solution,
        ]
    )
