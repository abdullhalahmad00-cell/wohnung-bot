import os, re, time, random, threading
from collections import Counter
from urllib.parse import urljoin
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
KA_BASE = "https://www.kleinanzeigen.de"
IM_BASE = "https://www.immosuchmaschine.de"
SEEN_FILE = "seen.txt"

# Staedte, die dich interessieren (fuer Quellen, die ganze Landkreise liefern)
WANTED_NAMES = ["norderstedt", "pinneberg", "quickborn", "henstedt", "kaltenkirchen"]
WANTED_PLZ = {"22844", "22846", "22848", "22850", "22851",  # Norderstedt
              "25421",                                       # Pinneberg
              "25451",                                       # Quickborn
              "24558",                                       # Henstedt-Ulzburg
              "24568"}                                       # Kaltenkirchen

# Quelle 1: Kleinanzeigen (URLs im Browser pruefen! Seite muss die richtige Stadt zeigen)
KA_SEARCHES = [
    ("Norderstedt", "https://www.kleinanzeigen.de/s-wohnung-mieten/norderstedt/c203l1119"),
    ("Pinneberg", "https://www.kleinanzeigen.de/s-wohnung-mieten/pinneberg/c203l1118"),
    ("Quickborn", "https://www.kleinanzeigen.de/s-wohnung-mieten/quickborn/c203l1121"),
    ("Henstedt-Ulzburg", "https://www.kleinanzeigen.de/s-wohnung-mieten/henstedt-ulzburg/c203l1122"),
    ("Kaltenkirchen", "https://www.kleinanzeigen.de/s-wohnung-mieten/kaltenkirchen/c203l1123"),
]
# Richtige URLs ohne Code-Aenderung setzen: Render -> Environment -> KA_URLS
# Format: Norderstedt|https://...;Pinneberg|https://...;Quickborn|https://...
_env = os.getenv("KA_URLS", "").strip()
if _env:
    KA_SEARCHES = [tuple(p.strip() for p in item.split("|", 1))
                   for item in _env.split(";") if "|" in item]
# Quelle 2: Immosuchmaschine (sammelt Angebote vieler Portale, pro Landkreis)
IM_SEARCHES = [
    ("Immosuche-Segeberg", "https://www.immosuchmaschine.de/k/segeberg/wohnung-mieten"),
    ("Immosuche-Pinneberg", "https://www.immosuchmaschine.de/k/pinneberg/wohnung-mieten"),
]

app = Flask(__name__)
http = requests.Session()
http.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.5",
})
KA_AD_RE = re.compile(r"/s-anzeige/([^/]+)/(\d+)")
IM_AD_RE = re.compile(r"/expose/(\d+)")

stats = Counter()
info_state = {"rounds": 0, "last_round": "-"}
fails = {}
warned = set()


def log(*a):
    print(*a, flush=True)


def count(ctx, name, key):
    """Im Normalbetrieb in die Statistik, im Probelauf in die Zusammenfassung."""
    if ctx is None:
        stats[f"{name} | {key}"] += 1
    else:
        ctx["summary"].setdefault(name, Counter())[key] += 1


# ---------------------------------------------------------------- Telegram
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


def deliver(tag, city, price, loc, title, link, test=False):
    head = "🧪 TEST - " if test else ""
    log(f"SENT {tag} {city} {price} EUR {loc} {title[:50]}")
    send(f"{head}🏠 Neue Wohnung - {city}! ({tag})\n\n💰 {price} €\n📍 {loc or '?'}\n\n{title}\n\n👉 {link}")


# ---------------------------------------------------------------- seen
def load_seen():
    try:
        with open(SEEN_FILE) as f:
            return set(f.read().split())
    except FileNotFoundError:
        return set()


def mark(seen, ad_id):
    seen.add(ad_id)
    try:
        with open(SEEN_FILE, "a") as f:
            f.write(ad_id + "\n")
    except OSError as e:
        log(f"save_seen error {e}")


# ---------------------------------------------------------------- Helfer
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


def parse_price(text):
    m = re.search(r"€\s*(\d[\d.]*)", text) or re.search(r"(\d[\d.]*)(?:,\d+|,-)?\s*€", text)
    if not m:
        return None
    digits = m.group(1).replace(".", "")
    return int(digits) if digits.isdigit() else None


def judge(price, plz, text):
    """None = passt, sonst Ablehnungsgrund."""
    if price is None:
        return "kein_preis"
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return "preis_ausserhalb"
    if plz and not plz.startswith(PLZ_PREFIXES):
        return "plz_ausserhalb"
    if BLOCKED.search(text or ""):
        return "gesperrte_stadt"
    return None


