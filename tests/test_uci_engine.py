import io
import re
import unittest
from contextlib import redirect_stdout

import chess

from fiveaichess.agents.alphaBetaAgent import SearchProgress, alphaBetaAgent
from fiveaichess.engines.uci_engine import UCIEngine
from fiveaichess.utilities.alphaBetaUtility import MATE_SCORE, alphaBetaUtility


INFO_LINE = re.compile(r"^info depth \d+ score (cp|mate) -?\d+ nodes \d+ nps \d+ time \d+ pv [a-h][1-8][a-h][1-8][qrbn]?$")


class UCIInfoTest(unittest.TestCase):

    def setUp(self):
        self.engine = UCIEngine(alphaBetaAgent(alphaBetaUtility(), time_limit_move=5.0))

    def info_line(self, board: chess.Board, white_score: int) -> str:
        self.engine.board = board
        progress = SearchProgress(depth=3, score=white_score, nodes=1234, seconds=0.5,
                                  best_move=next(iter(board.legal_moves)))
        output = io.StringIO()
        with redirect_stdout(output):
            self.engine.print_info(progress)
        return output.getvalue().strip()

    def test_info_line_has_uci_format(self):
        self.assertRegex(self.info_line(chess.Board(), 35), INFO_LINE)

    def test_score_is_from_side_to_move(self):
        black_to_move = chess.Board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
        self.assertIn("score cp -35", self.info_line(black_to_move, 35))

    def test_mate_score_is_reported_in_moves(self):
        # Mat na 3 plies (wit, zwart, wit) = mat in 2 zetten voor wit
        self.assertIn("score mate 2", self.info_line(chess.Board(), MATE_SCORE - 3))

    def test_engine_registers_itself_for_progress(self):
        self.assertIsNotNone(self.engine.agent.on_depth_completed)


if __name__ == "__main__":
    unittest.main()
