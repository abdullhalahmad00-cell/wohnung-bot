import os, time, threading, requests, re, json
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
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=15)
        print("send ok", flush=True)
    except Exception as e:
        print(f"send error {e}", flush=True)

def check():
    print("CHECK V4 - JSON MODE!", flush=True)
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
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                res = requests.get(url, headers=headers, timeout=20)
                html = res.text
                print(f"FETCH {city} status={res.status_code} len={len(html)}", flush=True)
                # الطريقة الجديدة: دور على الروابط بالـ Regex جوا الـ JSON
                links = re.findall(r'/s-anzeige/[^"\\\' ]+', html)
                # شيل التكرار
                links = list(dict.fromkeys(links))
                print(f"{city} links found: {len(links)}", flush=True)
                # دور على كل العناوين والاسعار بالـ JSON
                # Kleinanzeigen بيحط: "title":"..." و "price":...
                for link in links:
                    # نظف الرابط
                    link = link.replace("\\u002F", "/").split('"')[0].split("'")[0]
                    full = "https://www.kleinanzeigen.de" + link
                    if full in seen: continue
                    # حاول تلاقي السعر قريب من الرابط بالـ HTML
                    idx = html.find(link)
                    snippet = html[max(0, idx-2000): idx+2000] if idx > 0 else ""
                    # دور على سعر بالـ snippet
                    m = re.findall(r'(\d{2,4})\s*€', snippet)
                    price = None
                    for p in m:
                        try:
                            v = int(p.replace(".", ""))
                            if 100 <= v <= 800:
                                price = v
                                break
                        except: pass
                    # اذا ما لقينا سعر بالـ snippet، خد السعر من العنوان العام - ابعتو بدون سعر محدد
                    # دور على العنوان من الرابط نفسو
                    title_part = link.split("/")[-1].replace("-", " ").replace("_", " ")
                    # نظف العنوان
                    title = title_part[:100]
                    if len(title) < 10: continue
                    # اذا ما في سعر، لا تبعت - مشان ما نبعت شي غلط
                    if not price:
                        # جرب طريقة تانية: دور على "amount":XXX
                        m2 = re.findall(r'"amount":\s*(\d+)', snippet)
                        if m2:
                            for p in m2:
                                v = int(p)
                                if 100 <= v <= 800:
                                    price = v
                                    break
                    if not price: continue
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
    send("✅ Test V4 lebt!")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot V4 gestartet!\n\n🔍 NEUE JSON-Methode\n📍 Nur SH bei Hamburg - KEIN Hamburg!\n💰 100-800€ | 1-2 Zimmer")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
