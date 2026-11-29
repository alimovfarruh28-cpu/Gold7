import io, os, html, contextlib, sys
import requests
from xauusd_scalp import analyze

TOKEN = os.environ["TG_TOKEN"]
CHAT = os.environ["TG_CHAT"]
FORCE = os.environ.get("FORCE") == "1"

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    analyze()
text = buf.getvalue()

# Avtomatik rejimda faqat setup bo'lsa yuboradi; qo'lda ishga tushirsangiz doim yuboradi
if "NEYTRAL" in text and not FORCE:
    print("Setup yo'q, yuborilmadi")
    sys.exit(0)

r = requests.post(
    f"https://api.telegram.org/bot{TOKEN}/sendMessage",
    data={"chat_id": CHAT, "text": "<pre>" + html.escape(text) + "</pre>", "parse_mode": "HTML"},
    timeout=30,
)
print(r.status_code, r.text[:200])
if not r.ok:
    sys.exit(1)
