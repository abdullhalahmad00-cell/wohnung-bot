import os, time, threading, requests, re, json, random
from flask import Flask
from bs4 import BeautifulSoup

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
    print("CHECK V9 - ALL LINK FORMS!", flush=True)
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
            for city, url in urls:
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept-Language": "de-DE,de;q=0.9"}
                res = requests.get(url, headers=headers, timeout=20)
                html_text = res.text
                soup = BeautifulSoup(html_text, "html.parser")
                # الطريقة 1: كل <a> بالصفحة
                links = []
                for a in soup.find_all("a", href=True):
                    h = a["href"]
                    if "s-anzeige" in h:
                        links.append(h)
                # الطريقة 2: Regex على كل النص - كل اشكال الرابط
                if not links:
                    links = re.findall(r'(?:https://www\.kleinanzeigen\.de)?/s-anzeige/[^"\s\\\'<>]+', html_text)
                links = list(dict.fromkeys(links))
                print(f"{city} links={len(links)}", flush=True)
                if links:
                    print(f"{city} SAMPLE: {links[0][:150]}", flush=True)
                for raw in links:
                    full = raw if raw.startswith("http") else "https://www.kleinanzeigen.de" + raw
                    full = full.split('"')[0].split("'")[0].split(" ")[0]
                    if full in seen: continue
                    m = re.search(r'/s-anzeige/([a-z0-9\-\_]+)/', full)
                    if not m: continue
                    slug = m.group(1)
                    title = slug.replace("-", " ").replace("_", " ").strip()
                    if len(title) < 10 or title.replace(" ", "").isdigit(): continue
                    # اذا السلاغ فيه ارقام بس، تخطاه
                    if re.match(r'^\d+$', slug): continue
                    idx = html_text.find(raw)
                    snippet = html_text[max(0, idx-5000): idx+5000] if idx > 0 else ""
                    price = None
                    for pat in [r'"price"\s*:\s*"?(\d{2,4})', r'"amount"\s*:\s*(\d{2,4})', r'(\d{2,4})\s*€']:
                        pm = re.findall(pat, snippet)
                        for p in pm:
                            try:
                                v = int(str(p).replace(".", ""))
                                if 100 <= v <= 800:
                                    price = v
                                    break
                            except: pass
                        if price: break
                    if not price: continue
                    seen.add(full)
                    save_seen(full)
                    if first_run: continue
                    print(f"SENT {city} {price}€ {title[:60]}", flush=True)
                    send(f"🏠 Neue Wohnung - {city}!\n\n💰 {price} €\n\n{title}\n\n👉 {full}")
                    time.sleep(1)
                time.sleep(random.randint(2, 4))
            print(f"check done seen={len(seen)} first={first_run}", flush=True)
            first_run = False
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test V9 lebt!\n\n👉 https://www.kleinanzeigen.de/")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot V9 gestartet!\n\n🔍 Sucht ALLE Link-Formen\n📍 Nur SH bei Hamburg!\n💰 100-800€")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
