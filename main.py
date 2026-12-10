import os, time, threading, requests, re, json, random, html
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
        # بدون parse_mode HTML - مشان ما ينكسر الرابط ابدا!
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "disable_web_page_preview": False}, timeout=15)
        print("send ok", flush=True)
    except Exception as e:
        print(f"send error {e}", flush=True)

SEEN_FILE = "seen.txt"
def load_seen():
    try:
        with open(SEEN_FILE, "r") as f:
            return set(f.read().splitlines())
    except:
        return set()

def save_seen(link):
    try:
        with open(SEEN_FILE, "a") as f:
            f.write(link + "\n")
    except:
        pass

def clean_url(u):
    # نظف الرابط من اي " او [ او مسافة
    u = u.split('"')[0].split("'")[0].split(" ")[0].split("\\")[0]
    if not u.startswith("http"):
        u = "https://www.kleinanzeigen.de" + u
    # لازم يكون رابط اعلان حقيقي
    if "/s-anzeige/" not in u:
        return None
    return u

def check():
    print("CHECK V7 - LINK FIX!", flush=True)
    seen = load_seen()
    print(f"Loaded {len(seen)} old", flush=True)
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
                ld_blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html_text, re.DOTALL)
                for block in ld_blocks:
                    try:
                        data = json.loads(block)
                        items = []
                        if isinstance(data, dict) and "itemListElement" in data:
                            items = data["itemListElement"]
                        elif isinstance(data, list):
                            for d in data:
                                if isinstance(d, dict) and "itemListElement" in d:
                                    items.extend(d["itemListElement"])
                        for it in items:
                            item = it.get("item", it)
                            if not isinstance(item, dict): continue
                            title = item.get("name", "")
                            link_raw = item.get("url", "")
                            offers = item.get("offers", {})
                            price_raw = offers.get("price", "") if isinstance(offers, dict) else ""
                            date_str = item.get("datePublished", "") or item.get("dateCreated", "")
                            # فلتر العنوان - اذا فيه ارقام غريبة او "price" تخطاه!
                            if not title or len(title) < 10: continue
                            if "price" in title.lower() or '"]' in title or "1128" in title: continue
                            if title.strip().replace(" ", "").replace("-", "").isdigit(): continue
                            try: price = int(float(str(price_raw).replace(",", ".")))
                            except: continue
                            if price < 100 or price > 800: continue
                            full = clean_url(link_raw)
                            if not full: continue
                            if full in seen: continue
                            seen.add(full)
                            save_seen(full)
                            if first_run: continue
                            if date_str:
                                try:
                                    pub = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                                    if now - pub > timedelta(hours=3):
                                        continue
                                except: pass
                            # نظف العنوان
                            title_clean = title.replace("\n", " ").strip()[:120]
                            print(f"SENT {city} {price}€ {title_clean}", flush=True)
                            # الرابط بسطر لحالو - تليجرام بيعملو قابل للضغط!
                            msg = f"🏠 Neue Wohnung - {city}!\n\n💰 {price} €\n\n{title_clean}\n\n👉 {full}"
                            send(msg)
                            time.sleep(1)
                    except:
                        continue
                time.sleep(random.randint(2, 4))
            print(f"check done seen={len(seen)} first={first_run}", flush=True)
            first_run = False
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test V7 - Link sollte jetzt klickbar sein!\n\n👉 https://www.kleinanzeigen.de/")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot V7 gestartet!\n\n🔗 Link-Fix!\n🚫 Kein Spam mehr!\n📍 Nur NEUE (max 3h) - Nur SH bei Hamburg!\n💰 100-800€")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
