"""Ek istatistikler: ortanca için bootstrap %95 güven aralığı, Cliff δ etki büyüklüğü,
Holm düzeltmeli Mann–Whitney p değerleri ve başlama süresi ECDF şekli.

Kullanım: python3 analysis/stats_extra.py data/bim525_olcum_*.csv
Çıktılar: data/ek_istatistik.json, data/ozet_ga.csv, figures/sekil6_ecdf.png
"""
import json, sys, glob
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "axes.linewidth": 0.6})
B = 10_000
rng = np.random.default_rng(42)

files = sys.argv[1:] or glob.glob("data/bim525_olcum_*.csv")
raw = pd.concat([pd.read_csv(f) for f in files], ignore_index=True).drop_duplicates(subset=["run", "ts"])
ok = raw[raw.ok.astype(str).str.lower() == "true"].copy()
ok = ok.drop_duplicates(subset=["profile", "listen_s", "method", "tau_s", "scenario", "rep"], keep="last")
ok["y"] = np.where(ok.method == "M2", "M2_" + ok.tau_s.astype(int).astype(str), ok.method)

def cell(prof, L, y, sc):
    return ok[(ok.profile == prof) & (ok.listen_s == L) & (ok.y == y) & (ok.scenario == sc)].startup_ms.to_numpy()

def boot_ci(x):
    idx = rng.integers(0, len(x), size=(B, len(x)))
    med = np.median(x[idx], axis=1)
    return float(np.percentile(med, 2.5)), float(np.percentile(med, 97.5))

def cliff(x, y):
    d = np.sign(x[:, None] - y[None, :])
    return float(d.mean())

# --- Her hücre: ortanca ve %95 GA -----------------------------------------------------------
rows = []
for (prof, L, y, sc), g in ok.groupby(["profile", "listen_s", "y", "scenario"]):
    x = g.startup_ms.to_numpy()
    lo, hi = boot_ci(x)
    rows.append(dict(profile=prof, listen_s=L, yontem=y, scenario=sc, n=len(x),
                     ortanca=float(np.median(x)), ga_alt=lo, ga_ust=hi))
ga = pd.DataFrame(rows)
ga.round(1).to_csv("data/ozet_ga.csv", index=False)

# --- Karşılaştırmalar: Mann–Whitney, Cliff δ, Holm --------------------------------------------
C = {}
for prof in ["ev-wifi", "fast4g", "slow4g"]:
    C[f"{prof}_S1_M1_M3"] = ((prof, 12, "M1", "S1"), (prof, 12, "M3", "S1"))
    C[f"{prof}_S2_M1_M3"] = ((prof, 12, "M1", "S2"), (prof, 12, "M3", "S2"))
    C[f"{prof}_S2_M28_M3"] = ((prof, 12, "M2_8", "S2"), (prof, 12, "M3", "S2"))
C["erken_M24_M3"] = (("slow4g", 5, "M2_4", "S1"), ("slow4g", 5, "M3", "S1"))

res = {}
for k, (a, b) in C.items():
    x, y = cell(*a), cell(*b)
    res[k] = dict(p=float(mannwhitneyu(x, y, alternative="two-sided").pvalue), delta=cliff(x, y),
                  nx=len(x), ny=len(y))
# Holm–Bonferroni (adım adım küçülen)
keys = sorted(res, key=lambda k: res[k]["p"])
m, prev = len(keys), 0.0
for i, k in enumerate(keys):
    adj = min(1.0, max(prev, (m - i) * res[k]["p"]))
    res[k]["p_holm"] = adj
    prev = adj

out = dict(B=B, tohum=42, karsilastirma=res,
           ga={f"{r.profile}|{r.listen_s}|{r.yontem}|{r.scenario}": [r.ortanca, r.ga_alt, r.ga_ust] for r in ga.itertuples()})
json.dump(out, open("data/ek_istatistik.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1))

# --- Şekil: başlama süresi ECDF (L = 12 s) ----------------------------------------------------
PROF = {"ev-wifi": "Ev interneti", "fast4g": "Fast 4G", "slow4g": "Slow 4G"}
STY = {"M1": ("#2b6cb0", "-"), "M2_8": ("#6b9bd1", "--"), "M3": ("#707070", ":")}
LAB = {"M1": "M1", "M2_8": "M2 (τ=8 s)", "M3": "M3"}
fig, axes = plt.subplots(2, 3, figsize=(3.4, 2.6), dpi=300, sharey=True)
for r, sc in enumerate(["S1", "S2"]):
    for c, prof in enumerate(PROF):
        ax = axes[r, c]
        for y, (col, ls) in STY.items():
            x = np.sort(cell(prof, 12, y, sc))
            if not len(x): continue
            ax.step(np.maximum(x, 1), np.arange(1, len(x) + 1) / len(x), where="post",
                    color=col, ls=ls, lw=0.9, label=LAB[y])
        ax.set_xscale("log"); ax.set_xlim(2, 4000)
        ax.grid(alpha=0.3, lw=0.4)
        ax.tick_params(labelsize=5.5, length=2)
        if r == 0: ax.set_title(PROF[prof], fontsize=6.5)
        if c == 0: ax.set_ylabel(f"{sc}: ECDF", fontsize=6)
        if r == 1: ax.set_xlabel("Başlama süresi (ms)", fontsize=5.5)
axes[0, 0].legend(fontsize=5, loc="lower right", frameon=False, handlelength=1.6)
fig.tight_layout(pad=0.3, w_pad=0.3, h_pad=0.4)
fig.savefig("figures/sekil6_ecdf.png")
