"""Şekil 4: Slow 4G'de dinleme süresi L = 12 s ve L = 5 s için S1 başlama süresi."""
import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7})
T = json.load(open("data/nums.json"))["T"]
ys = [("M1", "M1"), ("M2_4", "M2 (τ=4 s)"), ("M2_8", "M2 (τ=8 s)"), ("M3", "M3")]
fig, ax = plt.subplots(figsize=(3.4, 1.8), dpi=300)
x = np.arange(len(ys))
for i, (L, c) in enumerate([(12, "#a8c5e8"), (5, "#2b6cb0")]):
    m = [T[f"slow4g|{L}|{y}|S1"]["ort"] for y, _ in ys]
    e = [T[f"slow4g|{L}|{y}|S1"]["p95"] - T[f"slow4g|{L}|{y}|S1"]["ort"] for y, _ in ys]
    b = ax.bar(x + (i - 0.5) * 0.38, m, 0.36, color=c, label=f"L = {L} s", yerr=[np.zeros(4), e], capsize=1.5, error_kw=dict(lw=0.5))
    for xx, v, ee in zip(x + (i - 0.5) * 0.38, m, e):
        ax.text(xx, v + ee + 45, f"{v:.0f}", ha="center", fontsize=5.5)
ax.set_xticks(x, [n for _, n in ys]); ax.set_ylabel("S1 başlama süresi (ms)")
ax.set_ylim(0, 2150); ax.grid(axis="y", lw=0.3, alpha=0.6); ax.legend(fontsize=6, frameon=False, loc="upper left")
plt.tight_layout(); plt.savefig("figures/sekil4_erken.png", bbox_inches="tight")
