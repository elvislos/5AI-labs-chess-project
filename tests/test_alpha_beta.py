import time
import unittest

import chess

from fiveaichess.agents.alphaBetaAgent import alphaBetaAgent
from fiveaichess.utilities.alphaBetaUtility import MATE_SCORE, alphaBetaUtility


# Kort houden zodat de tests snel lopen; genoeg om deze eenvoudige stellingen op te lossen
TEST_MOVETIME_MS = 1000

# Marge voor Python-overhead bovenop het tijdsbudget
TIME_MARGIN_S = 0.5


# Ruime tijd zodat de vaste diepte, en niet de klok, de zoektocht stopt
FIXED_DEPTH_TIME_MS = 600_000

MIDDLEGAME_FEN = "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8"


def make_agent(use_transposition_table: bool = True) -> alphaBetaAgent:
    agent = alphaBetaAgent(alphaBetaUtility(), time_limit_move=5.0,
                           use_transposition_table=use_transposition_table)
    # Deze tests gaan over het zoeken; het boek zou sommige stellingen meteen beantwoorden
    agent.use_opening_book = False
    return agent


def best_move(fen: str, constraints: dict[str, int] | None = None) -> tuple[chess.Board, chess.Move]:
    board = chess.Board(fen)
    move = make_agent().calculate_move(board, constraints or {"movetime": TEST_MOVETIME_MS})
    return board, move


def at_depth(depth: int) -> dict[str, int]:
    """Zoek tot een vaste diepte: zo hangt het resultaat niet af van hoe druk de machine is."""
    return {"depth": depth, "movetime": FIXED_DEPTH_TIME_MS}


def search_fixed_depth(fen: str, depth: int, use_transposition_table: bool = True) -> tuple[str, int]:
    """Zoekt tot een vaste diepte en geeft de gekozen zet (SAN) en de score van de wortel terug."""
    board = chess.Board(fen)
    agent = make_agent(use_transposition_table)
    scores = []
    agent.on_depth_completed = lambda progress: scores.append(progress.score)
    move = agent.calculate_move(board, {"depth": depth, "movetime": FIXED_DEPTH_TIME_MS})
    return board.san(move), scores[-1]


class AlphaBetaAgentTest(unittest.TestCase):

    def test_finds_mate_in_one_for_white(self):
        board, move = best_move("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", at_depth(2))
        self.assertEqual(board.san(move), "Ra8#")

    def test_finds_mate_in_one_for_black(self):
        board, move = best_move("r5k1/8/8/8/8/8/5PPP/6K1 b - - 0 1", at_depth(2))
        self.assertEqual(board.san(move), "Ra1#")

    def test_finds_mate_in_two(self):
        board, move = best_move("r2qkb1r/pp2nppp/3p4/2pNN1B1/2BnP3/3P4/PPP2PPP/R2bK2R w KQkq - 1 1", at_depth(3))
        self.assertEqual(board.san(move), "Nf6+")

    def test_captures_hanging_queen(self):
        board, move = best_move("rnb1kbnr/pppp1ppp/8/4p1q1/4P3/3P4/PPP2PPP/RNBQKBNR w KQkq - 1 3", at_depth(3))
        self.assertEqual(board.san(move), "Bxg5")

    def test_does_not_take_defended_pawn_with_queen(self):
        # Dxd5 of Pxd5 lijkt +1 pion, maar exd5 wint het stuk terug: quiescence moet dit zien
        board, move = best_move("rnbqkbnr/ppp2ppp/4p3/3p4/8/2N2Q2/PPPPPPPP/R1B1KBNR w KQkq - 0 3",
                                {"depth": 1, "movetime": 30000})
        self.assertNotIn(board.san(move), {"Qxd5", "Nxd5"})

    def test_returns_legal_move_and_leaves_board_unchanged_after_timeout(self):
        board = chess.Board(MIDDLEGAME_FEN)
        fen_before = board.fen()
        agent = make_agent()

        move = agent.calculate_move(board, {"movetime": 200})

        self.assertIn(move, board.legal_moves)
        self.assertEqual(board.fen(), fen_before)

    def test_respects_clock_time_budget(self):
        board = chess.Board()
        agent = make_agent()
        # 30 s resterend / 30 zetten + 0 increment = budget van 1 s
        constraints = {"wtime": 30000, "btime": 30000}

        start = time.time()
        agent.calculate_move(board, constraints)
        elapsed = time.time() - start

        self.assertLess(elapsed, 1.0 + TIME_MARGIN_S)


    def test_transposition_table_gives_same_move_and_score(self):
        # De TT mag het resultaat niet veranderen, alleen het werk verminderen
        for fen in (chess.STARTING_FEN, MIDDLEGAME_FEN,
                    "rnb1kbnr/pppp1ppp/8/4p1q1/4P3/3P4/PPP2PPP/RNBQKBNR w KQkq - 1 3"):
            with self.subTest(fen=fen):
                self.assertEqual(search_fixed_depth(fen, 3, use_transposition_table=False),
                                 search_fixed_depth(fen, 3, use_transposition_table=True))

    def test_king_does_not_retreat_in_pawn_endgame(self):
        # Tapered eval: in het eindspel hoort de koning naar het centrum, niet terug naar de 2e rij
        board, move = best_move("8/8/4k3/8/4P3/4K3/8/8 w - - 0 1", at_depth(6))
        self.assertEqual(board.piece_type_at(move.from_square), chess.KING)
        self.assertGreaterEqual(chess.square_rank(move.to_square), chess.square_rank(move.from_square))

    def test_check_extension_finds_quiet_mate_beyond_nominal_depth(self):
        # Mat in 2 met een rustige schaakzet en een rustige matzet: op diepte 2 enkel zichtbaar met de extensie
        move, score = search_fixed_depth("5K2/8/8/7k/8/2R5/2Q5/8 w - - 0 1", 2)
        self.assertEqual(move, "Qf5+")
        self.assertGreaterEqual(score, MATE_SCORE - 10)

    def test_search_stores_killer_moves(self):
        agent = make_agent()
        agent.calculate_move(chess.Board(MIDDLEGAME_FEN), {"depth": 3, "movetime": FIXED_DEPTH_TIME_MS})
        self.assertTrue(any(agent.killers), "na een zoektocht met cutoffs hoort er minstens één killer te zijn")

    def test_opening_book_answers_without_searching(self):
        board = chess.Board()
        agent = alphaBetaAgent(alphaBetaUtility(), time_limit_move=5.0)
        move = agent.calculate_move(board, {"movetime": TEST_MOVETIME_MS})
        self.assertIn(move, board.legal_moves)
        self.assertEqual(agent.nodes, 0)


if __name__ == "__main__":
    unittest.main()
