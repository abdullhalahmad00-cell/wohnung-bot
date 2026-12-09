import os, time, threading, requests
from bs4 import BeautifulSoup
from flask import Flask

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
app = Flask(__name__)
seen = set()

SEARCHES = [
    ("Norderstedt", "https://www.kleinanzeigen.de/s-wohnung-mieten/norderstedt/c203l1119+wohnung_mieten.qm_d:45,75+wohnung_mieten.zimmer_d:2,2+wohnung_mieten.preis_d:700,1200"),
    ("Kaltenkirchen", "https://www.kleinanzeigen.de/s-wohnung-mieten/kaltenkirchen/c203l1119+wohnung_mieten.qm_d:45,75+wohnung_mieten.zimmer_d:2,2+wohnung_mieten.preis_d:700,1200"),
    ("Henstedt-Ulzburg", "https://www.kleinanzeigen.de/s-wohnung-mieten/henstedt-ulzburg/c203l1119+wohnung_mieten.qm_d:45,75+wohnung_mieten.zimmer_d:2,2+wohnung_mieten.preis_d:700,1200"),
]

def send(msg):
    if not TOKEN or not CHAT_ID:
        print("Missing TOKEN or CHAT_ID")
        return
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=15)
        print("send status", r.status_code, r.text[:200])
    except Exception as e:
        print("send err", e)

def check():
    headers = {"User-Agent": "Mozilla/5.0"}
    for city, url in SEARCHES:
        try:
            r = requests.get(url, headers=headers, timeout=20)
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.select('a[href*="/s-anzeige/"]'):
                title = a.get_text(" ", strip=True)
                link = a.get("href")
                if not title or len(title) < 10:
                    continue
                full = "https://www.kleinanzeigen.de" + link
                if full in seen:
                    continue
                seen.add(full)
                send(f"🏠 <b>NEU in {city}</b>\n\n{title}\n\n<a href=\"{full}\">Anzeige öffnen</a>")
        except Exception as e:
            print("err", e)

def loop():
    time.sleep(10)
    send("✅ Dein Wohnung-Bot ist gestartet!\nIch suche jetzt in Norderstedt, Kaltenkirchen & Henstedt-Ulzburg (2 Zimmer, 45-75m², 700-1200€)")
    while True:
        check()
        time.sleep(600)

@app.route("/")
def home():
    return "Bot läuft!"

threading.Thread(target=loop, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
