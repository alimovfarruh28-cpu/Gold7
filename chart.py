import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pandas as pd

BG, FG = "#0d1117", "#9aa4b2"


def make_chart(m5, res, path="chart.png", bars=90):
    d = m5.iloc[-bars:]
    n = len(d)
    fig, ax = plt.subplots(figsize=(8, 5), dpi=110)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)

    for i, (o, h, l, c) in enumerate(zip(d.open, d.high, d.low, d.close)):
        col = "#26a69a" if c >= o else "#ef5350"
        ax.vlines(i, l, h, color=col, lw=1)
        ax.add_patch(Rectangle((i - 0.35, min(o, c)), 0.7, max(abs(c - o), 0.02), color=col))

    lo_view, hi_view = d.low.min(), d.high.max()
    plan = res.get("plan")
    levels = []
    if plan:
        levels = [plan["entry"], plan["sl"], plan["tp1"], plan["tp2"]]
    span = max(hi_view, *levels) - min(lo_view, *levels) if levels else hi_view - lo_view
    lo_view = min([lo_view] + levels) - span * 0.05
    hi_view = max([hi_view] + levels) + span * 0.05

    for label, kind, lo, hi in res.get("zones", []):
        if hi < lo_view or lo > hi_view:
            continue
        col = "#26a69a" if kind == "bull" else "#ef5350"
        ax.add_patch(Rectangle((0, lo), n + 8, hi - lo, color=col, alpha=0.18, lw=0))
        ax.text(1, hi, f"{label}", color=col, fontsize=7, va="bottom")

    qm = res.get("qm")
    if qm:
        for key, name, col, ls in (("qml", "QML", "#ffb300", "--"), ("S", "Sweep", "#ab47bc", ":"),
                                   ("L1", "L1 (buzildi)", "#90a4ae", ":")):
            v = qm[key]
            if lo_view <= v <= hi_view:
                ax.axhline(v, color=col, ls=ls, lw=1)
                ax.text(n + 7.5, v, name, color=col, fontsize=7, ha="right", va="bottom")

    if plan:
        for v, name, col in ((plan["entry"], "Kirish", "#ffffff"), (plan["sl"], "SL", "#ef5350"),
                             (plan["tp1"], "TP1", "#26a69a"), (plan["tp2"], "TP2", "#26a69a")):
            ax.axhline(v, color=col, ls="-", lw=0.9, alpha=0.9)
            ax.text(n + 7.5, v, f"{name} {v:.2f}", color=col, fontsize=7, ha="right", va="bottom")

    ax.set_xlim(-1, n + 8)
    ax.set_ylim(lo_view, hi_view)
    step = max(1, n // 6)
    ticks = list(range(0, n, step))
    ax.set_xticks(ticks)
    ax.set_xticklabels([(d.index[i] + pd.Timedelta(hours=5)).strftime("%H:%M") for i in ticks])
    ax.tick_params(colors=FG, labelsize=8)
    for sp in ax.spines.values():
        sp.set_color("#30363d")
    ax.grid(color="#21262d", lw=0.5)
    title = f"XAUUSD M5 (UZ vaqt) | ball {res.get('score', 0):+d}"
    if plan:
        title += f" | {plan['title']}"
    ax.set_title(title, color="white", fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path
