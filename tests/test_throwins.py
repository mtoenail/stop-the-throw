import numpy as np
import pandas as pd

from throwins.build import _attack_sign, tracking_file
from throwins.model import fit_choice, predict_choice, pressure, SIGMA
from throwins.stats import rate, throw_direction, throw_length, where_ball_went


def test_attack_sign_flips_for_away_team_and_second_half():
    match = {"home_team": {"id": 1}, "home_team_side": ["left_to_right", "right_to_left"]}
    assert _attack_sign(match, 1, 1) == 1
    assert _attack_sign(match, 2, 1) == -1
    assert _attack_sign(match, 1, 2) == -1


def test_tracking_file_layouts(tmp_path):
    (tmp_path / "5.jsonl").write_text("")
    assert tracking_file(tmp_path, 5).name == "5.jsonl"
    assert tracking_file(tmp_path, 6).name == "6_tracking_extrapolated.jsonl"


def test_rate_counts():
    df = pd.DataFrame({"g": ["a", "a", "b"], "lost": [True, False, True]})
    r = rate(df, "g").set_index("g")
    assert r.loc["a", "throws"] == 2 and r.loc["a", "rate"] == 0.5 and r.loc["b", "rate"] == 1.0


def test_where_ball_went_uses_stone_direction_and_length():
    df = pd.DataFrame({"length": [5, 8, 20, 0], "forward": [-3, 0, 15, 0]})
    df["direction"] = pd.Categorical(throw_direction(df.forward, df.length.where(df.length > 0)))
    df["length_band"] = pd.Categorical(throw_length(df.length))
    w = where_ball_went(df)
    assert w["throws"] == 3
    # -3 of 5 m = 127 deg (backwards), 0 of 8 m = 90 deg (lateral), 15 of 20 m = 41 deg (forwards)
    assert w["backwards"] == w["lateral"] == w["forwards"] == 0.33
    # 5 and 8 m are under 10 yards (short); 20 m is over 20 yards (long)
    assert (w["short"], w["medium"], w["long"]) == (0.67, 0.0, 0.33)


def test_pressure_is_one_for_a_defender_on_the_ball_and_ignores_keeper():
    p = pd.DataFrame({"match_id": 1, "event_id": "e", "defending": [True, True, True],
                      "role": ["CB", "GK", "CF"], "x": [10.0, 10.0, 10.0 + SIGMA], "y": [34.0, 34.0, 34.0],
                      "ball_x": 10.0})
    v = pressure(p).iloc[0]
    assert np.isclose(v, 1 + np.exp(-0.5))


def test_choice_probabilities_sum_to_one_and_prefer_near_free_players():
    rng = np.random.default_rng(0)
    rows = []
    for g in range(60):
        for j in range(5):
            d = rng.uniform(3, 30)
            sp = rng.uniform(0, 10)
            rows.append(dict(match_id=g % 6, event_id=str(g), player_id=j, log_d=np.log(d), fwd_pos=0.0,
                             fwd_neg=0.0, space=sp, intercepted=False, u=-2 * np.log(d) + 0.3 * sp))
    o = pd.DataFrame(rows)
    o["chosen"] = (o.u == o.groupby("event_id").u.transform("max")).astype(int)
    c = fit_choice(o)
    assert c["log_d"] < 0 and c["space"] > 0
    p = predict_choice(c, o)
    assert np.allclose(pd.Series(p).groupby(o.event_id.values).sum(), 1)
