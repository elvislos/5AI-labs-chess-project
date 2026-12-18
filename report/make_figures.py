"""
Maakt de grafieken van het rapport als SVG, rechtstreeks uit de meetdata in report/data/.

Stijl volgens de figuurstijlgids van onze studieversies: 1 eenheid = 0,25 mm, Helvetica,
en één kleurafspraak voor het hele rapport:
  blauw  (rol-a)  onze engine, MAX, wit
  oranje (rol-b)  de tegenstander, MIN, zwart, alpha-beta zonder ordering
  groen  (rol-c)  onze volledige engine in vergelijkingen met kale algoritmen
  grijs           buiten beschouwing, minimax zonder snoeien, remises
  rood            enkel verloren partijen

Gebruik (vanuit de projectmap):
  PYTHONPATH=. python report/make_figures.py
"""
import json
import math
from pathlib import Path

from fiveaichess.utilities.alphaBetaUtility import KING_ENDGAME_PST, KING_PST


REPORT_DIR = Path(__file__).resolve().parent
DATA_DIR = REPORT_DIR / "data"
FIGURE_DIR = REPORT_DIR / "figures"

UNITS_PER_MM = 4

BLUE, BLUE_FILL = "#1d5aa5", "#dce8f5"
ORANGE, ORANGE_FILL = "#b25a00", "#f8e3cf"
GREEN, GREEN_FILL = "#1e7b4a", "#d9efe2"
GREY, GREY_FILL = "#8c8c8c", "#e6e6e6"
RED, RED_FILL = "#c8202b", "#fbe0e2"
INK, INK_SOFT = "#1a1a1a", "#595959"
GRID_MAJOR, GRID_MINOR = "#b9b9b9", "#dedede"

STYLE = f"""
    text {{ font-family: Helvetica, Arial, sans-serif; fill: {INK}; font-size: 11px; }}
    .t-klein {{ font-size: 9.5px; }}
    .t-titel {{ font-size: 12px; font-weight: 700; }}
    .midden {{ text-anchor: middle; }}
    .eind {{ text-anchor: end; }}
    .zacht {{ fill: {INK_SOFT}; }}
    .as {{ stroke: {INK}; stroke-width: 1.1; fill: none; }}
    .raster-hoofd {{ stroke: {GRID_MAJOR}; stroke-width: 0.7; fill: none; }}
    .raster-neven {{ stroke: {GRID_MINOR}; stroke-width: 0.45; fill: none; }}
"""


def svg_document(width: int, height: int, title: str, description: str, body: list[str]) -> str:
    return "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width / UNITS_PER_MM}mm" height="{height / UNITS_PER_MM}mm">',
        f"  <title>{title}</title>",
        f"  <desc>{description}</desc>",
        f"  <defs><style>{STYLE}</style></defs>",
        *("  " + line for line in body),
        "</svg>",
        "",
    ])


def text(x: float, y: float, content: str, cls: str = "", fill: str | None = None, rotate: float | None = None) -> str:
    attributes = f'x="{x:.1f}" y="{y:.1f}"'
    if cls:
        attributes += f' class="{cls}"'
    if fill:
        attributes += f' style="fill:{fill}"'
    if rotate is not None:
        attributes += f' transform="rotate({rotate} {x:.1f} {y:.1f})"'
    return f"<text {attributes}>{content}</text>"


def line(x1, y1, x2, y2, stroke=INK, width=1.0, dash: str | None = None, cls: str = "") -> str:
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    extra += f' class="{cls}"' if cls else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}"{extra}/>')


def rect(x, y, w, h, fill, stroke="none", width=1.0, rx=0) -> str:
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')


def polyline(points, stroke, width=2.4, dash: str | None = None) -> str:
    coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<polyline points="{coords}" fill="none" stroke="{stroke}" stroke-width="{width}" '
            f'stroke-linejoin="round" stroke-linecap="round"{extra}/>')


def marker(x, y, stroke, fill="#ffffff", radius=3.2) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'


