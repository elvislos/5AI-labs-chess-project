import random
import time
from dataclasses import dataclass
from typing import Callable

import chess
from chess import Board, Move
from fiveaichess.agents.agent import Agent
from fiveaichess.utilities.utility import Utility
from fiveaichess.utilities.alphaBetaUtility import MATE_SCORE


INFINITY = 10**9

# Iterative deepening stopt hoe dan ook op deze diepte (enkel relevant bij zeer eenvoudige stellingen)
MAX_DEPTH = 64

# Hoeveel plies diep tabellen per ply (zoals de killer moves) maximaal gaan; ruim boven MAX_DEPTH,
# omdat quiescence en schaak-extensies dieper kunnen gaan dan de nominale diepte
MAX_PLY = 128

# Aantal killer moves dat we per ply onthouden
KILLERS_PER_PLY = 2

# Bij een schaakklok spelen we ongeveer alsof er nog zoveel zetten te gaan zijn
EXPECTED_MOVES_LEFT = 30

# Deel van de increment dat we per zet durven op te gebruiken (rest is veiligheidsmarge)
INCREMENT_USAGE = 0.8

# Enkel gebruikt om zetten te sorteren, niet om het bord te evalueren
ORDERING_PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 10,
}

# Prioriteiten bij het sorteren: hoe hoger, hoe vroeger de zet bekeken wordt
PRIORITY_PREVIOUS_BEST = 1000
PRIORITY_CAPTURE = 100
PRIORITY_PROMOTION = 90
PRIORITY_KILLER = 80

# Scores boven deze grens zijn mat-scores (geen materiaalvoordeel komt ooit zo hoog)
MATE_THRESHOLD = MATE_SCORE - 1000


class SearchTimeout(Exception):
    """Wordt opgegooid zodra de tijd voor deze zet op is, om de zoektocht meteen af te breken."""


@dataclass
class SearchProgress:
    """Wat we na elke volledig afgewerkte diepte weten; de UCI-engine toont dit als 'info'-regel."""
    depth: int
    score: int          # vanuit wit bekeken, zoals de Utility
    nodes: int
    seconds: float
    best_move: Move


class alphaBetaAgent(Agent):
    name = "AlphaBetaAgent"
    author = "UAntwerp - Robbe De Wit & Elvis Los"

    def __init__(self, utility: Utility, time_limit_move: float):
        super().__init__(utility, time_limit_move)
        self.deadline = 0.0
        self.last_completed_depth = 0
        # Aantal bezochte knopen in de laatste zoektocht (voor metingen in het rapport)
        self.nodes = 0
        # Lengte van de zetgeschiedenis bij de start van de zoektocht, om de mat-afstand te kennen
        self.root_ply = 0
        # Per ply de rustige zetten die er recent een cutoff gaven (killer moves)
        self.killers: list[list[Move]] = self.empty_killer_table()
        # Optioneel: wordt na elke afgewerkte diepte opgeroepen (de UCI-engine zet dit, scripts niet)
        self.on_depth_completed: Callable[[SearchProgress], None] | None = None

    def calculate_move(self, board: Board, constraints: dict[str, int] | None = None) -> Move:
        constraints = constraints or {}
        legal_moves = list(board.legal_moves)

        if not legal_moves:
            raise ValueError("Geen legale zetten beschikbaar")

        start_time = time.time()
        self.deadline = start_time + self.time_budget(board, constraints)
        max_depth = constraints.get("depth", MAX_DEPTH)

        # Iterative deepening: eerst diepte 1, dan 2, ... zolang er tijd is.
        # We spelen altijd de beste zet van de laatste diepte die we VOLLEDIG hebben doorzocht,
        # want een half afgewerkte diepte heeft niet alle zetten met elkaar vergeleken.
        best_move = random.choice(legal_moves)
        self.last_completed_depth = 0
        self.nodes = 0
        self.root_ply = len(board.move_stack)
        # Killers van een vorige zet horen bij een andere stelling: opnieuw beginnen
        self.killers = self.empty_killer_table()

        for depth in range(1, max_depth + 1):
            try:
                best_move, best_value = self.search_root(board, depth, legal_moves, best_move)
                self.last_completed_depth = depth
            except SearchTimeout:
                break

            if self.on_depth_completed:
                self.on_depth_completed(SearchProgress(depth, best_value, self.nodes,
                                                       time.time() - start_time, best_move))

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

    def search_root(self, board: Board, depth: int, legal_moves: list[Move],
                    previous_best: Move) -> tuple[Move, int]:
        maximizing = board.turn == chess.WHITE
        alpha = -INFINITY
        beta = INFINITY
        best_value = -INFINITY if maximizing else INFINITY
        best_move = previous_best

        for move in self.order_moves(board, legal_moves, previous_best):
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

        return best_move, best_value

    def order_moves(self, board: Board, moves, first_move: Move | None = None,
                    killers: list[Move] = ()) -> list[Move]:
        """
        Alpha-beta snoeit het meest als de beste zet als eerste bekeken wordt.
        Volgorde: beste zet van de vorige diepte, dan slagen (MVV-LVA), dan promoties,
        dan killer moves, dan de rest.
        """
        def priority(move: Move) -> int:
            if move == first_move:
                return PRIORITY_PREVIOUS_BEST
            if board.is_capture(move):
                return PRIORITY_CAPTURE + self.mvv_lva(board, move)
            if move.promotion:
                return PRIORITY_PROMOTION
            if move in killers:
                return PRIORITY_KILLER
            return 0

        return sorted(moves, key=priority, reverse=True)

    def mvv_lva(self, board: Board, move: Move) -> int:
        """Most Valuable Victim, Least Valuable Attacker: pion slaat dame eerst, dame slaat pion laatst."""
        # Bij en passant staat er niets op het doelveld; het geslagen stuk is dan een pion
        victim = board.piece_type_at(move.to_square) or chess.PAWN
        attacker = board.piece_type_at(move.from_square)
        return 10 * ORDERING_PIECE_VALUES[victim] - ORDERING_PIECE_VALUES[attacker]

    @staticmethod
    def empty_killer_table() -> list[list[Move]]:
        return [[] for _ in range(MAX_PLY)]

    def ply_from_root(self, board: Board) -> int:
        """Hoeveel zetten we sinds het begin van de zoektocht 'virtueel' gespeeld hebben."""
        return len(board.move_stack) - self.root_ply

    def store_killer(self, board: Board, move: Move) -> None:
        """
        Een rustige zet die een cutoff gaf, is vaak ook in een broer-tak op dezelfde ply sterk
        (bv. een dreiging die de tegenstander moet beantwoorden). Slagen en promoties niet:
        die komen via MVV-LVA al vooraan.
        """
        if board.is_capture(move) or move.promotion:
            return
        ply = self.ply_from_root(board)
        if ply >= MAX_PLY:
            return
        killers = self.killers[ply]
        if move in killers:
            return
        killers.insert(0, move)
        del killers[KILLERS_PER_PLY:]

    def evaluate(self, board: Board) -> int:
        """
        Utility-waarde, maar een mat dichter bij de wortel scoort extremer.
        Zonder deze correctie zijn 'mat in 1' en 'mat in 5' even goed, en kan de agent
        rond een gewonnen stelling blijven draaien zonder ooit mat te zetten.
        """
        value = self.utility.board_value(board)
        if abs(value) >= MATE_THRESHOLD:
            ply = self.ply_from_root(board)
            value = value - ply if value > 0 else value + ply
        return value

    def alpha_beta(self, board: Board, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
        if time.time() > self.deadline:
            raise SearchTimeout()
        self.nodes += 1

        if board.is_game_over():
            return self.evaluate(board)

        # Niet meteen evalueren op de horizon: eerst de slagwisselingen uitrekenen
        if depth == 0:
            return self.quiescence(board, alpha, beta, maximizing)

        ply = self.ply_from_root(board)
        killers = self.killers[ply] if ply < MAX_PLY else []
        ordered_moves = self.order_moves(board, board.legal_moves, killers=killers)

        if maximizing:
            value = -INFINITY
            for move in ordered_moves:
                board.push(move)
                try:
                    val = self.alpha_beta(board, depth - 1, alpha, beta, False)
                finally:
                    board.pop()

                value = max(value, val)
                alpha = max(alpha, value)
                if alpha >= beta:
                    self.store_killer(board, move)
                    break
            return value

        value = INFINITY
        for move in ordered_moves:
            board.push(move)
            try:
                val = self.alpha_beta(board, depth - 1, alpha, beta, True)
            finally:
                board.pop()

            value = min(value, val)
            beta = min(beta, value)
            if beta <= alpha:
                self.store_killer(board, move)
                break
        return value

    def quiescence(self, board: Board, alpha: int, beta: int, maximizing: bool) -> int:
        """
        Zoekt na de vaste diepte verder, maar enkel naar slagzetten, tot de stelling 'rustig' is.
        Zo evalueren we nooit midden in een slagwisseling (horizon effect): zonder dit denkt de agent
        dat 'dame slaat gedekte pion' +1 pion oplevert, omdat hij het terugslaan niet meer ziet.
        """
        if time.time() > self.deadline:
            raise SearchTimeout()
        self.nodes += 1

        in_check = board.is_check()

        if in_check:
            # Wie schaak staat, moet reageren: 'niets doen' (stand pat) is geen optie,
            # dus bekijken we alle uitwegen en niet alleen de slagzetten.
            moves = list(board.legal_moves)
            if not moves:
                return self.evaluate(board)  # schaakmat
            value = -INFINITY if maximizing else INFINITY
        else:
            # Stand pat: de speler aan zet is niet verplicht om te slaan,
            # dus de huidige evaluatie is al een ondergrens (wit) of bovengrens (zwart).
            stand_pat = self.evaluate(board)
            if maximizing:
                if stand_pat >= beta:
                    return stand_pat
                alpha = max(alpha, stand_pat)
            else:
                if stand_pat <= alpha:
                    return stand_pat
                beta = min(beta, stand_pat)
            value = stand_pat
            moves = board.generate_legal_captures()

        for move in self.order_moves(board, moves):
            board.push(move)
            try:
                val = self.quiescence(board, alpha, beta, not maximizing)
            finally:
                board.pop()

            if maximizing:
                value = max(value, val)
                alpha = max(alpha, value)
            else:
                value = min(value, val)
                beta = min(beta, value)
            if alpha >= beta:
                break
        return value
