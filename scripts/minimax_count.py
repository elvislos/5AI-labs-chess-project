"""
Telt hoeveel knopen minimax en alpha-beta bezoeken om een vaste diepte af te werken.

Dit is een bewust kale versie, los van onze agent (geen quiescence, geen tijdslimiet, geen TT),
zodat het effect van het snoeien en van de zetvolgorde apart zichtbaar wordt:
  minimax              alle knopen
  alphabeta            alpha-beta, zetten in de volgorde van python-chess
  alphabeta_ordered    alpha-beta, slagen eerst volgens MVV-LVA (zoals in onze agent)
  engine               onze volledige agent op die vaste diepte (telt ook quiescence-knopen mee)

Voorbeeld:
  python -m scripts.minimax_count --max-depth 4 --out report/data/nodes_vs_depth.json
"""
import argparse
import json
import time
from pathlib import Path

import chess

from fiveaichess.agents.alphaBetaAgent import ORDERING_PIECE_VALUES, alphaBetaAgent
from fiveaichess.utilities.alphaBetaUtility import alphaBetaUtility


POSITIONS = {
    "opening": chess.STARTING_FEN,
    "middlegame": "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8",
}

INFINITY = 10**9

VARIANTS = ("minimax", "alphabeta", "alphabeta_ordered", "engine")

# Ruime tijd zodat de vaste diepte, en niet de klok, de zoektocht van de agent stopt
ENGINE_TIME_LIMIT_MS = 600_000


class NodeCounter:
    def __init__(self, ordered: bool):
        self.utility = alphaBetaUtility()
        self.ordered = ordered
        self.nodes = 0

    def moves(self, board: chess.Board) -> list[chess.Move]:
        moves = list(board.legal_moves)
        if not self.ordered:
            return moves

        def capture_priority(move: chess.Move) -> int:
            if not board.is_capture(move):
                return 0
            victim = board.piece_type_at(move.to_square) or chess.PAWN
            return 100 + 10 * ORDERING_PIECE_VALUES[victim] - ORDERING_PIECE_VALUES[board.piece_type_at(move.from_square)]

        return sorted(moves, key=capture_priority, reverse=True)

    def minimax(self, board: chess.Board, depth: int, maximizing: bool) -> int:
        self.nodes += 1
        if depth == 0 or board.is_game_over():
            return self.utility.board_value(board)
        values = []
        for move in self.moves(board):
            board.push(move)
            values.append(self.minimax(board, depth - 1, not maximizing))
            board.pop()
        return max(values) if maximizing else min(values)

    def alpha_beta(self, board: chess.Board, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
        self.nodes += 1
        if depth == 0 or board.is_game_over():
            return self.utility.board_value(board)
        value = -INFINITY if maximizing else INFINITY
        for move in self.moves(board):
            board.push(move)
            child = self.alpha_beta(board, depth - 1, alpha, beta, not maximizing)
            board.pop()
            if maximizing:
                value = max(value, child)
                alpha = max(alpha, value)
            else:
                value = min(value, child)
                beta = min(beta, value)
            if alpha >= beta:
                break
        return value


def count_engine(fen: str, depth: int) -> dict:
    board = chess.Board(fen)
    agent = alphaBetaAgent(alphaBetaUtility(), 5.0)
    agent.use_opening_book = False
    scores = []
    agent.on_depth_completed = lambda progress: scores.append(progress.score)
    start = time.perf_counter()
    agent.calculate_move(board, {"depth": depth, "movetime": ENGINE_TIME_LIMIT_MS})
    return {"nodes": agent.nodes, "value": scores[-1], "seconds": round(time.perf_counter() - start, 2)}


def count(variant: str, fen: str, depth: int) -> dict:
    if variant == "engine":
        return count_engine(fen, depth)
    board = chess.Board(fen)
    counter = NodeCounter(ordered=(variant == "alphabeta_ordered"))
    maximizing = board.turn == chess.WHITE
    start = time.perf_counter()
    if variant == "minimax":
        value = counter.minimax(board, depth, maximizing)
    else:
        value = counter.alpha_beta(board, depth, -INFINITY, INFINITY, maximizing)
    return {"nodes": counter.nodes, "value": value, "seconds": round(time.perf_counter() - start, 2)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--max-depth", type=int, default=4)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    results: dict[str, dict] = {}
    for name, fen in POSITIONS.items():
        results[name] = {}
        for variant in args.variants:
            results[name][variant] = {}
            for depth in range(1, args.max_depth + 1):
                r = count(variant, fen, depth)
                results[name][variant][depth] = r
                print(f"{name:10} {variant:18} diepte {depth}: {r['nodes']:>9} knopen  "
                      f"waarde {r['value']:>6}  {r['seconds']}s", flush=True)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
