"""What the throwing team does after the throw: ground gained, value reached, shots (10 s window).

Uses the dynamic events (player possessions of the throwing team that start within 10 s of
the first touch). Event x is already in the attacking direction of the team on the ball, the same
frame as the throw table, so "metres gained" = furthest x reached - x of the throw.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .build import FPS
from .stats import throw_direction, throw_length

WINDOW = 10.0


def _events(matches_dir) -> pd.DataFrame:
    cols = ["match_id", "event_type", "team_id", "frame_start", "period", "x_start", "x_end",
            "possession_epv_for_start", "lead_to_shot"]
    e = pd.concat(pd.read_csv(f, low_memory=False, usecols=cols)
                  for f in sorted(Path(matches_dir).glob("*/*_dynamic_events.csv")))
    return e[e.event_type == "player_possession"]


def progression(throws: pd.DataFrame, matches_dir) -> pd.DataFrame:
    """Adds metres_gained, epv_peak, shot_10s, possessions and direction to each throw."""
    e = _events(matches_dir)
    t = throws.copy()
    touch = t.frame + (t.flight * FPS).round().astype(int)
    rows = []
    for r, f in zip(t.itertuples(), touch):
        w = e[(e.match_id == r.match_id) & (e.period == r.period) & (e.team_id == r.thrower_team)
              & (e.frame_start >= f - 3) & (e.frame_start <= f + WINDOW * FPS)]
        if len(w):
            xmax = np.nanmax(np.r_[w.x_start.values, w.x_end.values])
            rows.append((xmax - r.x, w.possession_epv_for_start.max(), bool(w.lead_to_shot.any()), len(w)))
        else:
            rows.append((np.nan, np.nan, False, 0))
    t[["metres_gained", "epv_peak", "shot_10s", "possessions"]] = pd.DataFrame(rows, index=t.index)
    t["reached_15m"] = t.metres_gained >= 15
    ok = t.length > 0
    t["direction"] = np.where(ok, throw_direction(t.forward, t.length), "none")
    t["length_band"] = np.where(ok, throw_length(t.length), "none")
    return t


def summary(t: pd.DataFrame, by: str) -> pd.DataFrame:
    """Throws the attack KEPT, grouped: median metres gained, share reaching 15 m, value, shots."""
    k = t[~t.lost.astype(bool)]
    return (k.groupby(by, observed=True)
            .agg(kept=("metres_gained", "size"), metres_gained=("metres_gained", "median"),
                 reached_15m=("reached_15m", "mean"), epv_peak=("epv_peak", "median"),
                 shot_10s=("shot_10s", "mean"))
            .round(3).reset_index())
