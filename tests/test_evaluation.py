import random
import unittest

import chess

from fiveaichess.utilities.alphaBetaUtility import alphaBetaUtility


# Vast zaadje: de 'willekeurige' stellingen zijn bij elke run dezelfde
RANDOM_SEED = 2026
RANDOM_POSITIONS = 200
MAX_RANDOM_PLIES = 80


def random_positions(count: int) -> list[chess.Board]:
    rng = random.Random(RANDOM_SEED)
    positions = []
    while len(positions) < count:
        board = chess.Board()
        for _ in range(rng.randint(1, MAX_RANDOM_PLIES)):
            moves = list(board.legal_moves)
            if not moves:
                break
            board.push(rng.choice(moves))
        if not board.is_game_over():
            positions.append(board)
    return positions


class EvaluationTest(unittest.TestCase):

    def setUp(self):
        self.utility = alphaBetaUtility()

    def test_starting_position_is_equal(self):
        self.assertEqual(self.utility.board_value(chess.Board()), 0)

    def test_mirrored_position_gets_opposite_score(self):
        # Wit en zwart worden exact gelijk behandeld: dezelfde stelling met omgewisselde kleuren
        for board in random_positions(RANDOM_POSITIONS):
            with self.subTest(fen=board.fen()):
                self.assertEqual(self.utility.board_value(board), -self.utility.board_value(board.mirror()))

    def test_passed_pawn_scores_higher_than_blocked_pawn(self):
        passed = chess.Board("4k3/8/8/3P4/8/8/8/4K3 w - - 0 1")
        blocked = chess.Board("4k3/2p5/8/3P4/8/8/8/4K3 w - - 0 1")
        self.assertGreater(self.utility.passed_pawn_score(passed), 0)
        self.assertEqual(self.utility.passed_pawn_score(blocked), 0)

    def test_passed_pawn_bonus_grows_with_rank(self):
        on_fourth = chess.Board("4k3/8/8/8/3P4/8/8/4K3 w - - 0 1")
        on_sixth = chess.Board("4k3/8/3P4/8/8/8/8/4K3 w - - 0 1")
        self.assertGreater(self.utility.passed_pawn_score(on_sixth), self.utility.passed_pawn_score(on_fourth))

    def test_game_phase_runs_from_opening_to_pawn_endgame(self):
        self.assertEqual(self.utility.game_phase(chess.Board()), 24)
        self.assertEqual(self.utility.game_phase(chess.Board("8/8/4k3/8/4P3/4K3/8/8 w - - 0 1")), 0)

    def test_central_king_is_better_in_endgame(self):
        central = chess.Board("8/8/4k3/8/4P3/3K4/8/8 w - - 0 1")
        corner = chess.Board("8/8/4k3/8/4P3/8/8/K7 w - - 0 1")
        self.assertGreater(self.utility.king_score(central), self.utility.king_score(corner))


if __name__ == "__main__":
    unittest.main()
