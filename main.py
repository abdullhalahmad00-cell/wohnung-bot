import os, time, threading, requests
from flask import Flask
from bs4 import BeautifulSoup

TOKEN = os.getenv("TOKEN", "").strip().strip('"').strip("'")
CHAT_ID = os.getenv("CHAT_ID", "").strip()
print(f"TOKEN check: starts {TOKEN[:10]} ends {TOKEN[-4:]} len {len(TOKEN)}", flush=True)

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running!"

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        r = requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=15)
        print(f"send status {r.status_code} {r.text[:200]}", flush=True)
        return r
    except Exception as e:
        print(f"send error {e}", flush=True)

def check_wg():
    seen = set()
    while True:
        try:
            # WG-Gesucht Hamburg 2-3 Zimmer bis 1200€
            urls = [
                "https://www.wg-gesucht.de/wohnungen-in-Hamburg.55.2.1.0.html?offer_filter=1&city_id=55&sort_column=0&noDeactivation=1&categories%5B%5D=1&rent_types%5B%5D=0&sMin=40&sMax=99&rMin=0&rMax=1200&rmMin=2&rmMax=3",
            ]
            for url in urls:
                headers = {"User-Agent": "Mozilla/5.0"}
                res = requests.get(url, headers=headers, timeout=20)
                soup = BeautifulSoup(res.text, "html.parser")
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    if "/wohnungen-in-Hamburg" in href and ".html" in href:
                        full = "https://www.wg-gesucht.de" + href if href.startswith("/") else href
                        title = a.get_text(strip=True)
                        if title and len(title) > 10 and full not in seen:
                            seen.add(full)
                            send(f"🏠 <b>Neue Wohnung Hamburg!</b>\n\n{title}\n\n<a href='{full}'>Anzeige ansehen</a>")
                            time.sleep(1)
            print("check done", flush=True)
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Dein Wohnung-Bot ist gestartet!")
    return "sent!"

if __name__ == "__main__":
    # ابعت رسالة بداية فورا
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Dein Wohnung-Bot ist gestartet!")), daemon=True).start()
    threading.Thread(target=check_wg, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
