import chess
from fiveaichess.utilities.utility import Utility

# ik merk op dat we nog andere zaken in rekening zouden kunnen brengen die naarmaten we tegen onze agent spelen belangrijk
#blijken te zijn
PAWN_PST = [
        0, 5, 10, 0, 5, 10, 5, 0,
        5, 10, 20, 20, 25, 20, 10, 5,
        5, 10, 20, 30, 30, 20, 10, 5,
        0, 5, 20, 30, 30, 20, 5, 0,
        5, 10, 10, 20, 20, 10, 10, 5,
        5, 10, 10, -10, -10, 10, 10, 5,
        5, 10, 10, -30, -30, 10, 10, 5,
        0, 0, 0, 0, 0, 0, 0, 0
    ]

KNIGHT_PST = [
        -50, -40, -30, -30, -30, -30, -40, -50,
        -40, -20, 0, 0, 0, 0, -20, -40,
        -30, 0, 10, 15, 15, 10, 0, -30,
        -30, 5, 15, 20, 20, 15, 5, -30,
        -30, 0, 15, 20, 20, 15, 0, -30,
        -30, 5, 10, 15, 15, 10, 5, -30,
        -40, -20, 0, 5, 5, 0, -20, -40,
        -50, -40, -30, -30, -30, -30, -40, -50,
    ]

BISHOP_PST = [
        -20, -10, -10, -10, -10, -10, -10, -20,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 5, 10, 10, 5, 0, -10,
        -10, 5, 5, 10, 10, 5, 5, -10,
        -10, 0, 10, 10, 10, 10, 0, -10,
        -10, 10, 10, 10, 10, 10, 10, -10,
        -10, 5, 0, 0, 0, 0, 5, -10,
        -20, -10, -10, -10, -10, -10, -10, -20,
    ]

ROOK_PST = [
        0, 0, 0, 5, 5, 0, 0, 0,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 0, 0, 0, 0, 0, -10,
        10, 10, 10, 10, 10, 10, 10, 10,
        0, 0, 0, 0, 0, 0, 0, 0
    ]

QUEEN_PST = [
        -20, -10, -10, -5, -5, -10, -10, -20,
        -10, 0, 0, 0, 0, 0, 0, -10,
        -10, 0, 5, 5, 5, 5, 0, -10,
        -5, 0, 5, 5, 5, 5, 0, -5,
        0, 0, 5, 5, 5, 5, 0, -5,
        -10, 5, 5, 5, 5, 5, 0, -10,
        -10, 0, 5, 0, 0, 0, 0, -10,
        -20, -10, -10, -5, -5, -10, -10, -20
    ]

KING_PST = [
        -30, -40, -40, -50, -50, -40, -40, -30,
        -30, -40, -40, -50, -50, -40, -40, -30,
        -30, -40, -40, -50, -50, -40, -40, -30,
        -30, -40, -40, -50, -50, -40, -40, -30,
        -20, -30, -30, -40, -40, -30, -30, -20,
        -10, -20, -20, -20, -20, -20, -20, -10,
        20, 20, 0, 0, 0, 0, 20, 20,
        20, 30, 10, 0, 0, 10, 30, 20
    ]


