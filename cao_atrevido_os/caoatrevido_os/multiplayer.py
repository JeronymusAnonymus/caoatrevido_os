"""Multiplayer tic-tac-toe (jogo do galo) over the Realtime Database.

This module is pure game logic — no network, no Firebase — so it
is tested without any credentials. The live session lives in the
Realtime Database at ``games/tictactoe/{code}`` (see
``realtime.py``): the host creates it and shares the code with a
friend, the guest joins with the code, and both sides take turns
by reading the session, playing a move and writing it back.

The code is the invitation: anyone signed in who knows the code
can join a waiting session, so share it only with the friend you
want to play with. The host plays X and always moves first; the
guest plays O. A move is only valid on an empty cell, on your
turn, while the session is playing.
"""

import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# A session code is short enough to read out loud, and random
# enough that nobody guesses an open session: 8 URL-safe chars.
SESSION_CODE_LENGTH = 8

# The board is a 9-character string, cells 1-9 left to right, top
# to bottom: "X", "O" or " " (empty). "XOX  O   " is a board with
# X in 1 and 3, O in 2 and 6.
EMPTY_BOARD = " " * 9
MARKS = ("X", "O")

SESSION_STATUSES = ("waiting", "playing", "finished")
SESSION_WINNERS = ("", "X", "O", "draw")

WIN_LINES = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)


def new_session_code() -> str:
    """A random session code, e.g. "k7Qw-2xZ"."""
    return secrets.token_urlsafe(6)[:SESSION_CODE_LENGTH]


def is_valid_session_code(code: Any) -> bool:
    """True for a session code: 4-16 URL-safe characters."""
    if not isinstance(code, str) or not 4 <= len(code) <= 16:
        return False
    return all(char.isalnum() or char in "-_" for char in code)


def new_board() -> str:
    """An empty board."""
    return EMPTY_BOARD


def winner(board: str) -> Optional[str]:
    """The winner of a board: "X", "O", "draw", or None (ongoing).

    A board with a line of three equal marks wins; a full board
    with no line is a draw. Anything else is still playing.
    """
    if not isinstance(board, str) or len(board) != 9:
        return None
    for first, second, third in WIN_LINES:
        mark = board[first]
        if mark in MARKS and mark == board[second] == board[third]:
            return mark
    if " " not in board:
        return "draw"
    return None


def render_board(board: str) -> str:
    """One board as an ASCII grid, with cell numbers on empty cells."""
    cells = []
    for index, mark in enumerate(board):
        cells.append(mark if mark in MARKS else str(index + 1))
    rows = [
        " " + cells[0] + " | " + cells[1] + " | " + cells[2] + " ",
        "---+---+---",
        " " + cells[3] + " | " + cells[4] + " | " + cells[5] + " ",
        "---+---+---",
        " " + cells[6] + " | " + cells[7] + " | " + cells[8] + " ",
    ]
    return "\n".join(rows)


def apply_move(board: str, cell: int, mark: str) -> str:
    """The board after ``mark`` plays in ``cell`` (1-9).

    Raises ValueError for a cell outside 1-9, a cell that is
    already taken, or a mark that is not X or O. The caller checks
    whose turn it is; this only checks the board itself.
    """
    if mark not in MARKS:
        raise ValueError("Marca inválida: usa X ou O.")
    if not isinstance(cell, int) or not 1 <= cell <= 9:
        raise ValueError("A casa tem de ser um número de 1 a 9.")
    if not isinstance(board, str) or len(board) != 9:
        raise ValueError("Tabuleiro inválido.")
    if board[cell - 1] != " ":
        raise ValueError("Essa casa já está ocupada.")
    return board[: cell - 1] + mark + board[cell:]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_session_fields(host_uid: str, host_email: str, code: str) -> Dict[str, Any]:
    """The fields of a fresh waiting session, created by the host."""
    now = _now_iso()
    return {
        "host": host_uid,
        "hostEmail": host_email,
        "guest": "",
        "guestEmail": "",
        "board": EMPTY_BOARD,
        "turn": "X",
        "status": "waiting",
        "winner": "",
        "createdAt": now,
        "updatedAt": now,
    }


def parse_session(data: Any, code: str) -> Optional[Dict[str, Any]]:
    """Parse one RTDB session into plain values, or None.

    A session that is missing, has the wrong shape, or has a
    board that is not 9 cells of X, O or space is not a session
    at all — the caller reports it instead of crashing.
    """
    if not isinstance(data, dict):
        return None
    board = data.get("board")
    if not isinstance(board, str) or len(board) != 9:
        return None
    if any(char not in ("X", "O", " ") for char in board):
        return None
    status = data.get("status")
    if status not in SESSION_STATUSES:
        return None
    turn = data.get("turn")
    if turn not in MARKS:
        return None
    winner_value = data.get("winner")
    if winner_value not in SESSION_WINNERS:
        return None
    host = data.get("host")
    if not isinstance(host, str) or not host:
        return None
    return {
        "code": code,
        "host": host,
        "hostEmail": data.get("hostEmail") or "",
        "guest": data.get("guest") or "",
        "guestEmail": data.get("guestEmail") or "",
        "board": board,
        "turn": turn,
        "status": status,
        "winner": winner_value,
        "createdAt": data.get("createdAt") or "",
        "updatedAt": data.get("updatedAt") or "",
    }


def mark_for(session: Dict[str, Any], uid: str) -> Optional[str]:
    """The mark ("X" or "O") one user plays in a session, or None."""
    if uid == session.get("host"):
        return "X"
    if uid and uid == session.get("guest"):
        return "O"
    return None


def session_path(code: str) -> str:
    """The RTDB path of one tic-tac-toe session."""
    return "games/tictactoe/" + code


def open_sessions_path() -> str:
    """The RTDB path listing every tic-tac-toe session."""
    return "games/tictactoe"


def describe_session(session: Dict[str, Any]) -> str:
    """One session as a single line for the open-sessions list."""
    host = session.get("hostEmail") or session.get("host") or "—"
    if len(host) > 24:
        host = host[:24] + "…"
    state = {
        "waiting": "à espera de adversário",
        "playing": "a decorrer",
        "finished": "terminada",
    }.get(session.get("status", ""), session.get("status", "—"))
    return session.get("code", "—") + " · " + host + " · " + state


def session_summary(session: Dict[str, Any], uid: str) -> List[str]:
    """The lines shown for one session: board, turn and result."""
    lines = [render_board(session.get("board", EMPTY_BOARD))]
    status = session.get("status")
    if status == "waiting":
        lines.append("À espera de um adversário. Partilha o código com um amigo.")
    elif status == "finished":
        result = session.get("winner")
        if result == "draw":
            lines.append("Empate!")
        elif result:
            mine = mark_for(session, uid) == result
            lines.append(
                ("Ganhaste!" if mine else "O adversário ganhou.")
                + " (" + result + ")"
            )
        else:
            lines.append("Sessão terminada.")
    else:
        turn = session.get("turn")
        mine = mark_for(session, uid) == turn
        if mine:
            lines.append("É a tua vez (" + str(turn) + "). Joga com: multiplayer play " + session.get("code", "") + " <1-9>")
        else:
            lines.append("Vez do adversário (" + str(turn) + ").")
    return lines
