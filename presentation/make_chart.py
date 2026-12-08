#!/usr/bin/env python3
"""Generate clean Euclidean-styled benchmark charts from verified report data."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BG = "#F9F7F2"
INK = "#181B20"
MUTED = "#5A6270"
GRID = "#E2DDD2"
COBALT = "#1E4D8C"
TEAL = "#0F6E66"
TERRACOTTA = "#B85A2A"
SLATE_LIGHT = "#C5CCD6"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Lato", "DejaVu Sans"],
    "axes.edgecolor": GRID,
    "axes.linewidth": 0.9,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
})

sizes = ["1 MiB", "4 MiB", "8 MiB", "32 MiB"]
x = np.arange(len(sizes))
w = 0.30
gap = 0.04

# Verified values from latex/report/report.tex (B = 4096, 1% middle edit)
full_mib = np.array([1049184, 4194912, 8389216, 33555040]) / (1024 * 1024)
delta_1pct_mib = np.array([30292, 102932, 197068, 761868]) / (1024 * 1024)
saved_1pct = ["97.11%", "97.55%", "97.65%", "97.73%"]

full_ms = np.array([14.4, 37.8, 72.6, 281.6])
delta_ms = np.array([22.1, 72.4, 141.0, 569.2])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 3.65), dpi=300)
fig.patch.set_facecolor(BG)

# --- Panel 1: MPI Payload (MiB) ---
ax1.set_facecolor(BG)
bars_f = ax1.bar(x - (w + gap)/2, full_mib, w, label="Full-only (--full-only)", color=SLATE_LIGHT, edgecolor=INK, linewidth=0.6)
bars_d = ax1.bar(x + (w + gap)/2, delta_1pct_mib, w, label="Delta sync (B = 4 KiB)", color=TEAL, edgecolor=INK, linewidth=0.6)

ax1.set_title("MPI Payload Transferred (1% Middle Edit)", fontsize=11.5, fontweight="bold", loc="left", pad=12, color=INK)
ax1.set_ylabel("Payload (MiB)", fontsize=9.5)
ax1.set_xticks(x)
ax1.set_xticklabels(sizes, fontsize=9.5)
ax1.set_xlim(-0.52, 3.62)
ax1.set_ylim(0, 39.0)
ax1.grid(axis="y", color=GRID, linestyle="--", linewidth=0.7)
ax1.set_axisbelow(True)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)
ax1.legend(frameon=False, fontsize=8.5, loc="upper left")

for bf, bd, pct in zip(bars_f, bars_d, saved_1pct):
    ax1.text(bf.get_x() + bf.get_width()/2, bf.get_height() + 0.7,
             f"{bf.get_height():.1f}", ha="center", va="bottom", fontsize=8, color=MUTED)
    ax1.text(bd.get_x() + bd.get_width()/2 + 0.05, bd.get_height() + 0.7,
             f"{bd.get_height():.2f}\n(-{pct})", ha="center", va="bottom",
             fontsize=7.3, fontweight="bold", color=TEAL)

# --- Panel 2: Shared-Memory Time (ms) ---
ax2.set_facecolor(BG)
tf = ax2.bar(x - (w + gap)/2, full_ms, w, label="Full-only (ms)", color=SLATE_LIGHT, edgecolor=INK, linewidth=0.6)
td = ax2.bar(x + (w + gap)/2, delta_ms, w, label="Delta sync (ms)", color=TERRACOTTA, edgecolor=INK, linewidth=0.6)

ax2.set_title("Wall Time on 1 Host (Shared Memory)", fontsize=11.5, fontweight="bold", loc="left", pad=12, color=INK)
ax2.set_ylabel("Elapsed Time (ms, median of 5)", fontsize=9.5)
ax2.set_xticks(x)
ax2.set_xticklabels(sizes, fontsize=9.5)
ax2.set_xlim(-0.52, 3.62)
ax2.set_ylim(0, 660)
ax2.grid(axis="y", color=GRID, linestyle="--", linewidth=0.7)
ax2.set_axisbelow(True)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)
ax2.legend(frameon=False, fontsize=8.5, loc="upper left")

for bf, bd in zip(tf, td):
    ax2.text(bf.get_x() + bf.get_width()/2, bf.get_height() + 10,
             f"{bf.get_height():.1f}", ha="center", va="bottom", fontsize=8, color=MUTED)
    ax2.text(bd.get_x() + bd.get_width()/2, bd.get_height() + 10,
             f"{bd.get_height():.1f}", ha="center", va="bottom", fontsize=8,
             fontweight="bold", color=TERRACOTTA)

plt.tight_layout(pad=1.5, w_pad=2.6)
out_path = "/home/kali/mpi-rsync/presentation/assets/benchmark_chart.png"
fig.savefig(out_path, dpi=300, facecolor=BG)
print("Saved:", out_path)
