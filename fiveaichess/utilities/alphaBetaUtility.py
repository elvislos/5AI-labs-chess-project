import chess
from fiveaichess.utilities.utility import Utility

# Waarde van schaakmat: veel groter dan alle materiaal samen, zodat mat altijd wint van materiaal
MATE_SCORE = 999999

PAWN_PST = [
    0, 0, 0, 0, 0, 0, 0, 0,
    5, 10, 10, -20, -20, 10, 10, 5,
    5, -5, -10, 0, 0, -10, -5, 5,
    0, 0, 0, 20, 20, 0, 0, 0,
    5, 5, 10, 25, 25, 10, 5, 5,
    10, 10, 20, 30, 30, 20, 10, 10,
    50, 50, 50, 50, 50, 50, 50, 50,
    0, 0, 0, 0, 0, 0, 0, 0,
]

KNIGHT_PST = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20, 0, 5, 5, 0, -20, -40,
    -30, 5, 10, 15, 15, 10, 5, -30,
    -30, 0, 15, 20, 20, 15, 0, -30,
    -30, 5, 15, 20, 20, 15, 5, -30,
    -30, 0, 10, 15, 15, 10, 0, -30,
    -40, -20, 0, 0, 0, 0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

BISHOP_PST = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10, 5, 0, 0, 0, 0, 5, -10,
    -10, 10, 10, 10, 10, 10, 10, -10,
    -10, 0, 10, 10, 10, 10, 0, -10,
    -10, 5, 5, 10, 10, 5, 5, -10,
    -10, 0, 5, 10, 10, 5, 0, -10,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

ROOK_PST = [
    0, 0, 0, 5, 5, 0, 0, 0,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    5, 10, 10, 10, 10, 10, 10, 5,
    0, 0, 0, 0, 0, 0, 0, 0,
]

QUEEN_PST = [
    -20, -10, -10, -5, -5, -10, -10, -20,
    -10, 0, 5, 0, 0, 0, 0, -10,
    -10, 5, 5, 5, 5, 5, 0, -10,
    0, 0, 5, 5, 5, 5, 0, -5,
    -5, 0, 5, 5, 5, 5, 0, -5,
    -10, 0, 5, 5, 5, 5, 0, -10,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -20, -10, -10, -5, -5, -10, -10, -20,
]

KING_PST = [
    20, 30, 10, 0, 0, 10, 30, 20,
    20, 20, 0, 0, 0, 0, 20, 20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
]

# Koning in het eindspel: weinig aanvallers meer over, dus de koning moet naar het centrum
# om mee te vechten (zelfde oriëntatie als de tabellen hierboven: index 0 = a1)
KING_ENDGAME_PST = [
    -50, -30, -30, -30, -30, -30, -30, -50,
    -30, -30, 0, 0, 0, 0, -30, -30,
    -30, -10, 20, 30, 30, 20, -10, -30,
    -30, -10, 30, 40, 40, 30, -10, -30,
    -30, -10, 30, 40, 40, 30, -10, -30,
    -30, -10, 20, 30, 30, 20, -10, -30,
    -30, -20, -10, 0, 0, -10, -20, -30,
    -50, -40, -30, -20, -20, -30, -40, -50,
]

# Spelfase uit het resterende materiaal: 24 = alle stukken nog op het bord, 0 = enkel koningen en pionnen
PHASE_WEIGHTS = {
    chess.KNIGHT: 1,
    chess.BISHOP: 1,
    chess.ROOK: 2,
    chess.QUEEN: 4,
}
MAX_PHASE = 24

BISHOP_PAIR_BONUS = 35
DOUBLED_PAWN_PENALTY = 15
ISOLATED_PAWN_PENALTY = 15

# Bonus voor een vrijpion per relatieve rang (index 1 = startrang van de pion, 6 = één stap voor promotie):
# hoe verder de pion staat, hoe moeilijker hij te stoppen is
PASSED_PAWN_BONUS_BY_RANK = [0, 10, 15, 25, 40, 60, 90, 0]


def _passed_pawn_mask(square: chess.Square, color: chess.Color) -> int:
    """Bitmasker van de velden vóór een pion, op zijn eigen lijn en de twee buurlijnen."""
    file, rank = chess.square_file(square), chess.square_rank(square)
    ranks_ahead = range(rank + 1, 8) if color == chess.WHITE else range(0, rank)
    mask = 0
    for f in range(max(0, file - 1), min(7, file + 1) + 1):
        for r in ranks_ahead:
            mask |= chess.BB_SQUARES[chess.square(f, r)]
    return mask


