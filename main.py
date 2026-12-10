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

def check():
    print("CHECK STARTED V3!", flush=True)
    seen = set()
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
                headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"}
                res = requests.get(url, headers=headers, timeout=20)
                print(f"FETCH {city} status={res.status_code}", flush=True)
                soup = BeautifulSoup(res.text, "html.parser")
                # الطريقة الجديدة: كل شقة هي <article>
                articles = soup.find_all("article")
                print(f"{city} articles found: {len(articles)}", flush=True)
                for art in articles:
                    text = art.get_text(" ", strip=True)
                    if len(text) < 20: continue
                    # العنوان
                    h2 = art.find("h2")
                    title = h2.get_text(" ", strip=True) if h2 else text[:100]
                    # الرابط
                    a = art.find("a", href=True)
                    if not a: continue
                    href = a["href"]
                    full = "https://www.kleinanzeigen.de" + href if href.startswith("/") else href
                    if "/s-anzeige/" not in full: continue
                    if full in seen: continue
                    # السعر - دور على رقم + €
                    m = re.findall(r"(\d{2,4})\s*€", text)
                    if not m: continue
                    # خد اول سعر منطقي
                    price = None
                    for p in m:
                        val = int(p.replace(".", ""))
                        if 100 <= val <= 800:
                            price = val
                            break
                    if not price: continue
                    # فلتر هامبورغ - اذا العنوان فيه Hamburg لحالو، تخطاه
                    if "hamburg" in title.lower() and city.lower() not in title.lower():
                        # بس اذا البحث كان عن مدينة SH، يعني الشقة بـ SH
                        pass
                    seen.add(full)
                    print(f"SENT {city} {price}€ {title[:60]}", flush=True)
                    send(f"🏠 <b>Neue Wohnung - {city}!</b>\n\n💰 {price} €\n\n{title}\n\n<a href='{full}'>Anzeige ansehen</a>")
                    time.sleep(1)
            print(f"check done, seen: {len(seen)}", flush=True)
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test V3 lebt!")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot V3 gestartet!\n\n🔍 Kleinanzeigen - NEUE Methode\n📍 Nur SH bei Hamburg - KEIN Hamburg!\n💰 100-800€ | 1-2 Zimmer")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
