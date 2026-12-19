"""Write the drag board: one self-contained HTML file built from your local cache.

    throwins-board throwins_cache --out board.html

The file holds tracking positions taken from the match data, so it is written
locally and not committed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .build import ZONE_NAMES
from .model import fit_all, frames, throw_table
from .stats import load

# the zone as the DEFENDING coach would say it (zones are stored from the thrower's side)
ZONE_FOR_DEFENDERS = dict(zip(ZONE_NAMES, ["our attacking 18-yard", "rest of our attacking half",
                                           "rest of our defensive half", "our defensive 18-yard"]))


def board_data(throws: pd.DataFrame, positions: pd.DataFrame, grid: np.ndarray) -> list[dict]:
    t = throw_table(throws, positions, grid)
    p = frames(throws, positions)
    out = []
    for r in t.sort_values(["defending_team_name", "match_id", "period", "minute"]).itertuples():
        q = p[(p.match_id == r.match_id) & (p.event_id == r.event_id)]
        players = [[int(s.player_id), s.name, s.role, int(s.defending), round(s.x, 1), round(s.y, 1),
                    round(s.vx, 2), round(s.vy, 2),
                    None if pd.isna(s.x_touch) else round(s.x_touch, 1),
                    None if pd.isna(s.y_touch) else round(s.y_touch, 1)] for s in q.itertuples()]
        out.append(dict(
            id=f"{r.match_id}_{r.event_id}", defending=r.defending_team_name, attacking=r.thrower_team_name,
            when=f"P{r.period} {int(r.minute)}'", zone=str(r.zone), zone_label=ZONE_FOR_DEFENDERS[str(r.zone)],
            ball_x=r.x, delay=float(r.delay), log_delay=float(np.log1p(max(r.delay, 0))),
            flight=float(min(max(r.flight, 0.5), 3.0)), thrower=int(r.thrower),
            receiver=None if pd.isna(r.receiver) else int(r.receiver), lost=bool(r.lost),
            intercepted=bool(r.intercepted), won_by=None if pd.isna(r.won_by_name) else r.won_by_name,
            seconds_to_loss=None if pd.isna(r.seconds_to_loss) else float(r.seconds_to_loss),
            players=players))
    return out


def write_board(cache: str | Path, out: str | Path = "board.html") -> Path:
    throws, positions = load(cache)
    grid = pd.read_csv(Path(cache) / "epv_grid.csv", index_col=0).values
    model = fit_all(throws, positions, grid)
    data = board_data(throws, positions, grid)
    html = (Path(__file__).parent / "board_template.html").read_text()
    html = html.replace("/*MODEL*/null", json.dumps(model, default=float)).replace("/*DATA*/[]", json.dumps(data))
    out = Path(out)
    out.write_text(html)
    return out


def main():
    ap = argparse.ArgumentParser(description="Write the throw-in drag board (HTML).")
    ap.add_argument("cache", help="folder from throwins-build (throws.csv, positions.csv)")
    ap.add_argument("--out", default="board.html")
    a = ap.parse_args()
    print(write_board(a.cache, a.out))


if __name__ == "__main__":
    main()
