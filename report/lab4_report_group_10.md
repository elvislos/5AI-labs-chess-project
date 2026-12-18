<div class="report-header">
<p class="course">5-Artificiële Intelligentie · University of Antwerp · 2026–2027</p>
<h1>Lab 4: an alpha-beta chess engine in Python</h1>
<p class="authors">Group 10 · Elvis Los &amp; Robbe De Wit</p>
</div>

## 1. Introduction

Chess has about 35 legal moves per position and games of 80 plies or more, so its game tree has about $35^{80} \approx 10^{123}$ nodes. An engine can only look a few moves ahead and has to guess the value of the positions where it stops. This report describes how we built such an engine on top of the provided `fiveaichess` framework, which choices we made and why, and what each choice is worth in measurements.

We chose **heuristic alpha-beta search**, the approach of lecture 8 and of classic engines such as Deep Blue, over Monte-Carlo tree search and reinforcement learning (section 6 explains why). The engine speaks UCI, so it plays in any chess GUI. Everything below is reproducible with the scripts in `scripts/` and the data in `report/data/`; `README.md` explains how to run them.

## 2. Architecture

We kept the three roles of the framework (figure 1). The **UCIEngine** reads the GUI's commands and prints `info` lines (depth, score, nodes, best move) after every completed depth, so the GUI can follow the search. The **agent** decides how to search. The **utility** only scores a position, always from white's point of view. Because the utility knows nothing about the search, we could change the evaluation (Robbe) and the search (Elvis) independently and measure each change separately.

![Figure 1. Architecture. The agent first tries the opening book, then runs iterative deepening over an alpha-beta search; every node goes through the steps listed in the middle column. Leaf positions are scored by the utility on the right.](figures/F1-architecture.svg)

The agent follows the minimax convention of the lecture: white is MAX, black is MIN, and every score is seen from white. A negamax formulation would have been shorter, but it flips the sign at every ply, and keeping one perspective throughout made the code easier to check against the utility.

## 3. Search

### 3.1 Alpha-beta and iterative deepening

Plain minimax visits every node: $O(b^m)$ for branching factor $b$ and depth $m$. **Alpha-beta** keeps two bounds, α (what MAX can already force) and β (what MIN can already force), and stops searching a node as soon as α ≥ β, because one player would never allow that line. The result is identical to minimax, but much of the tree is never visited: in our middlegame test position, depth 4 costs 1 955 861 nodes with minimax and 332 461 with alpha-beta (figure 2).

We do not know in advance how deep we can search in the time we have, so the agent uses **iterative deepening**: it searches depth 1, 2, 3, … until the deadline and plays the best move of the last depth it *completed*. An unfinished depth has not compared all moves, so its answer is not trusted. The deadline comes from the UCI clock: `movetime` if given, otherwise the remaining time divided by 30 plus 80 % of the increment. When time runs out, a `SearchTimeout` exception leaves the recursion at once; `try/finally` blocks undo every move on the way up, so the board is always restored. Repeating the shallow depths costs relatively little, because each depth costs several times as much as the one before (3 to 13 times for our engine in figure 2), and it pays for itself through move ordering.

### 3.2 Move ordering and killer moves

Alpha-beta prunes most when the best move is searched first; with perfect ordering the cost drops from $O(b^m)$ to $O(b^{m/2})$ nodes, so the same time buys twice the depth. We order moves in this priority:

1. the best move of the previous iteration, or the move stored in the transposition table;
2. captures, by **MVV-LVA** (most valuable victim, least valuable attacker): pawn takes queen first, king takes pawn last;
3. promotions;
4. two **killer moves** per ply: quiet moves that caused a cutoff in a sibling node at the same ply, because a strong threat is often strong in neighbouring lines too;
5. all other moves.

Figure 2 shows the effect: with MVV-LVA, depth 4 in the middlegame position needs 7 302 nodes instead of 332 461. Killer moves cut the nodes our engine needs for depth 4 in the same position from 110 488 to 38 603, and raised the depth it reaches in 3 s from 3 to 4 (figure 3).

![Figure 2. Nodes needed to complete depth 1 to 4 (log scale). Minimax, alpha-beta and alpha-beta with MVV-LVA use our engine's evaluation without quiescence, in one fixed-depth search. Our engine's count also includes its quiescence nodes, check extensions and the earlier iterations of iterative deepening, which is why it sits above plain ordered alpha-beta.](figures/F2-nodes-vs-depth.svg)

### 3.3 Transposition table

