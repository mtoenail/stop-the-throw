"""Counts, rates and checks on the throw-in table made by throwins.build.

Everything a coach sees is a count of real throws. The model is only used to check that
the defenders-nearby effect is not explained by where the throw is or how long it took.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .build import ZONE_NAMES

MIN_ON_CAMERA = 0.5           # share of the 22 players detected at release
FLIGHT = (0.2, 4.0)           # seconds from release to first touch; outside this the events and tracking disagree
BINS = [-1, 2, 4, 99]
BIN_NAMES = ["0-2", "3-4", "5+"]


# ---------------------------------------------------------------- loading
def load(cache: str | Path, visible_only: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    cache = Path(cache)
    throws = pd.read_csv(cache / "throws.csv")
    positions = pd.read_csv(cache / "positions.csv")
    throws["zone"] = pd.Categorical(throws.zone, ZONE_NAMES, ordered=True)
    throws["committed_bin"] = pd.cut(throws.committed, BINS, labels=BIN_NAMES)
    throws["quick"] = throws.delay <= 8
    throws["clip"] = throws.apply(lambda r: f"P{r.period} {int(r.minute)}'", axis=1)
    if visible_only:
        throws = throws[(throws.on_camera >= MIN_ON_CAMERA) & throws.flight.between(*FLIGHT)].copy()
        positions = positions[positions.event_id.isin(throws.event_id)
                              & positions.match_id.isin(throws.match_id)]
        keys = set(zip(throws.match_id, throws.event_id))
        positions = positions[[k in keys for k in zip(positions.match_id, positions.event_id)]]
    return throws.reset_index(drop=True), positions.reset_index(drop=True)


# ---------------------------------------------------------------- rates
def rate(df: pd.DataFrame, by: list[str] | str, outcome: str = "lost") -> pd.DataFrame:
    """n and share of throws where `outcome` happened, by group."""
    g = df.groupby(by, observed=True)[outcome]
    out = pd.DataFrame({"throws": g.size(), "lost": g.sum().astype(int)})
    out["rate"] = (out.lost / out.throws).round(2)
    return out.reset_index()


def zone_by_committed(df: pd.DataFrame) -> pd.DataFrame:
    """Wide table: rows = zone, columns = defenders within 15 m, cells = 'rate (n)'."""
    r = rate(df, ["zone", "committed_bin"])
    r["cell"] = r.apply(lambda x: f"{x.rate:.2f} ({x.throws})", axis=1)
    return r.pivot(index="zone", columns="committed_bin", values="cell").fillna("-")


def where_ball_went(df: pd.DataFrame) -> dict:
    """Share of throws that go backwards, short forward, long forward; median length."""
    d = df[df.length > 0]
    back = (d.forward < 0).mean()
    long_fwd = (d.forward >= 10).mean()
    return {"throws": len(d), "backwards": round(back, 2),
            "forward under 10 m": round(1 - back - long_fwd, 2),
            "forward 10 m+": round(long_fwd, 2), "median length m": round(d.length.median(), 1)}


# ---------------------------------------------------------------- model checks
def _design(df: pd.DataFrame, with_committed: bool = True) -> pd.DataFrame:
    X = pd.get_dummies(df.zone.astype(str), prefix="zone", drop_first=True, dtype=float)
    X["log_delay"] = np.log1p(df.delay.clip(lower=0))
    if with_committed:
        X["committed"] = df.committed
        X["own_near"] = df.own_near
    X.insert(0, "const", 1.0)
    return X


def fit(df: pd.DataFrame):
    """Logit of lost-within-7-s, errors clustered by match."""
    import statsmodels.api as sm
    X = _design(df)
    return sm.Logit(df.lost.astype(float), X).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": df.match_id.values})


def held_out(df: pd.DataFrame, folds: int = 5, boot: int = 1000, seed: int = 0) -> dict:
    """AUC on unseen matches: zone + delay, with and without defenders nearby."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(seed)
    matches = df.match_id.unique()
    rng.shuffle(matches)
    fold = {m: i % folds for i, m in enumerate(matches)}
    f = df.match_id.map(fold).values
    p_base, p_full = np.zeros(len(df)), np.zeros(len(df))
    y = df.lost.astype(int).values
    for k in range(folds):
        tr, te = f != k, f == k
        for p, w in ((p_base, False), (p_full, True)):
            X = _design(df, w).values
            m = LogisticRegression(max_iter=1000, C=1e6).fit(X[tr], y[tr])
            p[te] = m.predict_proba(X[te])[:, 1]
    a0, a1 = roc_auc_score(y, p_base), roc_auc_score(y, p_full)
    gains = []
    ids = df.match_id.values
    for _ in range(boot):
        pick = rng.choice(matches, len(matches))
        idx = np.concatenate([np.flatnonzero(ids == m) for m in pick])
        if y[idx].min() == y[idx].max():
            continue
        gains.append(roc_auc_score(y[idx], p_full[idx]) - roc_auc_score(y[idx], p_base[idx]))
    lo, hi = np.percentile(gains, [5, 95])
    return {"auc_zone_delay": round(a0, 3), "auc_with_defenders": round(a1, 3),
            "gain": round(a1 - a0, 3), "gain_90ci": (round(lo, 3), round(hi, 3))}


