import os, sys, json
from xauusd_scalp import analyze, tg_text, tg_photo, lot_text

STATE = "state.json"
FORCE = os.environ.get("FORCE") == "1"


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(s):
    with open(STATE, "w") as f:
        json.dump(s, f)


state = load_state()
res = analyze()
sig = res["sig"]

# Avtomatik rejimda: faqat YANGI setup bo'lsa yuboradi (takrorlanmaydi).
send = FORCE or (sig is not None and sig != state.get("sig"))
if sig is None:
    state["sig"] = None
elif send:
    state["sig"] = sig
save_state(state)

if not send:
    print("Yuborilmadi (setup yo'q yoki takror):", sig)
    sys.exit(0)

text = res["text"]
if res["plan"]:
    text += "\n" + lot_text(res["plan"])
if not tg_text(text):
    sys.exit(1)

if res["state"] == "ok":
    try:
        from chart import make_chart
        tg_photo(make_chart(res["m5"], res, "chart.png"))
    except Exception as ex:
        print("Grafik xato:", ex)
