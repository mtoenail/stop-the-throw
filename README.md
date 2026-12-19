# throwins: how many players to send at a throw-in

**Jeff Reuben and Brian Lawrence.** PySport x SkillCorner Analytics Cup 2.0, football. Video: *link to add*

How many players should we send at a throw-in? Stone, Smith and Barry (2021) studied every Premier League throw-in from 2018-19. They found that backward throws are kept far more often than forward ones, and suggested pressing high to take away the short throw. With event data they could not test it, because event data does not record where the defenders stand. SkillCorner tracking shows all 22 players at the moment of the throw, so we can count them.

## Method

1. **Throw.** The first player possession after `game_interruption_before` = `throw_in_for` or `throw_in_against`. Release is the last frame, between the ball going out and the first touch, where the ball is within 2 m of the touchline and the player nearest it (within 2 m) is from the throwing team. Every throw is turned so the throwing team attacks left to right.
2. **Players.** "Committed" = defenders within 15 m of the ball at release. "Open threat" = the share of the attackers' threat we leave unmarked: each attacker is weighted by SkillCorner EPV where he stands, may step 1 m to get free (2–3 m predicted worse), and counts as marked by 1 − exp(−d²/18), d = metres to our nearest outfield player.
3. **Outcome.** Ball won back: the throw is cut out, or the defending team has the next possession within 7 s of the first touch.
4. **Clean throws only.** We drop releases shown during replays (under half the players on camera) and throws whose first touch comes under 0.2 s or over 4 s after release, where events and tracking disagree: **351 of 712 throws, 20 matches.**

## Results

![Ball won back by players committed and by threat left open](figures/figure1_committed.png)

- **More of us near the ball wins it back.** With 0 to 2 of our players within 15 m we won the ball back after 0.26 of throws, with 3 to 4 after 0.37, with 5 or more after **0.57**.
- **Marking their dangerous men matters even more.** In the third of throws where we left the least threat open, we won it back 0.53 of the time; in the third where we left the most, 0.21.
- **Both count, separately.** In a logit with zone and log delay, errors clustered by match: each extra player within 15 m +0.35 log-odds (p = 0.009), open threat −6.2 per unit (p < 0.001). They are barely related (r = −0.14): crowd the ball *and* mark the danger.
- **It holds on unseen matches.** With 5 folds by match, AUC rises from 0.61 (zone and delay) to 0.71. Match bootstrap 90% interval for the gain: 0.05 to 0.13; open threat alone adds 0.02 to 0.08 over the head count. Won-back throws had less open threat in 18 of 20 matches.
- **Why crowding works: it takes the backward throw away.** With 0 to 2 committed, 0.74 of throws go backwards; with 5 or more, 0.24, and the median throw drops from 13 m to 8 m. Stone et al. found forward throws are lost far more often.
- **No cost found.** The throwing team had a shot within the window after 0 of 70 throws when we sent 5+, and 1 of 72 when we sent 0 to 2.

## The board

![The throw-in board: drag our players and see the chance change](figures/figure2_board.png)

`throwins-board` writes one HTML page from your copy of the data:

- **Pick a real throw**, filtered by their team.
- **Drag our players.** The ball-back chance, our players within 15 m, the thrower's likely targets and our team lines (back, midfield, attack, from the roles played that game) update live.
- **Play both, side by side.** Left: the real throw, release to first touch. Right: our version, where the thrower re-picks his likeliest target given our new positions, and our nearest player closes him down after the delay on a slider.
- **Find our best shape.** Choose how many players go to the ball and how far they may move, and how close everyone else holds their shape. Simulated annealing then moves our players, 2 m from the thrower (Law 15) and 1.2 m from anyone, to maximise ball back. Scores never go past the best 5% of real throws.

Models:

- **Ball back:** a logit on zone, log delay, pressure (Σ exp(−d²/200) over our outfielders, d = metres from the ball) and open threat.
- **Who gets it:** a conditional logit on log distance, metres forward or back, and space.
- **Flight:** movement during the throw's flight, fitted on real flights.

## Use it

```bash
pip install -e ".[app]"
# data: https://github.com/SkillCorner/opendata (tracking is Git LFS)
throwins-build opendata/data/matches opendata/data/matches --out throwins_cache
throwins-board throwins_cache --out board.html
```

```python
from throwins import load, zone_by_committed, opponent_card, audit
throws, positions = load("throwins_cache")
zone_by_committed(throws)            # rate (n) by zone and players committed
opponent_card(throws, "Sydney FC")   # how they throw, who receives, how they cope when pressed
audit(throws, "Sydney FC")           # throws we defended: players sent, what happened
```

Works on any SkillCorner match folder; no data is stored here. Every formula: [docs/metrics.md](docs/metrics.md). What the attack does after the throw: [docs/attack_progression.md](docs/attack_progression.md).

## Limits

- **Small sample.** 351 clean throws, one league; every rate shows its count. Our first version picked the wrong release frame for about half the throws; fixing it halved the head-count effect, so treat sizes as rough.
- **Association, not cause.**
- **The board is a sketch.** Attackers step 1 m and re-pick their target, but do not re-plan their runs. The best shape is the model's best, not a tested plan.

## References

- Stone, J.A., Smith, A., Barry, A. (2021). The undervalued set piece: analysis of soccer throw-ins during the English Premier League 2018-2019 season. *IJSSC* 16(3).
- SkillCorner open data: https://github.com/SkillCorner/opendata

MIT licence.
