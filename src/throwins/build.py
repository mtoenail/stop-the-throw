"""Build one row per throw-in from SkillCorner open data (dynamic events + tracking).

For each throw we find the moment it is released: the last tracking frame, between the
ball going out and the first touch, where the ball is within 2 m of the touchline and the
player nearest the ball (within 2 m) is from the throwing team. Throws with no such frame
are dropped.
Positions of all 22 players at that frame are kept, turned so the throwing team attacks +x.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

FPS = 10
WINDOW = 7.0          # seconds after the first touch in which a lost ball counts
NEAR = 15.0           # metres: "committed" defenders
TOUCHLINE_GAP = 2.0   # metres from the touchline that counts as the throw spot
THROWER_GAP = 2.0     # a player of the throwing team must be this close to the ball at release
LOOKBACK = 2          # seconds before release kept for movement (positions *_before)
# Pitch locations from the thrower's side, as in Stone et al. (2021), after Siegle & Lames and
# McKinley: the 18-yard box (16.5 m from the goal line) at each end, and the rest of each half.
ZONES = [-60, -36, 0, 36, 60]
ZONE_NAMES = ["defensive 18-yard", "rest of defensive half", "rest of attacking half", "attacking 18-yard"]

# Throw direction by angle to the touchline, measured from the direction of play
# (0 = straight down the line towards their goal, 180 = straight back), and throw length.
DIRECTIONS = [(60, "forwards"), (120, "lateral"), (180.1, "backwards")]
YARD = 0.9144
LENGTHS = [(10 * YARD, "short"), (20 * YARD, "medium"), (np.inf, "long")]


def tracking_file(tracking_dir, match_id) -> Path:
    """<dir>/<id>.jsonl, or the open-data layout <dir>/<id>/<id>_tracking_extrapolated.jsonl."""
    flat = Path(tracking_dir) / f"{match_id}.jsonl"
    return flat if flat.exists() else Path(tracking_dir) / str(match_id) / f"{match_id}_tracking_extrapolated.jsonl"


def _attack_sign(match: dict, team_id: int, period: int) -> int:
    side = match["home_team_side"][period - 1]
    if team_id != match["home_team"]["id"]:
        side = "left_to_right" if side == "right_to_left" else "right_to_left"
    return 1 if side == "left_to_right" else -1


def throw_candidates(events: pd.DataFrame, teams: list[int]) -> pd.DataFrame:
    """First possession after each throw-in, with the throwing team and what happened next."""
    pp = events[events.event_type == "player_possession"].sort_values("frame_start").reset_index(drop=True)
    out = []
    for i in pp.index[pp.game_interruption_before.isin(["throw_in_for", "throw_in_against"])]:
        r = pp.loc[i]
        if i == 0 or pp.loc[i - 1, "period"] != r.period:
            continue
        thrower_team = r.team_id if r.game_interruption_before == "throw_in_for" else next(t for t in teams if t != r.team_id)
        after = pp[(pp.frame_start > r.frame_start) & (pp.frame_start <= r.frame_start + WINDOW * FPS) & (pp.period == r.period)]
        lost_poss = after[after.team_id != thrower_team]
        first_loss = r if r.team_id != thrower_team else (lost_poss.iloc[0] if len(lost_poss) else None)
        out.append(dict(
            event_id=r.event_id, thrower_team=int(thrower_team), period=int(r.period), minute=int(r.minute_start),
            frame_out=int(pp.loc[i - 1, "frame_end"]), frame_touch=int(r.frame_start),
            first_touch_team=int(r.team_id), first_touch_player=int(r.player_id),
            intercepted=bool(r.team_id != thrower_team),
            lost=first_loss is not None,
            won_by=int(first_loss.player_id) if first_loss is not None else None,
            seconds_to_loss=round((first_loss.frame_start - r.frame_start) / FPS, 1) if first_loss is not None else None,
            shot_for_thrower=bool(r.lead_to_shot) and r.team_id == thrower_team,
        ))
    return pd.DataFrame(out)


def _read_frames(path: Path, wanted: set[int]) -> dict:
    frames = {}
    with open(path) as fh:
        for line in fh:
            f = int(line[10:line.index(",")])
            if f in wanted:
                d = json.loads(line)
                if d["player_data"] and d["ball_data"]["x"] is not None:
                    frames[f] = d
    return frames


def _thrower_at_ball(frame: dict, team_of: dict, team: int) -> bool:
    """Is a player of the throwing team, and nobody from the other team, nearest the ball within 2 m?"""
    bx, by = frame["ball_data"]["x"], frame["ball_data"]["y"]
    best, best_team = THROWER_GAP, None
    for p in frame["player_data"]:
        t = team_of.get(p["player_id"])
        d = ((p["x"] - bx) ** 2 + (p["y"] - by) ** 2) ** 0.5
        if t is not None and d < best:
            best, best_team = d, t
    return best_team == team


def _r(v):
    return None if v is None else round(float(v), 2)


def match_throws(match_dir: Path, tracking_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(throws, positions) for one match folder."""
    mid = int(match_dir.name)
    match = json.loads((match_dir / f"{mid}_match.json").read_text())
    events = pd.read_csv(match_dir / f"{mid}_dynamic_events.csv", low_memory=False)
    team_of = {p["id"]: p["team_id"] for p in match["players"]}
    name_of = {p["id"]: p["short_name"] for p in match["players"]}
    role_of = {p["id"]: p["player_role"]["acronym"] for p in match["players"]}
    teams = [match["home_team"]["id"], match["away_team"]["id"]]
    short = {match["home_team"]["id"]: match["home_team"]["short_name"], match["away_team"]["id"]: match["away_team"]["short_name"]}
    half_width = match["pitch_width"] / 2

    cands = throw_candidates(events, teams)
    if cands.empty:
        return cands, pd.DataFrame()
    wanted = set()
    for c in cands.itertuples():
        wanted.update(range(c.frame_out - LOOKBACK * FPS, c.frame_touch + 1))
    frames = _read_frames(tracking_file(tracking_dir, mid), wanted)

    rows, pos = [], []
    for c in cands.itertuples():
        near_line = [f for f in range(c.frame_out, c.frame_touch + 1)
                     if f in frames and abs(frames[f]["ball_data"]["y"]) > half_width - TOUCHLINE_GAP
                     and _thrower_at_ball(frames[f], team_of, c.thrower_team)]
        if not near_line:
            continue
        rel = max(near_line)
        fr, touch = frames[rel], frames.get(c.frame_touch)
        before = frames.get(rel - LOOKBACK * FPS)
        s = _attack_sign(match, c.thrower_team, c.period)
        bx, by = s * fr["ball_data"]["x"], s * fr["ball_data"]["y"]
        side = 1 if by > 0 else -1           # mirror so every throw is on the same touchline (y > 0)
        def spots(frame):
            if frame is None:
                return {}
            return {p["player_id"]: (s * p["x"], side * s * p["y"]) for p in frame["player_data"]}
        prev, arr = spots(before), spots(touch)
        players = []
        for p in fr["player_data"]:
            t = team_of.get(p["player_id"])
            if t is None:
                continue
            players.append((p["player_id"], t, s * p["x"], side * s * p["y"], bool(p["is_detected"])))
        ball = np.array([bx, side * by])
        d = {pid: float(np.hypot(x - ball[0], y - ball[1])) for pid, t, x, y, _ in players}
        own = [pid for pid, t, *_ in players if t == c.thrower_team]
        opp = [pid for pid, t, *_ in players if t != c.thrower_team]
        thrower = min(own, key=d.get)
        length = fwd = np.nan
        if touch is not None and touch["ball_data"]["x"] is not None:
            tx, ty = s * touch["ball_data"]["x"], side * s * touch["ball_data"]["y"]
            length, fwd = float(np.hypot(tx - ball[0], ty - ball[1])), float(tx - ball[0])
        opp_team = next(t for t in teams if t != c.thrower_team)
        rows.append(dict(
            match_id=mid, event_id=c.event_id, thrower_team=c.thrower_team, thrower_team_name=short[c.thrower_team],
            defending_team=opp_team, defending_team_name=short[opp_team],
            period=c.period, minute=c.minute, frame=rel, delay=round((rel - c.frame_out) / FPS, 1),
            flight=round((c.frame_touch - rel) / FPS, 1),
            x=round(float(ball[0]), 2), zone=pd.cut([ball[0]], ZONES, labels=ZONE_NAMES)[0],
            committed=sum(d[p] < NEAR for p in opp), committed_10m=sum(d[p] < 10 for p in opp),
            own_near=sum(1 < d[p] < NEAR for p in own if p != thrower),
            thrower=thrower, thrower_name=name_of.get(thrower),
            receiver=c.first_touch_player if not c.intercepted else None,
            receiver_name=name_of.get(c.first_touch_player) if not c.intercepted else None,
            receiver_role=role_of.get(c.first_touch_player) if not c.intercepted else None,
            length=round(length, 1) if length == length else None, forward=round(fwd, 1) if fwd == fwd else None,
            intercepted=c.intercepted, lost=c.lost, won_by=c.won_by, won_by_name=name_of.get(c.won_by),
            seconds_to_loss=c.seconds_to_loss, shot_for_thrower=c.shot_for_thrower,
            on_camera=round(float(np.mean([p[4] for p in players])), 2),
        ))
        for pid, t, x, y, det in players:
            pos.append(dict(match_id=mid, event_id=c.event_id, player_id=pid, name=name_of.get(pid), role=role_of.get(pid),
                            defending=t != c.thrower_team, x=round(x, 2), y=round(y, 2), detected=det,
                            x_before=_r(prev.get(pid, (None, None))[0]), y_before=_r(prev.get(pid, (None, None))[1]),
                            x_touch=_r(arr.get(pid, (None, None))[0]), y_touch=_r(arr.get(pid, (None, None))[1])))
    return pd.DataFrame(rows), pd.DataFrame(pos)


