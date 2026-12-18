"""Figure 1 for the README: ball back within 7 s, and where the throw goes, by our players within 15 m."""
import sys
import matplotlib.pyplot as plt
import numpy as np
from throwins.stats import load, rate, BIN_NAMES

cache = sys.argv[1] if len(sys.argv) > 1 else "throwins_cache"
t, _ = load(cache)
r = rate(t, "committed_bin")
d = t[t.length > 0]
back = d.groupby("committed_bin", observed=True).forward.apply(lambda f: (f < 0).mean())
n_back = d.groupby("committed_bin", observed=True).size()

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
ORANGE, BLUE, INK, MUTED = "#e8590c", "#2563eb", "#1f2937", "#6b7280"
x = np.arange(len(BIN_NAMES))
for a, vals, n, col, title in [(ax[0], r.rate.values, r.throws.values, ORANGE, "We win the ball back within 7 s"),
                               (ax[1], back.values, n_back.values, BLUE, "They throw it backwards")]:
    a.bar(x, vals, width=.6, color=col)
    for i, (v, k) in enumerate(zip(vals, n)):
        a.text(i, v + .02, f"{v:.2f}", ha="center", color=INK, fontweight="bold")
        a.text(i, .02, f"n={k}", ha="center", color="white", fontsize=9)
    a.set_xticks(x, BIN_NAMES); a.set_ylim(0, 1); a.set_title(title, loc="left", color=INK, fontsize=12)
    a.set_xlabel("our players within 15 m of the throw", color=MUTED)
    for s in ("top", "right"): a.spines[s].set_visible(False)
    a.tick_params(colors=MUTED); a.yaxis.grid(True, color="#e5e7eb"); a.set_axisbelow(True)
fig.tight_layout()
fig.savefig("figures/figure1_committed.png", dpi=180)
print(r, back.round(2), n_back)
