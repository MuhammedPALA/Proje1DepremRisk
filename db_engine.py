"""
SQLite Tarihsel Deprem Arşivi Motoru (data/depremler.db)
Her veri çekiminde yeni depremleri UPSERT ile kalıcı arşive ekler;
AFAD 7 günlük penceresi dışına çıkan küçük depremlerin kaybolmasını önler.
"""
import os
import sqlite3
import pandas as pd

DB_PATH = "data/depremler.db"


def init_db(db_path: str = DB_PATH):
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS depremler (
                event_key TEXT PRIMARY KEY,
                tarih TEXT,
                tarih_tr TEXT,
                buyukluk REAL,
                derinlik REAL,
                enlem REAL,
                boylam REAL,
                yer TEXT,
                il TEXT,
                saat INTEGER,
                ay TEXT,
                kaynak TEXT,
                fay_mesafesi_km REAL,
                en_yakin_fay TEXT,
                tahmini_mmi REAL,
                oncelik_skoru REAL,
                oncelik TEXT,
                tamp_seviye TEXT,
                nufus REAL,
                yogunluk REAL,
                maruziyet_skoru REAL,
                kume_id INTEGER,
                konsensus_kurum_sayisi INTEGER DEFAULT 1,
                konsensus_kaynaklar TEXT DEFAULT '',
                mag_farki_max REAL DEFAULT 0.0
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_depremler_tarih ON depremler(tarih)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_depremler_il ON depremler(il)")
        conn.commit()


def _make_event_key(row) -> str:
    # 2 dakikalık zaman dilimi + 0.1 derece grid anahtarı
    t_str = str(row.get("tarih", ""))[:15]
    lat_r = round(float(row.get("enlem", 0.0)), 1)
    lon_r = round(float(row.get("boylam", 0.0)), 1)
    return f"{t_str}_{lat_r:.1f}_{lon_r:.1f}"


def upsert_depremler(df: pd.DataFrame, db_path: str = DB_PATH) -> int:
    if df is None or df.empty:
        return 0
    init_db(db_path)
    cols = [
        "tarih", "tarih_tr", "buyukluk", "derinlik", "enlem", "boylam",
        "yer", "il", "saat", "ay", "kaynak", "fay_mesafesi_km", "en_yakin_fay",
        "tahmini_mmi", "oncelik_skoru", "oncelik", "tamp_seviye",
        "nufus", "yogunluk", "maruziyet_skoru", "kume_id",
        "konsensus_kurum_sayisi", "konsensus_kaynaklar", "mag_farki_max",
    ]
    rows = []
    for _, r in df.iterrows():
        key = _make_event_key(r)
        vals = [key]
        for c in cols:
            v = r.get(c, None)
            if pd.isna(v):
                vals.append(None)
            elif c in ("tarih", "tarih_tr", "yer", "il", "ay", "kaynak", "en_yakin_fay", "oncelik", "tamp_seviye", "konsensus_kaynaklar"):
                vals.append(str(v))
            elif c in ("saat", "kume_id", "konsensus_kurum_sayisi"):
                vals.append(int(v))
            else:
                vals.append(float(v))
        rows.append(tuple(vals))

    placeholders = ", ".join(["?"] * (len(cols) + 1))
    col_names = ", ".join(["event_key"] + cols)
    sql = f"INSERT OR REPLACE INTO depremler ({col_names}) VALUES ({placeholders})"

    with sqlite3.connect(db_path) as conn:
        conn.executemany(sql, rows)
        conn.commit()
    return len(rows)


def load_arsiv_depremler(db_path: str = DB_PATH) -> pd.DataFrame:
    if not os.path.exists(db_path):
        return pd.DataFrame()
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM depremler ORDER BY tarih DESC", conn)
    return df
