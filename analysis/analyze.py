"""Ham ölçümlerden tabloları, şekilleri ve model çıktılarını üretir.

Kullanım: python3 analysis/analyze.py data/bim525_olcum_*.csv
Çıktılar: data/ozet_*.csv, figures/sekil*.png, data/model.json
"""
import json, sys, glob
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "axes.linewidth": 0.6})
PROF = {"ev-wifi": "Ev interneti", "fast4g": "Fast 4G", "slow4g": "Slow 4G"}
PORDER = [p for p in PROF]
EGRESS_USD_PER_GB = 0.09          # AWS S3 fiyat sayfasındaki Avrupa örneği (ilk 100 GB/ay ücretsiz)

files = sys.argv[1:] or glob.glob("data/bim525_olcum_*.csv")
df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
df = df[df["ok"].astype(str).str.lower() == "true"].copy()
df = df.drop_duplicates(subset=["profile", "listen_s", "method", "tau_s", "scenario", "rep"], keep="last")
df["yontem"] = np.where(df.method == "M2", "M2 (τ=" + df.tau_s.astype(int).astype(str) + " s)", df.method)
YORDER = ["M1", "M2 (τ=4 s)", "M2 (τ=8 s)", "M3"]
df["waste_mb"] = df.wasted_bytes / 1e6
print("Geçerli deneme:", len(df), "| profil/dinleme:", df.groupby(["profile", "listen_s"]).size().to_dict())

def p(q): return lambda s: np.percentile(s, q)

# --- Tablo: başlama süresi ve boşa inen veri -------------------------------------------
g = df.groupby(["listen_s", "profile", "scenario", "yontem"])
tab = g.agg(n=("startup_ms", "size"), ort=("startup_ms", "mean"), std=("startup_ms", "std"),
            p50=("startup_ms", "median"), p95=("startup_ms", p(95)),
            bosa_mb=("waste_mb", "mean"), onyukleme_kullanildi=("used_prefetch", lambda s: (s.astype(str) == "True").mean()))
tab = tab.round(1).reset_index()
tab.to_csv("data/ozet_baslama.csv", index=False)
print(tab.to_string())

# --- Karar servisi gecikmesi ve soğuk başlangıç ------------------------------------------
dec = df.groupby("profile").decision_ms.describe(percentiles=[.5, .95]).round(1)
dec.to_csv("data/ozet_karar.csv")
print(dec)
df = df.sort_values("ts")
first = df.groupby("profile").head(1)[["profile", "decision_ms"]]
print("Her profilin ilk karar çağrısı (olası soğuk başlangıç):", first.to_dict("records"))

# --- Model: göstergeler ve kırılma noktası p* --------------------------------------------
L = int(df.listen_s.max())
base = df[df.listen_s == L]
model = {}
for prof in PORDER:
    d = base[base.profile == prof]
    if d.empty: continue
    t0 = d[(d.yontem == "M3") & (d.scenario == "S1")].startup_ms.mean()
    rows = {}
    for y in YORDER[:-1]:
        t1 = d[(d.yontem == y) & (d.scenario == "S1")].startup_ms.mean()
        t2 = d[(d.yontem == y) & (d.scenario == "S2")].startup_ms.mean()
        t3 = d[(d.yontem == "M3") & (d.scenario == "S2")].startup_ms.mean()
        w = d[(d.yontem == y) & (d.scenario == "S2")].waste_mb.mean()
        dT = t0 - t1                                   # S1'de kazanılan süre (ms)
        pen = t2 - t3                                  # S2'de ön yüklemenin getirdiği ek süre (ms)
        eta = dT / w if w > 0 else np.nan              # boşa giden MB başına kazanılan ms
        rows[y] = dict(T_M3_S1=t0, T_S1=t1, dT_ms=dT, ek_S2_ms=pen, W_MB=w, eta_ms_per_MB=eta)
    model[prof] = dict(T0=t0, yontemler=rows)
json.dump(model, open("data/model.json", "w"), indent=1, default=float)

def pstar(dT, w, lam):  # p*·dT = λ·(1−p*)·W  →  p* = λW / (dT + λW)
    return lam * w / (dT + lam * w)

