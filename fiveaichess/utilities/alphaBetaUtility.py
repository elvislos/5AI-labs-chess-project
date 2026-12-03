import chess
from fiveaichess.utilities.utility import Utility


# Waarde van schaakmat: veel groter dan alle materiaal samen, zodat mat altijd wint van materiaal
MATE_SCORE = 999999


class alphaBetaUtility(Utility):
    PIECE_VALUES = {
        chess.PAWN: 100,
        chess.KNIGHT: 300,
        chess.BISHOP: 300,
        chess.ROOK: 500,
        chess.QUEEN: 900,
        chess.KING: 0,
    }

    def board_value(self, board: chess.Board) -> int:
        if board.is_checkmate():
            return -MATE_SCORE if board.turn == chess.WHITE else MATE_SCORE

        # is_repetition(3) en is_fifty_moves() zijn veel goedkoper dan can_claim_draw(),
        # dat voor elke legale zet nagaat of die tot een remise-claim leidt. Dit wordt per blad opgeroepen.
        if (board.is_stalemate() or board.is_insufficient_material()
                or board.is_repetition(3) or board.is_fifty_moves()):
            return 0

        score = 0
        for piece_type, value in self.PIECE_VALUES.items():
            score += len(board.pieces(piece_type, chess.WHITE)) * value
            score -= len(board.pieces(piece_type, chess.BLACK)) * value

        return score
