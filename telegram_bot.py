import json
import os
import time
import urllib.parse
import urllib.request
from database import init_db, get_all_products, get_product_history, update_target_price
from fiyat_motoru import load_env, run_scan

ENV = load_env()
TOKEN = ENV.get("TELEGRAM_BOT_TOKEN")
ALLOWED = [u.strip() for u in ENV.get("TELEGRAM_ALLOWED_USERS", "").split(",") if u.strip()]


def api_call(method, data=None):
    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    encoded = urllib.parse.urlencode(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=encoded)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_text(chat_id, text):
    api_call("sendMessage", {"chat_id": chat_id, "text": text})


def send_chart_if_available(chat_id, urun_id=1):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        send_text(chat_id, "Grafik icin matplotlib kurulu degil. Kurulum: pip install matplotlib")
        return

    products = [p for p in get_all_products() if p["id"] == urun_id]
    if not products:
        send_text(chat_id, "Urun bulunamadi.")
        return
    p = products[0]
    hist = get_product_history(urun_id, limit=20)
    if len(hist) < 1:
        send_text(chat_id, "Bu urun icin fiyat gecmisi yok.")
        return

    xs = [h["kayit_zamani"][-8:] for h in hist]
    ys = [h["fiyat"] for h in hist]
    chart_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"grafik_{urun_id}.png")

    plt.figure(figsize=(8, 4))
    plt.plot(xs, ys, marker="o", linewidth=2, color="#2563eb")
    plt.axhline(y=p["hedef_fiyat"], color="#dc2626", linestyle="--", label=f"Hedef: {p['hedef_fiyat']:.0f} TL")
    plt.title(f"{p['ad']} - Fiyat Gecmisi")
    plt.ylabel("TL")
    plt.xticks(rotation=30)
    plt.legend()
    plt.tight_layout()
    plt.savefig(chart_path)
    plt.close()

    # Multipart photo upload using requests if available
    try:
        import requests
        with open(chart_path, "rb") as img:
            requests.post(
                f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                data={"chat_id": chat_id, "caption": f"{p['ad']} fiyat grafigi"},
                files={"photo": img},
                timeout=20,
            )
    except ImportError:
        send_text(chat_id, f"Grafik olusturuldu ancak gonderim icin 'requests' gerekli: {chart_path}")


def handle_command(chat_id, text):
    parts = text.strip().split()
    cmd = parts[0].lower()

    if cmd in ("/start", "/yardim"):
        send_text(
            chat_id,
            "Hermes Fiyat Takip v2.0 Komutlari:\n"
            "/durum - Tum urunleri ve fiyatlari gosterir\n"
            "/tara - Simdi fiyat taramasi yapar\n"
            "/hedef <id> <fiyat> - Hedef alarm fiyatini gunceller\n"
            "/grafik [id] - Fiyat degisim grafigi gonderir",
        )
    elif cmd == "/durum":
        lines = ["Guncel Urun Durumlari:"]
        for p in get_all_products():
            lines.append(
                f"#{p['id']} {p['ad']}\n"
                f"   Fiyat: {p['son_fiyat']:.0f} TL | Hedef: {p['hedef_fiyat']:.0f} TL | Min: {p['en_dusuk_fiyat']:.0f} TL"
            )
        send_text(chat_id, "\n".join(lines))
    elif cmd == "/tara":
        res = run_scan(kaynak="telegram_komut")
        alerts = sum(1 for r in res if r["should_alert"])
        send_text(chat_id, f"Tarama tamamlandi. {len(res)} urun kontrol edildi, {alerts} indirim yakalandi.")
    elif cmd == "/hedef" and len(parts) == 3:
        try:
            uid, yeni_hedef = int(parts[1]), float(parts[2])
            update_target_price(uid, yeni_hedef)
            send_text(chat_id, f"#{uid} nolu urunun hedef fiyati {yeni_hedef:.0f} TL olarak guncellendi.")
        except Exception as e:
            send_text(chat_id, f"Hata: {e}\nKullanim: /hedef 1 1900")
    elif cmd == "/grafik":
        uid = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
        send_chart_if_available(chat_id, uid)
    else:
        send_text(chat_id, "Bilinmeyen komut. Liste icin /yardim yaz.")


def main():
    init_db()
    if not TOKEN:
        print("HATA: ~/.hermes/.env icinde TELEGRAM_BOT_TOKEN bulunamadi.")
        return
    print("Hermes cift yonlu Telegram botu dinlemede...")
    offset = 0
    while True:
        try:
            data = api_call("getUpdates", {"timeout": 20, "offset": offset})
            for upd in data.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                chat_id = str(msg.get("chat", {}).get("id", ""))
                text = msg.get("text", "")
                if not chat_id or not text:
                    continue
                if ALLOWED and chat_id not in ALLOWED:
                    continue
                handle_command(chat_id, text)
        except Exception as e:
            print("Polling hatasi:", e)
            time.sleep(3)


if __name__ == "__main__":
    main()
