"""C_A OS error references and the interactive wiki index."""

from dataclasses import dataclass
from typing import Dict, Optional


ERROR_TOKEN_DOCUMENT_MISSING = "CAO26x00001"
ERROR_FIRESTORE_PERMISSION_DENIED = "CAO26x00002"
ERROR_TOKEN_PAYLOAD_JSON = "CAO26x00003"
ERROR_TOKEN_PAYLOAD_FORMAT = "CAO26x00004"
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
        "Firestore ou não tem o campo payload.",
        "Confirma o projectId, a base Firestore (default), a coleção systemConfig, "
        "o documento accessKeys e o campo payload do tipo string.",
    ),
    ERROR_FIRESTORE_PERMISSION_DENIED: ErrorPage(
        "Acesso Firestore recusado",
        "As regras Firestore não permitem ao utilizador autenticado ler os hashes.",
        "Permite leitura autenticada em systemConfig/accessKeys e publica as regras.",
    ),
    ERROR_TOKEN_PAYLOAD_JSON: ErrorPage(
        "JSON dos tokens inválido",
        "O valor de payload não contém JSON válido.",
        "Gera novamente o payload e cola a linha JSON completa no campo payload, "
        "do tipo string.",
    ),
    ERROR_TOKEN_PAYLOAD_FORMAT: ErrorPage(
        "Formato do payload de tokens inválido",
        "O payload não é um objeto JSON no formato esperado pelo C_A OS.",
        "Usa o objeto produzido por hash_access_keys: version 1, iterations e "
        "12 entradas keys com salt e digest.",
    ),
    ERROR_TOKENS_MISMATCH: ErrorPage(
        "Tokens de ativação não correspondem",
        "Um token está incorreto, os tokens foram introduzidos fora de ordem ou "
        "os hashes guardados não correspondem.",
        "Confirma os 12 tokens pela ordem original e verifica se o payload pertence "
        "ao mesmo conjunto.",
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
