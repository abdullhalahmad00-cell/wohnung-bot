import os, time, threading, requests, re, random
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

# بس هاد الـ PLZ مسموح! كلها SH قريب من هامبورغ!
ALLOWED_PLZ = ["228", "229", "254", "245", "253", "2284", "2285", "2542", "2545", "2455", "2456", "2533", "2288", "2546", "2547", "2549", "255", "238", "239"]
# مدن ممنوعة نهائيا - حتى لو اجت بالغلط
BLOCKED = ["düsseldorf", "duesseldorf", "köln", "cologne", "essen", "duisburg", "dortmund", "bochum", "wuppertal", "mönchengladbach", "krefeld", "oberhausen", "hagen", "berlin", "münchen", "munich", "frankfurt", "stuttgart", "hannover", "bremen", "leipzig", "dresden", "nürnberg"]
ALLOWED_CITIES = ["norderstedt", "pinneberg", "quickborn", "henstedt", "kaltenkirchen", "elmshorn", "wedel", "halstenbek", "rellingen", "schenefeld", "barmstedt", "ellerau", "ahrensburg", "bargteheide", "bad segeberg", "tornesch", "uetersen", "glinde"]

SEEN_FILE = "seen.txt"
def load_seen():
    try:
        with open(SEEN_FILE) as f: return set(f.read().splitlines())
    except: return set()
def save_seen(l):
    try:
        with open(SEEN_FILE, "a") as f: f.write(l+"\n")
    except: pass

def check_ad_page(full):
    """افتح صفحة الشقة وجيب السعر والمدينة والـ PLZ الحقيقية"""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        r = requests.get(full, headers=headers, timeout=15)
        html = r.text.lower()
        # 1. اذا فيها مدينة ممنوعة، ارفض فورا
        for b in BLOCKED:
            if b in html[:5000] or b in full.lower():
                return None, None, f"BLOCKED CITY {b}"
        # 2. السعر
        price = None
        m = re.findall(r'"price"\s*:\s*"?(\d{2,4})', html)
        for p in m:
            v = int(p)
            if 100 <= v <= 1200:
                price = v
                break
        if not price:
            m2 = re.findall(r'(\d{2,4})\s*€', html)
            for p in m2:
                v = int(p.replace(".", ""))
                if 100 <= v <= 800:
                    price = v
                    break
        # 3. الـ PLZ - دور على 5 ارقام
        plz_list = re.findall(r'\b(22\d{3}|23\d{3}|24\d{3}|25\d{3})\b', html)
        plz = plz_list[0] if plz_list else None
        # 4. المدينة من الصفحة
        city_found = None
        for c in ALLOWED_CITIES:
            if c in html[:8000]:
                city_found = c
                break
        return price, (plz, city_found), None
    except Exception as e:
        return None, None, str(e)

def check():
    print("CHECK V11 - NUR SH! KEIN DÜSSELDORF!", flush=True)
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
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                res = requests.get(url, headers=headers, timeout=20)
                html_text = res.text
                soup = BeautifulSoup(html_text, "html.parser")
                # بس الروابط يلي بالنتائج الرئيسية - قبل قسم "Ähnliche Anzeigen"
                # اقطع الصفحة عند "Ähnliche" مشان ما ناخد دوسلدورف
                cut_idx = html_text.lower().find("ähnliche anzeigen")
                if cut_idx > 0:
                    html_text = html_text[:cut_idx]
                    soup = BeautifulSoup(html_text, "html.parser")
                links = []
                for a in soup.find_all("a", href=True):
                    h = a["href"]
                    if "s-anzeige" in h:
                        links.append(h)
                if not links:
                    links = re.findall(r'(?:https://www\.kleinanzeigen\.de)?/s-anzeige/[^"\s\\\'<>]+', html_text)
                links = list(dict.fromkeys(links))
                print(f"{city} links={len(links)}", flush=True)
                for raw in links:
                    full = raw if raw.startswith("http") else "https://www.kleinanzeigen.de" + raw
                    full = full.split('"')[0].split("'")[0].split(" ")[0]
                    if full in seen: continue
                    m = re.search(r'/s-anzeige/([a-z0-9\-\_]+)/', full)
                    if not m: continue
                    title = m.group(1).replace("-", " ").replace("_", " ").strip()
                    if len(title) < 10 or title.replace(" ", "").isdigit(): continue
                    # فلتر سريع بالعنوان - اذا فيه دوسلدورف، تخطاه فورا
                    low = title.lower()
                    if any(b in low for b in BLOCKED):
                        print(f"SKIP BLOCKED TITLE {title[:50]}", flush=True)
                        seen.add(full); save_seen(full)
                        continue
                    if first_run:
                        seen.add(full); save_seen(full)
                        continue
                    print(f"NEW CHECK {city} {title[:50]}", flush=True)
                    price, loc, err = check_ad_page(full)
                    if err:
                        print(f"SKIP {err} {title[:40]}", flush=True)
                        seen.add(full); save_seen(full)
                        continue
                    plz, city_found = loc if loc else (None, None)
                    # لازم الـ PLZ يكون بـ SH قريب من هامبورغ (22xxx - 25xxx) ومو 40xxx تبع دوسلدورف
                    if plz:
                        if not (plz.startswith("22") or plz.startswith("23") or plz.startswith("24") or plz.startswith("25")):
                            print(f"SKIP WRONG PLZ {plz} {title[:50]}", flush=True)
                            seen.add(full); save_seen(full)
                            continue
                    else:
                        # اذا ما لقينا PLZ، لازم المدينة تكون مسموحة
                        if city_found is None:
                            print(f"SKIP NO CITY {title[:50]}", flush=True)
                            seen.add(full); save_seen(full)
                            continue
                    if not price:
                        print(f"SKIP NO PRICE {title[:50]}", flush=True)
                        seen.add(full); save_seen(full)
                        continue
                    if price < 100 or price > 800:
                        print(f"SKIP PRICE {price}€ {title[:50]}", flush=True)
                        seen.add(full); save_seen(full)
                        continue
                    seen.add(full); save_seen(full)
                    real_city = city_found.capitalize() if city_found else city
                    print(f"SENT {real_city} {price}€ PLZ {plz} {title[:60]}", flush=True)
                    send(f"🏠 Neue Wohnung - {real_city}!\n\n💰 {price} €\n📍 PLZ {plz}\n\n{title}\n\n👉 {full}")
                    time.sleep(2)
                time.sleep(random.randint(2, 4))
            print(f"check done seen={len(seen)} first={first_run}", flush=True)
            first_run = False
        except Exception as e:
            print(f"check error {e}", flush=True)
        time.sleep(120)

@app.route('/test')
def test():
    send("✅ Test V11 lebt!\n\n👉 https://www.kleinanzeigen.de/")
    return "sent!"

if __name__ == "__main__":
    threading.Thread(target=lambda: (time.sleep(3), send("✅ Bot V11 gestartet!\n\n🚫 KEIN Düsseldorf mehr!\n✅ Nur SH - PLZ 22xxx-25xxx bei Hamburg!\n💰 100-800€")), daemon=True).start()
    threading.Thread(target=check, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
