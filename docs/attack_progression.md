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

Direction and length use the terms in Stone et al. (2021, Figure 1): **forwards** 0–60° to the touchline, **lateral** 60–120°, **backwards** 120–180°; **short** under 10 yards, **medium** 10–20, **long** 20+ (see [metrics.md](metrics.md)).

| Direction | Throws | Lost (ball back) | If kept: metres gained | If kept: reached 15 m | If kept: shot within 10 s |
|---|---|---|---|---|---|
| Backwards | 126 | 0.11 | −6.5 | 0.09 | 0.04 |
| Lateral | 94 | 0.38 | +2.8 | 0.21 | 0.07 |
| Forwards | 131 | 0.66 | +13.8 | 0.44 | 0.11 |

| Length | Throws | Lost (ball back) | If kept: metres gained | If kept: reached 15 m | If kept: shot within 10 s |
|---|---|---|---|---|---|
| Short | 151 | 0.42 | +4.1 | 0.25 | 0.09 |
| Medium | 131 | 0.37 | +0.4 | 0.16 | 0.05 |
| Long | 69 | 0.36 | −16.5 | 0.16 | 0.02 |

Ball back by direction and length (throws in brackets):

| | Short | Medium | Long |
|---|---|---|---|
| Forwards | 0.53 (57) | 0.80 (50) | 0.67 (24) |
| Lateral | 0.38 (63) | 0.19 (21) | 0.80 (10) |
| Backwards | 0.29 (31) | 0.07 (60) | 0.03 (35) |

This is the trade-off for the attack:

- **Backward throws** are safe (kept 0.89 of the time) but lose ground. Medium and long backward throws are almost never lost.
- **Forward throws** gain ground and lead to the most shots when kept (0.11), but are lost two times in three.
- **Short throws** are the most dangerous length when kept (0.09 lead to a shot). A short forward throw is lost about half the time (0.53); a medium forward one four times in five.
- Length matters less than direction for keeping the ball (0.36 to 0.42 lost across lengths).

## What our defending changes

| Our players within 15 m | Kept | If kept: metres gained | If kept: reached 15 m | If kept: EPV peak | If kept: shot within 10 s |
|---|---|---|---|---|---|
| 0–2 | 53 | −1.2 | 0.15 | 0.028 | 0.075 |
| 3–4 | 132 | +1.4 | 0.23 | 0.030 | 0.061 |
| 5+ | 30 | +7.3 | 0.13 | 0.029 | 0.033 |

- **Crowding pushes the throw forward and short.** With 0 to 2 committed, 0.68 of throws go backwards and 0.17 forwards. With 5 or more, 0.11 go backwards and 0.56 forwards, and short throws rise from 0.28 to 0.64.
- **When they do escape a crowd, they gain more ground but not more danger.** Each extra player committed adds about 2.1 m of ground gained (OLS with pitch location, errors clustered by match, p = 0.001). The value reached does not rise (p = 0.57), and the shot rate after a 5+ press is the lowest of the three (1 shot in 30).
- **Marking the dangerous men barely changes what happens after an escape.** Open threat had no clear effect on ground gained (p = 0.98) or value reached (p = 0.07: more open threat, slightly higher value). Its effect is on winning the ball back in the first place.

## For a coach

- **Against a team that throws backwards to keep it**, committing players forces the forward throw, and that's where the ball is won.
- **The cost of committing is ground, not chances.** When they beat the press they get about 7 m further up the pitch, but they shoot less.
- **Watch the short forward throw.** It is the throw most likely to lead to a shot when it is kept (0.15, 4 of 27). Marking the man within 10 yards up the line is the job.

The numbers are small (215 kept throws, 13 shots), so read the shot rates as a direction, not a precise size.
