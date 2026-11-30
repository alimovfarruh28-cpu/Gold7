"""Backtest: oxirgi ma'lumotda har 15 daqiqada bot qarorini takrorlaydi va natijani hisoblaydi.
Qoidalar: bir vaqtda bitta savdo; SL va TP1 bir shamda bo'lsa SL deb olinadi (konservativ);
limit buyurtma 12 sham (1 soat) ichida to'lmasa bekor; 48 shamdan keyin bozor narxida yopiladi;
spred ($0.30) har savdoga ayiriladi. Yangilik filtri backtestda yo'q."""
import sys
from datetime import timedelta
import pandas as pd
from xauusd_scalp import load, evaluate, SOURCE, SPREAD, tg_text

STEP = 3          # har 3 ta M5 sham = 15 daqiqa
WARM = 300
LIMIT_WAIT = 12
MAX_HOLD = 48


def simulate(m5, k, plan):
    hi, lo, cl = m5.high.values, m5.low.values, m5.close.values
    n = len(m5)
    long = plan["side"] == "LONG"
    entry, sl, tp1, risk = plan["entry"], plan["sl"], plan["tp1"], plan["risk"]
    j = k + 1
    if plan["limit"]:
        end = min(n, k + 1 + LIMIT_WAIT)
        filled = False
        while j < end:
            if long:
                if hi[j] >= tp1 and lo[j] > entry:
                    return None, j + 1          # narx ketib qoldi
                if lo[j] <= entry:
                    filled = True
                    break
            else:
                if lo[j] <= tp1 and hi[j] < entry:
                    return None, j + 1
                if hi[j] >= entry:
                    filled = True
                    break
            j += 1
        if not filled:
            return None, end                     # muddati o'tdi
        if (long and lo[j] <= sl) or ((not long) and hi[j] >= sl):
            return {"R": -1.0, "out": "SL"}, j + 1
        j += 1
    stop = min(n, j + MAX_HOLD)
    while j < stop:
        if long:
            if lo[j] <= sl:
                return {"R": -1.0, "out": "SL"}, j + 1
            if hi[j] >= tp1:
                return {"R": plan["rr"], "out": "TP1"}, j + 1
        else:
            if hi[j] >= sl:
                return {"R": -1.0, "out": "SL"}, j + 1
            if lo[j] <= tp1:
                return {"R": plan["rr"], "out": "TP1"}, j + 1
        j += 1
    last = stop - 1
    if last <= k:
        return None, n
    r = ((cl[last] - entry) if long else (entry - cl[last])) / risk
    return {"R": float(r), "out": "vaqt"}, stop


def run(m5, m15, h1):
    trades, expired, last_sig = [], 0, None
    k = WARM
    while k < len(m5) - 2:
        t_now = m5.index[k] + pd.Timedelta(minutes=5)
        i15 = m15.index.searchsorted(t_now - pd.Timedelta(minutes=15), side="right")
        i1h = h1.index.searchsorted(t_now - pd.Timedelta(minutes=60), side="right")
        if i15 < 60 or i1h < 30:
            k += STEP
            continue
        try:
            res = evaluate(m5.iloc[:k + 1], m15.iloc[:i15], h1.iloc[:i1h], t_now.to_pydatetime(), None)
        except Exception:
            k += STEP
            continue
        plan = res.get("plan")
        if plan is None or res["sig"] == last_sig:
            if plan is None:
                last_sig = None
            k += STEP
            continue
        last_sig = res["sig"]
        tr, nk = simulate(m5, k, plan)
        if tr is None:
            expired += 1
        else:
            tr.update(kind=plan["kind"], side=plan["side"], risk=plan["risk"],
                      time=m5.index[k], Rn=tr["R"] - SPREAD / plan["risk"])
            trades.append(tr)
        k = max(nk, k + 1)
    return trades, expired


