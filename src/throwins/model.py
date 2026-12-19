"""The three small models behind the drag board, fitted on the throw-in table.

1. Ball back:   chance the defending team wins the ball within 7 s of the first touch.
                logit(zone, log delay, pressure). Pressure = sum over outfield defenders of
                exp(-d^2 / (2 * 10^2)), d = metres from the throw spot. It is a smooth version
                of "defenders within 15 m" so the number moves as you drag a player.
2. Who gets it: conditional logit over the thrower's team-mates:
                log distance to the throw, metres forward, metres back, space (nearest
                defender, capped at 10 m).
3. Flight:      how players move while the ball is in the air (median 1.1 s).
                Attackers keep going with their speed over the last 2 s; the receiver also
                drifts away from his nearest defender. Defenders run at the receiver after a
                reaction delay. Fitted by least squares / grid search.

Ball back also uses "open threat": each attacker may step 1 m to where SkillCorner EPV x how free
he is (1 - exp(-d^2 / 18), d = metres to our nearest outfield player) is highest; open threat is the
sum of that over attackers divided by their total EPV. Reaches of 2-3 m predicted worse held out.

Held-out checks (5 folds by match) are in ``checks``; numbers are written to model.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .build import GRID_X, GRID_Y, ZONE_NAMES

SIGMA = 10.0
REACH = 1.0     # metres an attacker may step to get free (larger reaches predicted worse)
MARK = 3.0      # metres: scale of "marked" in 1 - exp(-d^2 / (2 * 3^2))
MAX_FLIGHT = 4.0
CHOICE_COLS = ["log_d", "fwd_pos", "fwd_neg", "space"]


# ---------------------------------------------------------------- features
def frames(throws: pd.DataFrame, positions: pd.DataFrame) -> pd.DataFrame:
    """Positions joined to their throw, with speed over the 2 s before release."""
    p = positions.merge(throws[["match_id", "event_id", "x", "thrower", "receiver", "flight", "lost",
                                "intercepted", "zone", "delay"]].rename(columns={"x": "ball_x"}),
                        on=["match_id", "event_id"])
    p["defending"] = p.defending.astype(bool)
    p["vx"] = ((p.x - p.x_before) / 2).fillna(0)
    p["vy"] = ((p.y - p.y_before) / 2).fillna(0)
    return p


def pressure(p: pd.DataFrame) -> pd.Series:
    d = p[p.defending & (p.role != "GK")]
    w = np.exp(-((d.x - d.ball_x) ** 2 + (d.y - 34.0) ** 2) / (2 * SIGMA ** 2))
    return w.groupby([d.match_id, d.event_id]).sum().rename("pressure")


def grid_value(grid: np.ndarray, x, y) -> np.ndarray:
    xi = np.clip(np.digitize(x, GRID_X) - 1, 0, len(GRID_X) - 2)
    yi = np.clip(np.digitize(np.abs(y), GRID_Y) - 1, 0, len(GRID_Y) - 2)
    return grid[xi, yi]


def open_threat(p: pd.DataFrame, grid: np.ndarray, reach: float = REACH, mark: float = MARK) -> pd.Series:
    """Share of the attackers' EPV that is left open, after each attacker steps up to `reach` m
    to the spot where (EPV there) x (how free he is) is highest. 0 = all marked, 1 = all free."""
    ang = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    step = np.r_[[[0.0, 0.0]], np.c_[np.cos(ang), np.sin(ang)] * reach]
    out = {}
    for key, g in p.groupby(["match_id", "event_id"]):
        a = g[~g.defending & (g.role != "GK") & (g.player_id != g.thrower)][["x", "y"]].values
        d = g[g.defending & (g.role != "GK")][["x", "y"]].values
        if len(a) == 0 or len(d) == 0:
            continue
        c = a[:, None, :] + step[None, :, :]
        c[..., 1] = c[..., 1].clip(-34, 34)
        sp = np.sqrt(((c[:, :, None, :] - d[None, None, :, :]) ** 2).sum(-1)).min(-1)
        val = grid_value(grid, c[..., 0], c[..., 1]) * (1 - np.exp(-sp ** 2 / (2 * mark ** 2)))
        out[key] = val.max(1).sum() / grid_value(grid, a[:, 0], a[:, 1]).sum()
    s = pd.Series(out, name="open_threat")
    s.index.names = ["match_id", "event_id"]
    return s


def options(p: pd.DataFrame) -> pd.DataFrame:
    """One row per possible receiver (thrower's outfield team-mates) with choice features."""
    a = p[~p.defending & (p.role != "GK") & (p.player_id != p.thrower)].copy()
    d = p[p.defending & (p.role != "GK")][["match_id", "event_id", "player_id", "x", "y"]]
    m = a[["match_id", "event_id", "player_id", "x", "y"]].merge(d, on=["match_id", "event_id"], suffixes=("", "_d"))
    m["dd"] = np.hypot(m.x - m.x_d, m.y - m.y_d)
    near = m.loc[m.groupby(["match_id", "event_id", "player_id"]).dd.idxmin(),
                 ["match_id", "event_id", "player_id", "dd", "x_d", "y_d", "player_id_d"]]
    a = a.merge(near, on=["match_id", "event_id", "player_id"])
    a["d_ball"] = np.hypot(a.x - a.ball_x, a.y - 34.0)
    a["log_d"] = np.log(a.d_ball.clip(lower=1))
    a["fwd_pos"] = (a.x - a.ball_x).clip(lower=0)
    a["fwd_neg"] = (a.ball_x - a.x).clip(lower=0)
    a["space"] = a.dd.clip(upper=10)
    a["chosen"] = (a.player_id == a.receiver).astype(int)
    return a


def throw_table(throws: pd.DataFrame, positions: pd.DataFrame, grid: np.ndarray | None = None) -> pd.DataFrame:
    p = frames(throws, positions)
    t = throws.merge(pressure(p).reset_index(), on=["match_id", "event_id"], how="left")
    t["pressure"] = t.pressure.fillna(0)
    if grid is not None:
        t = t.merge(open_threat(p, grid).reset_index(), on=["match_id", "event_id"], how="left")
        t["open_threat"] = t.open_threat.fillna(t.open_threat.mean())
    t["log_delay"] = np.log1p(t.delay.clip(lower=0))
    return t


# ---------------------------------------------------------------- fitting
def _zone_X(t: pd.DataFrame, cols: list[str]) -> np.ndarray:
    z = np.column_stack([(t.zone.astype(str) == name).values for name in ZONE_NAMES[1:]]).astype(float)
    return np.column_stack([np.ones(len(t)), z, t[cols].values])


def fit_ball_back(t: pd.DataFrame, cols=("log_delay", "pressure", "open_threat")) -> dict:
    import statsmodels.api as sm
    X = _zone_X(t, list(cols))
    r = sm.Logit(t.lost.astype(float).values, X).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": t.match_id.values})
    names = ["const"] + [f"zone:{z}" for z in ZONE_NAMES[1:]] + list(cols)
    return {"coef": dict(zip(names, np.round(r.params, 4))), "p": dict(zip(names, np.round(r.pvalues, 5)))}


def predict_ball_back(model: dict, t: pd.DataFrame) -> np.ndarray:
    c = model["coef"]
    u = c["const"] + sum(c[f"zone:{z}"] * (t.zone.astype(str) == z) for z in ZONE_NAMES[1:])
    u = u + sum(c[k] * t[k] for k in ("log_delay", "pressure", "open_threat") if k in c)
    return 1 / (1 + np.exp(-np.asarray(u, float)))


def _cl_nll(b, X, g, y, G):
    u = X @ b
    u = u - u.max()
    e = np.exp(u)
    return -(u[y == 1] - np.log(np.bincount(g, e, G)[g[y == 1]])).sum()


def fit_choice(opts: pd.DataFrame, cols=CHOICE_COLS) -> dict:
    o = opts[~opts.intercepted.astype(bool)]
    o = o[o.groupby(["match_id", "event_id"]).chosen.transform("sum") == 1]
    g = o.groupby(["match_id", "event_id"]).ngroup().values
    r = minimize(_cl_nll, np.zeros(len(cols)), args=(o[list(cols)].values.astype(float), g, o.chosen.values, g.max() + 1),
                 method="BFGS")
    return dict(zip(cols, np.round(r.x, 4)))


def predict_choice(coef: dict, opts: pd.DataFrame) -> np.ndarray:
    u = sum(coef[c] * opts[c] for c in coef)
    u = u - u.groupby([opts.match_id, opts.event_id]).transform("max")
    e = np.exp(u)
    return (e / e.groupby([opts.match_id, opts.event_id]).transform("sum")).values


def fit_flight(p: pd.DataFrame, opts: pd.DataFrame) -> dict:
    """Receiver drift and defender reaction during the throw's flight."""
    r = opts[(opts.chosen == 1) & opts.x_touch.notna() & (opts.flight.between(0.3, MAX_FLIGHT))].copy()
    T = r.flight.values
    ux, uy = (r.x - r.x_d) / r.dd.clip(lower=0.1), (r.y - r.y_d) / r.dd.clip(lower=0.1)
    X = np.r_[np.c_[r.vx * T, ux * T], np.c_[r.vy * T, uy * T]]
    Y = np.r_[r.x_touch - r.x, r.y_touch - r.y]
    keep, away = np.linalg.lstsq(X, Y, rcond=None)[0]
    d = p[p.defending][["match_id", "event_id", "player_id", "x_touch", "y_touch"]]
    m = r.merge(d.rename(columns={"player_id": "player_id_d", "x_touch": "dx_t", "y_touch": "dy_t"}),
                on=["match_id", "event_id", "player_id_d"]).dropna(subset=["dx_t"])
    best = None
    for lag in np.arange(0, 1.01, 0.1):
        for speed in np.arange(0.5, 7.01, 0.25):
            tx, ty = m.x_touch - m.x_d, m.y_touch - m.y_d
            dist = np.hypot(tx, ty).clip(lower=0.01)
            step = np.minimum(speed * np.clip(m.flight - lag, 0, None), np.maximum(dist - 1.0, 0))
            err = np.hypot(m.x_d + tx / dist * step - m.dx_t, m.y_d + ty / dist * step - m.dy_t).mean()
            if best is None or err < best[0]:
                best = (err, lag, speed)
    frozen = np.hypot(m.x_d - m.dx_t, m.y_d - m.dy_t).mean()
    return {"receiver_keep_speed": round(float(keep), 3), "receiver_away_mps": round(float(away), 3),
            "marker_lag_s": round(float(best[1]), 2), "marker_speed_mps": round(float(best[2]), 2),
            "marker_error_m": round(float(best[0]), 2), "marker_error_if_frozen_m": round(float(frozen), 2),
            "n": int(len(m))}


def attacker_move(p: pd.DataFrame) -> dict:
    """How far attackers (not the thrower or keeper) move in the 2 s before release."""
    a = p[~p.defending & (p.role != "GK") & (p.player_id != p.thrower)].dropna(subset=["x_before"])
    d = np.hypot(a.x - a.x_before, a.y - a.y_before)
    return {"median": round(float(d.median()), 2), "p75": round(float(d.quantile(.75)), 1), "p90": round(float(d.quantile(.9)), 2)}


# ---------------------------------------------------------------- checks
def _folds(ids, k, seed):
    rng = np.random.default_rng(seed)
    u = np.unique(ids)
    rng.shuffle(u)
    f = {m: i % k for i, m in enumerate(u)}
    return np.array([f[m] for m in ids])


def checks(t: pd.DataFrame, opts: pd.DataFrame, seeds: int = 10) -> dict:
    from sklearn.metrics import roc_auc_score
    out = {}
    y = t.lost.astype(int).values
    for name, cols in {"zone_delay": ["log_delay"], "zone_delay_committed": ["log_delay", "committed"],
                       "zone_delay_pressure": ["log_delay", "pressure"],
                       "zone_delay_pressure_open": ["log_delay", "pressure", "open_threat"]}.items():
        if any(c not in t for c in cols):
            continue
        aucs = []
        for s in range(seeds):
            f = _folds(t.match_id.values, 5, s)
            pr = np.zeros(len(t))
            for k in range(5):
                m = fit_ball_back(t[f != k], cols)
                X = _zone_X(t[f == k], cols)
                pr[f == k] = 1 / (1 + np.exp(-(X @ np.array(list(m["coef"].values()), float))))
            aucs.append(roc_auc_score(y, pr))
        out[f"auc_{name}"] = round(float(np.mean(aucs)), 3)
    o = opts[~opts.intercepted.astype(bool)]
    o = o[o.groupby(["match_id", "event_id"]).chosen.transform("sum") == 1].copy()
    for name, cols in {"distance_direction": CHOICE_COLS[:3], "with_space": CHOICE_COLS}.items():
        top, ll = [], []
        for s in range(seeds):
            f = _folds(o.match_id.values, 5, s)
            pr = np.zeros(len(o))
            for k in range(5):
                c = fit_choice(o[f != k], cols)
                pr[f == k] = predict_choice(c, o[f == k])
            o["p"] = pr
            top.append(o.loc[o.groupby(["match_id", "event_id"]).p.idxmax()].chosen.mean())
            ll.append(-np.log(o[o.chosen == 1].p).mean())
        out[f"choice_top1_{name}"] = round(float(np.mean(top)), 3)
        out[f"choice_logloss_{name}"] = round(float(np.mean(ll)), 3)
    out["choice_throws"] = int(o.groupby(["match_id", "event_id"]).ngroups)
    out["choice_mean_options"] = round(len(o) / out["choice_throws"], 1)
    return out


def fit_all(throws: pd.DataFrame, positions: pd.DataFrame, grid: np.ndarray, out: str | Path | None = None) -> dict:
    t = throw_table(throws, positions, grid)
    p = frames(throws, positions)
    opts = options(p)
    model = {
        "sigma_m": SIGMA, "reach_m": REACH, "mark_m": MARK, "grid": np.round(grid, 4).tolist(),
        "grid_x": GRID_X.tolist(), "grid_y": GRID_Y.tolist(),
        "ball_back": fit_ball_back(t),
        "choice": fit_choice(opts),
        "flight": fit_flight(p, opts),
        "checks": checks(t, opts),
        # the board never scores a shape beyond what real throws reached (5th-95th percentile)
        "range": {"pressure_max": round(float(t.pressure.quantile(.95)), 3),
                  "open_threat_min": round(float(t.open_threat.quantile(.05)), 3)},
        "attacker_move": attacker_move(p),
        "throws": int(len(t)),
        "league_ball_back": round(float(t.lost.mean()), 3),
    }
    if out:
        Path(out).write_text(json.dumps(model, indent=2, default=float))
    return model
