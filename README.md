# throwins: how many players to send at a throw-in

**Jeff Reuben and Brian Lawrence.** PySport x SkillCorner Analytics Cup 2.0, football. Video: *link to add*

A defending coach has to decide, 20 to 40 times a game, how many players to send at a throw-in. Stone, Smith and Barry (2021) studied every Premier League throw-in from 2018-19. They found that backward throws are kept far more often than forward ones, and suggested pressing high to take away the short throw. With event data they could not test it, because event data does not record where the defenders stand. Freeze-frames often miss part of the box (Greenhalgh and Anghel, Hudl 2025). SkillCorner tracking shows all 22 players at the moment of the throw, so we can count them.

## Method

1. **Throw.** The first player possession after `game_interruption_before` = `throw_in_for` or `throw_in_against`. Release is the last frame, between the ball going out and the first touch, where the ball is within 2 m of the touchline. Every throw is turned so the throwing team attacks left to right.
2. **Players.** "Committed" means defenders within 15 m of the ball at release. We also measure each attacker's space (distance to the nearest defender) and movement before and during the flight.
3. **Outcome.** Ball won back: the throw is cut out, or the defending team has the next possession within 7 s of the first touch.
4. **Camera.** About a quarter of releases happen during broadcast replays. We keep throws where at least half the players are on camera: **501 of 818 throws, 20 matches.**

## Results

![Ball won back and throw direction by players committed](figures/figure1_committed.png)

- **Send five and you win it back nearly two times in three.** With 0 to 2 of our players within 15 m, we won the ball back after 0.22 of throws. With 3 to 4 it was 0.31, and with 5 or more it was **0.63**.
- **It is not where the throw is or how long it takes.** In a logit controlling for zone and log delay, with errors clustered by match, each extra player adds 0.54 log-odds (p < 0.001). The thrower's own team-mates nearby make no difference (p = 0.31).
- **It holds on unseen matches.** Testing with 5 folds by match, AUC rises from 0.62 to 0.71 (match bootstrap 90% interval for the gain: 0.05 to 0.14). Same direction in 19 of 20 matches, and for quick and slow throws.
- **Why: it takes the backward throw away.** With 0 to 2 committed, 0.83 of throws go backwards. With 5 or more, only 0.14 do, and the median throw drops from 12 m to 7 m. The thrower is forced into the short forward throw, the kind Stone et al. found is lost most often.
- **The exception is near your own goal.** There, throws often go long into the box, and sending players does not help (0.52 with 0 to 2 committed, 0.38 with 5+).
- **No cost found.** The throwing team had a shot within the window after 0.013 of throws when we sent 5+, against 0.016 when we sent 0 to 2.

**The throw is decided before it is taken.** Once you know who received it, his space at release predicts the outcome better than the head count (AUC 0.76 v 0.71). But the receiver is hard to call in advance: our choice model picks the right man only 0.46 of the time. Our nearest player starts moving at once (about 0.0 s delay, 2.75 m/s), and space at first touch adds nothing beyond the positions at release. So the usable rule is bodies around the ball, set before the throw.

## The board

![The throw-in board: drag our players and see the chance change](figures/figure2_board.png)

`throwins-board` writes one HTML page from your copy of the data:

- **Pick a real throw**, filtered by their team.
- **Drag our players.** The ball-back chance, our players within 15 m and the thrower's likely targets update live. Line width shows how likely each target is.
- **Play the throw.** The ball goes to the likeliest receiver. Attackers keep their real runs, and our nearest player closes him down after the delay set on a slider.
- **See what really happened** at first touch.

The board runs on three models:

- **Ball back:** a logit on zone, log delay and pressure. Pressure is Σ exp(−d²/200) over our outfield players, d in metres from the ball: a smooth "within 15 m", so the number moves as you drag.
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

Works on any SkillCorner match folder. No data is stored here; keep the board file local.

## Limits

- **Small sample.** 501 throws, one league; every rate shows its count.
- **Association, not proof of cause.** Teams that send more players may be better in other ways. The held-out test and the 19-of-20 consistency make the link hard to dismiss, but do not prove it.
- **The board is a sketch.** Attackers keep their real runs and do not re-plan around a moved defender.

## References

- Stone, J.A., Smith, A., Barry, A. (2021). The undervalued set piece: analysis of soccer throw-ins during the English Premier League 2018-2019 season. *IJSSC* 16(3).
- Greenhalgh, S., Anghel, D. (2025). Defending the Long Throw: a dual model framework for minimising defensive risk. Hudl Performance Insights.
- SkillCorner open data: https://github.com/SkillCorner/opendata

MIT licence.
