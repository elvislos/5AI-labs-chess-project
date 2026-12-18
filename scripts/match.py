"""
Speelt een reeks partijen tussen twee UCI-engines en schrijft de uitslag (JSON) en de partijen (PGN) weg.

Spelers:
  current          onze engine uit deze checkout
  git:<revisie>    onze engine zoals ze was in een oudere commit (bv. git:851e6fe)
  stockfish:<elo>  Stockfish, afgezwakt tot ongeveer deze Elo (minimum 1320)

Elke opening uit OPENINGS wordt twee keer gespeeld met omgewisselde kleuren,
zodat geen van beide spelers voordeel heeft van de opening of van de kleur.

Voorbeeld:
  python -m scripts.match --a current --b stockfish:1500 --games 10 --movetime 1000 \
      --out report/data/match_current_vs_sf1500.json
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

import chess
import chess.engine
import chess.pgn


REPO_ROOT = Path(__file__).resolve().parents[1]
ENGINE_MODULE = "fiveaichess.engines.alphaBetaEngine"

# Korte, gangbare openingen (UCI-notatie) om de partijen te laten verschillen
OPENINGS = {
    "Italian": "e2e4 e7e5 g1f3 b8c6 f1c4",
    "Queen's Gambit Declined": "d2d4 d7d5 c2c4 e7e6",
    "Sicilian": "e2e4 c7c5 g1f3 d7d6",
    "French": "e2e4 e7e6 d2d4 d7d5",
    "English": "c2c4 e7e5 b1c3 g8f6",
}

# Een partij die zo lang duurt, wordt als remise beschouwd (adjudicatie)
MAX_PLIES = 240

# Stockfish aanvaardt geen lagere UCI_Elo dan dit
STOCKFISH_MIN_ELO = 1320

# Grens voor de Elo-schatting: bij 0% of 100% score is het verschil oneindig
SCORE_CLAMP = 0.01


class PlayerSpecError(ValueError):
    """Een spelernaam die dit script niet kent."""


def open_player(spec: str, stack: ExitStack) -> tuple[str, chess.engine.SimpleEngine]:
    """Start de engine voor een spelernaam en registreert het afsluiten op de ExitStack."""
    if spec == "current":
        return "current", stack.enter_context(_python_engine(REPO_ROOT))

    if spec.startswith("git:"):
        revision = spec.removeprefix("git:")
        worktree = stack.enter_context(_temporary_worktree(revision))
        return f"git:{revision}", stack.enter_context(_python_engine(worktree))

    if spec.startswith("stockfish:"):
        elo = int(spec.removeprefix("stockfish:"))
        if elo < STOCKFISH_MIN_ELO:
            raise PlayerSpecError(f"Stockfish kan niet zwakker dan Elo {STOCKFISH_MIN_ELO}")
        engine = stack.enter_context(_engine(_stockfish_path()))
        engine.configure({"UCI_LimitStrength": True, "UCI_Elo": elo})
        return f"Stockfish {elo}", engine

    raise PlayerSpecError(f"Onbekende speler '{spec}'. Gebruik current, git:<revisie> of stockfish:<elo>.")


def _python_engine(project_root: Path):
    """Onze engine als apart proces, met de code uit project_root."""
    env = dict(os.environ, PYTHONPATH=str(project_root))
    return _engine([sys.executable, "-m", ENGINE_MODULE], env=env, cwd=project_root)


def _engine(command, **popen_args):
    return chess.engine.SimpleEngine.popen_uci(command, **popen_args)


def _stockfish_path() -> str:
    path = os.getenv("UCI_ENGINE_PATH") or shutil.which("stockfish")
    if not path:
        raise FileNotFoundError("Stockfish niet gevonden: zet UCI_ENGINE_PATH of installeer stockfish")
    return path


class _temporary_worktree:
    """Een losse checkout van een oudere commit, die na de match weer verdwijnt."""

    def __init__(self, revision: str):
        self.revision = revision
        self.path = Path(tempfile.mkdtemp(prefix="chess-match-"))

    def __enter__(self) -> Path:
        subprocess.run(["git", "-C", str(REPO_ROOT), "worktree", "add", "--detach", "--quiet",
                        str(self.path), self.revision], check=True)
        return self.path

    def __exit__(self, *exc_info) -> None:
        subprocess.run(["git", "-C", str(REPO_ROOT), "worktree", "remove", "--force", str(self.path)], check=True)


def play_game(white, black, opening_moves: str, movetime: float) -> chess.pgn.Game:
    (white_name, white_engine), (black_name, black_engine) = white, black
    board = chess.Board()
    for uci in opening_moves.split():
        board.push_uci(uci)

    limit = chess.engine.Limit(time=movetime)
    while not board.is_game_over(claim_draw=True) and len(board.move_stack) < MAX_PLIES:
        engine = white_engine if board.turn == chess.WHITE else black_engine
        board.push(engine.play(board, limit).move)

    game = chess.pgn.Game.from_board(board)
    game.headers["White"] = white_name
    game.headers["Black"] = black_name
    game.headers["Result"] = board.result(claim_draw=True) if board.is_game_over(claim_draw=True) else "1/2-1/2"
    return game


def score_for(player_name: str, game: chess.pgn.Game) -> float:
    result = game.headers["Result"]
    if result == "1/2-1/2":
        return 0.5
    winner = game.headers["White"] if result == "1-0" else game.headers["Black"]
    return 1.0 if winner == player_name else 0.0


def elo_difference(score_fraction: float) -> float:
    """Elo-verschil dat bij deze scorefractie hoort (logistisch Elo-model)."""
    p = min(max(score_fraction, SCORE_CLAMP), 1 - SCORE_CLAMP)
    return -400 * math.log10(1 / p - 1)


def run_match(spec_a: str, spec_b: str, games: int, movetime: float, pgn_path: Path | None) -> dict:
    with ExitStack() as stack:
        player_a = open_player(spec_a, stack)
        player_b = open_player(spec_b, stack)
        name_a = player_a[0]

        openings = list(OPENINGS.items())
        played = []
        start = time.perf_counter()
        for index in range(games):
            opening_name, opening_moves = openings[(index // 2) % len(openings)]
            white, black = (player_a, player_b) if index % 2 == 0 else (player_b, player_a)
            game = play_game(white, black, opening_moves, movetime)
            game.headers["Event"] = f"Lab 4 match: {opening_name}"
            game.headers["Round"] = str(index + 1)
            played.append(game)
            print(f"partij {index + 1}/{games} ({opening_name}): {game.headers['White']} - "
                  f"{game.headers['Black']} {game.headers['Result']}", flush=True)

    scores = [score_for(name_a, g) for g in played]
    wins, draws = scores.count(1.0), scores.count(0.5)
    fraction = sum(scores) / len(scores)

    if pgn_path:
        pgn_path.parent.mkdir(parents=True, exist_ok=True)
        with pgn_path.open("w", encoding="utf-8") as pgn_file:
            for game in played:
                print(game, file=pgn_file, end="\n\n")

    return {
        "player_a": name_a,
        "player_b": player_b[0],
        "games": len(played),
        "movetime_s": movetime,
        "wins_a": wins,
        "draws": draws,
        "losses_a": len(played) - wins - draws,
        "score_a": round(fraction, 3),
        "elo_difference_a": round(elo_difference(fraction)),
        "minutes": round((time.perf_counter() - start) / 60, 1),
        "results": [g.headers["Result"] for g in played],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--a", required=True, help="speler A (current, git:<revisie>, stockfish:<elo>)")
    parser.add_argument("--b", required=True, help="speler B")
    parser.add_argument("--games", type=int, default=10)
    parser.add_argument("--movetime", type=int, default=1000, help="denktijd per zet in milliseconden")
    parser.add_argument("--out", type=Path, help="JSON-bestand voor de uitslag (de PGN komt ernaast)")
    args = parser.parse_args()

    pgn_path = args.out.with_suffix(".pgn") if args.out else None
    summary = run_match(args.a, args.b, args.games, args.movetime / 1000, pgn_path)
    print(json.dumps(summary, indent=2))

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
