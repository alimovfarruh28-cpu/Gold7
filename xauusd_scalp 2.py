"""
XAUUSD SCALP ANALIZ: Bank (SMC) + Algoritm + Quasimodo (QM)
Mahalliy sinov:  python xauusd_scalp.py
Narx manbai: TD_KEY bo'lsa Twelve Data (spot XAU/USD), bo'lmasa yoki xato bo'lsa yfinance (GC=F).
TF: H1 = bias, M15 = struktura/zona, M5 = kirish.
"""
import os, sys, math, html
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd
import requests

# ---------- SOZLAMALAR ----------
PIP = 0.10            # 1 pip = $0.10 (XAUUSD)
SL_MIN_PIPS = 20       # SL eng kami
SL_MAX_PIPS = 50      # SL eng ko'pi (oshsa, savdo berilmaydi)
SL_BUFFER = 1.5       # QM SL: daraja/retest cho'qqisidan narida ($)
SCORE_GATE = 6       # signal uchun minimal |ball|
MIN_RR = 1.5          # TP1 uchun minimal Risk:Reward
SPREAD = 0.30         # backtestda har savdoga spred ($)
NEWS_BEFORE = 30      # yangilikdan necha daqiqa OLDIN savdo yo'q
NEWS_AFTER = 15       # yangilikdan keyin necha daqiqa savdo yo'q
LINE = "=" * 30
SOURCE = {"name": "YF"}


# ---------- MA'LUMOT ----------
def load_td(tf, bars):
    iv = {"5m": "5min", "15m": "15min", "1h": "1h"}[tf]
    r = requests.get("https://api.twelvedata.com/time_series",
                     params={"symbol": "XAU/USD", "interval": iv, "outputsize": bars,
                             "timezone": "UTC", "order": "ASC", "apikey": os.environ["TD_KEY"]},
                     timeout=30)
    j = r.json()
    if j.get("status") == "error" or "values" not in j:
        raise RuntimeError(str(j.get("message", "TD xato")))
    df = pd.DataFrame(j["values"])
    df.index = pd.to_datetime(df["datetime"], utc=True)
    df = df[["open", "high", "low", "close"]].astype(float)
    df["volume"] = 0.0
    return df.sort_index()


