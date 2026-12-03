import time
import unittest

import chess

from fiveaichess.agents.alphaBetaAgent import alphaBetaAgent
from fiveaichess.utilities.alphaBetaUtility import alphaBetaUtility


# Kort houden zodat de tests snel lopen; genoeg om deze eenvoudige stellingen op te lossen
TEST_MOVETIME_MS = 1000

# Marge voor Python-overhead bovenop het tijdsbudget
TIME_MARGIN_S = 0.5


def best_move(fen: str, constraints: dict[str, int] | None = None) -> tuple[chess.Board, chess.Move]:
    board = chess.Board(fen)
    agent = alphaBetaAgent(alphaBetaUtility(), time_limit_move=5.0)
    move = agent.calculate_move(board, constraints or {"movetime": TEST_MOVETIME_MS})
    return board, move


class AlphaBetaAgentTest(unittest.TestCase):

    def test_finds_mate_in_one_for_white(self):
        board, move = best_move("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
        self.assertEqual(board.san(move), "Ra8#")

    def test_finds_mate_in_one_for_black(self):
        board, move = best_move("r5k1/8/8/8/8/8/5PPP/6K1 b - - 0 1")
        self.assertEqual(board.san(move), "Ra1#")

    def test_finds_mate_in_two(self):
        board, move = best_move("r2qkb1r/pp2nppp/3p4/2pNN1B1/2BnP3/3P4/PPP2PPP/R2bK2R w KQkq - 1 1")
        self.assertEqual(board.san(move), "Nf6+")

    def test_captures_hanging_queen(self):
        board, move = best_move("rnb1kbnr/pppp1ppp/8/4p1q1/4P3/3P4/PPP2PPP/RNBQKBNR w KQkq - 1 3")
        self.assertEqual(board.san(move), "Bxg5")

    def test_does_not_take_defended_pawn_with_queen(self):
        # Dxd5 lijkt +1 pion, maar exd5 wint de dame: quiescence moet dit zien
        board, move = best_move("rnbqkbnr/ppp2ppp/4p3/3p4/8/2N2Q2/PPPPPPPP/R1B1KBNR w KQkq - 0 3",
                                {"depth": 1, "movetime": 30000})
        self.assertNotIn(board.san(move), {"Qxd5", "Nxd5"})

    def test_returns_legal_move_and_leaves_board_unchanged_after_timeout(self):
        board = chess.Board("r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8")
        fen_before = board.fen()
        agent = alphaBetaAgent(alphaBetaUtility(), time_limit_move=5.0)

        move = agent.calculate_move(board, {"movetime": 200})

        self.assertIn(move, board.legal_moves)
        self.assertEqual(board.fen(), fen_before)

    def test_respects_clock_time_budget(self):
        board = chess.Board()
        agent = alphaBetaAgent(alphaBetaUtility(), time_limit_move=5.0)
        # 30 s resterend / 30 zetten + 0 increment = budget van 1 s
        constraints = {"wtime": 30000, "btime": 30000}

        start = time.time()
        agent.calculate_move(board, constraints)
        elapsed = time.time() - start

        self.assertLess(elapsed, 1.0 + TIME_MARGIN_S)


if __name__ == "__main__":
    unittest.main()
