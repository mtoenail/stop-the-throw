"""Figure 1 for the README: ball back within 7 s by players committed, and by threat left open."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from throwins.stats import load, rate
from throwins.model import throw_table

cache = sys.argv[1] if len(sys.argv) > 1 else "throwins_cache"
t, p = load(cache)
grid = pd.read_csv(f"{cache}/epv_grid.csv", index_col=0).values
d = throw_table(t, p, grid)
d["open_bin"] = pd.qcut(d.open_threat, 3, labels=["least open", "middle", "most open"])
a_ = rate(d, "committed_bin")
b_ = rate(d, "open_bin")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
ORANGE, INK, MUTED = "#e8590c", "#1f2937", "#6b7280"
for a, r, xlab, title in [(ax[0], a_, "our players within 15 m of the throw", "More of us near the ball"),
                          (ax[1], b_, "their threat we leave open (thirds of throws)", "Their dangerous men marked")]:
    x = np.arange(len(r))
    a.bar(x, r.rate.values, width=.6, color=ORANGE)
    for i, (v, k) in enumerate(zip(r.rate.values, r.throws.values)):
        a.text(i, v + .02, f"{v:.2f}", ha="center", color=INK, fontweight="bold")
        a.text(i, .02, f"n={k}", ha="center", color="white", fontsize=9)
    a.set_xticks(x, r.iloc[:, 0].astype(str)); a.set_ylim(0, 1)
    a.set_title(title, loc="left", color=INK, fontsize=12); a.set_xlabel(xlab, color=MUTED)
    for s in ("top", "right"): a.spines[s].set_visible(False)
    a.tick_params(colors=MUTED); a.yaxis.grid(True, color="#e5e7eb"); a.set_axisbelow(True)
ax[0].set_ylabel("ball back within 7 s", color=MUTED)
fig.tight_layout()
fig.savefig("figures/figure1_committed.png", dpi=180)
print(a_, b_)
