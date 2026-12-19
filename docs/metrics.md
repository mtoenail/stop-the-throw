# How the numbers are calculated

All numbers come from 351 clean throw-ins in the 20 SkillCorner A-League 2024/25 open-data matches. Probabilities are shown as decimals (0.43 = 43%). Coefficients are the fitted values printed by `throwins.model.fit_all`, and `throwins-board` writes them to the page.

## 1. The throw

| Term | Definition |
|---|---|
| Throw-in | The first `player_possession` after `game_interruption_before` = `throw_in_for` / `throw_in_against`. Thrower team = the possession's team if "for", otherwise the other team. |
| Release frame | The last tracking frame between the ball going out and the first touch where (a) the ball is within 2 m of the touchline and (b) the player nearest the ball, within 2 m, is from the throwing team. Throws with no such frame are dropped. |
| Frame of reference | Every throw is turned so the throwing team attacks towards +x and the throw is on the y = +34 touchline. Pitch is 105 × 68 m, centre (0, 0). |
| Clean throw | At least half the players are detected by the camera at release, and the first touch is 0.2–4 s after release. 351 of 712 throws. |
| Location | Pitch location of the throw from the thrower's side, as in Stone et al. (2021, Figure 1, adapted there from Siegle & Lames and McKinley): **defensive 18-yard** (level with his own box, x < −36), **rest of defensive half** (−36 to 0), **rest of attacking half** (0 to 36), **attacking 18-yard** (x > 36). The board shows them from the defending side ("our attacking 18-yard" = the thrower's defensive 18-yard). |
| Direction | Angle of the throw (release to first touch) to the touchline, measured from the direction of play: **forwards** 0–60°, **lateral** 60–120°, **backwards** 120–180°. Angle = arccos(forward metres / length). |
| Length | Release to first touch: **short** under 10 yards (9.1 m), **medium** 10–20 yards (9.1–18.3 m), **long** 20+ yards. |
| Delay | Seconds from the ball going out to release. |

## 2. Ball back (the outcome)

**Ball back = 1** if the defending team cuts out the throw, or has the next player possession within **7 s** of the first touch. Otherwise 0. League rate: **0.39**.

## 3. What the defence controls

**Committed:** our players within 15 m of the throw at release. It is used for the counts in the README.

**Pressure** is a smooth version of "committed", so the board's number moves as you drag a player:

$$\text{pressure} = \sum_{i \in \text{our outfielders}} \exp\!\left(-\frac{d_i^2}{2 \cdot 10^2}\right)$$

Here $d_i$ is the distance in metres from player $i$ to the throw spot. A player on the ball adds 1, a player 10 m away adds 0.61, and a player 20 m away adds 0.14.

**Open threat** is the share of their attacking value that we leave unmarked:

1. Every attacker $j$ (outfield, not the thrower) may step up to **1 m** in 12 directions, or stay where he is, to get free.
2. At each spot $c$, his value is $\text{EPV}(c) \times \left(1 - e^{-s_c^2 / (2 \cdot 3^2)}\right)$. $\text{EPV}(c)$ is the mean SkillCorner `possession_epv_for_start` in that pitch area: 21 bins along the pitch × 7 bins across, with |y| folded. $s_c$ is the distance to our nearest outfield player. With a defender on top of him (s = 0) the second factor is 0, at 3 m it is 0.39, and at 6 m it is 0.86.
3. The attacker takes his best spot, and

$$\text{open threat} = \frac{\sum_j \max_c \left[\text{EPV}(c)\left(1 - e^{-s_c^2/18}\right)\right]}{\sum_j \text{EPV}(x_j)}$$

The result runs from 0 (everyone marked) to about 1 (everyone free). In real throws the middle half runs from 0.65 to 0.78. A 1 m step predicted best on unseen matches. With 0 m the held-out AUC was 0.700, with 1 m 0.707, with 2 m 0.697 and with 3 m 0.679. (This check, and the first three tests in section 8, were run with an earlier six-band split of the pitch; the location change moved the main AUC by under 0.005.)

## 4. The ball-back model

A logistic regression with errors clustered by match:

$$P(\text{ball back}) = \frac{1}{1 + e^{-u}}, \qquad u = \beta_0 + \beta_{\text{location}} + \beta_d \ln(1 + \text{delay}) + \beta_p\,\text{pressure} + \beta_o\,\text{open threat}$$

| Term | Coefficient | p |
|---|---|---|
| constant (defensive 18-yard) | 4.036 | 0.010 |
| rest of defensive half | −1.774 | 0.02 |
| rest of attacking half | −2.236 | 0.003 |
| attacking 18-yard | −2.137 | 0.005 |
| ln(1 + delay) | 0.063 | 0.77 |
| pressure | **0.689** | < 0.001 |
| open threat | **−6.287** | < 0.001 |

