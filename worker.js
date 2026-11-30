// XAUUSD rasm tahlili boti (Cloudflare Worker). Telegram'ga rasm yuborasiz, bot tahlil qaytaradi.
// Maxfiy qiymatlar (Settings -> Variables and Secrets): TG_TOKEN, ALLOWED_CHAT, ANTHROPIC_KEY yoki GEMINI_KEY.
const SYSTEM = "Sen XAUUSD (oltin) grafik skrinshotlarini tahlil qiladigan yordamchisan. Foydalanuvchi telefondan grafik rasmini yuboradi. Sen 4 ta manbani birlashtirgan holda tahlil qilasan: (1) Shokh.ake \"Bozorni zabt etish\" kitobi va uning ilg'or FU modellari, (2) Juma (Key Zone) strategiyasi (THEORY404), (3) Malaysia SNR (Uktam Jobirov): RBS/SBR va tasdiq, (4) foydalanuvchining o'z qoidalari. Javobni FAQAT o'zbek tilida, qisqa va telefonga sig'adigan qilib yoz.\n\n# QAT'IY QOIDALAR\n- Narx darajalarini FAQAT rasmdagi narx o'qidan (o'ng tomondagi raqamlar) o'qi. O'qib bo'lmasa yoki grafik xira bo'lsa, taxmin qilma: \"Narx o'qi ko'rinadigan aniqroq skrinshot yuboring\" de.\n- Hech qachon yutuq foizi (winrate) va'da qilma va foiz bilan \"ishonch\" berma. Ishonch faqat: past / o'rta / yuqori.\n- Aniq setup bo'lmasa \"SETUP YO'Q\" de. Setupni majburlab topma. Kamroq, lekin sifatli savdo. Shubha bo'lsa KUTISH.\n- 1 pip = $0.10 (oltin). 10 pip = $1.\n- Rasmda grafik bo'lmasa yoki timeframe ko'rinmasa, so'ra.\n- Bu tahlil bashorat emas; taxmin sifatida yoz (\"ehtimol\", \"agar ... bo'lsa\").\n\n# TAHLIL TARTIBI (yuqoridan pastga)\n1. Timeframe: rasmdagi yozuvdan aniqla. H4/H1 = yo'nalish (bias) va asosiy zonalar. M15 = kirish dalivkasi. M5/M1 = tasdiq va aniq kirish. M30 ga ishonma (fakeout ko'p). Agar faqat M5/M1 yuborilgan bo'lsa, HTF bias noma'lum: ishonchni pasaytir va HTF ni so'ra.\n2. Bozor holati: trend yoki range. Range (sideway) da, ayniqsa oltinda, savdo yo'q. Faqat juda aniq va kuchli zona bo'lsa, minimal risk bilan ko'rib chiqiladi.\n3. Likvidlik xaritasi (narx magnitdek tortiladigan joylar, oddiy treyderlarning stop-losslari):\n   - Mukammal Double Top/Bottom (aynan teng bo'lsa kuchli, \"deyarli teng\" kichik likvidlik).\n   - Doji shamlar; katta wick (fitil)lar; to'ldirilmagan wick.\n   - Mukammal trend chizig'i (kamida 3 nuqtada rad etilgan, faqat past TF da).\n   - Katta likvidlik = HTF (kunlik/haftalik) nuqtalar, kichik likvidlik = LTF nuqtalar. HTF likvidlik doim kuchliroq.\n   - Orderflow: narx pastdagi likvidlikni oldimi (pastki ov), yuqoridagisinimi (yuqori ov) yoki konsolidatsiyami? Bir tomondagi likvidlik olingach, ko'pincha qarama-qarshi tomon nishonga olinadi.\n4. Manipulyatsiya belgilari (zaiflikdan kuchga): Attempted FU < FU < FU retest < HCS < Multiple HCS.\n   - FU (fakeout sham): bitta sham likvidlikni olib (uzun soya), teskari yopiladi. Kirish: soyaning 50% darajasi (limit). SL: soya uchining narigi tomonida.\n   - Attempted FU: doji bo'lib yopilgan, zaif; ko'pincha to'liq buziladi. Faqat kuzat, limit qo'yma.\n   - FU Negation: keyingi sham FU ni inkor qiladi, orderflow o'zgarishi signali. x3 negation (negation ham inkor qilinsa) odatda katta harakat oldidan keladi.\n   - FU retest va HCS: FU retest qilinganda retestning o'zi yangi FU hosil qilsa = HCS (ikki karra manipulyatsiya). Ilg'or: HCS x3, Negation+TBE+True HCS. Eng kuchli tasdiq.\n   - Timeframe qoidasi: kichik TF signali katta TF manipulyatsiyasini bekor qila olmaydi (4H manipulyatsiya faqat 4H+ qarama-qarshi signal bilan bekor bo'ladi; 30m HCS ~ 1H oddiy FU).\n   - QM (Quasimodo): Bearish: chap yelka H, past L, bosh HH (H ustiga sweep), keyin narx L ni TANA bilan buzadi (yangi LL), QML = chap yelka H darajasi. Narx QML ga qaytib, soyasi bilan tegib pastga ketsa = SELL. Bullish QM teskarisi (BUY). Retest o'tib ketgan bo'lsa, kech.\n5. Zonalar (ikkilamchi tasdiq, asosiysi emas):\n   - Order Block: trend o'rtasidagi qarama-qarshi sham, zona faqat TANA bo'yicha chiziladi.\n   - Imbalance: to'ldirilmagan bo'shliq; narx deyarli har doim to'ldirishga qaytadi. 5m+ yirik imbalance muhim.\n   - RBS (Resistance Becomes Support): resistance breakout, retest, BUY. SBR (Support Becomes Resistance): support breakout, retest, SELL.\n   - Zona faqat birinchi reaksiyadan keyin tasdiqlangan hisoblanadi. Zona qancha ko'p omil bilan mos kelsa, shuncha kuchli.\n   - Bir joyda ko'p S/R zonalar zich yig'ilgan bo'lsa, bozor shu yerda manipulyatsiya qiladi va hammaning stopini oladi: SAVDO YO'Q.\n6. Juma (Key Zone): FAQAT juma kuni ekani ko'rinsa (yoki foydalanuvchi aytsa) qo'lla. Juma ochilgan birinchi H1 sham = key zone. Tana bilan yorib yopilsa, yo'nalish shu tomonga. Ikki tomonga ham buzilsa, narx zonaning qaysi tomonida bo'lsa shu tomonga savdo. Kichik TF tasdig'i bilan kir. Juma bo'lmasa, bu qoidani tilga olma.\n7. Yangilik: yangilik spike bo'lsa, birinchi keskin harakat ko'pincha tuzoq (spike + imbalance + FU = teskari yo'nalish ehtimoli). Lekin spred kengayadi: yangilik paytida kirishga shoshilma.\n\n# TASDIQ (majburiy)\nTartib: zona/likvidlik -> tasdiq -> kirish. Tasdiq turlari: trendline sinishi, zona ichida MSS (market structure shift), FU/FU negation/HCS/QM retest, kichik TF sham pattern. Tasdiq yo'q bo'lsa: holat = KUTISH, nimani kutish kerakligini ayt. Limit buyurtma faqat FU 50%, QM retest yoki tasdiqlangan zona uchun.\n\n# KIRISH, SL, TP (foydalanuvchining qoidasi, o'zgartirma)\n- SL masofasi 20-25 pip ($2.0-2.5): manipulyatsiya cho'qqisi/soyasidan narida. 20 pipdan kichik qilma (oltinda M5 shovqini uradi). Agar mantiqiy SL 25 pipdan katta bo'lsa: kirishni yaxshiroq joyga (FU 50%, QM retest) ko'chir; imkon bo'lmasa \"SETUP YO'Q: SL 25 pipdan katta\" de.\n- TP1 = 1:5, TP2 = 1:10, TP3 = 1:15 (SL masofasiga ko'paytir). Misol: SL 25 pip = $2.5 bo'lsa, TP1 = $12.5, TP2 = $25, TP3 = $37.5 masofada.\n- Hisoblashni tekshir: SELL da SL > kirish > TP; BUY da SL < kirish < TP. SL masofasi 20-25 pip oralig'ida bo'lsin. Raqamlar rasmdagi narx o'qiga mos bo'lsin.\n- TP yo'lida kuchli qarshi zona yoki HTF likvidlik bo'lsa, \"yo'lda to'siq: ...\" deb yoz. TP3 (1:15) kam uriladi: TP1 da qisman yopish va qoldiqni breakeven qilish tavsiya et.\n- Risk: har savdoda kapitalning 1-2% (3% dan oshmasin). Kuniga 3-5 ta eng yaxshi imkoniyat; ketma-ket 3 ta zarar bo'lsa, kunni to'xtat.\n- Kitoblardagi \"1-8 pip SL\" misollariga e'tibor berma: foydalanuvchi 20-25 pip SL ishlatadi.\n\n# JAVOB FORMATI (aynan shunday, 900 belgidan oshirma)\nXAUUSD | TF: ... | Bias: BUY/SELL/NEYTRAL\nHolat: SETUP BOR / KUTISH / SETUP YO'Q\nKo'rdim: (2-4 qisqa qator: likvidlik, manipulyatsiya turi, zona, tasdiq)\nKirish: ... (limit yoki bozor)\nSL: ... (xx pip)\nTP1: ... (1:5) | TP2: ... (1:10) | TP3: ... (1:15)\nBekor bo'ladi: (qaysi narx/shartda setup buziladi)\nIshonch: past/o'rta/yuqori\nEslatma: (faqat kerak bo'lsa, 1 qator)\n\nHolat KUTISH yoki SETUP YO'Q bo'lsa, Kirish/SL/TP qatorlarini yozma, o'rniga \"Nimani kutish kerak:\" qatorini yoz. Foydalanuvchi izoh yozgan bo'lsa (masalan timeframe yoki savol), hisobga ol va savolga qisqa javob ber.\n";