# ---------------------------------------------------------------- Kleinanzeigen
def ka_list(html):
    cut = html.lower().find("ähnliche anzeigen")
    if cut > 0:
        html = html[:cut]
    soup = BeautifulSoup(html, "html.parser")
    page_title = soup.title.get_text(" ", strip=True) if soup.title else ""
    ads = {}
    for a in soup.find_all("a", href=True):
        m = KA_AD_RE.search(a["href"])
        if not m:
            continue
        href = a["href"].split("?")[0]
        link = href if href.startswith("http") else KA_BASE + href
        ads.setdefault(m.group(2), (m.group(1), link))
    return ads, page_title


def ka_details(url):
    html = fetch(url)
    if html is None:
        return None
    soup = BeautifulSoup(html, "html.parser")

    def text(sel):
        el = soup.select_one(sel)
        return el.get_text(" ", strip=True) if el else ""

    price_txt, loc = text("#viewad-price"), text("#viewad-locality")
    price = parse_price(price_txt)
    if price is None:
        m = re.search(r"\d[\d.]*", price_txt)
        price = int(m.group().replace(".", "")) if m else None
    m = re.search(r"\b\d{5}\b", loc)
    return {"title": text("#viewad-title"), "price": price,
            "plz": m.group() if m else None, "loc": loc}


def process_ka(city, url, seen, ready, ctx=None):
    html = fetch(url)
    if html is None:
        count(ctx, city, "fetch_fehler")
        return
    ads, page_title = ka_list(html)
    log(f"{city} ads={len(ads)} seitentitel='{page_title[:70]}'")
    if ctx is not None:
        ctx["summary"].setdefault(city, Counter())["gelesen"] = len(ads)
        ctx["titles"][city] = page_title[:70]
    # Schutz: Seite muss wirklich die richtige Stadt zeigen
    if city.lower() not in page_title.lower():
        count(ctx, city, "falsche_stadt_uebersprungen")
        log(f"WARNUNG {city}: Seitentitel passt nicht -> uebersprungen ('{page_title[:60]}')")
        if ctx is None and city not in warned:
            warned.add(city)
            send(f"⚠️ Kleinanzeigen-URL fuer {city} zeigt die falsche Stadt:\n'{page_title[:80]}'\n"
                 "Bitte richtige URL in Render (KA_URLS) setzen.")
        return
    first = ctx is None and city not in ready
    checked = 0
    for ad_id, (slug, link) in ads.items():
        if ctx is None and ad_id in seen:
            continue
        if ctx is not None and (ctx["sent"] >= ctx["max"] or checked >= 6):
            break
        if BLOCKED.search(slug.replace("-", " ")):
            if ctx is None:
                mark(seen, ad_id)
            continue
        if first:
            mark(seen, ad_id)
            continue
        checked += 1
        d = ka_details(link)
        if d is None:
            count(ctx, city, "detail_fehler")
            if ctx is None:
                fails[ad_id] = fails.get(ad_id, 0) + 1
                if fails[ad_id] >= 3:
                    mark(seen, ad_id)
            continue
        if ctx is None:
            mark(seen, ad_id)
        count(ctx, city, "neu" if ctx is None else "geprueft")
        reason = judge(d["price"], d["plz"], d["loc"])
        if reason:
            count(ctx, city, "rej_" + reason)
            log(f"REJECT {reason} | {city} {ad_id} preis={d['price']} plz={d['plz']} "
                f"loc='{d['loc']}' titel='{d['title'][:40]}'")
            continue
        count(ctx, city, "gesendet")
        deliver("Kleinanzeigen", city, d["price"], d["loc"] or d["plz"],
                d["title"] or slug.replace("-", " "), link, test=ctx is not None)
        if ctx is not None:
            ctx["sent"] += 1
        time.sleep(2)
    if ads and ctx is None:
        ready.add(city)


# ---------------------------------------------------------------- Immosuchmaschine
def im_list(html):
    """Liest Anzeigenkarten direkt von der Listenseite. Gibt (ads, anzahl_links) zurueck."""
    soup = BeautifulSoup(html, "html.parser")
    ads, n_links = {}, 0
    for a in soup.find_all("a", href=True):
        m = IM_AD_RE.search(a["href"])
        if not m:
            continue
        ad_id = "im" + m.group(1)
        if ad_id in ads:
            continue
        n_links += 1
        card, text, found = a, "", False
        for _ in range(7):
            if card.parent is None:
                break
            card = card.parent
            t = card.get_text(" ", strip=True)
            if len(t) > 1500:
                break
            text = t
            if "€" in t and re.search(r"\b\d{5}\b", t):
                found = True
                break
        if not found:
            continue
        heading = card.find(["h2", "h3"])
        title = (heading.get_text(" ", strip=True) if heading else "") \
            or a.get_text(" ", strip=True) or text[:80]
        plz = re.search(r"\b(\d{5})\b", text).group(1)
        ads[ad_id] = {"title": title, "price": parse_price(text), "plz": plz,
                      "text": text, "link": urljoin(IM_BASE, a["href"]).split("#")[0]}
    return ads, n_links