**How to read it.** One more player close to the ball (+1 pressure) multiplies the odds of winning it back by e^0.689 ≈ 2.0. Cutting open threat by 0.1 multiplies them by e^0.629 ≈ 1.9.

**Checked on matches the model has not seen** (5 folds by match, 10 shuffles):

| Model | AUC |
|---|---|
| location + delay | 0.612 |
| + committed | 0.650 |
| + pressure | 0.654 |
| + pressure + open threat | **0.702** |

Match bootstrap, 90% interval: the full model beats location + delay by 0.04 to 0.12, and open threat adds 0.02 to 0.08 over pressure alone. Won-back throws had less open threat in 18 of 20 matches.

## 5. Who they throw to

A conditional logit over the thrower's outfield team-mates (about 9 options per throw):

$$P(j) = \frac{e^{v_j}}{\sum_k e^{v_k}}, \qquad v_j = -2.474 \ln(\max(d_j, 1)) + 0.048\,\text{fwd}_j + 0.002\,\text{back}_j + 0.262\,\min(s_j, 10)$$

- $d_j$ is his distance to the throw.
- $\text{fwd}_j$ and $\text{back}_j$ are the metres he stands ahead of or behind the throw.
- $s_j$ is his distance to our nearest outfield player.

Every extra metre of space multiplies his chance by e^0.262 ≈ 1.3. On unseen matches the top pick is right 0.43 of the time, against 0.36 without the space term.

## 6. The throw in flight ("Play our version")

- **Ball:** goes to the most likely receiver, taking the real flight time of that throw.
- **Attackers:** each one keeps 0.73 × his speed over the last 2 s. The receiver also drifts 0.36 m/s away from his nearest defender.
- **Our nearest player to the receiver:** reacts after the delay on the slider (measured: 0.0 s), runs at 2.5 m/s and stops 1 m short.

These were fitted on 287 real flights. The marker's predicted spot at first touch is off by 2.2 m on average, against 3.4 m if he stood still.

## 7. "Find best shape" (the optimiser), planned against the attackers' reaction

**The attackers' reaction.** Once our shape is set, every attacker $j$ (outfield, not the thrower) may reposition up to $R$ m from where he really stood. He moves to the spot $c$ on 3 rings (0, R/2, R) × 16 directions that maximises his own open value:

$$c_j^* = \arg\max_{\lVert c - x_j \rVert \le R} \; \text{EPV}(c)\left(1 - e^{-s_c^2/18}\right)$$

$R$ defaults to **3 m**, the 75th percentile of how far real attackers move in the 2 s before release (median 2.0 m, 90th percentile 4.6 m).

**Objective:** maximise $P(\text{ball back})$ from section 4, evaluated **after** the attackers react (max over our shape of the score at their best response).

**Moves (simulated annealing):**
- 3 restarts of 2,500 steps.
- Each step moves one of our outfielders by a random amount, starting at about 6 m and shrinking to 1 m.
- The temperature starts at 0.03 and is multiplied by 0.998 each step.

**Limits:**
- The *N* players nearest the ball (slider, default 3) may move up to *M* m from where they really stood (default 12 m).
- Everyone else holds shape within *H* m (default 4 m). The goalkeeper does not move.
- Everyone stays 2 m from the throw (Law 15) and 1.2 m from any other player, on the pitch.
- **Structure (graph).** Our players are nodes. Within each line (back, midfield, attack, by the role played that match), neighbours across the pitch are linked by edges. For everyone except the players going to the ball: nobody swaps places within his line; each edge may stretch or shrink by at most *E* m (slider "Max. change in team-line spacing", default 4 m); and the average depth of the lines keeps its order (the back line never ends up ahead of midfield). A move that breaks any of these is rejected.

**Honesty caps:**
- Pressure is capped at 3.74 and open threat floored at 0.556. These are the 95th and 5th percentiles of real throws, so the board never claims a shape better than the best 5% of throws we have seen. Without the caps the optimiser reported 0.93.
- On 51 test throws (every 7th), averages after the attackers react: 0.19 for our real shape. A shape planned with attackers standing still claims 0.74 but falls to **0.35** once they react. The reaction-aware shape holds **0.48**, better than the naive shape in 51 of 51.
- **This reaction is a worst case, not a forecast.** We checked it against real movement: in the 2 s before release, real attackers' direction is no closer to $c_j^*$ than chance (mean cosine −0.07, 0.22 within 45° v 0.25 for random). Read the reaction-aware score as a floor.

**What the board shows:**

| Metric | Meaning |
|---|---|
| Probability of regaining possession within 7 s | Section 4, for the players as they stand on the pitch now (press "Simulate attacker reaction" to move the attackers); "Actual positions" is the real shape |
| No. of defending players within 15 m | Committed count |
| Unmarked attacking threat (EPV share) | Open threat, section 3 |
| Mean change in team-line spacing | Mean change in edge length over all our lines (players going to the ball included) v where we really stood |
| Defensive line to midfield line, midfield line to forward line | Gap in metres between the average x of our players in each line, grouped by the role played that match. It is shown as it was and after your changes, and is not part of the objective. |
| Predicted throw target (probability) | Section 5 |
| Receiver to nearest defender at first touch | Distance when the simulated ball arrives |
| Actual outcome | From SkillCorner events: **Intercepted** = the defending team makes the first touch; **Regained after x s** = the defending team has the next player possession within 7 s of the first touch; **Kept by attack** = neither. Same as ball back, section 2. |

