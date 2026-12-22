import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fiyat_takip.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS urunler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kod TEXT UNIQUE NOT NULL,
            ad TEXT NOT NULL,
            url TEXT NOT NULL,
            hedef_fiyat REAL NOT NULL,
            min_indirim_yuzde REAL DEFAULT 10.0,
            son_fiyat REAL,
            en_dusuk_fiyat REAL,
            en_yuksek_fiyat REAL,
            stok TEXT DEFAULT 'Stokta Var',
            son_tarama TEXT,
            aktif INTEGER DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS fiyat_gecmisi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            urun_id INTEGER NOT NULL,
            fiyat REAL NOT NULL,
            stok TEXT,
            kaynak TEXT DEFAULT 'hermes',
            kayit_zamani TEXT NOT NULL,
            FOREIGN KEY (urun_id) REFERENCES urunler(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bildirim_loglari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            urun_id INTEGER NOT NULL,
            eski_fiyat REAL,
            yeni_fiyat REAL,
            indirim_yuzde REAL,
            mesaj TEXT,
            durum TEXT,
            kaynak TEXT,
            gonderim_zamani TEXT NOT NULL,
            FOREIGN KEY (urun_id) REFERENCES urunler(id)
        )
    """)

    conn.commit()
    seed_defaults(conn)
    conn.close()


def seed_defaults(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM urunler")
    if cur.fetchone()[0] > 0:
        return

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    defaults = [
        ("klavye-pro", "Kablosuz Mekanik Klavye Pro", "http://localhost:8080/magaza_urunler.html", 2000, 10, 2499, 2499, 2499, "Stokta Var", now),
        ("kulaklik-x", "Wireless Gaming Kulaklik 7.1", "http://localhost:8080/magaza_urunler.html", 1500, 10, 1899, 1899, 1899, "Stokta Var", now),
        ("monitor-27", "27 Inc 165Hz IPS Monitor", "http://localhost:8080/magaza_urunler.html", 5800, 8, 6499, 6499, 6499, "Stokta Var", now),
    ]
    for d in defaults:
        cur.execute("""
            INSERT INTO urunler (kod, ad, url, hedef_fiyat, min_indirim_yuzde, son_fiyat, en_dusuk_fiyat, en_yuksek_fiyat, stok, son_tarama)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, d)
        uid = cur.lastrowid
        cur.execute("""
            INSERT INTO fiyat_gecmisi (urun_id, fiyat, stok, kaynak, kayit_zamani)
            VALUES (?, ?, ?, ?, ?)
        """, (uid, d[5], d[8], "baslangic", now))
    conn.commit()


def record_price(kod, ad, fiyat, stok, kaynak="motor"):
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cur.execute("SELECT * FROM urunler WHERE kod = ?", (kod,))
    row = cur.fetchone()
    if not row:
        cur.execute("""
            INSERT INTO urunler (kod, ad, url, hedef_fiyat, min_indirim_yuzde, son_fiyat, en_dusuk_fiyat, en_yuksek_fiyat, stok, son_tarama)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (kod, ad, "http://localhost:8080/magaza_urunler.html", round(fiyat * 0.85, 2), 10.0, fiyat, fiyat, fiyat, stok, now))
        uid = cur.lastrowid
        eski_fiyat = None
        hedef_fiyat = round(fiyat * 0.85, 2)
        min_indirim = 10.0
    else:
        uid = row["id"]
        eski_fiyat = row["son_fiyat"]
        hedef_fiyat = row["hedef_fiyat"]
        min_indirim = row["min_indirim_yuzde"]
        en_dusuk = min(row["en_dusuk_fiyat"] or fiyat, fiyat)
        en_yuksek = max(row["en_yuksek_fiyat"] or fiyat, fiyat)
        cur.execute("""
            UPDATE urunler
            SET ad = ?, son_fiyat = ?, en_dusuk_fiyat = ?, en_yuksek_fiyat = ?, stok = ?, son_tarama = ?
            WHERE id = ?
        """, (ad, fiyat, en_dusuk, en_yuksek, stok, now, uid))

    cur.execute("""
        INSERT INTO fiyat_gecmisi (urun_id, fiyat, stok, kaynak, kayit_zamani)
        VALUES (?, ?, ?, ?, ?)
    """, (uid, fiyat, stok, kaynak, now))
    conn.commit()

    should_alert = False
    indirim_yuzde = 0.0
    reason = ""

    if eski_fiyat is not None and fiyat < eski_fiyat:
        indirim_yuzde = round((eski_fiyat - fiyat) / eski_fiyat * 100, 1)
        if indirim_yuzde >= min_indirim:
            should_alert = True
            reason = f"%{indirim_yuzde} indirim"
        elif fiyat <= hedef_fiyat:
            should_alert = True
            reason = f"Hedef fiyat ({hedef_fiyat:.0f} TL) yakalandi"

    conn.close()
    return {
        "urun_id": uid,
        "kod": kod,
        "ad": ad,
        "eski_fiyat": eski_fiyat,
        "yeni_fiyat": fiyat,
        "hedef_fiyat": hedef_fiyat,
        "indirim_yuzde": indirim_yuzde,
        "stok": stok,
        "should_alert": should_alert,
        "reason": reason,
    }


def log_notification(urun_id, eski_fiyat, yeni_fiyat, indirim_yuzde, mesaj, durum, kaynak="motor"):
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("""
        INSERT INTO bildirim_loglari (urun_id, eski_fiyat, yeni_fiyat, indirim_yuzde, mesaj, durum, kaynak, gonderim_zamani)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (urun_id, eski_fiyat, yeni_fiyat, indirim_yuzde, mesaj, durum, kaynak, now))
    conn.commit()
    conn.close()


def get_all_products():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM urunler ORDER BY id ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_product_history(urun_id, limit=30):
    conn = get_conn()
    rows = conn.execute("""
        SELECT fiyat, stok, kaynak, kayit_zamani
        FROM fiyat_gecmisi
        WHERE urun_id = ?
        ORDER BY id DESC
        LIMIT ?
    """, (urun_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in reversed(rows)]


def get_recent_notifications(limit=15):
    conn = get_conn()
    rows = conn.execute("""
        SELECT b.*, u.ad as urun_ad, u.kod as urun_kod
        FROM bildirim_loglari b
        JOIN urunler u ON u.id = b.urun_id
        ORDER BY b.id DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_target_price(urun_id, hedef_fiyat):
    conn = get_conn()
    conn.execute("UPDATE urunler SET hedef_fiyat = ? WHERE id = ?", (float(hedef_fiyat), int(urun_id)))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"SQLite veritabani hazir: {DB_PATH}")
