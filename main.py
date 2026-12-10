import os, time, threading, requests, re, random
from flask import Flask
from bs4 import BeautifulSoup

TOKEN = os.getenv("TOKEN", "").strip().strip('"').strip("'")
CHAT_ID = os.getenv("CHAT_ID", "").strip()
app = Flask(__name__)

@app.route('/')
def home(): return "Bot FINAL is running!"

def send(msg):
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": msg, "disable_web_page_preview": False}, timeout=15)
        print("send ok", flush=True)
    except Exception as e: print(f"send error {e}", flush=True)

SEEN_FILE = "seen.txt"
def load_seen():
    try:
        with open(SEEN_FILE) as f: return set(f.read().splitlines())
    except: return set()
def save_seen(l):
    try:
        with open(SEEN_FILE, "a") as f: f.write(l+"\n")
    except: pass

def get_details(full):
    try:
        r = requests.get(full, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        html = r.text
        price = None
        for p in re.findall(r'"price"\s*:\s*"?(\d{2,4})', html.lower()):
            v = int(p)
            if 100 <= v <= 800: price = v; break
        plz = None
        m = re.findall(r'\b(228\d\d|229\d\d|254\d\d|245\d\d|253\d\d|255\d\d|238\d\d)\b', html)
        if m: plz = m[0]
        return price, plz
    except: return None, None

def check():
    print("CHECK FINAL!", flush=True)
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
                res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
                html_text = res.text
                cut = html_text.lower().find("ähnliche anzeigen")
                if cut > 0: html_text = html_text[:cut]
                soup = BeautifulSoup(html_text, "html.parser")
                links = list(dict.fromkeys([a["href"] for a in soup.find_all("a", href=True) if "s-anzeige" in a["href"]]))
                print(f"{city} links={len(links)}", flush=True)
                for raw in links:
                    full = raw if raw.startswith("http") else "https://www.kleinanzeigen.de" + raw
                    full = full.split('"')[0].split("'")[0].split(" ")[0]
                    if full in seen: continue
                    m = re.search(r'/s-anzeige/([a-z0-9\-\_]+)/', full)
                    if not m: continue
                    title = m.group(1).replace("-", " ").replace("_", " ").strip()
                    if len(title) < 10 or title.replace(" ", "").isdigit(): continue
                    if re.search(r'\b(düsseldorf|duesseldorf|köln|cologne)\b', title.lower()):
                        seen.add(full); save_seen(full); continue
                    if first_run:
                        seen.add(full); save_seen(full); continue
                    price, plz = get_details(full)
                    seen.add(full); save_seen(full)
                    if not price or not (100 <= price <= 800): continue
                    if plz and not (plz.startswith("22") or plz.startswith("23") or plz.startswith("24") or plz.startswith("25")): continue
                    print(f"SENT {city} {price}€ PLZ {plz} {title[:50]}", flush=True)
                    send(f"🏠 Neue Wohnung - {city}!\n\n💰 {price} €\n📍 PLZ {plz}\n\n{title}\n\n👉 {full}")
                    time.sleep(2)
                time.sleep(random.randint(2, 4))
            print(f"check done seen={len(seen)} first={first_run}", flush=True)
            first_run = False
        except Exception as e: print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test FINAL lebt!")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot FINAL gestartet!\n\n✅ Nur SH 22xxx-25xxx\n🚫 Kein Düsseldorf\n💰 100-800€ | Nur NEUE")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