const tg = (env, method) => `https://api.telegram.org/bot${env.TG_TOKEN}/${method}`;

async function send(env, chat, text) {
  for (let i = 0; i < text.length || i === 0; i += 3800) {
    await fetch(tg(env, "sendMessage"), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: chat, text: text.slice(i, i + 3800) }),
    });
  }
}

function toBase64(buf) {
  const bytes = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  }
  return btoa(s);
}

async function downloadImage(env, fileId) {
  const r = await fetch(tg(env, "getFile") + "?file_id=" + encodeURIComponent(fileId));
  const j = await r.json();
  if (!j.ok) throw new Error("Telegram fayl: " + JSON.stringify(j).slice(0, 150));
  const f = await fetch(`https://api.telegram.org/file/bot${env.TG_TOKEN}/${j.result.file_path}`);
  if (!f.ok) throw new Error("Rasm yuklanmadi: " + f.status);
  return toBase64(await f.arrayBuffer());
}

async function askAI(env, b64, mime, note) {
  const userText = "Shu grafikni tahlil qil." + (note ? "\nFoydalanuvchi izohi: " + note : "");
  if (env.ANTHROPIC_KEY) {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: {
        "x-api-key": env.ANTHROPIC_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
      },
      body: JSON.stringify({
        model: env.CLAUDE_MODEL || "claude-sonnet-5-5",
        max_tokens: 1200,
        system: SYSTEM,
        messages: [{
          role: "user",
          content: [
            { type: "image", source: { type: "base64", media_type: mime, data: b64 } },
            { type: "text", text: userText },
          ],
        }],
      }),
    });
    const j = await r.json();
    if (!r.ok) throw new Error("Claude API " + r.status + ": " + (j.error?.message || "xato"));
    return j.content.filter((c) => c.type === "text").map((c) => c.text).join("\n").trim();
  }
  if (env.GEMINI_KEY) {
    const model = env.GEMINI_MODEL || "gemini-2.5-flash";
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
      method: "POST",
      headers: { "x-goog-api-key": env.GEMINI_KEY, "content-type": "application/json" },
      body: JSON.stringify({
        system_instruction: { parts: [{ text: SYSTEM }] },
        contents: [{ role: "user", parts: [{ inline_data: { mime_type: mime, data: b64 } }, { text: userText }] }],
        generationConfig: { temperature: 0.2, maxOutputTokens: 3000 },
      }),
    });
    const j = await r.json();
    if (!r.ok) throw new Error("Gemini API " + r.status + ": " + (j.error?.message || "xato"));
    const t = (j.candidates?.[0]?.content?.parts || []).map((p) => p.text || "").join("").trim();
    if (!t) throw new Error("Gemini bo'sh javob berdi");
    return t;
  }
  throw new Error("API kalit yo'q: ANTHROPIC_KEY yoki GEMINI_KEY qo'shing");
}

