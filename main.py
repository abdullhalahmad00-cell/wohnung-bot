import os, re, time, random, threading
import requests
from flask import Flask
from bs4 import BeautifulSoup

TOKEN = os.getenv("TOKEN", "").strip().strip("\"'")
CHAT_ID = os.getenv("CHAT_ID", "").strip()
INTERVAL = int(os.getenv("INTERVAL", "300"))  # Sekunden zwischen den Runden
MIN_PRICE = int(os.getenv("MIN_PRICE", "100"))
MAX_PRICE = int(os.getenv("MAX_PRICE", "800"))
PLZ_PREFIXES = ("22", "23", "24", "25")
BLOCKED = re.compile(r"\b(düsseldorf|duesseldorf|köln|koeln|cologne)\b", re.I)
BASE = "https://www.kleinanzeigen.de"
SEEN_FILE = "seen.txt"

# WICHTIG: Die URLs selbst auf kleinanzeigen.de bauen:
# Stadt suchen -> Filter setzen -> "Neueste zuerst" -> URL aus dem Browser kopieren.
SEARCHES = [
    ("Norderstedt", "https://www.kleinanzeigen.de/s-wohnung-mieten/norderstedt/c203l1119"),
    ("Pinneberg", "https://www.kleinanzeigen.de/s-wohnung-mieten/pinneberg/c203l1118"),
    ("Henstedt-Ulzburg", "https://www.kleinanzeigen.de/s-wohnung-mieten/henstedt-ulzburg/c203l1122"),
    ("Kaltenkirchen", "https://www.kleinanzeigen.de/s-wohnung-mieten/kaltenkirchen/c203l1123"),
]

app = Flask(__name__)
http = requests.Session()
http.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.5",
})
AD_RE = re.compile(r"/s-anzeige/([^/]+)/(\d+)")


def log(*a):
    print(*a, flush=True)


@app.route("/")
def home():
    return "Bot is running!"


def send(msg):
    if not TOKEN or not CHAT_ID:
        log("TOKEN oder CHAT_ID fehlt")
        return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": msg},
            timeout=15,
        )
        if r.ok:
            log("send ok")
            return True
        log(f"send failed {r.status_code} {r.text[:200]}")
    except requests.RequestException as e:
        log(f"send error {e}")
    return False


def load_seen():
    try:
        with open(SEEN_FILE) as f:
            return set(f.read().split())
    except FileNotFoundError:
        return set()


def save_seen(ad_id):
    try:
        with open(SEEN_FILE, "a") as f:
            f.write(ad_id + "\n")
    except OSError as e:
        log(f"save_seen error {e}")


def fetch(url):
    try:
        r = http.get(url, timeout=20)
    except requests.RequestException as e:
        log(f"fetch error {url[:70]} {e}")
        return None
    if r.status_code != 200:
        log(f"HTTP {r.status_code} fuer {url[:80]}")
        return None
    return r.text


def list_ads(html):
    cut = html.lower().find("ähnliche anzeigen")
    if cut > 0:
        html = html[:cut]
    soup = BeautifulSoup(html, "html.parser")
    ads = {}
    for a in soup.find_all("a", href=True):
        m = AD_RE.search(a["href"])
        if not m:
            continue
        href = a["href"].split("?")[0]
        link = href if href.startswith("http") else BASE + href
        ads.setdefault(m.group(2), (m.group(1), link))
    return ads


def get_details(url):
    html = fetch(url)
    if html is None:
        return None
    soup = BeautifulSoup(html, "html.parser")

    def text(sel):
        el = soup.select_one(sel)
        return el.get_text(" ", strip=True) if el else ""

    price_txt, loc = text("#viewad-price"), text("#viewad-locality")
    m = re.search(r"\d[\d.]*", price_txt)
    price = int(m.group().replace(".", "").strip()) if m else None
    m = re.search(r"\b\d{5}\b", loc)
    return {"title": text("#viewad-title"), "price": price,
            "plz": m.group() if m else None, "loc": loc}


fails = {}
stats = {"rounds": 0, "new_ads": 0, "sent": 0, "no_price": 0, "rej_price": 0,
         "rej_plz": 0, "rej_blocked": 0, "detail_fail": 0, "last_round": "-"}


@app.route("/test")
def test():
    ok = send("✅ Test: der Bot lebt und Telegram funktioniert!")
    return "gesendet!" if ok else "FEHLER: siehe Logs (TOKEN/CHAT_ID pruefen)", (200 if ok else 500)


@app.route("/status")
def status():
    lines = [f"{k}: {v}" for k, v in stats.items()]
    return "<pre>" + "\n".join(lines) + "</pre>"


def process_city(city, url, seen, ready):
    html = fetch(url)
    if html is None:
        return
    ads = list_ads(html)
    log(f"{city} ads={len(ads)}")
    first = city not in ready
    for ad_id, (slug, link) in ads.items():
        if ad_id in seen:
            continue
        if first or BLOCKED.search(slug.replace("-", " ")):
            seen.add(ad_id)
            save_seen(ad_id)
            continue
        d = get_details(link)
        if d is None:  # Fehler -> naechste Runde nochmal, nach 3 Versuchen aufgeben
            fails[ad_id] = fails.get(ad_id, 0) + 1
            stats["detail_fail"] += 1
            log(f"NEU {city} {ad_id}: Detailseite fehlgeschlagen (Versuch {fails[ad_id]})")
            if fails[ad_id] >= 3:
                seen.add(ad_id)
                save_seen(ad_id)
            continue
        seen.add(ad_id)
        save_seen(ad_id)
        stats["new_ads"] += 1
        price, plz = d["price"], d["plz"]
        info = f"{city} {ad_id} preis={price} plz={plz} loc='{d['loc']}' titel='{d['title'][:40]}'"
        if price is None:
            stats["no_price"] += 1
            log(f"REJECT kein Preis gelesen | {info}")
            continue
        if not (MIN_PRICE <= price <= MAX_PRICE):
            stats["rej_price"] += 1
            log(f"REJECT Preis ausserhalb {MIN_PRICE}-{MAX_PRICE} | {info}")
            continue
        if plz and not plz.startswith(PLZ_PREFIXES):
            stats["rej_plz"] += 1
            log(f"REJECT PLZ ausserhalb | {info}")
            continue
        if BLOCKED.search(d["loc"]):
            stats["rej_blocked"] += 1
            log(f"REJECT gesperrte Stadt | {info}")
            continue
        stats["sent"] += 1
        title = d["title"] or slug.replace("-", " ")
        log(f"SENT {city} {price} EUR PLZ {plz} {title[:50]}")
        send(f"🏠 Neue Wohnung - {city}!\n\n💰 {price} €\n📍 {d['loc'] or plz or '?'}\n\n{title}\n\n👉 {link}")
        time.sleep(2)
    if ads:
        ready.add(city)


def check():
    log("CHECK gestartet")
    seen, ready = load_seen(), set()
    while True:
        for city, url in SEARCHES:
            try:
                process_city(city, url, seen, ready)
            except Exception as e:
                log(f"{city} error {e}")
            time.sleep(random.randint(3, 6))
        stats["rounds"] += 1
        stats["last_round"] = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        log(f"Runde fertig seen={len(seen)} ready={len(ready)}/{len(SEARCHES)} stats={stats}")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    threading.Thread(
        target=lambda: (time.sleep(3), send("✅ Bot gestartet\n📍 PLZ 22-25\n🚫 Kein Düsseldorf/Köln\n💰 100-800 € | nur NEUE")),
        daemon=True,
    ).start()
    threading.Thread(target=check, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
