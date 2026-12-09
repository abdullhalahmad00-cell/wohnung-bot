import os, time, threading, requests, re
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
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=15)
        print("send ok", flush=True)
    except Exception as e:
        print(f"send error {e}", flush=True)

# بس Schleswig-Holstein القريب من هامبورغ - هامبورغ ممنوعة!
CITIES = ["Norderstedt", "Pinneberg", "Quickborn", "Henstedt-Ulzburg", "Henstedt", "Ulzburg", "Kaltenkirchen", "Elmshorn", "Wedel", "Halstenbek", "Rellingen", "Schenefeld", "Barmstedt", "Ellerau", "Ahrensburg", "Bargteheide", "Bad Segeberg", "Tangstedt", "Kisdorf", "Hasloh", "Bönningstedt", "Alveslohe", "Wakendorf", "Itzstedt", "Kayhude", "Nahe", "Sülfeld", "Seth", "Oersdorf", "Wrist", "Tornesch", "Uetersen", "Prisdorf", "Heist", "Moorrege", "Appen", "Ellerbek", "Langeln", "Seester", "Friedrichsgabe", "Garstedt", "Glashütte", "Harksheide", "Ulzburg Süd"]

def get_price(text):
    m = re.findall(r"(\d{3,4})\s*€", text.replace(".", ""))
    if m:
        try:
            return int(m[0])
        except:
            return None
    return None

def check():
    seen = set()
    while True:
        try:
            urls = [
                "https://www.wg-gesucht.de/wohnungen-in-Norderstedt.100.2.1.0.html?offer_filter=1&sort_column=0&noDeactivation=1&categories%5B%5D=1&rent_types%5B%5D=0&rMin=100&rMax=800&rmMin=1&rmMax=2",
                "https://www.wg-gesucht.de/wohnungen-in-Pinneberg.101.2.1.0.html?offer_filter=1&sort_column=0&noDeactivation=1&categories%5B%5D=1&rent_types%5B%5D=0&rMin=100&rMax=800&rmMin=1&rmMax=2",
                "https://www.wg-gesucht.de/wohnungen-in-Quickborn.102.2.1.0.html?offer_filter=1&sort_column=0&noDeactivation=1&categories%5B%5D=1&rent_types%5B%5D=0&rMin=100&rMax=800&rmMin=1&rmMax=2",
                "https://www.wg-gesucht.de/wohnungen-in-Hamburg.55.2.1.0.html?offer_filter=1&city_id=55&sort_column=0&noDeactivation=1&categories%5B%5D=1&rent_types%5B%5D=0&rMin=100&rMax=800&rmMin=1&rmMax=2",
            ]
            for url in urls:
                headers = {"User-Agent": "Mozilla/5.0"}
                res = requests.get(url, headers=headers, timeout=20)
                soup = BeautifulSoup(res.text, "html.parser")
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    title = a.get_text(" ", strip=True)
                    if ".html" not in href: continue
                    if "wohnungen-in-" not in href: continue
                    if len(title) < 25: continue
                    if "€" not in title: continue
                    if "Wohnungen (" in title: continue
                    price = get_price(title)
                    if price is None: continue
                    if price < 100 or price > 800: continue
                    # لازم يكون فيه مدينة من SH
                    city_found = None
                    for c in CITIES:
                        if c.lower() in title.lower():
                            city_found = c
                            break
                    if not city_found: continue
                    # اذا العنوان بيبلش بهامبورغ، تجاهلو حتى لو فيه SH
                    if title.strip().lower().startswith("hamburg"): continue
                    if "hamburg-wandsbek" in title.lower(): continue
                    if "hamburg eppendorf" in title.lower(): continue
                    if "hamburg jenfeld" in title.lower(): continue
                    full = "https://www.wg-gesucht.de" + href if href.startswith("/") else href
                    if full in seen: continue
                    seen.add(full)
                    send(f"🏠 <b>Neue Wohnung - {city_found}!</b>\n\n💰 {price} € | 🛏️ 1-2 Zimmer\n\n{title}\n\n<a href='{full}'>Anzeige ansehen</a>")
                    time.sleep(1)
            print("check done, seen:", len(seen), flush=True)
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test - Nur SH bei Hamburg!")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Dein Wohnung-Bot ist gestartet!\n\n🔍 Filter: 1-2 Zimmer | 100-800€\n📍 Nur Schleswig-Holstein bei Hamburg - KEIN Hamburg!")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