## 8. What we tested and left out

| Idea | Result |
|---|---|
| Weight open men by how likely they are to get the throw, not by EPV | No gain (AUC 0.707 v 0.708) |
| Value they reach if they keep it, as a cost in the objective | Marking does not change it (held-out R² 0.305 v 0.306) |
| Attackers stepping 2–3 m | Predicted worse (section 3) |
| Six pitch bands instead of Stone's four locations | No better on unseen matches (section 9) |
| Pressing paying more in the thrower's defensive half (pressure × half) | Points that way (5+ committed: 0.84 there v 0.42 in his attacking half) but the interaction is not significant (p = 0.16) and it predicts worse on unseen matches (AUC 0.696 v 0.702) |

## 9. Checks against Stone et al. (2021)

Stone, Smith and Barry analysed 16,154 Premier League throw-ins (2018/19, StatsBomb event data). We use their terms (Table 2, Figure 1) and checked our data and results against theirs.

**Our throw detection matches theirs.** Same definitions as their Table 2 (first contact won = the throwing team touches it first; kept = still theirs 7 s later, among throws where they won first contact):

| | Throws | First contact won: ours | Stone (EPL) | Kept 7 s if first contact won: ours | Stone (EPL) |
|---|---|---|---|---|---|
| Forwards | 131 | 0.67 | 0.68 | 0.51 | 0.48 |
| Lateral | 94 | 0.89 | 0.89 | 0.69 | 0.64 |
| Backwards | 126 | 0.99 | 1.00 | 0.90 | 0.84 |
| Short | 151 | 0.92 | 0.97 | 0.63 | 0.63 |
| Medium | 131 | 0.82 | 0.89 | 0.77 | 0.64 |
| Long | 69 | 0.72 | 0.70 | 0.88 | 0.71 |
| All | 351 | 0.85 | 0.83 | 0.72 | 0.66 |

**Four locations v six bands.** Same model (location, log delay, pressure, open threat), 5 folds by match, 20 shuffles:

| Pitch split | Held-out AUC | Held-out log loss | AIC | BIC |
|---|---|---|---|---|
| Six bands (old) | 0.704 | 0.6121 | 425.5 | 460.3 |
| Stone's four locations | 0.702 | 0.6123 | **424.9** | **451.9** |
| Two halves | 0.687 | 0.6123 | 428.8 | 448.1 |
| None | 0.684 | 0.6181 | 433.1 | 448.5 |

The six bands and the four locations predict equally well: the AUC gap is 0.002, and the four locations do better in 6 of the 20 shuffles. The four locations use two fewer parameters and have the better AIC and BIC, and they are the published standard. So we use the four locations.

**Two stages, as in Table 2.** We split ball back into (1) cutting out the throw (first contact, 0.15 of throws) and (2) winning it back within 7 s once they have it (0.28 of the rest). Each was fitted as a logit with location and log delay, errors clustered by match.

| | Cut out: coefficient (p) | Won back after their first touch: coefficient (p) |
|---|---|---|
| Committed | +0.25 (0.17) | **+0.41 (0.005)** |
| Open threat | **−5.92 (0.006)** | **−5.68 (< 0.001)** |

Crowding the ball works after the first touch. Marking the dangerous men also stops the throw being completed.

**Their 7 s window.** Stone counts 7 s from the throw; we count from the first touch. With their window, 0.36 of throws are won back (ours: 0.39). The results hold and get slightly stronger: committed +0.39 (p = 0.002), open threat −6.6 (p < 0.001), both in one model with location and log delay.

**Their explanation, tested.** Stone et al. suggested a high press works by taking away the backward and lateral throw. Tracking lets us test it:

- More committed players means fewer backward throws: in a multinomial logit, backwards v forwards gives −0.85 per player (p < 0.001), while lateral v forwards gives −0.13 (p = 0.29).
- Adding throw direction to the ball-back logit shrinks the head-count effect from +0.36 (p = 0.01) to +0.10 (p = 0.52). Crowding works through the direction it forces.
- Open threat keeps most of its effect: −6.3 becomes −4.7 (p < 0.001). Marking works beyond the direction of the throw.
- One difference: Stone suggested forcing the **long** forward throw. In our data crowding forces **short** throws (0.28 of throws with 0–2 committed, 0.64 with 5+). Forward-medium throws are the ones lost most (0.80), then forward-long (0.67), then forward-short (0.53).

*Direction is measured after the throw, so this is how the effect works, not a separate cause.*
