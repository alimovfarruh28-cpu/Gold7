"""
XAUUSD SCALP ANALIZ: Bank (SMC) + Algoritm aralash
O'rnatish:  pip install yfinance pandas numpy
Ishlatish:  python xauusd_scalp.py          (bir marta)
            python xauusd_scalp.py --loop   (har 60 soniyada)
TF: H1 = bias, M15 = struktura/zona, M5 = kirish
Eslatma: GC=F futures narxi, spot XAUUSD'dan bir necha $ farq qiladi.
         MT5 ulaganda faqat load() funksiyasini almashtirasiz.
"""
import sys, time
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import yfinance as yf

SYMBOL = "GC=F"
MAX_RISK_ATR = 1.0   # SL masofasi M5 ATR dan oshsa, savdo berilmaydi (kichikroq = qattiqroq)
MIN_RISK_ATR = 0.5   # SL juda yaqin bo'lmasin (shovqin urib chiqmasin)
MIN_RR = 1.5         # TP1 uchun minimal Risk:Reward
LINE = "=" * 30


# ---------- MA'LUMOT ----------
def load(interval, period):
    df = yf.download(SYMBOL, interval=interval, period=period,
                     progress=False, auto_adjust=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    if df.index.tz is None:
        df.index = df.index.tz_localize("America/New_York").tz_convert("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    return df


# ---------- ALGORITM INDIKATORLAR ----------
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def atr(df, n=14):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def rsi(s, n=14):
    d = s.diff()
    up = d.clip(lower=0).rolling(n).mean()
    dn = (-d.clip(upper=0)).rolling(n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def vwap(df):
    tp = (df.high + df.low + df.close) / 3
    day = df.index.date
    v = df.volume.replace(0, np.nan).fillna(1)
    return (tp * v).groupby(day).cumsum() / v.groupby(day).cumsum()


# ---------- SMC: BANK MANIPULYATSIYASI ----------
def swings(df, n=2):
    h, l = df.high.values, df.low.values
    sh, sl = [], []
    for i in range(n, len(df) - n):
        if h[i] == max(h[i - n:i + n + 1]):
            sh.append((i, h[i]))
        if l[i] == min(l[i - n:i + n + 1]):
            sl.append((i, l[i]))
    return sh, sl


def structure(df):
    sh, sl = swings(df)
    if len(sh) < 2 or len(sl) < 2:
        return "range", None, None, None
    h1, h2 = sh[-2][1], sh[-1][1]
    l1, l2 = sl[-2][1], sl[-1][1]
    trend = "bull" if (h2 > h1 and l2 > l1) else "bear" if (h2 < h1 and l2 < l1) else "range"
    c = df.close.iloc[-1]
    event = None
    if c > h2:
        event = "BOS yuqoriga" if trend == "bull" else "CHoCH yuqoriga"
    elif c < l2:
        event = "BOS pastga" if trend == "bear" else "CHoCH pastga"
    return trend, h2, l2, event


def liquidity_sweep(df, look=12):
    """Swing high/low ustidan wick bilan chiqib, ichkariga yopilgan sham."""
    sh, sl = swings(df)
    n = len(df)
    for k in range(n - 1, n - look - 1, -1):
        hi, lo, cl = df.high.iloc[k], df.low.iloc[k], df.close.iloc[k]
        for i, p in reversed(sh):
            if k - 40 < i < k - 2 and hi > p and cl < p:
                return "bear", p, n - 1 - k
        for i, p in reversed(sl):
            if k - 40 < i < k - 2 and lo < p and cl > p:
                return "bull", p, n - 1 - k
    return None


def equal_levels(df, a, tol=0.15):
    sh, sl = swings(df)
    eqh = [p for (_, p) in sh[-6:] if any(abs(p - q) < tol * a for (_, q) in sh[-6:] if q != p)]
    eql = [p for (_, p) in sl[-6:] if any(abs(p - q) < tol * a for (_, q) in sl[-6:] if q != p)]
    return (max(eqh) if eqh else None), (min(eql) if eql else None)


def order_blocks(df, a, tf):
    o, h, l, c = df.open.values, df.high.values, df.low.values, df.close.values
    out = []
    start = max(2, len(df) - 60)
    for i in range(start, len(df)):
        body = c[i] - o[i]
        if abs(body) <= 1.5 * a:
            continue
        j = i - 1
        while j >= 0 and ((body > 0 and c[j] >= o[j]) or (body < 0 and c[j] <= o[j])):
            j -= 1
        if j < 0:
            continue
        kind = "bull" if body > 0 else "bear"
        lo_, hi_ = l[j], h[j]
        after = c[i + 1:]
        mitigated = after.size > 0 and ((kind == "bull" and after.min() < lo_) or
                                        (kind == "bear" and after.max() > hi_))
        if not mitigated:
            out.append((f"OB {tf}", kind, lo_, hi_))
    return out


def fvgs(df, tf):
    h, l = df.high.values, df.low.values
    out = []
    for i in range(max(2, len(df) - 60), len(df)):
        if l[i] > h[i - 2]:
            if not (l[i + 1:].size and l[i + 1:].min() <= h[i - 2]):
                out.append((f"FVG {tf}", "bull", h[i - 2], l[i]))
        if h[i] < l[i - 2]:
            if not (h[i + 1:].size and h[i + 1:].max() >= l[i - 2]):
                out.append((f"FVG {tf}", "bear", h[i], l[i - 2]))
    return out


def session_name(ts):
    h = ts.hour  # UTC
    if 0 <= h < 7:
        return "Osiyo (past likvidlik)"
    if 7 <= h < 12:
        return "London"
    if 12 <= h < 16:
        return "London+NY (eng kuchli)"
    if 16 <= h < 21:
        return "NY"
    return "Yopiq/past likvidlik"


# ---------- ASOSIY ANALIZ ----------
def analyze():
    m5, m15, h1 = load("5m", "5d"), load("15m", "10d"), load("1h", "60d")
    now = datetime.now(timezone.utc)
    age = (now - m5.index[-1].to_pydatetime()).total_seconds() / 60
    if age > 30 or age < -10:
        tsh0 = (now + pd.Timedelta(hours=5)).strftime("%H:%M")
        print(LINE)
        print(f"XAUUSD   {tsh0} (UZ)")
        print("NEYTRAL: bozor yopiq yoki")
        print(f"ma'lumot eski ({abs(age) / 60:.1f} soat)")
        print(LINE)
        return
    price = m5.close.iloc[-1]
    a5, a15 = atr(m5).iloc[-1], atr(m15).iloc[-1]

    score, notes = 0, []

    # H1 bias
    t1, _, _, e1 = structure(h1)
    h1_ema = ema(h1.close, 50).iloc[-1]
    if t1 == "bull" and h1.close.iloc[-1] > h1_ema:
        score += 2; notes.append("H1: bullish struktura, EMA50 tepasida (+2)")
    elif t1 == "bear" and h1.close.iloc[-1] < h1_ema:
        score -= 2; notes.append("H1: bearish struktura, EMA50 ostida (-2)")
    else:
        notes.append("H1: aniq bias yo'q (0)")

    # M15 struktura
    t15, sh15, sl15, e15 = structure(m15)
    if t15 == "bull":
        score += 2; notes.append(f"M15: HH/HL {('| ' + e15) if e15 else ''} (+2)")
    elif t15 == "bear":
        score -= 2; notes.append(f"M15: LH/LL {('| ' + e15) if e15 else ''} (-2)")
    else:
        notes.append("M15: range (0)")

    # M5 struktura / CHoCH
    t5, _, _, e5 = structure(m5)
    if e5:
        s = 1 if "yuqoriga" in e5 else -1
        score += s; notes.append(f"M5: {e5} ({s:+d})")

    # Likvidlik sweep (bank manipulyatsiyasi)
    sw = liquidity_sweep(m5) or liquidity_sweep(m15, 6)
    if sw:
        side, lvl, ago = sw
        if side == "bull":
            score += 2; notes.append(f"Sweep: past likvidlik {lvl:.2f} olindi, qaytdi, {ago} sham oldin (+2)")
        else:
            score -= 2; notes.append(f"Sweep: yuqori likvidlik {lvl:.2f} olindi, qaytdi, {ago} sham oldin (-2)")
    eqh, eql = equal_levels(m15, a15)

    # Algoritm: EMA, VWAP, RSI
    e20, e50 = ema(m5.close, 20).iloc[-1], ema(m5.close, 50).iloc[-1]
    if e20 > e50 and price > e20:
        score += 1; notes.append("M5 EMA20>EMA50, narx tepada (+1)")
    elif e20 < e50 and price < e20:
        score -= 1; notes.append("M5 EMA20<EMA50, narx pastda (-1)")
    vw = vwap(m5).iloc[-1]
    if price > vw:
        score += 1; notes.append(f"VWAP {vw:.2f} tepasida (+1)")
    else:
        score -= 1; notes.append(f"VWAP {vw:.2f} ostida (-1)")
    r = rsi(m5.close).iloc[-1]
    if r < 30:
        score += 1; notes.append(f"RSI {r:.0f} oversold (+1)")
    elif r > 70:
        score -= 1; notes.append(f"RSI {r:.0f} overbought (-1)")

    # Premium / Discount (M15 oraliq)
    if sh15 and sl15 and sh15 > sl15:
        eq = (sh15 + sl15) / 2
        if price < eq:
            score += 1; notes.append("Discount zonada (+1)")
        else:
            score -= 1; notes.append("Premium zonada (-1)")

    # Zonalar
    zones = (order_blocks(m5, a5, "M5") + order_blocks(m15, a15, "M15") +
             fvgs(m5, "M5") + fvgs(m15, "M15"))
    bull_z = sorted([z for z in zones if z[1] == "bull" and z[3] <= price], key=lambda z: -z[3])
    bear_z = sorted([z for z in zones if z[1] == "bear" and z[2] >= price], key=lambda z: z[2])

    # Xulosa
    if score >= 4:
        verdict = "BULLISH (LONG ssenariy)"
    elif score <= -4:
        verdict = "BEARISH (SHORT ssenariy)"
    else:
        verdict = "NEYTRAL: kut, setup yo'q"

    # Chiqarish
    tsh = (now + pd.Timedelta(hours=5)).strftime("%H:%M")
    print(LINE)
    print(f"XAUUSD {price:.2f}   {tsh} (UZ)")
    print(f"Sessiya: {session_name(now)}")
    print(f"ATR(M5): {a5:.2f}")
    print(f"BALL {score:+d}: {verdict}")
    print("-" * 30)
    for n in notes:
        print("•", n)
    print("-" * 30)
    if eqh or eql:
        print(f"EQH {eqh and round(eqh, 2)} | EQL {eql and round(eql, 2)}")
    if bull_z:
        z = bull_z[0]; print(f"Demand: {z[0]} {z[2]:.2f}-{z[3]:.2f}")
    if bear_z:
        z = bear_z[0]; print(f"Supply: {z[0]} {z[2]:.2f}-{z[3]:.2f}")

    # Ssenariy: kirish zona o'rtasida (50%), SL zona chetidan tashqarida
    sh_m15, sl_m15 = swings(m15)
    max_risk = MAX_RISK_ATR * a5
    found = False
    if score >= 4 and bull_z:
        for z in bull_z[:4]:
            entry = (z[2] + z[3]) / 2
            sl = min(z[2] - 0.1 * a5, entry - MIN_RISK_ATR * a5)
            risk = entry - sl
            if risk > max_risk:
                continue
            ups = [p for (_, p) in sh_m15 if p > entry + MIN_RR * risk]
            tp1 = min(ups) if ups else entry + MIN_RR * risk
            tp2 = max(entry + 3 * risk, tp1 + risk)
            print(f"\nLONG {z[0]} retest")
            print(f"Kirish {entry:.2f}")
            print(f"SL {sl:.2f} (${risk:.1f})")
            print(f"TP1 {tp1:.2f} RR {(tp1 - entry) / risk:.1f}")
            print(f"TP2 {tp2:.2f}")
            found = True
            break
    elif score <= -4 and bear_z:
        for z in bear_z[:4]:
            entry = (z[2] + z[3]) / 2
            sl = max(z[3] + 0.1 * a5, entry + MIN_RISK_ATR * a5)
            risk = sl - entry
            if risk > max_risk:
                continue
            dns = [p for (_, p) in sl_m15 if p < entry - MIN_RR * risk]
            tp1 = max(dns) if dns else entry - MIN_RR * risk
            tp2 = min(entry - 3 * risk, tp1 - risk)
            print(f"\nSHORT {z[0]} retest")
            print(f"Kirish {entry:.2f}")
            print(f"SL {sl:.2f} (${risk:.1f})")
            print(f"TP1 {tp1:.2f} RR {(entry - tp1) / risk:.1f}")
            print(f"TP2 {tp2:.2f}")
            found = True
            break
    if not found:
        if abs(score) >= 4:
            print(f"\nZonalar keng, SL > ${max_risk:.1f}.")
            print("Kirma, kichik zona kut.")
        else:
            print("\nSetup yo'q. Sweep+CHoCH yoki")
            print("zonaga retest kut.")
    print(LINE)


if __name__ == "__main__":
    if "--loop" in sys.argv:
        while True:
            try:
                analyze()
            except Exception as ex:
                print("Xato:", ex)
            time.sleep(60)
    else:
        analyze()
