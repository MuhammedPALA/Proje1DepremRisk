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
    if db_path == DB_PATH and aktif_motor_bilgisi()["kurumsal"]:
        try:
            return postgis_upsert_depremler(df)
        except Exception:
            pass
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


def aktif_motor_bilgisi() -> dict:
    """Aktif veritabanı motorunu (SQLite veya Kurumsal PostgreSQL/PostGIS) döndürür."""
    db_url = os.environ.get("DATABASE_URL", "").strip()
    if db_url.startswith("postgresql://") or db_url.startswith("postgres://"):
        return {"motor": "PostgreSQL + PostGIS", "hedef": db_url.split("@")[-1], "kurumsal": True}
    return {"motor": "SQLite (Yerel)", "hedef": DB_PATH, "kurumsal": False}


def postgis_upsert_depremler(df: pd.DataFrame, database_url: str | None = None) -> int:
    """
    Kurumsal PostgreSQL + PostGIS veritabanına GEOMETRY(Point, 4326) ile UPSERT yapar.
    DATABASE_URL ortam değişkeni tanımlı ve psycopg2 kurulu olduğunda kullanılır.
    """
    url = database_url or os.environ.get("DATABASE_URL", "").strip()
    if not url or df is None or df.empty:
        return 0
    import psycopg2  # Kurumsal on-premise ortamında kurulur
    sql = """
        INSERT INTO depremler (
            event_key, tarih, tarih_tr, buyukluk, derinlik, enlem, boylam, geom,
            yer, il, saat, ay, kaynak, en_yakin_fay, fay_mesafesi_km,
            tahmini_mmi, tamp_seviye, oncelik_skoru, oncelik, nufus, yogunluk,
            maruziyet_skoru, kume_id, konsensus_kurum_sayisi, konsensus_kaynaklar, mag_farki_max
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326),
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (event_key) DO UPDATE SET
            buyukluk = EXCLUDED.buyukluk,
            tahmini_mmi = EXCLUDED.tahmini_mmi,
            oncelik_skoru = EXCLUDED.oncelik_skoru,
            konsensus_kurum_sayisi = EXCLUDED.konsensus_kurum_sayisi,
            konsensus_kaynaklar = EXCLUDED.konsensus_kaynaklar,
            mag_farki_max = EXCLUDED.mag_farki_max,
            guncellenme_zamani = CURRENT_TIMESTAMP
    """
    rows = []
    for _, r in df.iterrows():
        lat, lon = float(r.get("enlem", 0.0)), float(r.get("boylam", 0.0))
        rows.append((
            _make_event_key(r), str(r.get("tarih", "")), str(r.get("tarih_tr", ""))[:19],
            float(r.get("buyukluk", 0.0)), float(r.get("derinlik", 0.0)), lat, lon, lon, lat,
            str(r.get("yer", "")), str(r.get("il", "")), int(r.get("saat", 0) or 0),
            str(r.get("ay", "")), str(r.get("kaynak", "")), str(r.get("en_yakin_fay", "")),
            float(r.get("fay_mesafesi_km", 0.0) or 0.0), float(r.get("tahmini_mmi", 0.0) or 0.0),
            str(r.get("tamp_seviye", "")), float(r.get("oncelik_skoru", 0.0) or 0.0),
            str(r.get("oncelik", "")),
            float(r.get("nufus", 0.0) or 0.0) if pd.notna(r.get("nufus")) else None,
            float(r.get("yogunluk", 0.0) or 0.0) if pd.notna(r.get("yogunluk")) else None,
            float(r.get("maruziyet_skoru", 0.0) or 0.0),
            int(r.get("kume_id", -1) if pd.notna(r.get("kume_id", -1)) else -1),
            int(r.get("konsensus_kurum_sayisi", 1) if pd.notna(r.get("konsensus_kurum_sayisi", 1)) else 1),
            str(r.get("konsensus_kaynaklar", "") or ""),
            float(r.get("mag_farki_max", 0.0) or 0.0),
        ))
    with psycopg2.connect(url) as conn:
        with conn.cursor() as cur:
            cur.executemany(sql, rows)
        conn.commit()
    return len(rows)


def load_arsiv_depremler(db_path: str = DB_PATH) -> pd.DataFrame:
    if db_path == DB_PATH and aktif_motor_bilgisi()["kurumsal"]:
        try:
            import psycopg2
            with psycopg2.connect(os.environ["DATABASE_URL"]) as conn:
                return pd.read_sql_query(
                    "SELECT event_key, tarih, tarih_tr, buyukluk, derinlik, enlem, boylam, "
                    "yer, il, saat, ay, kaynak, fay_mesafesi_km, en_yakin_fay, tahmini_mmi, "
                    "oncelik_skoru, oncelik, tamp_seviye, nufus, yogunluk, maruziyet_skoru, "
                    "kume_id, konsensus_kurum_sayisi, konsensus_kaynaklar, mag_farki_max "
                    "FROM depremler ORDER BY tarih DESC",
                    conn,
                )
        except Exception:
            pass
    if not os.path.exists(db_path):
        return pd.DataFrame()
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM depremler ORDER BY tarih DESC", conn)
    return df