# --- Şekil 2: başlama süresi (S1 ve S2), profil × yöntem ---------------------------------
colors = {"M1": "#2b6cb0", "M2 (τ=4 s)": "#6b9bd1", "M2 (τ=8 s)": "#a8c5e8", "M3": "#b0b0b0"}
fig, axes = plt.subplots(2, 1, figsize=(3.4, 3.7), dpi=300)
for ax, sc, ttl in zip(axes, ["S1", "S2"], ["(a) S1: sıradaki şarkıya geçiş", "(b) S2: listeden başka şarkı"]):
    x = np.arange(len([q for q in PORDER if q in base.profile.unique()]))
    profs = [q for q in PORDER if q in base.profile.unique()]
    for i, y in enumerate(YORDER):
        m = [base[(base.profile == q) & (base.scenario == sc) & (base.yontem == y)].startup_ms for q in profs]
        mean = [s.mean() for s in m]; p95 = [np.percentile(s, 95) - s.mean() if len(s) else 0 for s in m]
        ax.bar(x + (i - 1.5) * 0.2, mean, 0.19, yerr=[np.zeros(len(p95)), p95], capsize=1.5,
               color=colors[y], label=y, error_kw=dict(lw=0.5))
    ax.set_xticks(x, [PROF[q] for q in profs]); ax.set_title(ttl, fontsize=7.5)
    ax.set_ylabel("Başlama süresi (ms)"); ax.grid(axis="y", lw=0.3, alpha=0.6)
axes[0].legend(fontsize=6, frameon=False, ncol=2)
plt.tight_layout(); plt.savefig("figures/sekil3_baslama.png", bbox_inches="tight")

# --- Şekil 3: karışık dinleme, p'ye göre beklenen başlama süresi ve boşa veri -----------
profs = [q for q in PORDER if q in model]
fig, axes = plt.subplots(2, 1, figsize=(3.4, 3.7), dpi=300)
pp = np.linspace(0, 1, 101)
for q, ls in zip(profs, ["-", "--", ":"]):
    d = base[base.profile == q]
    T = lambda y, s: d[(d.yontem == y) & (d.scenario == s)].startup_ms.mean()
    for y, c in [("M1", "#2b6cb0"), ("M3", "#888")]:
        axes[0].plot(pp, pp * T(y, "S1") + (1 - pp) * T(y, "S2"), ls=ls, color=c, lw=0.9,
                     label=f"{y} – {PROF[q]}")
axes[0].set_xlabel("Sıradaki şarkıya geçme olasılığı p"); axes[0].set_ylabel("Beklenen başlama süresi (ms)")
axes[0].set_title("(a) Beklenen başlama süresi", fontsize=7.5)
lams = np.logspace(1, 4, 200)
for q, ls in zip(profs, ["-", "--", ":"]):
    r = model[q]["yontemler"]["M1"]
    axes[1].plot(lams, [pstar(r["dT_ms"], r["W_MB"], l) for l in lams], ls=ls, color="#2b6cb0", lw=0.9, label=PROF[q])
axes[1].set_xscale("log"); axes[1].set_xlabel("λ: boşa giden 1 MB'ın karşılığı (ms)"); axes[1].set_ylabel("Kırılma noktası p*")
axes[1].set_title("(b) Kırılma noktası (M1 ↔ M3)", fontsize=7.5)
for a in axes: a.grid(lw=0.3, alpha=0.6, which="both")
axes[0].legend(fontsize=5.2, frameon=False, ncol=2, loc="center right", bbox_to_anchor=(1.0, 0.62)); axes[1].legend(fontsize=5.5, frameon=False)
plt.tight_layout(); plt.savefig("figures/sekil5_karisik.png", bbox_inches="tight")

# --- Erken atlama turu (varsa) ----------------------------------------------------------
early = df[df.listen_s < L]
if not early.empty:
    e = early.groupby(["listen_s", "profile", "scenario", "yontem"]).agg(
        ort=("startup_ms", "mean"), p95=("startup_ms", p(95)), bosa_mb=("waste_mb", "mean"),
        kullanildi=("used_prefetch", lambda s: (s.astype(str) == "True").mean())).round(2)
    e.to_csv("data/ozet_erken.csv"); print(e)

# Maliyet: 1000 geçiş başına boşa egress ($)
for q in profs:
    w = model[q]["yontemler"]["M1"]["W_MB"]
    print(f"{q}: S2'de geçiş başına boşa {w:.3f} MB → 1000 geçişte {w*1000/1024:.3f} GB ≈ ${w*1000/1024*EGRESS_USD_PER_GB:.4f}")
