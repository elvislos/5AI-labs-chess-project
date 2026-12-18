"""
Meet de zoekprestaties van de alpha-beta agent op een vaste set stellingen.

Twee modi:
  --movetime MS   vaste tijd per stelling: welke diepte halen we, hoeveel knopen per seconde?
  --depth D       vaste diepte per stelling: hoeveel knopen zijn er nodig om diepte D af te werken?

Het script gebruikt enkel publieke attributen van de agent (nodes, last_completed_depth),
zodat het ook tegen oudere versies van de agent kan draaien (via PYTHONPATH naar een andere checkout).

Voorbeelden:
  python -m scripts.bench --movetime 3000
  python -m scripts.bench --depth 4 --out report/data/bench_depth4.json --label final
"""
import argparse
import json
import time
from pathlib import Path

import chess

from fiveaichess.agents.alphaBetaAgent import alphaBetaAgent
from fiveaichess.utilities.alphaBetaUtility import alphaBetaUtility


BENCH_POSITIONS = {
    "opening": chess.STARTING_FEN,
    "middlegame": "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8",
    "hanging_queen": "rnb1kbnr/pppp1ppp/8/4p1q1/4P3/3P4/PPP2PPP/RNBQKBNR w KQkq - 1 3",
    "horizon_trap": "rnbqkbnr/ppp2ppp/4p3/3p4/8/2N2Q2/PPPPPPPP/R1B1KBNR w KQkq - 0 3",
    "king_pawn_endgame": "8/8/4k3/8/4P3/4K3/8/8 w - - 0 1",
    "mate_in_two": "r2qkb1r/pp2nppp/3p4/2pNN1B1/2BnP3/3P4/PPP2PPP/R2bK2R w KQkq - 1 1",
}

# Ruime tijdslimiet in de diepte-modus, zodat de diepte en niet de klok de zoektocht stopt
DEPTH_MODE_TIME_LIMIT_MS = 600_000


def make_agent() -> alphaBetaAgent:
    agent = alphaBetaAgent(alphaBetaUtility(), 5.0)
    # Het openingsboek zou de zoektocht overslaan; bij een meting willen we altijd zoeken
    if hasattr(agent, "use_opening_book"):
        agent.use_opening_book = False
    return agent


def measure_position(fen: str, constraints: dict[str, int]) -> dict:
    board = chess.Board(fen)
    agent = make_agent()

    start = time.perf_counter()
    move = agent.calculate_move(board, constraints)
    elapsed = time.perf_counter() - start

    nodes = getattr(agent, "nodes", None)
    return {
        "move": board.san(move),
        "depth": getattr(agent, "last_completed_depth", None),
        "nodes": nodes,
        "seconds": round(elapsed, 3),
        "nodes_per_second": round(nodes / elapsed) if nodes else None,
        "tt_hits": getattr(agent, "tt_hits", None),
    }


def run_bench(constraints: dict[str, int]) -> dict[str, dict]:
    return {name: measure_position(fen, constraints) for name, fen in BENCH_POSITIONS.items()}


def print_table(results: dict[str, dict]) -> None:
    print(f"{'position':18} {'move':7} {'depth':>5} {'nodes':>10} {'nodes/s':>8} {'time':>7}")
    for name, r in results.items():
        print(f"{name:18} {r['move']:7} {str(r['depth']):>5} {str(r['nodes']):>10} "
              f"{str(r['nodes_per_second']):>8} {r['seconds']:>6.2f}s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--movetime", type=int, help="tijd per stelling in milliseconden")
    mode.add_argument("--depth", type=int, help="vaste zoekdiepte per stelling")
    parser.add_argument("--out", type=Path, help="schrijf de resultaten als JSON naar dit bestand")
    parser.add_argument("--label", default="current", help="naam van deze versie in de JSON")
    args = parser.parse_args()

    if args.movetime:
        constraints = {"movetime": args.movetime}
    else:
        constraints = {"depth": args.depth, "movetime": DEPTH_MODE_TIME_LIMIT_MS}

    results = run_bench(constraints)
    print_table(results)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        payload = {"label": args.label, "constraints": constraints, "results": results}
        args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"\nopgeslagen in {args.out}")


if __name__ == "__main__":
    main()
