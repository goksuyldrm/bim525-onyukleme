"""Şekil 1: Deney mimarisi (özgün çizim)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8})
fig, ax = plt.subplots(figsize=(3.5, 2.35), dpi=300)
ax.set_xlim(0, 12); ax.set_ylim(0, 7); ax.axis("off")

def box(x, y, w, h, title, lines, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.25",
                                fc=fc, ec="#333", lw=0.8))
    ax.text(x + w / 2, y + h - 0.38, title, ha="center", va="top", fontsize=7.5, weight="bold")
    ax.text(x + w / 2, y + h - 1.0, "\n".join(lines), ha="center", va="top", fontsize=5.5, linespacing=1.3)

# AWS bölgesi
ax.add_patch(FancyBboxPatch((6.6, 0.25), 5.3, 6.5, boxstyle="round,pad=0.02,rounding_size=0.3",
                            fc="#f3f6fb", ec="#7a8fb0", lw=0.8, ls="--"))
ax.text(9.25, 6.55, "AWS eu-north-1 (Stockholm)", ha="center", va="top", fontsize=5.8, color="#3a4f70")
box(6.95, 3.55, 4.6, 2.6, "Karar servisi", ["AWS Lambda (Node.js 22)", "Function URL", "M1 / M2(τ) / M3 / M4"], "#ffe9c7")
box(6.95, 0.55, 4.6, 2.6, "Nesne deposu", ["Amazon S3", "20 MP3 (192 kbps CBR)", "HTTP Range → 206"], "#d9f0e3")
box(0.1, 1.6, 3.2, 3.6, "İstemci", ["Chrome", "MSE oynatıcı", "DevTools ağ", "profili", "ölçüm: başlama", "süresi, boşa bayt"], "#e4e2f7")

def arrow(p, q, label, dy=0.0, c="#333"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, lw=0.8, color=c))
    ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + dy, label, ha="center", va="center", fontsize=5.6,
            bbox=dict(fc="white", ec="none", pad=0.4))

arrow((3.3, 4.6), (6.95, 5.2), "① karar isteği", 0.38)
arrow((6.95, 4.2), (3.3, 3.9), "② eylem, τ, adres", -0.38)
arrow((3.3, 2.7), (6.95, 2.3), "③ Range: bytes=0–P", 0.38)
arrow((6.95, 1.3), (3.3, 2.0), "④ ilk bölüm / kalan", -0.4)
plt.savefig("/home/claude/repo/figures/sekil1_mimari.png", bbox_inches="tight", pad_inches=0.02)