def process_im(name, url, seen, ready, ctx=None):
    html = fetch(url)
    if html is None:
        count(ctx, name, "fetch_fehler")
        return
    ads, n_links = im_list(html)
    log(f"{name} ads={len(ads)} (links={n_links})")
    if ctx is not None:
        ctx["summary"].setdefault(name, Counter())["gelesen"] = len(ads)
    if n_links and not ads:
        log(f"{name}: Links gefunden, aber keine Karte lesbar -> Seitenaufbau pruefen")
    first = ctx is None and name not in ready
    for ad_id, a in ads.items():
        if ctx is None and ad_id in seen:
            continue
        if ctx is not None and ctx["sent"] >= ctx["max"]:
            break
        if first:
            mark(seen, ad_id)
            continue
        wanted = a["plz"] in WANTED_PLZ or any(n in a["text"].lower() for n in WANTED_NAMES)
        if ctx is None:
            mark(seen, ad_id)
        if not wanted:
            count(ctx, name, "rej_andere_stadt")
            continue
        count(ctx, name, "neu" if ctx is None else "geprueft")
        reason = judge(a["price"], a["plz"], a["text"])
        if reason:
            count(ctx, name, "rej_" + reason)
            log(f"REJECT {reason} | {name} {ad_id} preis={a['price']} plz={a['plz']} "
                f"titel='{a['title'][:40]}'")
            continue
        count(ctx, name, "gesendet")
        deliver("Immosuche", name, a["price"], a["plz"], a["title"], a["link"],
                test=ctx is not None)
        if ctx is not None:
            ctx["sent"] += 1
        time.sleep(2)
    if ads and ctx is None:
        ready.add(name)


# ---------------------------------------------------------------- Hauptschleife
def check():
    log("CHECK gestartet")
    seen, ready = load_seen(), set()
    while True:
        for kind, name, url in ([("ka", n, u) for n, u in KA_SEARCHES] +
                                [("im", n, u) for n, u in IM_SEARCHES]):
            try:
                (process_ka if kind == "ka" else process_im)(name, url, seen, ready)
            except Exception as e:
                log(f"{name} error {e}")
            time.sleep(random.randint(3, 6))
        info_state["rounds"] += 1
        info_state["last_round"] = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        log(f"Runde fertig seen={len(seen)} ready={len(ready)}/{len(KA_SEARCHES) + len(IM_SEARCHES)}")
        time.sleep(INTERVAL)


# ---------------------------------------------------------------- Probelauf
probe_state = {"running": False}


def run_probe():
    probe_state["running"] = True
    ctx = {"max": 3, "sent": 0, "summary": {}, "titles": {}}
    try:
        for kind, name, url in ([("ka", n, u) for n, u in KA_SEARCHES] +
                                [("im", n, u) for n, u in IM_SEARCHES]):
            try:
                (process_ka if kind == "ka" else process_im)(name, url, set(), set(), ctx)
            except Exception as e:
                log(f"probe {name} error {e}")
            time.sleep(2)
        lines = [f"🔎 Probe fertig (max {MAX_PRICE} €), {ctx['sent']} Test-Anzeige(n) gesendet"]
        for name, c in ctx["summary"].items():
            lines.append(f"• {name}: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items())))
        for name, t in ctx["titles"].items():
            lines.append(f"  Seite {name}: {t}")
        send("\n".join(lines))
    finally:
        probe_state["running"] = False


@app.route("/")
def home():
    return "Bot is running!"


@app.route("/test")
def test():
    ok = send("✅ Test: der Bot lebt und Telegram funktioniert!")
    return "gesendet!" if ok else "FEHLER: siehe Logs (TOKEN/CHAT_ID pruefen)", (200 if ok else 500)


@app.route("/probe")
def probe():
    if probe_state["running"]:
        return "Probe laeuft schon..."
    threading.Thread(target=run_probe, daemon=True).start()
    return "Probe gestartet - Ergebnis kommt in ca. 1-2 Minuten per Telegram."


@app.route("/status")
def status():
    lines = [f"MAX_PRICE: {MAX_PRICE}  MIN_PRICE: {MIN_PRICE}  INTERVAL: {INTERVAL}",
             f"rounds: {info_state['rounds']}  last_round: {info_state['last_round']}", ""]
    lines += [f"{k}: {v}" for k, v in sorted(stats.items())]
    return "<pre>" + "\n".join(lines) + "</pre>"


if __name__ == "__main__":
    threading.Thread(
        target=lambda: (time.sleep(3), send(
            f"✅ Bot gestartet\n📍 PLZ 22-25\n🚫 Kein Düsseldorf/Köln\n💰 {MIN_PRICE}-{MAX_PRICE} € | nur NEUE\n"
            "🔎 /probe testet alle Quellen sofort")),
        daemon=True,
    ).start()
    threading.Thread(target=check, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