class UltimateUtility(Utility):

    # de waarde van de pionnen,(x 100) omdat we dan met ints werkt idpv floats
    PIECE_VALUE = {
        chess.PAWN: 100,
        chess.KNIGHT: 320,
        chess.BISHOP: 330,
        chess.ROOK: 500,
        chess.QUEEN: 900,
        chess.KING: 0,
    }

    # mobility weights
    MOBILITY_WEIGHT = 5

    # pawn structure penalties
    DOUBLED_PAWN_PENALTY = 15
    ISOLATED_PAWN_PENALTY = 15
    PASSED_PAWN_BONUS = 30

    # bishop pair bonus
    BISHOP_PAIR_BONUS = 35


    def board_value(self, board: chess.Board) -> int:

       # als we schaakmat zijn gezet (afhankelijk van welke speler geven we gewoon een zeer slechte value terug)
        if board.is_checkmate():
            return -999999 if board.turn else 999999

        score = 0

        # feature die het de overige stukken zal bepalen met hun waarde
       # ogeveer zoals de example utility
        for piece_type, val in self.PIECE_VALUE.items():
            score += len(board.pieces(piece_type, chess.WHITE)) * val
            score -= len(board.pieces(piece_type, chess.BLACK)) * val

        # hier gaan we zien hoeveel zetten ieders kan doen: wit tegen zwart
        mobility = len(list(board.legal_moves))
        if board.turn == chess.WHITE:
            score += self.MOBILITY_WEIGHT * mobility
        else:
            score -= self.MOBILITY_WEIGHT * mobility

        # feature: het loperpaar omdat een paar vaak sterker is dan 2 paarden of loper+paard
        if len(board.pieces(chess.BISHOP, chess.WHITE)) >= 2:
            score += self.BISHOP_PAIR_BONUS
        if len(board.pieces(chess.BISHOP, chess.BLACK)) >= 2:
            score -= self.BISHOP_PAIR_BONUS

        # PAWN STRUCTURE
        score += self.evaluate_pawn_structure(board)

        # KING SAFETY
        score += self.evaluate_king_safety(board)

       #PICE SQUARE TABLES
        score += self.pst_score(board)

        return score


    def evaluate_pawn_structure(self, board: chess.Board) -> int:
        score = 0

        for color in [chess.WHITE, chess.BLACK]:
            pawns = board.pieces(chess.PAWN, color)
            files = [chess.square_file(p) for p in pawns]

            # doubled pawns
            for f in range(8):
                if files.count(f) > 1:
                    score += (-self.DOUBLED_PAWN_PENALTY
                              if color == chess.WHITE else
                              self.DOUBLED_PAWN_PENALTY)

            # isolated pawns
            for p in pawns:
                f = chess.square_file(p)
                if (f - 1 not in files) and (f + 1 not in files):
                    score += (-self.ISOLATED_PAWN_PENALTY
                              if color == chess.WHITE else
                              self.ISOLATED_PAWN_PENALTY)

            # passed pawns
            for p in pawns:
                if self.is_passed_pawn(board, p, color):
                    score += (self.PASSED_PAWN_BONUS
                              if color == chess.WHITE else
                              -self.PASSED_PAWN_BONUS)

        return score


    def is_passed_pawn(self, board: chess.Board, square, color) -> bool:
        rank = chess.square_rank(square)
        file = chess.square_file(square)
        enemy = chess.BLACK if color == chess.WHITE else chess.WHITE

        for f in [file - 1, file, file + 1]:
            if 0 <= f < 8:
                # white pawn going up, black going down
                ranks = range(rank + 1, 8) if color == chess.WHITE else range(0, rank)
                for r in ranks:
                    sq = chess.square(f, r)
                    piece = board.piece_at(sq)
                    if piece and piece.piece_type == chess.PAWN and piece.color == enemy:
                        return False

        return True


    def evaluate_king_safety(self, board: chess.Board) -> int:
        score = 0

        white_king = board.king(chess.WHITE)
        black_king = board.king(chess.BLACK)

        center_squares = {chess.E4, chess.E5, chess.D4, chess.D5}

        # king in center is dangerous
        if white_king in center_squares:
            score -= 25
        if black_king in center_squares:
            score += 25

        # Castling bonus: if neither side has rochaderechten, assume castled
        if not board.has_kingside_castling_rights(chess.WHITE) \
           and not board.has_queenside_castling_rights(chess.WHITE):
            score += 20

        if not board.has_kingside_castling_rights(chess.BLACK) \
           and not board.has_queenside_castling_rights(chess.BLACK):
            score -= 20

        return score

    def pst_score(self, board: chess.Board) -> int:
        score = 0

        piece_tables = {
            chess.PAWN: PAWN_PST,
            chess.KNIGHT: KNIGHT_PST,
            chess.BISHOP: BISHOP_PST,
            chess.ROOK: ROOK_PST,
            chess.QUEEN: QUEEN_PST,
            chess.KING: KING_PST,
        }

        for piece_type, pst in piece_tables.items():
            for square in board.pieces(piece_type, chess.WHITE):
                score += pst[square]
            for square in board.pieces(piece_type, chess.BLACK):
                score -= pst[chess.square_mirror(square)]

        return score