def summary(trades, expired, m5):
    d0, d1 = m5.index[WARM].strftime("%d.%m"), m5.index[-1].strftime("%d.%m")
    L = [f"BACKTEST XAUUSD {d0}-{d1}", f"Manba: {SOURCE['name']} | spred ${SPREAD:.2f}", "-" * 30]
    n = len(trades)
    if n == 0:
        L += ["Savdo chiqmadi.", f"Limit to'lmagan: {expired}"]
        return "\n".join(L)
    R = [t["R"] for t in trades]
    Rn = [t["Rn"] for t in trades]
    wins = sum(1 for r in Rn if r > 0)
    cum, peak, dd, streak, mstreak = 0.0, 0.0, 0.0, 0, 0
    for r in Rn:
        cum += r
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
        streak = streak + 1 if r <= 0 else 0
        mstreak = max(mstreak, streak)
    L += [f"Savdolar: {n} (limit to'lmagan: {expired})",
          f"Yutuq (spred bilan): {wins} ({wins / n * 100:.0f}%)",
          f"O'rtacha R spredsiz: {sum(R) / n:+.2f}",
          f"O'rtacha R spred bilan: {sum(Rn) / n:+.2f}",
          f"Jami R spred bilan: {sum(Rn):+.1f}",
          f"Eng katta pasayish: {dd:.1f} R",
          f"Eng uzun yo'qotish qatori: {mstreak}",
          "-" * 30]
    groups = {}
    for t in trades:
        groups.setdefault(t["kind"], []).append(t["Rn"])
    for g, v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        L.append(f"{g}: {len(v)} ta, {sum(1 for x in v if x > 0) / len(v) * 100:.0f}% | {sum(v) / len(v):+.2f} R")
    avg_risk = sum(t["risk"] for t in trades) / n
    L.append("-" * 30)
    L.append(f"O'rtacha SL: {avg_risk / 0.10:.0f} pip, spred = {SPREAD / avg_risk:.2f} R")
    if n < 30:
        L.append("Namuna kichik (<30), ishonchsiz.")
    return "\n".join(L)


CONFIGS = [  # (SL min pip, SL max pip, SL bufer $, ball chegarasi)
    (5, 15, 0.3, 4),     # hozirgi sozlama
    (10, 30, 0.8, 4),
    (20, 50, 1.5, 4),
    (30, 80, 2.5, 4),
    (20, 50, 1.5, 6),
    (30, 80, 2.5, 6),
]


def one_line(cfg, trades, expired):
    mn, mx, buf, gate = cfg
    n = len(trades)
    if n == 0:
        return f"SL {mn}-{mx}p, ball>={gate}: savdo yo'q"
    rn = [t["Rn"] for t in trades]
    w = sum(1 for r in rn if r > 0) / n * 100
    return f"SL {mn}-{mx}p, b>={gate}: {n} ta, {w:.0f}%, {sum(rn) / n:+.2f}R, jami {sum(rn):+.0f}R"


if __name__ == "__main__":
    import xauusd_scalp as x
    m5, m15, h1 = load("5m", True), load("15m", True), load("1h", True)
    print("M5:", len(m5), "sham", m5.index[0], "->", m5.index[-1])
    rows, best = [], None
    for cfg in CONFIGS:
        x.SL_MIN_PIPS, x.SL_MAX_PIPS, x.SL_BUFFER, x.SCORE_GATE = cfg
        trades, expired = run(m5, m15, h1)
        rows.append(one_line(cfg, trades, expired))
        print(rows[-1])
        if len(trades) >= 10:
            avg = sum(t["Rn"] for t in trades) / len(trades)
            if best is None or avg > best[0]:
                best = (avg, cfg, trades, expired)
    d0, d1 = m5.index[WARM].strftime("%d.%m"), m5.index[-1].strftime("%d.%m")
    text = f"BACKTEST {d0}-{d1} | {SOURCE['name']} | spred ${SPREAD:.2f}\n" + "-" * 30 + "\n" + "\n".join(rows)
    if best:
        x.SL_MIN_PIPS, x.SL_MAX_PIPS, x.SL_BUFFER, x.SCORE_GATE = best[1]
        text += "\n" + "-" * 30 + "\nENG YAXSHISI:\n" + summary(best[2], best[3], m5)
    print(text)
    try:
        tg_text(text)
    except Exception as ex:
        print("Telegram xato:", ex)
