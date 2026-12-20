"""Şekil 2: Denklem (3)'teki üç durumun zaman çizelgesi (özgün çizim)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.5})
fig, ax = plt.subplots(figsize=(3.4, 1.9), dpi=300)
L = 6.0
rows = [("(a) τ + D_P ≤ L", 1.0, 2.2), ("(b) τ < L < τ + D_P", 4.6, 2.6), ("(c) τ ≥ L", 7.0, None)]
for i, (lab, tau, dp) in enumerate(rows):
    y = 2 - i
    ax.barh(y, L, left=0, height=0.32, color="#e4e2f7", edgecolor="#555", lw=0.5)
    ax.text(0.1, y, "çalan şarkı", va="center", fontsize=5.5)
    ax.text(-0.15, y, lab, va="center", ha="right", fontsize=6)
    if dp:
        ax.barh(y + 0.3, dp, left=tau, height=0.2, color="#ffcf8a", edgecolor="#555", lw=0.5)
        ax.text(tau + dp / 2, y + 0.3, "ön yükleme (P)", va="center", ha="center", fontsize=5)
    end = max(L, tau + dp) if dp else L
    if dp and tau + dp <= L:
        ax.barh(y, 0.15, left=L, height=0.32, color="#2b6cb0"); ax.text(L + 0.3, y, "δ", va="center", fontsize=6)
    elif dp:
        ax.barh(y, tau + dp - L, left=L, height=0.32, color="#c05621", alpha=0.8)
        ax.text(tau + dp + 0.15, y, "bekleme + δ", va="center", fontsize=5.5)
    else:
        ax.barh(y, 1.6, left=L, height=0.32, color="#999")
        ax.text(L + 1.75, y, "T₀ (yeni istek)", va="center", fontsize=5.5)
        ax.plot([tau, tau], [y + 0.18, y + 0.42], color="#555", lw=0.6); ax.text(tau, y + 0.5, "τ", ha="center", fontsize=6)
ax.axvline(L, color="k", lw=0.7, ls="--"); ax.text(L, 2.62, "L: şarkı değişir", ha="center", fontsize=6)
ax.set_xlim(-0.1, 10.5); ax.set_ylim(-0.5, 2.8); ax.set_yticks([]); ax.set_xticks([])
ax.set_xlabel("zaman →", fontsize=6)
for s in ["top", "right", "left"]: ax.spines[s].set_visible(False)
plt.savefig("figures/sekil2_zaman.png", bbox_inches="tight", pad_inches=0.02)
