# how many players to send at a throw-in

**Jeff Reuben and Brian Lawrence.** PySport x SkillCorner Analytics Cup 2.0, football. Video: https://youtu.be/drCXjaCVwYg

How many players should we send at a throw-in and who should they mark? Stone, Smith and Barry (2021) found backward throws are kept far more often than forward ones, and suggested pressing high. Event data cannot test that; tracking can.

## Method

1. **Throw.** The first player possession after `game_interruption_before` = `throw_in_for` or `throw_in_against`. Release is the last frame where the ball is within 2 m of the touchline and the player nearest it (within 2 m) is from the throwing team.
2. **Players.** "Committed" = defenders within 15 m of the ball at release. "Open threat" = the share of the attackers' threat we leave unmarked: each attacker is weighted by SkillCorner EPV where he stands, may step 1 m to get free, and counts as marked by 1 − exp(−d²/18), d = metres to our nearest outfield player.
3. **Outcome.** Ball won back: the throw is cut out, or the defending team has the next possession within 7 s of the first touch.
4. **Terms** follow Stone et al. (2021, Table 2, Figure 1). Location (thrower's side): defensive 18-yard, rest of defensive half, rest of attacking half, attacking 18-yard. Direction, angle to the touchline: forwards 0–60°, lateral 60–120°, backwards 120–180°. Length: short under 10 yards, medium 10–20, long 20+. **Check:** the throwers win first contact after 0.67 of forward, 0.89 of lateral, 0.99 of backward throws; Stone's Premier League: 0.68, 0.89, 1.00.
5. **Clean throws only.** We drop replays (under half the players on camera) and throws whose first touch is under 0.2 s or over 4 s after release: **351 of 712 throws, 20 matches.**

## Results

![Ball won back by players committed and by threat left open](figures/figure1_committed.png)

- **More of us near the ball wins it back.** With 0 to 2 of our players within 15 m we won it back after 0.26 of throws, 3 to 4 after 0.37, 5 or more **0.57**.
- **Marking their dangerous men matters even more.** "Dangerous" means standing where possession is worth most, by SkillCorner EPV (the chance the team on the ball scores next from that spot). It rates the spot, not the player. Leaving the least threat open, we won it back 0.53 of the time; the most, 0.21.
- **Both count, separately.** In a logit with location and log delay, errors clustered by match: each extra player within 15 m +0.34 log-odds (p = 0.009), open threat −6.1 per unit (p < 0.001). Barely related (r = −0.14). Crowding wins it after the first touch; marking also stops the throw being completed.
- **It holds on unseen matches.** With 5 folds by match, AUC rises from 0.61 (location and delay) to 0.70. Gain, match bootstrap 90% interval: 0.04 to 0.12; open threat alone adds 0.02 to 0.08 over the head count. Won-back throws had less open threat in 18 of 20 matches.
- **Why crowding works: it takes the backward throw away**, as Stone et al. proposed. With 0 to 2 committed, 0.68 of throws go backwards; with 5 or more, 0.11. We won back 0.11 of backward throws, 0.38 of lateral, 0.66 of forwards. Add direction to the logit and the head-count effect disappears (+0.36 to +0.10, p = 0.52); open threat stays (−4.7, p < 0.001).
Crowding could also lead to defensive liabilities if ball isn't won back, so the actual EPV of the players marked must be taken into account, and reducing the attacking threat must also play a key factor, rather than just commiting many players.

- **No cost found.** They shot after 0 of 70 throws when we sent 5+, 1 of 72 when we sent 0 to 2. This is largely due to the small sample size of the matches and can definitely vary.

## The board

![Best shape for one real throw, planned against their reaction](figures/figure2_best_shape.gif)

`throwins-board` writes one HTML page from your copy of the data:

- **Drag our players.** Everything updates live.
- **Play both.** The real throw beside ours, where the thrower re-picks his likeliest target.
- **Find our best shape, planned against their reaction.** Choose how many players go to the ball and how far they may move; everyone else holds shape as a graph (players = nodes, neighbours in each line = edges: no swaps, edges stretch at most 4 m, lines never cross). Simulated annealing moves our players (2 m from the thrower, Law 15) to maximise ball back *after* every attacker repositions up to 3 m (75th percentile of real pre-throw movement) to his most dangerous free spot. Scores never go past the best 5% of real throws.

Simulated annealing also enables us to optimize player positions to minimize the threat(EPV) of the opponent, or any other metric for that matter. Amar Shah's winning submission from last year explained that clearly, so coaches can choose to use the Drag board to either maximize the chance of winning the ball back of minimizing the chance of causing attacking threat to their goal. 

**Why plan against the reaction.** On 51 test throws, a shape planned with attackers standing still claims 0.74 but falls to 0.35 once they react; the reaction-aware shape holds 0.48, better in all 51. This reaction is a worst case (real attackers' pre-throw movement does not follow it), so read 0.48 as a floor.

## Use it

```bash
pip install -e ".[app]"
# data: https://github.com/SkillCorner/opendata (tracking is Git LFS)
throwins-build opendata/data/matches opendata/data/matches --out throwins_cache
throwins-board throwins_cache --out board.html
```

```python
from throwins import load, opponent_card, audit
throws, positions = load("throwins_cache")
opponent_card(throws, "Sydney FC")
audit(throws, "Sydney FC")
```

No data is stored here. Every formula: [docs/metrics.md](docs/metrics.md). What the attack does after the throw: [docs/attack_progression.md](docs/attack_progression.md).

## Open-source potential and future scope

- **A reusable package.** `throwins` is pip-installable, MIT-licensed and tested, and runs on a plain positions table from any tracking provider.
- **DataBallPy.** DataBallPy 0.8.1 cannot yet read SkillCorner data. Next step: contribute a SkillCorner parser and a set-piece features module.
- **Other restarts.** The same approach could extend to corners, free kicks and goal kicks.
- **Real reactions.** Learn attacker movement from more matches, replacing the worst case.

## Limits

- **Small sample.** 351 clean throws, one league; every rate shows its count. Fixing an early release-frame error halved the head-count effect, so treat sizes as rough.
- **Association, not cause.** The best shape is the model's best, not a tested plan.

## References

- Stone, J.A., Smith, A., Barry, A. (2021). The undervalued set piece: analysis of soccer throw-ins during the English Premier League 2018-2019 season. *IJSSC* 16(3).
- SkillCorner open data: https://github.com/SkillCorner/opendata

MIT licence.