def load_json(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# F2: knopen tegenover diepte (log-schaal), opening en middenspel
# ---------------------------------------------------------------------------

NODE_SERIES = [
    ("minimax", "minimax", GREY, "5 3"),
    ("alphabeta", "alpha-beta", ORANGE, None),
    ("alphabeta_ordered", "alpha-beta + MVV-LVA", BLUE, None),
    ("engine", "our engine (incl. quiescence)", GREEN, None),
]


def figure_nodes_vs_depth() -> str:
    data = load_json("nodes_vs_depth.json")
    engine = load_json("nodes_vs_depth_engine.json")
    for position in data:
        data[position]["engine"] = engine[position]["engine"]

    width, height = 534, 236
    panel_w, panel_h = 215, 150
    top, left_margin = 28, 46
    decades = range(1, 8)  # 10^1 .. 10^7
    body = []

    for index, (position, title) in enumerate((("opening", "(a) opening position"),
                                               ("middlegame", "(b) middlegame position"))):
        x0 = left_margin + index * (panel_w + 50)
        y0 = top
        body.append(text(x0, y0 - 10, title, "t-titel"))

        def to_x(depth: int) -> float:
            return x0 + (depth - 1) / 3 * panel_w

        def to_y(nodes: float) -> float:
            log_value = math.log10(max(nodes, 10))
            return y0 + panel_h - (log_value - 1) / 6 * panel_h

        for decade in decades:
            y = to_y(10 ** decade)
            body.append(line(x0, y, x0 + panel_w, y, cls="raster-hoofd"))
            body.append(text(x0 - 6, y + 3.5, f"10<tspan dy='-4' font-size='7'>{decade}</tspan>", "t-klein eind"))
        for depth in range(1, 5):
            x = to_x(depth)
            body.append(line(x, y0, x, y0 + panel_h, cls="raster-neven"))
            body.append(text(x, y0 + panel_h + 13, str(depth), "t-klein midden"))
        body.append(rect(x0, y0, panel_w, panel_h, "none", INK, 1.1))
        body.append(text(x0 + panel_w / 2, y0 + panel_h + 27, "search depth (plies)", "t-klein midden"))
        if index == 0:
            body.append(text(x0 - 34, y0 + panel_h / 2, "nodes visited", "t-klein midden", rotate=-90))

        for key, _label, colour, dash in NODE_SERIES:
            series = data[position].get(key, {})
            points = [(to_x(int(d)), to_y(r["nodes"])) for d, r in sorted(series.items(), key=lambda kv: int(kv[0]))]
            if not points:
                continue
            body.append(polyline(points, colour, 2.0 if dash else 2.4, dash))
            body.extend(marker(x, y, colour) for x, y in points)

    legend_y = height - 12
    legend_x = left_margin
    for _key, label, colour, dash in NODE_SERIES:
        body.append(line(legend_x, legend_y - 3.5, legend_x + 20, legend_y - 3.5, colour, 2.2, dash))
        body.append(text(legend_x + 25, legend_y, label, "t-klein"))
        legend_x += 25 + len(label) * 5.2 + 22

    return svg_document(width, height, "F2. Nodes visited per search depth",
                        "Two log-scale line charts of the nodes needed to finish depth 1 to 4 for minimax, "
                        "alpha-beta, alpha-beta with MVV-LVA ordering and our engine, in an opening and a "
                        "middlegame position.", body)


# ---------------------------------------------------------------------------
# F3: ablatie over de versies: knopen per seconde en bereikte diepte in 3 s
# ---------------------------------------------------------------------------

VERSION_SHORT_NAMES = ["base", "+ID", "+MVV", "+QS", "+draw", "+mate", "+eval",
                       "+killer", "+taper", "+passed", "+TT", "+check"]

DEPTH_SERIES = [
    ("opening", "opening", BLUE),
    ("middlegame", "middlegame", ORANGE),
    ("king_pawn_endgame", "K+P endgame", GREEN),
]


def load_ablation() -> list[dict]:
    files = sorted((DATA_DIR / "ablation").glob("*_time3000.json"))
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def figure_ablation() -> str:
    versions = load_ablation()
    count = len(versions)
    width, height = 534, 318
    left, plot_w = 52, 440
    nps_top, nps_h = 22, 96
    depth_top, depth_h = 152, 110
    step = plot_w / count
    body = []

    def centre(i: int) -> float:
        return left + step * (i + 0.5)

    # (a) knopen per seconde (gemiddelde over de zes teststellingen)
    body.append(text(left, nps_top - 9, "(a) search speed: nodes per second, mean of 6 positions", "t-titel"))
    max_nps = 95_000
    for tick in range(0, 80_001, 20_000):
        y = nps_top + nps_h - tick / max_nps * nps_h
        body.append(line(left, y, left + plot_w, y, cls="raster-hoofd"))
        body.append(text(left - 6, y + 3.5, f"{tick // 1000}k", "t-klein eind"))
    for i, version in enumerate(versions):
        speeds = [r["nodes_per_second"] for r in version["results"].values() if r["nodes_per_second"]]
        x = centre(i) - step * 0.32
        if not speeds:
            body.append(text(centre(i), nps_top + nps_h - 5, "n/a", "t-klein midden zacht"))
            continue
        mean = sum(speeds) / len(speeds)
        bar_h = mean / max_nps * nps_h
        body.append(rect(x, nps_top + nps_h - bar_h, step * 0.64, bar_h, BLUE_FILL, BLUE, 1.2))
        body.append(text(centre(i), nps_top + nps_h - bar_h - 4, f"{mean / 1000:.0f}k", "t-klein midden"))
    body.append(line(left, nps_top + nps_h, left + plot_w, nps_top + nps_h, INK, 1.1))

    # (b) bereikte diepte in 3 seconden
    body.append(text(left, depth_top - 9, "(b) depth completed in 3 s per move", "t-titel"))
    max_depth = 18
    for tick in range(0, max_depth + 1, 3):
        y = depth_top + depth_h - tick / max_depth * depth_h
        body.append(line(left, y, left + plot_w, y, cls="raster-hoofd"))
        body.append(text(left - 6, y + 3.5, str(tick), "t-klein eind"))
    for key, _label, colour in DEPTH_SERIES:
        points = []
        for i, version in enumerate(versions):
            depth = version["results"][key]["depth"]
            # De eerste versie had geen iteratieve verdieping: altijd exact diepte 3
            depth = 3 if depth is None else depth
            points.append((centre(i), depth_top + depth_h - depth / max_depth * depth_h))
        body.append(polyline(points, colour, 2.2))
        body.extend(marker(x, y, colour, radius=2.8) for x, y in points)
    body.append(line(left, depth_top + depth_h, left + plot_w, depth_top + depth_h, INK, 1.1))

    for i, name in enumerate(VERSION_SHORT_NAMES[:count]):
        body.append(text(centre(i), depth_top + depth_h + 14, name, "t-klein midden"))
        body.append(text(centre(i), depth_top + depth_h + 25, f"{i + 1:02d}", "t-klein midden zacht"))

    legend_x = left + 230
    for _key, label, colour in DEPTH_SERIES:
        body.append(line(legend_x, depth_top - 12.5, legend_x + 16, depth_top - 12.5, colour, 2.2))
        body.append(text(legend_x + 20, depth_top - 9, label, "t-klein"))
        legend_x += 26 + len(label) * 5.2

    return svg_document(width, height, "F3. What each engine version added",
                        "Bar chart of nodes per second and line chart of the depth completed in three seconds "
                        "for twelve successive engine versions, from the first alpha-beta agent to the final engine.",
                        body)


# ---------------------------------------------------------------------------
# F4: koningstabel middenspel tegenover eindspel
# ---------------------------------------------------------------------------

def heat_colour(value: int, limit: int = 50) -> str:
    """Positief = blauw (goed veld), negatief = oranje (slecht veld), 0 = wit."""
    strength = min(abs(value) / limit, 1.0)
    base = (0x1d, 0x5a, 0xa5) if value > 0 else (0xb2, 0x5a, 0x00)
    channels = [round(255 + (c - 255) * strength * 0.85) for c in base]
    return "#" + "".join(f"{c:02x}" for c in channels)


def figure_king_tables() -> str:
    square = 16
    board_size = 8 * square
    width, height = 534, 196
    body = []
    boards = ((KING_PST, "(a) middlegame", "hide the king in a corner", 30),
              (KING_ENDGAME_PST, "(b) endgame", "bring the king to the centre", 30 + board_size + 40))
    top = 36
    for table, title, subtitle, x0 in boards:
        body.append(text(x0, top - 20, title, "t-titel"))
        body.append(text(x0, top - 7, subtitle, "t-klein zacht"))
        for index, value in enumerate(table):
            file, rank = index % 8, index // 8
            x = x0 + file * square
            y = top + (7 - rank) * square
            body.append(rect(x, y, square, square, heat_colour(value), "#ffffff", 0.6))
            body.append(text(x + square / 2, y + square / 2 + 3, str(value), "t-klein midden"
                             if abs(value) < 40 else "t-klein midden", fill=INK if abs(value) < 40 else "#ffffff"))
        body.append(rect(x0, top, board_size, board_size, "none", INK, 1.1))
        for file in range(8):
            body.append(text(x0 + file * square + square / 2, top + board_size + 12, "abcdefgh"[file], "t-klein midden"))
        for rank in range(8):
            body.append(text(x0 - 5, top + (7 - rank) * square + square / 2 + 3.5, str(rank + 1), "t-klein eind"))

    # Mengformule rechts van de borden
    fx = 30 + 2 * board_size + 76
    body.append(text(fx, top + 6, "blend by game phase", "t-titel"))
    body.append(text(fx, top + 26, "phase = N + B + 2R + 4Q", "t-klein"))
    body.append(text(fx, top + 40, "(24 at the start, 0 with", "t-klein"))
    body.append(text(fx, top + 52, "only kings and pawns)", "t-klein"))
    body.append(text(fx, top + 74, "king value =", "t-klein"))
    body.append(text(fx, top + 88, "(mg · phase + eg · (24 − phase))", "t-klein"))
    body.append(text(fx, top + 100, "/ 24", "t-klein"))
    bar_y = top + 118
    for i in range(24):
        shade = round(255 - i * 7)
        body.append(rect(fx + i * 4.6, bar_y, 4.6, 10, f"#{shade:02x}{shade:02x}{shade:02x}"))
    body.append(rect(fx, bar_y, 24 * 4.6, 10, "none", INK, 0.8))
    body.append(text(fx, bar_y + 22, "eg", "t-klein"))
    body.append(text(fx + 24 * 4.6, bar_y + 22, "mg", "t-klein eind"))
    body.append(text(fx + 12 * 4.6, bar_y + 22, "phase →", "t-klein midden zacht"))

    return svg_document(width, height, "F4. Tapered king evaluation",
                        "Two eight by eight heat maps of the king piece-square table for the middlegame and the "
                        "endgame, with the formula that blends them by game phase.", body)


# ---------------------------------------------------------------------------
# F5: matchresultaten
# ---------------------------------------------------------------------------

MATCHES = [
    ("match_current_vs_git_851e6fe.json", "first alpha-beta agent"),
    ("match_current_vs_stockfish_1320.json", "Stockfish, Elo 1320"),
    ("match_current_vs_stockfish_1500.json", "Stockfish, Elo 1500"),
    ("match_current_vs_stockfish_1700.json", "Stockfish, Elo 1700"),
]


def figure_matches() -> str | None:
    available = [(name, label) for name, label in MATCHES if (DATA_DIR / name).exists()]
    if not available:
        return None
    row_h, label_w, bar_w = 30, 150, 250
    top = 26
    width, height = 534, top + row_h * len(available) + 30
    body = [text(label_w, top - 10, "wins · draws · losses of our engine (10 games each, 1 s per move)", "t-klein zacht")]
    for i, (name, label) in enumerate(available):
        result = load_json(name)
        y = top + i * row_h
        body.append(text(label_w - 8, y + 15, f"vs {label}", "t-klein eind"))
        games = result["games"]
        x = label_w
        for count, fill, stroke in ((result["wins_a"], BLUE_FILL, BLUE), (result["draws"], GREY_FILL, GREY),
                                    (result["losses_a"], RED_FILL, RED)):
            if count:
                w = count / games * bar_w
                body.append(rect(x, y + 2, w, 20, fill, stroke, 1.1))
                body.append(text(x + w / 2, y + 16, str(count), "t-klein midden"))
                x += w
        elo = result["elo_difference_a"]
        body.append(text(label_w + bar_w + 10, y + 16,
                         f"score {result['score_a'] * 100:.0f}%  (Elo diff. {elo:+d})", "t-klein"))
    legend_y = height - 8
    lx = label_w
    for label, fill, stroke in (("win", BLUE_FILL, BLUE), ("draw", GREY_FILL, GREY), ("loss", RED_FILL, RED)):
        body.append(rect(lx, legend_y - 9, 12, 10, fill, stroke, 1))
        body.append(text(lx + 16, legend_y, label, "t-klein"))
        lx += 60
    return svg_document(width, height, "F5. Match results",
                        "Horizontal stacked bars of wins, draws and losses of our engine against its first version "
                        "and Stockfish at three strength levels, with the score and the implied Elo difference.", body)


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    figures = {
        "F2-nodes-vs-depth.svg": figure_nodes_vs_depth(),
        "F3-ablation.svg": figure_ablation(),
        "F4-king-tables.svg": figure_king_tables(),
        "F5-matches.svg": figure_matches(),
    }
    for name, svg in figures.items():
        if svg is None:
            print(f"{name}: nog geen data, overgeslagen")
            continue
        (FIGURE_DIR / name).write_text(svg, encoding="utf-8")
        print(f"{name} geschreven")


if __name__ == "__main__":
    main()
