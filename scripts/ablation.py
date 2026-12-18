"""
Draait scripts/bench.py op een reeks oudere versies van de engine, om te tonen wat elke stap opleverde.

Elke versie wordt in een tijdelijke git worktree uitgecheckt; het meetscript van de huidige versie
meet er de agent van die versie (via PYTHONPATH), zodat alle versies op dezelfde manier gemeten worden.

Voorbeeld:
  python -m scripts.ablation --movetime 3000 --out-dir report/data/ablation
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
BENCH_SCRIPT = REPO_ROOT / "scripts" / "bench.py"

# (commit, korte naam) in de volgorde waarin de features toegevoegd werden
VERSIONS = [
    ("851e6fe", "01 alpha-beta, depth 3, material"),
    ("2570b91", "02 + iterative deepening"),
    ("7e7cbac", "03 + MVV-LVA ordering"),
    ("69b7fe0", "04 + quiescence"),
    ("1777902", "05 + cheap draw checks"),
    ("4506d59", "06 + mate distance"),
    ("ead4f4c", "07 + PST, bishop pair, pawns"),
    ("83c2c49", "08 + killer moves"),
    ("0bc80b7", "09 + tapered king"),
    ("25d3733", "10 + passed pawns"),
    ("1d1efbf", "11 + transposition table"),
    ("04521e2", "12 + check extension"),
]


def bench_version(commit: str, label: str, mode_args: list[str], out_file: Path) -> None:
    worktree = Path(tempfile.mkdtemp(prefix="chess-ablation-"))
    subprocess.run(["git", "-C", str(REPO_ROOT), "worktree", "add", "--detach", "--quiet",
                    str(worktree), commit], check=True)
    try:
        env = dict(os.environ, PYTHONPATH=str(worktree))
        subprocess.run([sys.executable, str(BENCH_SCRIPT), *mode_args, "--label", label, "--out", str(out_file)],
                       check=True, env=env, cwd=worktree)
    finally:
        subprocess.run(["git", "-C", str(REPO_ROOT), "worktree", "remove", "--force", str(worktree)], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--movetime", type=int)
    mode.add_argument("--depth", type=int)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    mode_args = ["--movetime", str(args.movetime)] if args.movetime else ["--depth", str(args.depth)]
    suffix = f"time{args.movetime}" if args.movetime else f"depth{args.depth}"
    args.out_dir.mkdir(parents=True, exist_ok=True)

    for commit, label in VERSIONS:
        print(f"\n=== {label} ({commit}) ===", flush=True)
        out_file = (args.out_dir / f"{label.split()[0]}_{commit}_{suffix}.json").resolve()
        bench_version(commit, label, mode_args, out_file)


if __name__ == "__main__":
    main()
