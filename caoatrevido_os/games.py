"""Small built-in text games for the C_A OS launcher."""

import random
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class GameInfo:
    slug: str
    title: str
    description: str


@dataclass
class GameState:
    slug: str
    target: int = 0
    attempts: int = 0
    left: int = 0
    right: int = 0
    score: int = 0


GAME_CATALOG = (
    GameInfo("guess", "Adivinha o número", "Descobre o número secreto entre 1 e 20."),
    GameInfo("math", "Conta relâmpago", "Resolve somas rápidas e aumenta a pontuação."),
)
GAME_BY_SLUG = {game.slug: game for game in GAME_CATALOG}


def start_game(slug: str, rng: Optional[random.Random] = None) -> GameState:
    generator = rng or random.Random()
    game_slug = slug.lower()
    if game_slug == "guess":
        return GameState(slug=game_slug, target=generator.randint(1, 20))
    if game_slug == "math":
        return GameState(
            slug=game_slug,
            left=generator.randint(1, 20),
            right=generator.randint(1, 20),
        )
    raise ValueError("Jogo não disponível: " + slug)


def submit_game_answer(
    state: GameState, answer: str, rng: Optional[random.Random] = None
) -> Tuple[str, bool]:
    generator = rng or random.Random()
    try:
        value = int(answer.strip())
    except ValueError:
        return "Escreve um número inteiro.", False

    if state.slug == "guess":
        state.attempts += 1
        if value == state.target:
            return "Acertaste em " + str(state.attempts) + " tentativas!", True
        if value < state.target:
            return "É mais alto.", False
        return "É mais baixo.", False

    if state.slug == "math":
        if value != state.left + state.right:
            return "Ainda não. Tenta outra vez.", False
        state.score += 1
        state.left = generator.randint(1, 20)
        state.right = generator.randint(1, 20)
        return "Certo! Pontuação: " + str(state.score) + ".", False

    return "Jogo não disponível.", True