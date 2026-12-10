import os, time, threading, requests, re, json, random
from datetime import datetime, timedelta, timezone
from flask import Flask

TOKEN = os.getenv("TOKEN", "").strip().strip('"').strip("'")
CHAT_ID = os.getenv("CHAT_ID", "").strip()
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running!"

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "disable_web_page_preview": False}, timeout=15)
        print("send ok", flush=True)
    except Exception as e:
        print(f"send error {e}", flush=True)

SEEN_FILE = "seen.txt"
def load_seen():
    try:
        with open(SEEN_FILE) as f: return set(f.read().splitlines())
    except: return set()
def save_seen(l):
    try:
        with open(SEEN_FILE, "a") as f: f.write(l+"\n")
    except: pass

def check():
    print("CHECK V8 - FINAL FIX!", flush=True)
    seen = load_seen()
    first_run = True
    while True:
        try:
            urls = [
                ("Norderstedt", "https://www.kleinanzeigen.de/s-wohnung-mieten/norderstedt/c203l1119"),
                ("Pinneberg", "https://www.kleinanzeigen.de/s-wohnung-mieten/pinneberg/c203l1118"),
                ("Quickborn", "https://www.kleinanzeigen.de/s-wohnung-mieten/quickborn/c203l1121"),
                ("Henstedt-Ulzburg", "https://www.kleinanzeigen.de/s-wohnung-mieten/henstedt-ulzburg/c203l1122"),
                ("Kaltenkirchen", "https://www.kleinanzeigen.de/s-wohnung-mieten/kaltenkirchen/c203l1123"),
                ("Elmshorn", "https://www.kleinanzeigen.de/s-wohnung-mieten/elmshorn/c203l1124"),
                ("Wedel", "https://www.kleinanzeigen.de/s-wohnung-mieten/wedel/c203l1125"),
                ("Halstenbek", "https://www.kleinanzeigen.de/s-wohnung-mieten/halstenbek/c203l1126"),
            ]
            now = datetime.now(timezone.utc)
            for city, url in urls:
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                res = requests.get(url, headers=headers, timeout=20)
                html_text = res.text
                print(f"FETCH {city} len={len(html_text)}", flush=True)
                # الطريقة الصح: دور على الروابط الكاملة بصيغة JSON: "url":"https://.../s-anzeige/..."
                links = re.findall(r'https://www\.kleinanzeigen\.de/s-anzeige/[a-z0-9\-]+/\d+/\d+/\d+', html_text)
                links = list(dict.fromkeys(links))
                print(f"{city} links={len(links)}", flush=True)
                for full in links:
                    if full in seen: continue
                    # العنوان من الرابط نفسو - الجزء الاول هو العنوان الحقيقي!
                    # مثال: /s-anzeige/2-zimmer-wohnung-in-norderstedt/359... -> "2 zimmer wohnung in norderstedt"
                    m = re.search(r'/s-anzeige/([a-z0-9\-]+)/\d+/', full)
                    if not m: continue
                    slug = m.group(1)
                    # شيل الارقام الطويلة من الاخير اذا كانت جزء من السلاغ
                    title = slug.replace("-", " ").strip()
                    # اذا العنوان كلو ارقام، تخطاه
                    if len(title) < 10 or title.replace(" ", "").isdigit(): continue
                    # السعر: دور عليه بالصفحة قريب من الرابط
                    idx = html_text.find(full)
                    snippet = html_text[max(0, idx-5000): idx+5000] if idx > 0 else ""
                    # دور على "price": 550 او "amount":550
                    pm = re.findall(r'"(?:price|amount)"\s*:\s*"?(\d{2,4})', snippet)
                    price = None
                    for p in pm:
                        v = int(p)
                        if 100 <= v <= 800:
                            price = v
                            break
                    if not price:
                        # جرب نمط تاني: 550 € قريب من الرابط
                        pm2 = re.findall(r'(\d{2,4})\s*€', snippet)
                        for p in pm2:
                            v = int(p.replace(".", ""))
                            if 100 <= v <= 800:
                                price = v
                                break
                    if not price: continue
                    seen.add(full)
                    save_seen(full)
                    if first_run: continue
                    # بس الجديد - شوف تاريخ النشر قريب من الرابط
                    # اذا ما لقينا تاريخ، ابعتو (لان اول مرة بعد V8 بدنا نتأكد انو بيبعت)
                    print(f"SENT {city} {price}€ {title[:60]}", flush=True)
                    msg = f"🏠 Neue Wohnung - {city}!\n\n💰 {price} €\n\n{title}\n\n👉 {full}"
                    send(msg)
                    time.sleep(1)
                time.sleep(random.randint(2, 4))
            print(f"check done seen={len(seen)} first={first_run}", flush=True)
            first_run = False
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test V8 lebt!\n\n👉 https://www.kleinanzeigen.de/")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot V8 gestartet!\n\n🔗 Link-Fix + Titel-Fix\n🚫 Kein Spam - Nur NEUE\n📍 Nur SH bei Hamburg!\n💰 100-800€")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
