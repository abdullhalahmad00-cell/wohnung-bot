import os, time, threading, requests
from flask import Flask
from bs4 import BeautifulSoup

TOKEN = os.getenv("TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is running!"

def send(msg):
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": msg},
            timeout=15
        )
        print(f"send status {r.status_code}", flush=True)
    except Exception as e:
        print(f"send error {e}", flush=True)

seen = set()

def check_city(city_slug, city_name):
    url = f"https://www.kleinanzeigen.de/s-immobilien/{city_slug}/c195"
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(url, headers=headers, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.select("a[href*='/s-anzeige/']")[:10]:
            link = "https://www.kleinanzeigen.de" + a.get("href")
            title = a.get_text(" ", strip=True)[:120]
            if link in seen or len(title) < 10:
                continue
            seen.add(link)
            send(f"🏠 NEU in {city_name}\n{title}\n{link}")
    except Exception as e:
        print(f"check error {city_name} {e}", flush=True)

def bot_loop():
    print("BOT LOOP STARTED", flush=True)
    if not TOKEN or not CHAT_ID:
        print("Missing TOKEN or CHAT_ID", flush=True)
        return
    send("✅ Dein Wohnung-Bot ist gestartet!\nIch suche jetzt in Norderstedt, Kaltenkirchen & Henstedt-Ulzburg")
    while True:
        check_city("norderstedt", "Norderstedt")
        check_city("kaltenkirchen", "Kaltenkirchen")
        check_city("henstedt-ulzburg", "Henstedt-Ulzburg")
        time.sleep(300)

threading.Thread(target=bot_loop, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
