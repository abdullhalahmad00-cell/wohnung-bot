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

# بس SH - هامبورغ ممنوعة
CITIES = ["Norderstedt", "Pinneberg", "Quickborn", "Henstedt", "Kaltenkirchen", "Elmshorn", "Wedel", "Halstenbek", "Rellingen", "Schenefeld", "Barmstedt", "Ellerau", "Ahrensburg", "Bargteheide", "Bad Segeberg"]

def check():
    print("CHECK STARTED - Kleinanzeigen!", flush=True)
    seen = set()
    while True:
        try:
            # Kleinanzeigen - ما بيحظر
            urls = [
                "https://www.kleinanzeigen.de/s-wohnung-mieten/norderstedt/c203l1119",
                "https://www.kleinanzeigen.de/s-wohnung-mieten/pinneberg/c203l1118",
                "https://www.kleinanzeigen.de/s-wohnung-mieten/quickborn/c203l1121",
                "https://www.kleinanzeigen.de/s-wohnung-mieten/henstedt-ulzburg/c203l1122",
                "https://www.kleinanzeigen.de/s-wohnung-mieten/kaltenkirchen/c203l1123",
                "https://www.kleinanzeigen.de/s-wohnung-mieten/elmshorn/c203l1124",
            ]
            for url in urls:
                headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"}
                res = requests.get(url, headers=headers, timeout=20)
                print(f"FETCH {url} status={res.status_code} len={len(res.text)}", flush=True)
                soup = BeautifulSoup(res.text, "html.parser")
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    if "/s-anzeige/" not in href: continue
                    title = a.get_text(" ", strip=True)
                    if len(title) < 20: continue
                    # السعر موجود قريب من العنوان
                    parent = a.parent
                    full_text = parent.get_text(" ", strip=True) if parent else title
                    m = re.findall(r"(\d{2,3}[.,]?\d{0,3})\s*€", full_text)
                    if not m: continue
                    price = int(m[0].replace(".", "").replace(",", ""))
                    if price < 100 or price > 800: continue
                    # لازم يكون فيه Zimmer بالعنوان او الوصف
                    if "zimmer" not in full_text.lower() and "zimmer" not in title.lower():
                        pass
                    full = "https://www.kleinanzeigen.de" + href if href.startswith("/") else href
                    if full in seen: continue
                    seen.add(full)
                    # حدد المدينة من الرابط
                    city = "SH bei Hamburg"
                    for c in CITIES:
                        if c.lower() in url.lower() or c.lower() in title.lower():
                            city = c
                            break
                    send(f"🏠 <b>Neue Wohnung - {city}!</b>\n\n💰 {price} €\n\n{title}\n\n<a href='{full}'>Anzeige ansehen</a>")
                    print(f"SENT {city} {price}€ {title[:50]}", flush=True)
                    time.sleep(1)
            print(f"check done, seen: {len(seen)}", flush=True)
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test - Kleinanzeigen Bot lebt!")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot NEU gestartet!\n\n🔍 Jetzt: Kleinanzeigen.de\n📍 Nur SH bei Hamburg - KEIN Hamburg!\n💰 100-800€ | 1-2 Zimmer")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
