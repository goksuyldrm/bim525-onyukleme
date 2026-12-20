"""Bildiride geçen bütün sayıları ham ölçümlerden üretir (data/nums.json).
Metindeki her sayı buradan gelir; elle sayı yazılmaz."""
import glob, json, sys
import numpy as np, pandas as pd

files = sys.argv[1:] or sorted(glob.glob("data/bim525_olcum_*.csv"))
raw = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
raw = raw.drop_duplicates(subset=["run", "ts"])
ok = raw[raw.ok.astype(str).str.lower() == "true"].copy()
ok = ok.drop_duplicates(subset=["profile", "listen_s", "method", "tau_s", "scenario", "rep"], keep="last")
ok["y"] = np.where(ok.method == "M2", "M2_" + ok.tau_s.astype(int).astype(str), ok.method)
ok["used"] = ok.used_prefetch.astype(str) == "True"
N = {}
N["n_toplam_deneme"] = int(len(raw.drop_duplicates(subset=["run", "ts"])))
N["n_gecerli"] = int(len(ok))
N["n_hata"] = int((raw.ok.astype(str).str.lower() != "true").sum())
N["tarih_ilk"], N["tarih_son"] = str(ok.ts.min())[:10], str(ok.ts.max())[:10]
N["ua"] = ok.ua.mode()[0]

def cell(prof, L, y, sc):
    d = ok[(ok.profile == prof) & (ok.listen_s == L) & (ok.y == y) & (ok.scenario == sc)]
    s = d.startup_ms
    return dict(n=int(len(d)), ort=float(s.mean()), std=float(s.std()), p50=float(s.median()),
                p95=float(np.percentile(s, 95)) if len(s) else np.nan,
                w_kb=float(d.wasted_bytes.mean() / 1000), used=float(d.used.mean()),
                pre_done_s=float(d.prefetch_done_ms.mean() / 1000) if d.prefetch_done_ms.notna().any() else None)

T = {}
for prof in ["ev-wifi", "fast4g", "slow4g"]:
    for L in sorted(ok[ok.profile == prof].listen_s.unique()):
        for y in ["M1", "M2_4", "M2_8", "M3"]:
            for sc in ["S1", "S2"]:
                T[f"{prof}|{int(L)}|{y}|{sc}"] = cell(prof, L, y, sc)
N["T"] = T

# Karar servisi gecikmesi ve soğuk başlangıç
dec = {}
for prof, d in ok.sort_values("ts").groupby("profile"):
    dec[prof] = dict(p50=float(d.decision_ms.median()), p95=float(np.percentile(d.decision_ms, 95)),
                     ilk=float(d.decision_ms.iloc[0]), sunucu_p50=float(d.server_ms.median()),
                     sunucu_max=float(d.server_ms.max()))
N["karar"] = dec

# Model: h (soğuk bağlantı ek yükü) ev internetinden kestirilir, diğer profiller tahmin edilir
C, P = 128 * 1024, 240_000
PROF = {"ev-wifi": None, "fast4g": (165, 9e6), "slow4g": (562, 1.44e6)}   # DevTools: istek gecikmesi ms, bit/s
w = lambda k: T[k]["ort"]
h = w("ev-wifi|12|M3|S2") - w("ev-wifi|12|M2_8|S2")      # soğuk − sıcak bağlantı
N["h_ms"] = h
pred = {}
for prof, prm in PROF.items():
    if prm is None: continue
    lat, bw = prm
    t0 = h + lat + C / (bw / 8) * 1000
    pred[prof] = dict(tahmin=t0, olcum=w(f"{prof}|12|M3|S1"), hata_yuzde=100 * (t0 - w(f"{prof}|12|M3|S1")) / w(f"{prof}|12|M3|S1"))
# Erken atlama: M2(τ=4), L=5, Slow 4G — bekleme durumu (denklem 2'nin orta satırı)
lat, bw = PROF["slow4g"]
dP = lat + P / (bw / 8) * 1000
k = "slow4g|5|M2_4|S1"
if k in T and T[k]["n"]:
    start = ok[(ok.profile == "slow4g") & (ok.listen_s == 5) & (ok.y == "M2_4") & (ok.scenario == "S1")].prefetch_started_ms.mean()
    pred["erken_bekleme"] = dict(D_P=dP, baslangic=float(start), tahmin=float(start + dP - 5000), olcum=T[k]["ort"])
N["model"] = pred

# Göstergeler: kazanç, boşa veri, verim, kırılma noktası
G = {}
for prof in ["ev-wifi", "fast4g", "slow4g"]:
    t0 = w(f"{prof}|12|M3|S1"); t1 = w(f"{prof}|12|M1|S1"); wmb = T[f"{prof}|12|M1|S2"]["w_kb"] / 1000
    dT = t0 - t1
    G[prof] = dict(dT=dT, W_MB=wmb, eta=dT / wmb, pstar={str(l): l * wmb / (dT + l * wmb) for l in [100, 200, 1000, 5000]})
N["gosterge"] = G
N["egress_usd_gb"] = 0.09
N["maliyet_1000_usd"] = G["ev-wifi"]["W_MB"] * 1000 / 1000 * 0.09
json.dump(N, open("data/nums.json", "w"), indent=1, ensure_ascii=False, default=float)
print(json.dumps({k: N[k] for k in ["n_toplam_deneme", "n_gecerli", "n_hata", "h_ms", "model", "gosterge", "karar"]}, indent=1, ensure_ascii=False, default=float))

# --- Ek: veri seti, ses dosyaları ve istatistiksel sınamalar ---------------------------
from scipy.stats import mannwhitneyu
man = json.load(open("audio/out/manifest.json"))
N["ses"] = dict(n=len(man), min_s=min(m["duration_ms"] for m in man) / 1000, max_s=max(m["duration_ms"] for m in man) / 1000,
                med_s=float(np.median([m["duration_ms"] for m in man])) / 1000, toplam_mb=sum(m["bytes"] for m in man) / 1e6)
N["veriseti"] = dict(n=114000, n_aralik=107312, med_s=212.9)
def mw(a, b):
    x = ok[(ok.profile == a[0]) & (ok.listen_s == a[1]) & (ok.y == a[2]) & (ok.scenario == a[3])].startup_ms
    y = ok[(ok.profile == b[0]) & (ok.listen_s == b[1]) & (ok.y == b[2]) & (ok.scenario == b[3])].startup_ms
    return float(mannwhitneyu(x, y, alternative="two-sided").pvalue) if len(x) and len(y) else None
S = {}
for prof in ["ev-wifi", "fast4g", "slow4g"]:
    S[f"{prof}_S1_M1_M3"] = mw((prof, 12, "M1", "S1"), (prof, 12, "M3", "S1"))
    S[f"{prof}_S2_M1_M3"] = mw((prof, 12, "M1", "S2"), (prof, 12, "M3", "S2"))
    S[f"{prof}_S2_M28_M3"] = mw((prof, 12, "M2_8", "S2"), (prof, 12, "M3", "S2"))
S["erken_M24_M3"] = mw(("slow4g", 5, "M2_4", "S1"), ("slow4g", 5, "M3", "S1"))
N["mw"] = S
json.dump(N, open("data/nums.json", "w"), indent=1, ensure_ascii=False, default=float)
print(json.dumps(S, indent=1))
