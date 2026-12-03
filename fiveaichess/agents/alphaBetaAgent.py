import random
import time
import chess
from chess import Board, Move
from fiveaichess.agents.agent import Agent
from fiveaichess.utilities.utility import Utility


INFINITY = 10**9

# Iterative deepening stopt hoe dan ook op deze diepte (enkel relevant bij zeer eenvoudige stellingen)
MAX_DEPTH = 64

# Bij een schaakklok spelen we ongeveer alsof er nog zoveel zetten te gaan zijn
EXPECTED_MOVES_LEFT = 30

# Deel van de increment dat we per zet durven op te gebruiken (rest is veiligheidsmarge)
INCREMENT_USAGE = 0.8


class SearchTimeout(Exception):
    """Wordt opgegooid zodra de tijd voor deze zet op is, om de zoektocht meteen af te breken."""


class alphaBetaAgent(Agent):
    name = "AlphaBetaAgent"
    author = "UAntwerp - Robbe De Wit & Elvis Los"

    def __init__(self, utility: Utility, time_limit_move: float):
        super().__init__(utility, time_limit_move)
        self.deadline = 0.0
        self.last_completed_depth = 0

    def calculate_move(self, board: Board, constraints: dict[str, int] | None = None) -> Move:
        constraints = constraints or {}
        legal_moves = list(board.legal_moves)

        if not legal_moves:
            raise ValueError("Geen legale zetten beschikbaar")

        self.deadline = time.time() + self.time_budget(board, constraints)
        max_depth = constraints.get("depth", MAX_DEPTH)

        # Iterative deepening: eerst diepte 1, dan 2, ... zolang er tijd is.
        # We spelen altijd de beste zet van de laatste diepte die we VOLLEDIG hebben doorzocht,
        # want een half afgewerkte diepte heeft niet alle zetten met elkaar vergeleken.
        best_move = random.choice(legal_moves)
        self.last_completed_depth = 0

        for depth in range(1, max_depth + 1):
            try:
                best_move = self.search_root(board, depth, legal_moves, best_move)
                self.last_completed_depth = depth
            except SearchTimeout:
                break

        return best_move

    def time_budget(self, board: Board, constraints: dict[str, int]) -> float:
        """Hoeveel seconden we aan deze zet mogen besteden. UCI geeft alle tijden in milliseconden."""
        if "movetime" in constraints:
            return constraints["movetime"] / 1000

        remaining_key = "wtime" if board.turn == chess.WHITE else "btime"
        increment_key = "winc" if board.turn == chess.WHITE else "binc"

        if remaining_key not in constraints:
            return self.time_limit_move

        remaining = constraints[remaining_key] / 1000
        increment = constraints.get(increment_key, 0) / 1000
        return remaining / EXPECTED_MOVES_LEFT + increment * INCREMENT_USAGE

    def search_root(self, board: Board, depth: int, legal_moves: list[Move], previous_best: Move) -> Move:
        maximizing = board.turn == chess.WHITE
        alpha = -INFINITY
        beta = INFINITY
        best_value = -INFINITY if maximizing else INFINITY
        best_move = previous_best

        # De beste zet van de vorige diepte eerst proberen: die is meestal nog steeds goed,
        # waardoor alpha/beta meteen scherp staan en we meer kunnen snoeien.
        ordered_moves = [previous_best] + [move for move in legal_moves if move != previous_best]

        for move in ordered_moves:
            board.push(move)
            try:
                val = self.alpha_beta(board, depth - 1, alpha, beta, not maximizing)
            finally:
                board.pop()

            if maximizing:
                if val > best_value:
                    best_value = val
                    best_move = move
                alpha = max(alpha, best_value)
            else:
                if val < best_value:
                    best_value = val
                    best_move = move
                beta = min(beta, best_value)

        return best_move

    def alpha_beta(self, board: Board, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
        if time.time() > self.deadline:
            raise SearchTimeout()

        if depth == 0 or board.is_game_over():
            return self.utility.board_value(board)

        if maximizing:
            value = -INFINITY
            for move in board.legal_moves:
                board.push(move)
                try:
                    val = self.alpha_beta(board, depth - 1, alpha, beta, False)
                finally:
                    board.pop()

                value = max(value, val)
                alpha = max(alpha, value)
                if alpha >= beta:
                    break
            return value

        value = INFINITY
        for move in board.legal_moves:
            board.push(move)
            try:
                val = self.alpha_beta(board, depth - 1, alpha, beta, True)
            finally:
                board.pop()

            value = min(value, val)
            beta = min(beta, value)
            if beta <= alpha:
                break
        return value