The same position is often reached through different move orders (1.e4 e5 2.Nf3 and 1.Nf3 e5 2.e4). A **transposition table** stores, per position, the depth searched, the value, the move that was best, and what kind of value it is. Because alpha-beta cuts lines off, a stored value is not always exact. We store it as **exact** when it fell strictly inside the window the node was called with, as a **lower bound** after a cutoff (value ≥ β), and as an **upper bound** when no move beat α. A later visit may only reuse the value if the stored search was at least as deep; even when it was not, the stored best move is tried first. Positions are keyed with Zobrist hashing (`chess.polyglot.zobrist_hash`). Mate scores are stored relative to the node instead of the root, so they stay correct when the same position appears at another ply. The table persists between moves and is cleared above 500 000 entries.

At a fixed depth of 4 the table chose the same move on all six test positions as a search without it, with 18–30 % fewer nodes; a unit test checks that move and score stay the same at depth 3. Its largest gain is in endgames, where many move orders lead to the same position: in a king-and-pawn ending the engine now reaches depth 16 in 3 s instead of 8.

### 3.4 Quiescence search and check extension

Stopping at a fixed depth means some leaves are evaluated in the middle of an exchange, one form of the **horizon effect**. If the last move of a line is "queen takes a defended pawn", the evaluation sees a pawn more and misses that the queen is lost one move later. In our horizon test position, our versions without quiescence search grabbed a defended pawn at depth 1: `Qxf7+`, after which the king takes the queen, or `Nxd5` once captures were ordered. At depth 0 our engine therefore does not evaluate at once, but runs a **quiescence search**: it only tries captures, until the position is quiet. The side to move may also decline to capture (**stand pat**), so the static evaluation is a bound. A side in check cannot stand pat, so there all moves are searched.

The **check extension** searches one ply deeper when the side to move is in check. Such positions have few legal moves, so the extra ply costs less than elsewhere, although in our benchmark it still added up to 75 % nodes at depth 4; in return it finds mates just beyond the horizon. In a test position with a mate in two that starts with a quiet check (`Qf5+`), a depth-2 search without the extension played `Ke7`; with it, it found the mate. Mate scores include the distance to mate, so the engine prefers the fastest mate instead of postponing a won mate forever.

### 3.5 Opening book

In the opening there are few positions and they are well studied, so looking a move up is both faster and better than searching (lecture 8: search versus lookup). The engine first looks for the position in a polyglot opening book (`performance.bin` from the python-chess repository) and picks one of its moves at random, weighted by the weight the book gives each move. Outside the book it searches. The benchmarks and the ablation switch the book off; in the matches the engine used it after the fixed opening moves.

## 4. Evaluation

The utility scores a position in centipawns, from white's view. Mate is ±999 999; stalemate, insufficient material, threefold repetition and the fifty-move rule are 0. The rest is a weighted sum of features, as in lecture 8:

- **material**: pawn 100, knight and bishop 300, rook 500, queen 900;
- **piece-square tables**: a bonus or penalty per piece and square, for instance knights in the centre and pawns that advance (the tables of the Simplified Evaluation Function on chessprogramming.org);
- **bishop pair**: +35, two bishops cover both square colours;
- **pawn structure**: −15 per extra pawn on a file and per isolated pawn;
- **passed pawns**: a bonus that grows from 10 to 90 as the pawn advances, because a passed pawn close to promotion decides most endgames.

One fixed table cannot describe the king: in the middlegame it should hide behind its pawns, in the endgame it must walk to the centre to support its pawns. With a single middlegame table our engine played `Kf2` in a king-and-pawn ending, walking away from its pawn. We therefore use a **tapered evaluation** (figure 4): the game phase runs from 24 (all pieces on the board) to 0 (only kings and pawns), and the king value blends both tables by that phase. The engine now plays `Kd4`.

![Figure 4. Tapered king evaluation. Blue squares are good for the king, orange squares bad. The middlegame table rewards the castled corners; the endgame table rewards the centre. The engine blends both by game phase.](figures/F4-king-tables.svg)

Every feature costs time at every leaf, so a better evaluation means a shallower search. Adding the piece-square tables and pawn features lowered our speed from about 74 000 to 46 000 nodes per second, and the middlegame depth from 5 to 3. The moves became sensible (`Nf3` instead of `h3` or `b3` in the opening, `O-O` in the middlegame), but the search regained depth only with killer moves and the transposition table, and the middlegame stayed one ply short (4 instead of 5). Our first passed-pawn detection compared every pawn with every enemy pawn and cost a quarter of the speed (43 000 to 32 000 nodes per second); precomputed bit masks, one lookup per pawn, won most of it back (41 000). A unit test checks on 200 random positions that a position and its colour-mirrored twin get exactly opposite scores. It caught a rounding bug in the tapered king score, which favoured black by one or two centipawns.

## 5. Experiments

All measurements were made on one laptop core with the scripts in `scripts/`: `bench.py` measures depth, nodes and speed on six fixed positions, `ablation.py` runs it on twelve successive versions of the engine from our git history, and `match.py` plays full games. Figure 3 shows what each version added.

