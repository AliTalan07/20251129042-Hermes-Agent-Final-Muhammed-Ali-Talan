import os
import re
import urllib.parse
import urllib.request
from database import init_db, record_price, log_notification

STORE_URL = os.environ.get("STORE_URL", "http://localhost:8080/magaza_urunler.html")
ENV_PATH = os.path.expanduser("~/.hermes/.env")


def load_env(path=ENV_PATH):
    env = {}
    if not os.path.exists(path):
        return env
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def send_telegram_message(text):
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN")
    users = env.get("TELEGRAM_ALLOWED_USERS", "")
    chat_id = users.split(",")[0].strip() if users else None

    if not token or not chat_id:
        print("[BILGI] ~/.hermes/.env icinde Telegram bilgisi bulunamadi, mesaj sadece loglandi.")
        return False, "ENV eksik"

    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200, f"HTTP {resp.status}"
    except Exception as e:
        return False, str(e)


def fetch_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": "HermesPriceAgent/2.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.read().decode("utf-8")


def parse_products(html):
    products = []
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for card in soup.select(".urun-karti"):
            kod = card.get("data-kod", "").strip()
            ad = card.select_one(".urun-adi").get_text(strip=True)
            fiyat_txt = card.select_one(".fiyat-deger").get_text(strip=True)
            stok = card.select_one(".stok").get_text(strip=True)
            fiyat = float(fiyat_txt.replace(".", "").replace(",", "."))
            if kod and ad:
                products.append({"kod": kod, "ad": ad, "fiyat": fiyat, "stok": stok})
    except ImportError:
        # Fallback: bs4 yoksa regex ile kesintisiz calis
        pattern = re.compile(
            r'data-kod="([^"]+)".*?class="urun-adi">([^<]+)<.*?class="fiyat-deger">([0-9.,]+)<.*?class="stok">([^<]+)<',
            re.S,
        )
        for m in pattern.finditer(html):
            fiyat = float(m.group(3).replace(".", "").replace(",", "."))
            products.append({
                "kod": m.group(1).strip(),
                "ad": m.group(2).strip(),
                "fiyat": fiyat,
                "stok": m.group(4).strip(),
            })
    return products


def run_scan(kaynak="hermes_fallback"):
    init_db()
    html = fetch_html(STORE_URL)
    items = parse_products(html)
    results = []

    for item in items:
        res = record_price(item["kod"], item["ad"], item["fiyat"], item["stok"], kaynak=kaynak)
        if res["should_alert"]:
            msg = (
                f"Fiyat Dustu!\n"
                f"Urun: {res['ad']}\n"
                f"Eski: {res['eski_fiyat']:.0f} TL\n"
                f"Yeni: {res['yeni_fiyat']:.0f} TL\n"
                f"Indirim: %{res['indirim_yuzde']}\n"
                f"Neden: {res['reason']}\n"
                f"Stok: {res['stok']}\n"
                f"Motor: {kaynak}"
            )
            ok, status = send_telegram_message(msg)
            log_notification(
                res["urun_id"],
                res["eski_fiyat"],
                res["yeni_fiyat"],
                res["indirim_yuzde"],
                msg,
                "gonderildi" if ok else f"loglandi ({status})",
                kaynak=kaynak,
            )
            res["telegram_ok"] = ok
            res["telegram_status"] = status
        results.append(res)
    return results


if __name__ == "__main__":
    sonuclar = run_scan(kaynak="yerel_motor")
    for s in sonuclar:
        print(f"{s['ad']}: {s['yeni_fiyat']:.0f} TL (Eski: {s['eski_fiyat']}) -> Alarm={s['should_alert']}")