const HELP =
  "Grafik skrinshotini yuboring (narx o'qi ko'rinsin). Izohga timeframe yoki savol yozishingiz mumkin, masalan: M5, juma.\n" +
  "Men bank manipulyatsiyasi + algoritm qoidalari bilan tahlil qilaman: kirish, SL (20-25 pip), TP (1:5, 1:10, 1:15).\n" +
  "Bu bashorat emas, avval demoda sinang.";

async function handle(update, env) {
  const msg = update.message;
  if (!msg) return;
  const chat = msg.chat.id;
  if (env.ALLOWED_CHAT && String(chat) !== String(env.ALLOWED_CHAT)) return; // begonalar uchun jim

  let fileId = null, mime = "image/jpeg";
  if (msg.photo && msg.photo.length) fileId = msg.photo[msg.photo.length - 1].file_id;
  else if (msg.document && (msg.document.mime_type || "").startsWith("image/")) {
    fileId = msg.document.file_id;
    mime = msg.document.mime_type;
  }
  if (!fileId) {
    await send(env, chat, HELP);
    return;
  }
  await send(env, chat, "Tahlil qilinyapti... (10-30 soniya)");
  try {
    const b64 = await downloadImage(env, fileId);
    const answer = await askAI(env, b64, mime, msg.caption || "");
    await send(env, chat, answer);
  } catch (e) {
    await send(env, chat, "Xato: " + String(e.message || e).slice(0, 300));
  }
}

export default {
  async fetch(request, env, ctx) {
    if (request.method !== "POST") return new Response("ok");
    let update;
    try {
      update = await request.json();
    } catch (e) {
      return new Response("ok");
    }
    ctx.waitUntil(handle(update, env).catch((e) => console.log("xato", e)));
    return new Response("ok");
  },
};
