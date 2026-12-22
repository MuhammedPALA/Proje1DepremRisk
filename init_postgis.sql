CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS depremler (
    event_key TEXT PRIMARY KEY,
    tarih TEXT,
    tarih_tr TEXT,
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
    fay_mesafesi_km DOUBLE PRECISION,
    en_yakin_fay TEXT,
    tahmini_mmi DOUBLE PRECISION,
    oncelik_skoru DOUBLE PRECISION,
    oncelik TEXT,
    tamp_seviye TEXT,
    nufus DOUBLE PRECISION,
    yogunluk DOUBLE PRECISION,
    maruziyet_skoru DOUBLE PRECISION,
    kume_id INTEGER DEFAULT -1,
    konsensus_kurum_sayisi INTEGER DEFAULT 1,
    konsensus_kaynaklar TEXT DEFAULT '',
    mag_farki_max DOUBLE PRECISION DEFAULT 0.0,
    guncellenme_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_depremler_geom ON depremler USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_depremler_tarih ON depremler (tarih DESC);
CREATE INDEX IF NOT EXISTS idx_depremler_il ON depremler (il);
