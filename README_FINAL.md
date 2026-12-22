# Hermes Otonom Fiyat Takip Ajanı — Final Sürümü (v2.0)

**Hazırlayan:** 20251129042 - Muhammed Ali Talan

## Vize -> Final Yenilikleri
1. **SQLite Veritabanı (`fiyat_takip.db`):** `urunler`, `fiyat_gecmisi` ve `bildirim_loglari` tabloları.
2. **Çoklu Ürün & Hedef Fiyat:** Tek ürün yerine 3 ürün aynı anda izlenir; minimum indirim yüzdesi veya hedef fiyat yakalandığında alarm üretilir.
3. **Çift Yönlü Telegram Bot (`telegram_bot.py`):** `/durum`, `/tara`, `/hedef <id> <fiyat>`, `/grafik [id]` komutları.
4. **Canlı Web Dashboard (`dashboard.py`):** Flask + Chart.js arayüzü (`http://localhost:5000`). Tek tıkla **-%22 İndir**, **Şimdi Tara** ve **Hedef Fiyat Güncelle** özellikleri.
5. **Fallback / Hata Toleransı:** `HTTP 429` API limiti veya `BeautifulSoup4` eksikliğinde bile sistem durmadan yerel motor ve regex ayrıştırıcı ile çalışmaya devam eder.

## Kurulum ve Çalıştırma (WSL / Ubuntu)
```bash
pip install flask beautifulsoup4 requests matplotlib
chmod +x baslat.sh
./baslat.sh
```

Ardından tarayıcıda aç:
- **Dashboard:** `http://localhost:5000`
- **Demo Mağaza:** `http://localhost:8080/magaza_urunler.html`

## Canlı Sunumda Tek Tık Demo
1. Dashboard'ı aç (`http://localhost:5000`).
2. Herhangi bir ürün satırındaki **`-%22 İndir`** butonuna bas.
3. Sistem mağazadaki fiyatı canlı düşürür, SQLite'a yazar, Telegram'a bildirimi yollar ve grafiği günceller.
4. İstersen Telegram'dan `/durum` veya `/grafik 1` yazarak çift yönlü etkileşimi göster.