def matches_positive(df: pd.DataFrame) -> tuple[int, int]:
    """In how many matches is the lost rate higher with 4+ committed than with 0-3?"""
    pos = tot = 0
    for _, g in df.groupby("match_id"):
        hi, lo = g[g.committed >= 4].lost, g[g.committed < 4].lost
        if len(hi) and len(lo):
            tot += 1
            pos += hi.mean() > lo.mean()
    return pos, tot


# ---------------------------------------------------------------- team views
def opponent_card(df: pd.DataFrame, team: str) -> dict:
    """How a team takes its throws, and how it copes when defenders come close."""
    t = df[df.thrower_team_name == team]
    league = rate(df, "committed_bin").set_index("committed_bin")
    mine = rate(t, "committed_bin").set_index("committed_bin")
    facing = pd.DataFrame({"their throws": mine.throws, "they lost": mine.lost,
                           "their rate": mine.rate, "league rate": league.rate}).fillna(0)
    rec = (t.dropna(subset=["receiver_name"])
           .groupby(["receiver_name", "receiver_role"])
           .agg(received=("lost", "size"), lost=("lost", "sum"))
           .reset_index().sort_values("received", ascending=False))
    rec["rate"] = (rec.lost / rec.received).round(2)
    return {"throws": len(t), "matches": t.match_id.nunique(),
            "by_zone": rate(t, "zone"), "facing": facing.reset_index(),
            "where": where_ball_went(t), "receivers": rec}


def audit(df: pd.DataFrame, team: str) -> pd.DataFrame:
    """Throws a team defended: how many it committed and what happened, worst first."""
    d = df[df.defending_team_name == team].copy()
    d["we won it"] = d.lost
    cols = ["match_id", "clip", "thrower_team_name", "zone", "committed", "delay",
            "receiver_name", "we won it", "seconds_to_loss"]
    return d.sort_values(["committed", "zone"])[cols]


def committed_v_league(df: pd.DataFrame, team: str) -> pd.DataFrame:
    """Average defenders within 15 m by zone: this team defending v the league."""
    league = df.groupby("zone", observed=True).committed.mean()
    mine = df[df.defending_team_name == team].groupby("zone", observed=True).committed
    return pd.DataFrame({"throws": mine.size(), "we commit": mine.mean().round(1),
                         "league": league.round(1)}).dropna().reset_index()


# ---------------------------------------------------------------- shape
def shape(throws: pd.DataFrame, positions: pd.DataFrame, n_players: int = 10) -> pd.DataFrame:
    """Average spot of the defenders, ranked by distance to the ball, relative to the throw.

    Coordinates: x along the pitch towards the thrower's attack (+), y = 0 at the touchline,
    negative = infield. Rank 1 = nearest defender to the ball at release.
    """
    key = throws[["match_id", "event_id", "x"]].rename(columns={"x": "ball_x"})
    p = positions[positions.defending.astype(bool) & (positions.role != "GK")].merge(key, on=["match_id", "event_id"])
    p["dx"] = p.x - p.ball_x
    p["dy"] = p.y - 34.0
    p["dist"] = np.hypot(p.dx, p.dy)
    p["rank"] = p.groupby(["match_id", "event_id"]).dist.rank(method="first").astype(int)
    p = p[p["rank"] <= n_players]
    return (p.groupby("rank").agg(dx=("dx", "mean"), dy=("dy", "mean"),
                                  sd_x=("dx", "std"), sd_y=("dy", "std"), n=("dx", "size"))
            .round(1).reset_index())