![Figure 3. Twelve engine versions, from the first alpha-beta agent (fixed depth 3, material only) to the final engine. Versions 01 and 02 have no node counter. Replacing an expensive draw test (05) gives the largest jump in speed and depth; the transposition table (11) gives the largest jump in depth, although it lowers the speed.](figures/F3-ablation.svg)

The largest gain in speed was not an algorithm. The first utility called `board.can_claim_draw()` on every leaf, which tests every legal move for a threefold-repetition claim. Replacing it with `is_repetition(3)` and `is_fifty_moves()` raised the speed from about 15 000 to 76 000 nodes per second and added at least one ply in every position (version 05). Profiling before optimising would have found this sooner.

| Version (3 s per move) | Opening | Middlegame | K+P ending | Nodes/s (mean of 6) |
|---|---|---|---|---|
| 01 first alpha-beta agent | depth 3 | depth 3 | depth 3 | – |
| 04 + deepening, ordering, quiescence | 5 | 4 | 8 | 15 k |
| 05 + cheap draw checks | 6 | 5 | 10 | 76 k |
| 07 + positional evaluation | 5 | 3 | 8 | 46 k |
| 12 final engine | 6 | 4 | 16 | 35 k |

Strength was measured in games of 1 s per move from five common openings, each played with both colours (figure 5). Stockfish was weakened with `UCI_LimitStrength` and `UCI_Elo`; the Elo difference follows from the score with the logistic Elo model.

Against its first version (the alpha-beta agent at fixed depth 3) the final engine scored 9 wins and 1 draw. Against Stockfish it scored 85 % at Elo 1320, 75 % at 1500 and 70 % at 1700 (7 wins, 3 losses), which puts it roughly 150 Elo above Stockfish's 1700 level. That number is rough: ten games per level leave an uncertainty of about ±200 Elo, and Stockfish's weakened levels play deliberately weaker moves and were calibrated at 120 s + 1 s per game, not at 1 s per move. The trend is consistent, though: the stronger the level, the lower our score.

![Figure 5. Results of our final engine, 10 games per opponent at 1 s per move.](figures/F5-matches.svg)

## 6. Discussion and future work

**Why alpha-beta, not MCTS or reinforcement learning.** Monte-Carlo tree search estimates a position from random playouts. That works when no good evaluation exists or the branching factor is huge, as in Go, but random chess games say little about a position, and in Python a random game to the end takes about 11 ms (335 plies on average), so only about 90 playouts fit in a second. Chess is also tactical: one move can change the result, and sampling can miss it where alpha-beta finds it as long as it lies within the search depth. Reinforcement learning in the style of AlphaZero needs millions of self-play games, far beyond our time and hardware. Hand-made chess knowledge is good and cheap, so heuristic alpha-beta was the best use of our time.

**Limitations.** Python and python-chess limit us to about 35 000 nodes per second. On one core of the same laptop Stockfish searches about 425 000 nodes per second in our middlegame test position, fifteen times more than our 28 000, prunes far more aggressively and reaches depth 21 in 3 s, where we complete only 4 plies. The transposition table is keyed on the position alone and ignores the move history, so in rare cases a repetition draw and a normal score are mixed up. The evaluation weights were set by hand, not tuned. The engine also has no notion of king safety beyond the piece-square table.

**Ideas we did not finish.** We considered **mobility**, but generating moves at every leaf slows every leaf down, and we did not measure whether the better evaluation makes up for the lost depth. With more time we would add **null-move pruning**, which needs care in endgames because of zugzwang, and **late move reductions**, which search unpromising moves less deeply; **principal variation search** with aspiration windows; a static exchange evaluation to drop losing captures from the quiescence search; and **automatic tuning** of the evaluation weights from self-play games. A side-by-side MCTS agent would have made the comparison in this section measured instead of argued.

<div class="references">

## References

- Lecture 8, *Adversarial Search and Games*, 5-Artificiële Intelligentie, University of Antwerp, 2026.
- S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed., Global Edition, Pearson, 2021, chapter 5.
- Chessprogramming wiki: Alpha-Beta, Iterative Deepening, MVV-LVA, Killer Heuristic, Transposition Table, Zobrist Hashing, Quiescence Search, Check Extensions, Tapered Eval, Simplified Evaluation Function. https://www.chessprogramming.org
- N. Fiekas, *python-chess* documentation and repository (polyglot opening book `performance.bin`, originally from WBEC Ridderkerk). https://python-chess.readthedocs.io
- D. Silver et al., "A general reinforcement learning algorithm that masters chess, shogi, and Go through self-play", *Science* 362(6419), 2018.
- Stockfish documentation, *UCI & Commands* (UCI_Elo calibration). https://official-stockfish.github.io/docs/stockfish-wiki/UCI-Protocol-and-Stockfish-Commands.html

</div>
