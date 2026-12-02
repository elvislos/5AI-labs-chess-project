import time
import random
import chess

from chess import Board, Move
from fiveaichess.agents.agent import Agent
from fiveaichess.utilities.utility import Utility

# 12 piece types × 64 squares (voor eigen Zobrist hashing)
ZOBRIST_TABLE = [[random.getrandbits(64) for _ in range(64)] for _ in range(12)]
MAX_Q_DEPTH = 5  # max diepte voor als we quiescence doen


class UltimateAgent(Agent):

    name = "5AIChessAgent"
    author = "UAntwerp_Lucas_Vica"

    def __init__(self, utility: Utility, time_limit_move: float):
        super().__init__(utility, time_limit_move)
        self.TT = {}
        self.killer_moves = {}  # bijv. killer_moves[depth] = [move1, move2]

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

    def calculate_move(self, board: Board, constraints: dict[str, int] = {}) -> Move:
        start_time = time.time()
        max_depth = constraints.get("depth", 3) # de maximale zoekdiepte

        self.TT.clear()
        self.killer_moves.clear()

        # de beste zet van laatste diepte die we zijn afgegaan
        global_best_move = None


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
                val = self.alpha_beta(board,depth - 1,-10**9,10**9,start_time)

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
    def alpha_beta(self, board: Board, depth, alpha, beta, start_time,did_null=False):

        # hash maken van het spelbord bij deze move
        key = self.zobrist_hash(board)
        # gaan we nodig hebben om de TT-flags te gaan bepalen
        alpha_orig, beta_orig = alpha, beta
        # als we onze diepte hebben bereikt gaan we verder met quiescence, wat ons toelaat verder te kijken dan de cuttof
        # => horizon effect verminderen/vermijden
        if depth == 0:
            return self.quiescence(board, alpha, beta, start_time, q_depth=0)

        # ook hier weer een tijdscontrole
        if time.time() - start_time > self.time_limit_move:
            return self.utility.board_value(board)



        # als deze board layout reeds in de TT zit gaan we kijken wat voor informatie er gepaard gaat met dit bord
        # zo hebben we een aantal flags ????????????????
        if key in self.TT:
            entry = self.TT[key]
            if entry["depth"] >= depth: # als we reeds deze board layout hebben tegengekomen op een diepere diepte als nu

                if entry["flag"] == 0:      # EXACT => de value
                    return entry["value"]

                elif entry["flag"] == 1:    # LOWERBOUND
                    alpha = max(alpha, entry["value"])

                elif entry["flag"] == 2:    # UPPERBOUND
                    beta = min(beta, entry["value"])

                if alpha >= beta:
                    return entry["value"]





            # -------- NULL MOVE PRUNING --------
        NULL_MOVE_REDUCTION = 2
        if depth >= 3 and not board.is_check() and not did_null:
            board.push(chess.Move.null())
            score = -self.alpha_beta(board,depth - 1 - NULL_MOVE_REDUCTION,-beta,-beta + 1,start_time,True)
            board.pop()
            if score >= beta:
                return beta




        # --- MOVE ORDERING --------------------------------------------------------------------------------------
        # we lijsten eerst alle mogelijk moves op die we op deze moment kunnen zetten
        moves = list(board.legal_moves)

        tt_move = None
        if key in self.TT and "best_move" in self.TT[key]:
            tt_move = self.TT[key]["best_move"]
            if tt_move not in moves:
                tt_move = None

        killers = set(self.killer_moves.get(depth, []))

        captures = []
        killer_moves = []
        quiet_moves = []

        for move in moves:
            if move == tt_move:
                continue
            if board.is_capture(move):
                captures.append(move)
            elif move in killers:
                killer_moves.append(move)
            else:
                quiet_moves.append(move)

        def get_piece_value(piece_type):
            piece_values = { chess.PAWN: 1,chess.KNIGHT: 3,chess.BISHOP: 3,chess.ROOK: 5,chess.QUEEN: 9,chess.KING: 100}
            return piece_values.get(piece_type, 0)

        def mvv_lva_score(move):
            victim = board.piece_at(move.to_square)
            attacker = board.piece_at(move.from_square)

            victim_value = (
                get_piece_value(chess.PAWN)
                if victim is None else
                get_piece_value(victim.piece_type)
            )
            attacker_value = (
                0 if attacker is None else
                get_piece_value(attacker.piece_type)
            )

            return 10 * victim_value - attacker_value
        # we sorteren enkel de captures op mvv-lva
        captures.sort(key=mvv_lva_score, reverse=True)

        # Finale volgorde
        ordered_moves = []

        # we gaan dus eerst de TT moves hebben, nadien de captures (gesorteerd volgens mvv-lva)
        # dan de killer moves en dan de andere moves
        if tt_move:
            ordered_moves.append(tt_move)
        ordered_moves.extend(captures)
        ordered_moves.extend(killer_moves)
        ordered_moves.extend(quiet_moves)








        maximizing = (board.turn == chess.WHITE)


        if maximizing: #----------- ---------- ---------- --------- -------- -------
            value = -10**9
            best_move_local = None

            for move in ordered_moves: # we gaan over de geordende zetten
                board.push(move)
                val = self.alpha_beta(board, depth - 1, alpha, beta, start_time,did_null=False) # recursieve call
                board.pop()

                if val > value:
                    value = val
                    best_move_local = move

                alpha = max (alpha, val)
                if beta <= alpha:
                    # Sla killer move op als het geen capture is
                    if not board.is_capture(move):
                        self.store_killer_move(move, depth)
                    break

        else: # we gaan aan minimizing doen ---------- ---------- ------------ ----------
            value = 10**9
            best_move_local = None

            for move in ordered_moves:
                board.push(move)
                val = self.alpha_beta(board, depth - 1, alpha, beta, start_time,did_null=False)
                board.pop()

                if val < value:
                    value = val
                    best_move_local = move

                beta = min(beta, val)
                if beta <= alpha:
                    # Sla killer move op als het geen capture is
                    if not board.is_capture(move):
                        self.store_killer_move(move, depth)
                    break # dit is de exacte moment waarop we niet verder een bepaalde pad opgaan => PRUNING!!!!!



        # TT store (zelfde logica voor max en min)
        if value <= alpha_orig:
            flag = 2  # UPPERBOUND
        elif value >= beta_orig:
            flag = 1  # LOWERBOUND
        else:
            flag = 0  # EXACT =>

        self.TT[key] = {"value": value,"depth": depth,"flag": flag,"best_move": best_move_local}

        return value





    def quiescence(self, board: Board, alpha, beta, start_time, q_depth=0):

        #controle op tijdslimiet
        if time.time() - start_time > self.time_limit_move:
            return self.utility.board_value(board)

        # de score van de huidige positie
        huidige_waarde = self.utility.board_value(board)

        # we mogen onze boudary niet overschrijden
        if q_depth >= MAX_Q_DEPTH:
            return huidige_waarde

        #Alpha-beta pruning op basis van de huidige score
        if board.turn == chess.WHITE:
            if huidige_waarde >= beta:
                return beta
            alpha = max(alpha, huidige_waarde)
        else:
            if huidige_waarde <= alpha:
                return alpha
            beta = min(beta, huidige_waarde)

        # we gaan Alleen de captures  onderzoeken
        for move in board.generate_legal_captures():
            board.push(move)
            score = self.quiescence(board, alpha, beta, start_time, q_depth + 1)
            board.pop()

            if board.turn == chess.WHITE:
                if score >= beta:
                    return beta
                alpha = max(alpha, score)
            else:
                if score <= alpha:
                    return alpha
                beta = min(beta, score)

        return alpha if board.turn == chess.WHITE else beta

    def store_killer_move(self, move, depth):
        if depth not in self.killer_moves:
            self.killer_moves[depth] = []
        if move not in self.killer_moves[depth]:
            self.killer_moves[depth].insert(0, move)
            # Beperk tot 2 killer moves
            if len(self.killer_moves[depth]) > 2:
                self.killer_moves[depth] = self.killer_moves[depth][:2]