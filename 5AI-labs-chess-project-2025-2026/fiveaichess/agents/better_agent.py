import time
import random
import chess

from chess import Board, Move
from fiveaichess.agents.agent import Agent
from fiveaichess.utilities.utility import Utility

# 12 piece types × 64 squares (voor eigen Zobrist hashing)
ZOBRIST_TABLE = [[random.getrandbits(64) for _ in range(64)] for _ in range(12)]

MAX_Q_DEPTH = 5  # max diepte voor als we quiescence doen


class better_Agent(Agent):

    name = "5AIChessAgent"
    author = "UAntwerp_Lucas"

    def __init__(self, utility: Utility, time_limit_move: float):
        super().__init__(utility, time_limit_move)
        self.TT = {}

    # Zobrist hash van de huidige bordpositie die de key zal zijn in onze Transposition table => dictionary !
    def zobrist_hash(self, board: Board) -> int:
        h = 0
        for square in range(64): # we gaan over alle 64 velden
            piece = board.piece_at(square) # als er een pion staat bepalen we welke
            if piece:
                index = (piece.piece_type - 1) + (6 if piece.color == chess.BLACK else 0)
                h ^= ZOBRIST_TABLE[index][square]
        return h





    #-------------------------------------------------------------------------------------------------------------------
    # dit is eigenlijk de top level van onze agent die aan iterative deepening zal (onderling alpha beta)
    # ik merk ook op dat we steeds gaan controleren of we niet over de tijdslimiet gaan (self.time_limit_move)
    #
    def calculate_move(self, board: Board, constraints: dict[str, int] = {}) -> Move:
        start_time = time.time()

        max_depth = constraints.get("depth", 3) # de maximale zoekdiepte

        # de beste zet van laatste diepte die we zijn afgegaan
        global_best_move = None
        #global_best_value = None

        # hier is het principe van iterative deepening gebruikt: eerst diepte 1, dan 2, dan 3
        for depth in range(1, max_depth + 1):
            if time.time() - start_time > self.time_limit_move:
                break

            if board.turn == chess.WHITE: # initialisatie van de values afh van welke kleur men heeft
                best_value = -10**9 # want we doen aan maximizing
            else:
                best_value = 10**9 # we doen aan minimizing

            best_move = None

            for move in board.legal_moves:
                if time.time() - start_time > self.time_limit_move:
                    break

                board.push(move)
                # voor elke move die we kunnen doen gaan we deze 'virtueel' spelen op het bord en bepalen we
                #welke waarde deze move heeft. na het bepalen zetten we het bord terug met board.pop()
                val = self.alpha_beta(
                    board,
                    depth - 1,
                    -10**9,
                    10**9,
                    start_time
                )
                board.pop()

                # hier slagen we steeds de move op met de beste waarde tot nu toe
                if board.turn == chess.WHITE:
                    # witte agent kiest max
                    if val > best_value:
                        best_value = val
                        best_move = move
                else:
                    # zwarte agent kiest min
                    if val < best_value:
                        best_value = val
                        best_move = move

            # als we deze diepte volledig gehaald hebben: update global best
            if best_move is not None and (time.time() - start_time) <= self.time_limit_move:
                global_best_move = best_move
                global_best_value = best_value
            else:
                # konden deze diepte niet afwerken → stop met verdiepen
                break

        # fallback: als er nog niets gevonden is, neem random
        if global_best_move is None:
            global_best_move = random.choice(list(board.legal_moves))

        return global_best_move







    # dit ils het eigenlijke searching algoritme die we gaan gebruiken om de serach tree van de mogelijke zetten
    # te gaan overlopen, je gaat zien dat we hier gebruikmaken van de Transposition table en move ordering om
    # zo snel efficient mogelijk te gaan werken (geen overbodige werk leveren)
    def alpha_beta(self, board: Board, depth, alpha, beta, start_time):

        # gaan we nodig hebben om de TT-flags te gaan bepalen
        alpha_orig, beta_orig = alpha, beta

        # ook hier weer een tijdscontrole
        if time.time() - start_time > self.time_limit_move:
            return self.utility.board_value(board)

        # hash maken van het spelbord bij deze move
        key = self.zobrist_hash(board)

        # als deze layout reeds in de TT zit gaan we kijken wat voor informatie er gepaard gaat met dit bord
        # zo hebben we een aantal flags ????????????????
        if key in self.TT:
            entry = self.TT[key]
            if entry["depth"] >= depth:

                if entry["flag"] == 0:      # EXACT
                    return entry["value"]
                elif entry["flag"] == 1:    # LOWERBOUND
                    alpha = max(alpha, entry["value"])
                elif entry["flag"] == 2:    # UPPERBOUND
                    beta = min(beta, entry["value"])

                if alpha >= beta:
                    return entry["value"]

        # als we onze diepte hebben beriekt gaan we verder met quiescence, wat ons toelaat verder te kijken dan de cuttof
        # => horizon effect verminderen/vermijden
        if depth == 0:
            return self.quiescence(board, alpha, beta, start_time, q_depth=0)

        # --- MOVE ORDERING ---
        # we lijsten eerst alle mogelijk moves op
        moves = list(board.legal_moves)

        # TT move first ???????????????????????????????????????
        if key in self.TT and "best_move" in self.TT[key]:
            tt_move = self.TT[key]["best_move"]
            if tt_move in moves:
                moves.remove(tt_move)
                moves.insert(0, tt_move)

        # we gaan de moves verder sorteren zodat we eerst de moves gaan bekijken die zorgen dat we de tegenstander
        # pakken (capture)
        moves.sort(key=lambda m: board.is_capture(m), reverse=True)

        maximizing = (board.turn == chess.WHITE)

        if maximizing: #----------- ---------- ---------- --------- -------- -------
            value = -10**9
            best_move_local = None

            for move in moves: # we gaan over de geordende zetten
                board.push(move)
                val = self.alpha_beta(board, depth - 1, alpha, beta, start_time) # recursieve call
                board.pop()

                if val > value:
                    value = val
                    best_move_local = move

                alpha = max(alpha, val)
                if alpha >= beta:
                    break

        else: # we gaan aan minimizing doen ---------- ---------- ------------ ----------
            value = 10**9
            best_move_local = None

            for move in moves:
                board.push(move)
                val = self.alpha_beta(board, depth - 1, alpha, beta, start_time)
                board.pop()

                if val < value:
                    value = val
                    best_move_local = move

                beta = min(beta, val)
                if beta <= alpha:
                    break

        # TT store (zelfde logica voor max en min)
        if value <= alpha_orig:
            flag = 2  # UPPERBOUND
        elif value >= beta_orig:
            flag = 1  # LOWERBOUND
        else:
            flag = 0  # EXACT

        self.TT[key] = {
            "value": value,
            "depth": depth,
            "flag": flag,
            "best_move": best_move_local
        }

        return value

    def quiescence(self, board: Board, alpha, beta, start_time, q_depth=0):
        # tijdslimiet
        if time.time() - start_time > self.time_limit_move:
            return self.utility.board_value(board)

        stand_pat = self.utility.board_value(board)

        # quiescence dieptelimiet
        if q_depth >= MAX_Q_DEPTH:
            return stand_pat

        # alpha-beta check
        # ???????????????????????????????
        if stand_pat >= beta:
            return beta
        if alpha < stand_pat:
            alpha = stand_pat

        # alleen tactische zetten onderzoeken (capturen)
        for move in board.generate_legal_captures():
            board.push(move)
            score = -self.quiescence(board, -beta, -alpha, start_time, q_depth + 1)
            board.pop()

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha
