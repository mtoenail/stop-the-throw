# How the attack progresses from a throw-in

What the throwing team did in the **10 s after the first touch**, in the 215 clean throws where it kept the ball (no ball back within 7 s). Everything here is counted from the SkillCorner dynamic events (`player_possession` rows of the throwing team), not modelled. Reproduce with:

```python
from throwins import load
from throwins.progress import progression, summary
throws, _ = load("throwins_cache")
t = progression(throws, "opendata/data/matches")
summary(t, "committed_bin"); summary(t[t.direction != "none"], "direction")
```

| Term | Definition |
|---|---|
| Metres gained | The furthest x the throwing team reached (start or end of any of its possessions in the window), minus x of the throw. Positive means towards our goal. |
| Reached 15 m | Metres gained ≥ 15 |
| EPV peak | The highest SkillCorner `possession_epv_for_start` in the window: the chance they score next |
| Shot within 10 s | Any of their possessions in the window has `lead_to_shot` = True |

## A typical kept throw goes nowhere fast

- **Ground:** the median kept throw gains **1.4 m** in 10 s, and only **0.20** get 15 m or more up the pitch.
- **Shots:** they shoot within 10 s after **0.06** of kept throws (13 of 215).
- **Possessions:** a median of 3 possessions, so a throw, a lay-off and a pass.

## The direction of the throw decides it

| Throw | Throws | Lost (ball back) | If kept: metres gained | If kept: reached 15 m | If kept: shot within 10 s |
|---|---|---|---|---|---|
| Backwards | 166 | 0.17 | −2.5 | 0.10 | 0.04 |
| Forward, under 10 m | 123 | 0.49 | +7.3 | 0.27 | 0.10 |
| Forward, 10 m+ | 62 | 0.76 | +27.7 | 0.73 | 0.07 |

This is the trade-off for the attack:

- **Backward throws** are safe and kept 0.83 of the time, but they lose ground.
- **Forward throws** gain ground. The short forward throw is the most dangerous kind (0.10 lead to a shot when kept), but it is lost half the time.
- **Long forward throws** are lost three times in four.

## What our defending changes

| Our players within 15 m | Kept | If kept: metres gained | If kept: reached 15 m | If kept: EPV peak | If kept: shot within 10 s |
|---|---|---|---|---|---|
| 0–2 | 53 | −1.2 | 0.15 | 0.028 | 0.075 |
| 3–4 | 132 | +1.4 | 0.23 | 0.030 | 0.061 |
| 5+ | 30 | +7.3 | 0.13 | 0.029 | 0.033 |

- **Crowding pushes the throw forward.** With 0 to 2 committed, 0.74 of throws go backwards. With 5 or more, only 0.24 do (README, figure 1).
- **When they do escape a crowd, they gain more ground but not more danger.** Each extra player committed adds about 2.2 m of ground gained (OLS with zone, errors clustered by match, p < 0.001). The value reached does not rise (p = 0.39), and the shot rate after a 5+ press is the lowest of the three (1 shot in 30).
- **Marking the dangerous men barely changes what happens after an escape.** Open threat had no clear effect on ground gained (p = 0.50) or value reached (p = 0.21). Its effect is on winning the ball back in the first place.

## For a coach

- **Against a team that throws backwards to keep it**, committing players forces the forward throw, and that's where the ball is won.
- **The cost of committing is ground, not chances.** When they beat the press they get about 7 m further up the pitch, but they shoot less.
- **Watch the short forward throw.** It is the throw most likely to lead to a shot when it is kept (0.10). Marking the man 5 to 10 m up the line is the job.

The numbers are small (215 kept throws, 13 shots), so read the shot rates as a direction, not a precise size.