def load_yf(tf, long=False):
    import yfinance as yf
    period = {"5m": "59d" if long else "5d", "15m": "59d" if long else "10d",
              "1h": "700d" if long else "60d"}[tf]
    df = yf.download("GC=F", interval=tf, period=period, progress=False, auto_adjust=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    if df.index.tz is None:
        df.index = df.index.tz_localize("America/New_York").tz_convert("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    return df


def _load_raw(tf, long=False):
    bars = {"5m": 5000 if long else 400, "15m": 5000 if long else 400,
            "1h": 2000 if long else 300}[tf]
    if os.environ.get("TD_KEY"):
        try:
            df = load_td(tf, bars)
            if len(df):
                SOURCE["name"] = "TD"
                return df
        except Exception as ex:
            print("TD xato, yfinance'ga o'tildi:", ex, file=sys.stderr)
    SOURCE["name"] = "YF"
    return load_yf(tf, long)


def price_offset():
    """Brokeringiz narxiga moslash: PRICE_OFFSET secret yoki repodagi offset.txt (masalan -7.4)."""
    v = os.environ.get("PRICE_OFFSET", "").strip()
    if not v and os.path.exists("offset.txt"):
        v = open("offset.txt").read().strip()
    try:
        return float(v) if v else 0.0
    except ValueError:
        return 0.0


def load(tf, long=False):
    df = _load_raw(tf, long)
    off = price_offset()
    if off:
        df = df.copy()
        df[["open", "high", "low", "close"]] += off
    return df


# ---------- YANGILIK ----------
def load_news():
    """Yuqori ta'sirli USD yangiliklar [(vaqt UTC, nomi)] yoki None (olib bo'lmasa)."""
    try:
        r = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",
                         timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        ev = []
        for e in r.json():
            if e.get("country") == "USD" and e.get("impact") == "High":
                t = pd.Timestamp(e["date"])
                t = t.tz_localize("America/New_York") if t.tzinfo is None else t
                ev.append((t.tz_convert("UTC").to_pydatetime(), str(e.get("title", ""))))
        return ev
    except Exception as ex:
        print("Yangilik olinmadi:", ex, file=sys.stderr)
        return None


def uz(t):
    return (t + timedelta(hours=5)).strftime("%H:%M")


def news_state(news, now):
    """(hozir to'siq bo'lgan yangilik, 3 soat ichidagi eng yaqini)"""
    blk = nxt = None
    if not news:
        return None, None
    for t, title in news:
        d = (t - now).total_seconds() / 60
        if -NEWS_AFTER <= d <= NEWS_BEFORE:
            blk = (t, title, d)
        elif 0 < d <= 180 and (nxt is None or d < nxt[2]):
            nxt = (t, title, d)
    return blk, nxt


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


# ---------- A / V MODEL (QUASIMODO) ----------
def flip(df):
    return pd.DataFrame({"open": -df.open, "high": -df.low, "low": -df.high,
                         "close": -df.close, "volume": df.volume})


def a_model(d, a, look=80):
    """Bearish Quasimodo / A model (SHORT): H1 cho'qqi -> L1 pasti -> H1 ustiga sweep (S)
    -> L1 tana bilan buziladi -> QML (H1) ga retest.
    Bosqich: 3 = buzildi, retest kut | 4 = retest zonasida (kirish) | 5 = retest o'tdi, kech."""
    d = d.iloc[-look:].reset_index(drop=True)
    sh, _ = swings(d)
    price = d.close.iloc[-1]
    tol = 0.25 * a
    for k2 in range(len(sh) - 1, 0, -1):
        i2, S = sh[k2]
        for k1 in range(k2 - 1, -1, -1):
            i1, H1 = sh[k1]
            if i2 - i1 < 3 or S <= H1 + 0.05 * a:
                continue
            L1 = d.low.iloc[i1:i2 + 1].min()
            if H1 - L1 < 0.5 * a:
                continue
            brk = np.where(d.close.values[i2 + 1:] < L1)[0]
            if brk.size == 0:
                continue
            ib = i2 + 1 + brk[0]
            if (d.close.values[ib:] > S).any():
                continue
            post = d.iloc[ib + 1:]
            touch = np.where(post.high.values >= H1 - tol)[0]
            R = None
            if touch.size == 0:
                stage = 3
            else:
                R = post.high.values[touch].max()
                if R > S:
                    continue
                last_touch = ib + 1 + touch[-1]
                if (len(d) - 1 - last_touch) <= 6 and price <= R:
                    # QML ga soya bilan tegib, tana ostida yopilgan bo'lsa = rad etish (kirish)
                    stage = 4 if d.close.values[last_touch] < H1 else 3
                else:
                    stage = 5
            return {"stage": stage, "H1": H1, "S": S, "L1": L1, "R": R, "price": price, "d": d}
    return None


def model_trade(df, a, flipped):
    """flipped=False: A model (SHORT). flipped=True: V model (LONG, narx ko'zgusida hisoblanadi)."""
    d = flip(df) if flipped else df
    m = a_model(d, a)
    if not m:
        return None
    sg = -1 if flipped else 1
    out = {"side": "LONG" if flipped else "SHORT", "stage": m["stage"],
           "qml": float(sg * m["H1"]), "S": float(sg * m["S"]), "L1": float(sg * m["L1"])}
    if m["stage"] == 5:
        return out
    entry = m["price"] if m["stage"] == 4 else m["H1"]
    base = m["R"] if m["R"] is not None else m["H1"]
    sl = base + SL_BUFFER
    risk = max(sl - entry, SL_MIN_PIPS * PIP)
    sl = entry + risk
    _, sl_d = swings(m["d"])
    dns = [p for (_, p) in sl_d if p < entry - MIN_RR * risk]
    tp1 = max(dns) if dns else entry - MIN_RR * risk
    tp2 = min(entry - 3 * risk, tp1 - risk)
    out.update(entry=float(sg * entry), sl=float(sg * sl), tp1=float(sg * tp1), tp2=float(sg * tp2),
               risk=float(risk), rr=float((entry - tp1) / risk), wide=bool(risk > SL_MAX_PIPS * PIP))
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


# ---------- ASOSIY BAHOLASH ----------
def evaluate(m5, m15, h1, now, news=None, source=""):
    """Toza hisob-kitob: tarmoqsiz. Natija: matn, plan, signal kaliti, grafik ma'lumotlari."""
    m5, m15, h1 = m5.iloc[-400:], m15.iloc[-400:], h1.iloc[-300:]
    out = []
    P = out.append
    tsh = uz(now)
    res = {"state": "ok", "sig": None, "plan": None, "zones": [], "qm": None, "score": 0}

    age = (now - m5.index[-1].to_pydatetime()).total_seconds() / 60
    if age > 30 or age < -10:
        P(LINE)
        P(f"XAUUSD   {tsh} (UZ)")
        P("NEYTRAL: bozor yopiq yoki")
        P(f"ma'lumot eski ({abs(age) / 60:.1f} soat)")
        P(LINE)
        res.update(state="stale", text="\n".join(out))
        return res

    blk, nxt = news_state(news, now)
    if blk:
        t, title, d = blk
        P(LINE)
        P(f"XAUUSD   {tsh} (UZ)")
        P("NEYTRAL: YANGILIK vaqti")
        P(f"{title[:24]} {uz(t)} UZ")
        P("Kirma, kut.")
        P(LINE)
        res.update(state="news", text="\n".join(out))
        return res

    price = m5.close.iloc[-1]
    a5, a15 = atr(m5).iloc[-1], atr(m15).iloc[-1]
    score, notes = 0, []

    # H1 bias
    t1, _, _, e1 = structure(h1)
    h1_ema = ema(h1.close, 50).iloc[-1]
    if t1 == "bull" and h1.close.iloc[-1] > h1_ema:
        score += 2; notes.append("H1: bullish, EMA50 tepasida (+2)")
    elif t1 == "bear" and h1.close.iloc[-1] < h1_ema:
        score -= 2; notes.append("H1: bearish, EMA50 ostida (-2)")
    else:
        notes.append("H1: aniq bias yo'q (0)")

    # M15 struktura
    t15, sh15, sl15, e15 = structure(m15)
    ev15 = f"| {e15}" if e15 else ""
    if t15 == "bull":
        score += 2; notes.append(f"M15: HH/HL {ev15} (+2)")
    elif t15 == "bear":
        score -= 2; notes.append(f"M15: LH/LL {ev15} (-2)")
    else:
        notes.append("M15: range (0)")

    # M5 struktura / CHoCH
    t5, _, _, e5 = structure(m5)
    if e5:
        s_ = 1 if "yuqoriga" in e5 else -1
        score += s_; notes.append(f"M5: {e5} ({s_:+d})")

    # Likvidlik sweep (bank manipulyatsiyasi)
    sw = liquidity_sweep(m5) or liquidity_sweep(m15, 6)
    if sw:
        side, lvl, ago = sw
        if side == "bull":
            score += 2; notes.append(f"Sweep: past {lvl:.2f} olindi, {ago} sham oldin (+2)")
        else:
            score -= 2; notes.append(f"Sweep: yuqori {lvl:.2f} olindi, {ago} sham oldin (-2)")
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
    r_ = rsi(m5.close).iloc[-1]
    if r_ < 30:
        score += 1; notes.append(f"RSI {r_:.0f} oversold (+1)")
    elif r_ > 70:
        score -= 1; notes.append(f"RSI {r_:.0f} overbought (-1)")

    # Premium / Discount
    if sh15 and sl15 and sh15 > sl15:
        eq = (sh15 + sl15) / 2
        if price < eq:
            score += 1; notes.append("Discount zonada (+1)")
        else:
            score -= 1; notes.append("Premium zonada (-1)")

    # A / V model (Quasimodo)
    ma = model_trade(m5, a5, False)
    mv = model_trade(m5, a5, True)
    for mt_ in (ma, mv):
        if mt_:
            nm_ = "V" if mt_["side"] == "LONG" else "A"
            if mt_["stage"] in (3, 4):
                sc_ = 3 if mt_["side"] == "LONG" else -3
                score += sc_
                notes.append(f"QM ({nm_}): {mt_['stage']}-bosqich ({sc_:+d})")
            else:
                notes.append(f"QM ({nm_}): retest o'tdi, kech (0)")

    # Zonalar
    zones = (order_blocks(m5, a5, "M5") + order_blocks(m15, a15, "M15") +
             fvgs(m5, "M5") + fvgs(m15, "M15"))
    bull_z = sorted([z for z in zones if z[1] == "bull" and z[3] <= price], key=lambda z: -z[3])
    bear_z = sorted([z for z in zones if z[1] == "bear" and z[2] >= price], key=lambda z: z[2])

    if score >= SCORE_GATE:
        verdict = "BULLISH (LONG)"
    elif score <= -SCORE_GATE:
        verdict = "BEARISH (SHORT)"
    else:
        verdict = "NEYTRAL: kut, setup yo'q"

    # Chiqarish
    P(LINE)
    P(f"XAUUSD {price:.2f}   {tsh} (UZ)")
    P(f"Sessiya: {session_name(now)}")
    P(f"ATR(M5): {a5:.2f}" + (f" | {source}" if source else ""))
    if nxt:
        P(f"Yangilik: {nxt[1][:20]} {uz(nxt[0])} UZ")
    P(f"BALL {score:+d}: {verdict}")
    P("-" * 30)
    for n in notes:
        P("• " + n)
    P("-" * 30)
    if eqh or eql:
        P(f"EQH {eqh and round(eqh, 2)} | EQL {eql and round(eql, 2)}")
    if bull_z:
        z = bull_z[0]; P(f"Demand: {z[0]} {z[2]:.2f}-{z[3]:.2f}")
    if bear_z:
        z = bear_z[0]; P(f"Supply: {z[0]} {z[2]:.2f}-{z[3]:.2f}")

    # Ssenariy
    sh_m15, sl_m15 = swings(m15)
    max_risk, min_risk = SL_MAX_PIPS * PIP, SL_MIN_PIPS * PIP
    plan = None
    msg = None
    mt = None
    if score >= SCORE_GATE and mv and mv["stage"] in (3, 4):
        mt = mv
    elif score <= -SCORE_GATE and ma and ma["stage"] in (3, 4):
        mt = ma
    if mt:
        nm = "V" if mt["side"] == "LONG" else "A"
        if mt["wide"]:
            msg = [f"QM ({nm}), lekin SL {mt['risk'] / PIP:.0f} pip > {SL_MAX_PIPS}.", "Kirma, kichik retest kut."]
        else:
            plan = dict(side=mt["side"], kind="QM", stage=mt["stage"], entry=mt["entry"], sl=mt["sl"],
                        tp1=mt["tp1"], tp2=mt["tp2"], risk=mt["risk"], rr=mt["rr"],
                        limit=(mt["stage"] == 3), level=mt["qml"],
                        title=f"QM {mt['side']} ({nm}), " + ("retest zonasida" if mt["stage"] == 4 else "limit, retest kut"))
    if plan is None and msg is None and score >= SCORE_GATE and bull_z:
        for z in bull_z[:4]:
            entry = (z[2] + z[3]) / 2
            sl = min(z[2] - 0.1 * a5, entry - min_risk)
            risk = entry - sl
            if risk > max_risk:
                continue
            ups = [p for (_, p) in sh_m15 if p > entry + MIN_RR * risk]
            tp1 = min(ups) if ups else entry + MIN_RR * risk
            tp2 = max(entry + 3 * risk, tp1 + risk)
            plan = dict(side="LONG", kind=z[0], stage=0, entry=float(entry), sl=float(sl), tp1=float(tp1),
                        tp2=float(tp2), risk=float(risk), rr=float((tp1 - entry) / risk), limit=True,
                        level=float(entry), title=f"LONG {z[0]} retest")
            break
    elif plan is None and msg is None and score <= -SCORE_GATE and bear_z:
        for z in bear_z[:4]:
            entry = (z[2] + z[3]) / 2
            sl = max(z[3] + 0.1 * a5, entry + min_risk)
            risk = sl - entry
            if risk > max_risk:
                continue
            dns = [p for (_, p) in sl_m15 if p < entry - MIN_RR * risk]
            tp1 = max(dns) if dns else entry - MIN_RR * risk
            tp2 = min(entry - 3 * risk, tp1 - risk)
            plan = dict(side="SHORT", kind=z[0], stage=0, entry=float(entry), sl=float(sl), tp1=float(tp1),
                        tp2=float(tp2), risk=float(risk), rr=float((entry - tp1) / risk), limit=True,
                        level=float(entry), title=f"SHORT {z[0]} retest")
            break

    if plan:
        P("")
        P(plan["title"])
        P(f"Kirish {plan['entry']:.2f}" + (" (limit)" if plan["limit"] else ""))
        P(f"SL {plan['sl']:.2f} ({plan['risk'] / PIP:.0f} pip)")
        P(f"TP1 {plan['tp1']:.2f} RR {plan['rr']:.1f}")
        P(f"TP2 {plan['tp2']:.2f}")
        if news is None:
            P("Yangilik tekshirilmadi!")
        res["sig"] = f"{plan['side']}|{plan['kind']}|{plan['stage']}|{int(round(plan['level']))}"
    elif msg:
        P("")
        for ln in msg:
            P(ln)
    elif abs(score) >= SCORE_GATE:
        P("")
        P(f"SL {SL_MAX_PIPS} pip dan katta.")
        P("Kirma, kichik zona kut.")
    else:
        P("")
        P("Setup yo'q. Sweep+CHoCH yoki")
        P("zonaga retest kut.")
    P(LINE)

    qm_src = mt or (None if plan else next((m for m in (mv, ma) if m and m["stage"] in (3, 4)), None))
    res.update(text="\n".join(out), plan=plan, score=score,
               zones=[z for z in (bull_z[:1] + bear_z[:1])],
               qm=({"side": qm_src["side"], "qml": qm_src["qml"], "S": qm_src["S"], "L1": qm_src["L1"]}
                   if qm_src else None))
    return res


def analyze():
    m5, m15, h1 = load("5m"), load("15m"), load("1h")
    off = price_offset()
    src = SOURCE["name"] + (f" ofs{off:+.1f}" if off else "")
    res = evaluate(m5, m15, h1, datetime.now(timezone.utc), load_news(), src)
    res["m5"] = m5
    return res


# ---------- LOT ----------
def lot_text(plan):
    try:
        bal = float(os.environ.get("BALANCE") or 0)
        pct = float(os.environ.get("RISK_PCT") or 1)
        contract = float(os.environ.get("CONTRACT") or 100)
    except ValueError:
        return "Lot: BALANCE/RISK_PCT noto'g'ri"
    if bal <= 0:
        return "Lot: BALANCE kiritilmagan"
    risk_usd = bal * pct / 100
    lot = math.floor(risk_usd / (plan["risk"] * contract) * 100) / 100
    if lot < 0.01:
        return f"Lot < 0.01 (risk ${risk_usd:.1f} uchun SL katta)"
    return f"Lot {lot:.2f} (risk ${risk_usd:.1f}, {pct:g}%)"


# ---------- TELEGRAM ----------
def tg_text(text):
    r = requests.post(f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage",
                      data={"chat_id": os.environ["TG_CHAT"], "text": "<pre>" + html.escape(text) + "</pre>",
                            "parse_mode": "HTML"}, timeout=30)
    print("tg_text", r.status_code, r.text[:120])
    return r.ok


def tg_photo(path):
    with open(path, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendPhoto",
                          data={"chat_id": os.environ["TG_CHAT"]}, files={"photo": f}, timeout=60)
    print("tg_photo", r.status_code, r.text[:120])
    return r.ok


if __name__ == "__main__":
    print(analyze()["text"])