GRID_X = np.linspace(-52.5, 52.5, 22)   # 21 bins along the pitch
GRID_Y = np.linspace(0, 34, 8)          # 7 bins from the middle to the touchline (|y|)


def epv_grid(matches_dir) -> pd.DataFrame:
    """Mean SkillCorner possession EPV (for the team on the ball) by pitch area.

    Event x/y are already turned so the team on the ball attacks +x; y is folded (|y|).
    """
    rows = []
    for f in sorted(Path(matches_dir).glob("*/*_dynamic_events.csv")):
        e = pd.read_csv(f, low_memory=False, usecols=["event_type", "x_start", "y_start", "possession_epv_for_start"])
        rows.append(e[e.event_type == "player_possession"].dropna(subset=["possession_epv_for_start"]))
    e = pd.concat(rows)
    xi = np.clip(np.digitize(e.x_start, GRID_X) - 1, 0, len(GRID_X) - 2)
    yi = np.clip(np.digitize(e.y_start.abs(), GRID_Y) - 1, 0, len(GRID_Y) - 2)
    g = e.groupby([xi, yi]).possession_epv_for_start.mean().unstack()
    g.index.name, g.columns.name = "x_bin", "y_bin"
    return g.round(4)


def build(matches_dir, tracking_dir, out=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """All matches in ``matches_dir`` (one folder per match id)."""
    T, P = [], []
    for md in sorted(p for p in Path(matches_dir).iterdir() if p.is_dir() and p.name.isdigit()):
        t, p = match_throws(md, Path(tracking_dir))
        T.append(t), P.append(p)
        print(f"{md.name}: {len(t)} throw-ins")
    throws, positions = pd.concat(T, ignore_index=True), pd.concat(P, ignore_index=True)
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        throws.to_csv(Path(out) / "throws.csv", index=False)
        positions.to_csv(Path(out) / "positions.csv", index=False)
        epv_grid(matches_dir).to_csv(Path(out) / "epv_grid.csv")
    return throws, positions


def main():
    ap = argparse.ArgumentParser(description="Build the throw-in table from SkillCorner open data.")
    ap.add_argument("matches_dir", help="folder with one sub-folder per match (events + match.json)")
    ap.add_argument("tracking_dir", help="folder with tracking: <id>.jsonl or <id>/<id>_tracking_extrapolated.jsonl")
    ap.add_argument("--out", default="throwins_cache")
    a = ap.parse_args()
    build(a.matches_dir, a.tracking_dir, a.out)


if __name__ == "__main__":
    main()