# Eén keer vooraf berekend: een pion is vrij als er geen vijandelijke pion in zijn masker staat
PASSED_PAWN_MASKS = {
    color: [_passed_pawn_mask(square, color) for square in chess.SQUARES]
    for color in (chess.WHITE, chess.BLACK)
}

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

        score += self.pst_score(board)
        score += self.king_score(board)
        score += self.bishop_pair_score(board)
        score += self.pawn_structure_score(board)
        score += self.passed_pawn_score(board)

        return score

    def pst_score(self, board: chess.Board) -> int:
        score = 0

        piece_tables = {
            chess.PAWN: PAWN_PST,
            chess.KNIGHT: KNIGHT_PST,
            chess.BISHOP: BISHOP_PST,
            chess.ROOK: ROOK_PST,
            chess.QUEEN: QUEEN_PST,
        }

        for piece_type, pst in piece_tables.items():
            for square in board.pieces(piece_type, chess.WHITE):
                score += pst[square]
            for square in board.pieces(piece_type, chess.BLACK):
                score -= pst[chess.square_mirror(square)]

        return score

    def game_phase(self, board: chess.Board) -> int:
        """24 in de beginstelling, daalt naarmate stukken (geen pionnen) van het bord gaan."""
        phase = 0
        for piece_type, weight in PHASE_WEIGHTS.items():
            phase += weight * len(board.pieces(piece_type, chess.WHITE))
            phase += weight * len(board.pieces(piece_type, chess.BLACK))
        # Na een promotie kan er meer materiaal zijn dan in de beginstelling
        return min(phase, MAX_PHASE)

    def king_score(self, board: chess.Board) -> int:
        """
        Tapered evaluation: de koningswaarde glijdt van de middenspeltabel (koning veilig in de hoek)
        naar de eindspeltabel (koning naar het centrum), afhankelijk van de spelfase.
        Eén vaste tabel kan niet allebei; daardoor trok de koning in eindspelen terug.
        """
        phase = self.game_phase(board)
        weighted_sum = 0
        for color, sign in ((chess.WHITE, 1), (chess.BLACK, -1)):
            square = board.king(color)
            if square is None:
                continue
            index = square if color == chess.WHITE else chess.square_mirror(square)
            middlegame, endgame = KING_PST[index], KING_ENDGAME_PST[index]
            weighted_sum += sign * (middlegame * phase + endgame * (MAX_PHASE - phase))
        # Afronden naar nul (niet naar beneden zoals //), zodat een gespiegelde stelling exact de tegengestelde score krijgt
        return int(weighted_sum / MAX_PHASE)

    def bishop_pair_score(self, board: chess.Board) -> int:
        score = 0
        if len(board.pieces(chess.BISHOP, chess.WHITE)) >= 2:
            score += BISHOP_PAIR_BONUS
        if len(board.pieces(chess.BISHOP, chess.BLACK)) >= 2:
            score -= BISHOP_PAIR_BONUS
        return score

    def pawn_structure_score(self, board: chess.Board) -> int:
        score = 0

        for color in (chess.WHITE, chess.BLACK):
            sign = 1 if color == chess.WHITE else -1
            pawns = board.pieces(chess.PAWN, color)
            files = [chess.square_file(sq) for sq in pawns]

            # Dubbele pionnen: straf per extra pion op dezelfde lijn
            for file_idx in range(8):
                extra_pawns = files.count(file_idx) - 1
                if extra_pawns > 0:
                    score -= sign * DOUBLED_PAWN_PENALTY * extra_pawns

            # Geïsoleerde pionnen: geen eigen pionnen op aangrenzende lijnen
            for sq in pawns:
                file_idx = chess.square_file(sq)
                has_neighbor = (
                        (file_idx > 0 and (file_idx - 1) in files)
                        or (file_idx < 7 and (file_idx + 1) in files)
                )
                if not has_neighbor:
                    score -= sign * ISOLATED_PAWN_PENALTY

        return score

    def passed_pawn_score(self, board: chess.Board) -> int:
        """Bonus voor pionnen die geen vijandelijke pion meer voor zich hebben op hun eigen of een buurlijn."""
        score = 0
        for color, sign in ((chess.WHITE, 1), (chess.BLACK, -1)):
            enemy_pawns = board.pieces_mask(chess.PAWN, not color)
            for square in board.pieces(chess.PAWN, color):
                if PASSED_PAWN_MASKS[color][square] & enemy_pawns:
                    continue
                relative_rank = chess.square_rank(square) if color == chess.WHITE \
                    else 7 - chess.square_rank(square)
                score += sign * PASSED_PAWN_BONUS_BY_RANK[relative_rank]
        return score
