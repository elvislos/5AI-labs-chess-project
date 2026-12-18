from typing import Any

import chess

from fiveaichess.agents.agent import Agent
from fiveaichess.utilities.alphaBetaUtility import MATE_SCORE


# Scores boven deze grens zijn mat-scores (zelfde grens als in de agent)
MATE_THRESHOLD = MATE_SCORE - 1000


class UCIEngine():
    option_definitions: dict[str, dict[str, Any]] = {}

    def __init__(self, agent: Agent) -> None:
        self.agent = agent
        self.options = {}
        self.board = chess.Board()
        # Agents die hun voortgang melden, laten de GUI na elke diepte een 'info'-regel zien
        if hasattr(agent, 'on_depth_completed'):
            agent.on_depth_completed = self.print_info

    def run(self):
        board = chess.Board()

        # continuously receive commands and process them
        while True:
            input_val = input().split(' ')

            match input_val:

                case ['uci']:
                    print(f'id name {self.agent.name}')
                    print(f'id author {self.agent.author}')
                    self.declare_options()
                    print('uciok')

                case ['setoption', 'name', name]:
                    if name in self.option_definitions:
                        definition = self.option_definitions[name]
                        match definition['type']:
                            case 'button':
                                self.options[name] = True
                            case _:
                                self.options[name] = definition['default']

                case ['setoption', 'name', name, 'value', value]:
                    if name in self.option_definitions:
                        definition = self.option_definitions[name]
                        match definition['type']:
                            case 'spin':
                                value = int(value)
                            case 'check':
                                value = bool(value == 'true')
                            case 'string':
                                pass
                            case 'combo':
                                pass
                    self.options[name] = value

                case ['isready']:
                    print('readyok')

                case ['ucinewgame']:
                    board = chess.Board()

                case ['position', 'startpos']:
                    board = chess.Board()

                case ['position', 'startpos', 'moves', *moves]:
                    board = chess.Board()
                    for move in moves:
                        board.push_uci(move)

                case ['position', 'fen', *args] if 'moves' in args:
                    index = args.index('moves')
                    board = chess.Board(' '.join(args[:index]))
                    for move in args[index + 1:]:
                        board.push_uci(move)

                case ['position', 'fen', *fen]:
                    board = chess.Board(' '.join(fen))

                case ['go', *args]:
                    it = iter(args)
                    known_keys = {'wtime', 'btime', 'winc', 'binc', 'movestogo', 'depth', 'nodes', 'mate', 'movetime'}
                    constraints = {key: int(next(it)) for key in it if key in known_keys}
                    self.board = board
                    move = self.agent.calculate_move(board, constraints)
                    print(f'bestmove {move}')

                case ['quit']:
                    break

    def print_info(self, progress) -> None:
        """Stuurt de voortgang van de zoektocht naar de GUI, in het UCI 'info'-formaat."""
        milliseconds = max(1, round(progress.seconds * 1000))
        nodes_per_second = round(progress.nodes / (milliseconds / 1000))
        print(f'info depth {progress.depth} score {self.uci_score(progress.score)} '
              f'nodes {progress.nodes} nps {nodes_per_second} time {milliseconds} '
              f'pv {progress.best_move.uci()}', flush=True)

    def uci_score(self, white_score: int) -> str:
        """
        UCI verwacht de score vanuit de speler aan zet, in centipionnen,
        of als 'mate N' (N zetten, negatief als de speler aan zet mat gaat).
        """
        score = white_score if self.board.turn == chess.WHITE else -white_score
        if abs(score) < MATE_THRESHOLD:
            return f'cp {score}'
        plies_to_mate = MATE_SCORE - abs(score)
        moves_to_mate = (plies_to_mate + 1) // 2
        return f'mate {moves_to_mate if score > 0 else -moves_to_mate}'

    def declare_options(self):
        for o_name, definition in self.option_definitions.items():
            o_type = definition['type']
            declaration = f"option name {o_name} type {o_type}"
            if 'default' in definition:
                o_default = definition['default']
                declaration += f" default {o_default}"
            match o_type:
                case 'spin':
                    o_min = definition['min']
                    o_max = definition['max']
                    declaration += f" min {o_min} max {o_max}"
                case 'check':
                    pass
                case 'string':
                    pass
                case 'combo':
                    o_vars = definition['vars']
                    for o_var in o_vars.split(' '):
                        declaration += f" var {o_var}"
                case 'button':
                    pass
            print(declaration)