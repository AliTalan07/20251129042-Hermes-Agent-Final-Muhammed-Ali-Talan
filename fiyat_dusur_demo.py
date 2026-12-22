import os
import re
import sys

HTML_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "magaza_urunler.html")


def set_price(kod, yeni_fiyat):
    with open(HTML_PATH, "r", encoding="utf-8") as f:
        html = f.read()

    pattern = re.compile(
        rf'(data-kod="{re.escape(kod)}".*?class="fiyat-deger">)([0-9.,]+)(</span>)',
        re.S,
    )
    new_html, count = pattern.subn(rf"\g<1>{int(yeni_fiyat)}\g<3>", html)
    if count == 0:
        raise ValueError(f"Urun kodu bulunamadi: {kod}")

    with open(HTML_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)
    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Kullanim: python3 fiyat_dusur_demo.py <urun_kodu> <yeni_fiyat>")
        print("Ornek:    python3 fiyat_dusur_demo.py klavye-pro 1799")
        sys.exit(1)
    set_price(sys.argv[1], sys.argv[2])
    print(f"{sys.argv[1]} fiyati {sys.argv[2]} TL olarak guncellendi.")
