CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS depremler (
    event_key TEXT PRIMARY KEY,
    tarih_tr TIMESTAMP,
    buyukluk DOUBLE PRECISION,
    derinlik DOUBLE PRECISION,
    enlem DOUBLE PRECISION,
    boylam DOUBLE PRECISION,
    geom GEOMETRY(Point, 4326),
    yer TEXT,
    il TEXT,
    saat INTEGER,
    ay TEXT,
    kaynak TEXT,
    kurum_sayisi INTEGER DEFAULT 1,
    konsensus_kaynaklar TEXT,
    mag_farki DOUBLE PRECISION DEFAULT 0.0,
    en_yakin_fay TEXT,
    fay_mesafesi_km DOUBLE PRECISION,
    tahmini_mmi DOUBLE PRECISION,
    tamp_seviye TEXT,
    oncelik_skoru DOUBLE PRECISION,
    oncelik TEXT,
    il_nufusu INTEGER,
    nufus_yogunlugu DOUBLE PRECISION,
    maruziyet_skoru DOUBLE PRECISION,
    kume_id INTEGER DEFAULT -1,
    guncellenme_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_depremler_geom ON depremler USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_depremler_tarih ON depremler (tarih_tr DESC);
CREATE INDEX IF NOT EXISTS idx_depremler_il ON depremler (il);
