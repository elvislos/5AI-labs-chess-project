
from fiveaichess.agents.better_agent import better_Agent
from fiveaichess.utilities.better_utility import BetterUtility

from fiveaichess.engines.uci_engine import UCIEngine

if __name__ == "__main__":
    # create your utility
    utility = BetterUtility()
    # create your agent
    agent = better_Agent(utility, 5.0)
    # create the engine
    engine = UCIEngine(agent)

    # run the engine (will loop until the game is done or exited)
    engine.run()
