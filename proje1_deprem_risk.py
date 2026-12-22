"""
Proje 1 FINAL v10 - Modüler Mimari (core/) + AFAD 12 Ay + Homojen b-Değeri + GEM/MTA HD Faylar
Tüm çekirdek fonksiyonlar `core/` paketinden dışa aktarılır (geriye dönük tam uyumlu).
Çalıştırmak için: .venv/bin/python proje1_deprem_risk.py
"""
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "matplotlib"))
import pandas as pd
import numpy as np

from core import (
    ILLER_81, GEO_NAME_MAP, GEO_DATA, FAULT_DATA,
    load_turkey_geojson, load_fault_lines,
    koordinattan_il_bul, en_yakin_fay_bul, dist_point_to_segment,
    fetch_afad_recent, fetch_afad_history, fetch_kandilli, fetch_emsc_recent, fetch_usgs_history,
    clean_df, tekillestir,
    load_tuik_nufus, skor_ekle, dbscan_kumele,
    gutenberg_richter_b_degeri, konum_risk_karnesi,
    deprem_senaryo_simulasyonu, sismik_anomali_hesapla, omori_artci_analizi,
    renk_getir, _il_rengi, interaktif_harita_olustur, harita_duzelt,
)
from db_engine import upsert_depremler


def analiz_et(df):
    os.makedirs("outputs", exist_ok=True)
    os.makedirs("data", exist_ok=True)
    if df.empty:
        print("Analiz edilecek veri yok.")
        return pd.DataFrame()

    yurt_disi = df[df["il"] == "Bilinmiyor / Yurt Dışı"]
    df_tr = df[df["il"] != "Bilinmiyor / Yurt Dışı"].copy()
    df_tr = dbscan_kumele(df_tr, eps_km=30.0, min_samples=5)

    print(f"Türkiye içi: {len(df_tr)}, Yurt dışı / bilinmiyor: {len(yurt_disi)}")
    n_clusters = df_tr[df_tr["kume_id"] >= 0]["kume_id"].nunique()
    print(f"DBSCAN Tespit Edilen Deprem Fırtınası Kümesi: {n_clusters}")

    b_12, err_12, n_12 = gutenberg_richter_b_degeri(df_tr, mc=3.0, pencere_gun=365)
    b_7, err_7, n_7 = gutenberg_richter_b_degeri(df_tr, mc=2.0, pencere_gun=7)
    if b_12 is not None:
        print(f"Gutenberg-Richter (12 Ay Homojen, Mc=3.0, N={n_12}): b = {b_12} ± {err_12}")
    if b_7 is not None:
        print(f"Gutenberg-Richter (Son 7 Gün Homojen, Mc=2.0, N={n_7}): b = {b_7} ± {err_7}")

    il_ozet = df_tr.groupby("il").agg(
        deprem_sayisi=("buyukluk", "count"),
        ort_buyukluk=("buyukluk", "mean"),
        max_buyukluk=("buyukluk", "max"),
        ort_skor=("oncelik_skoru", "mean"),
        ort_maruziyet=("maruziyet_skoru", "mean"),
        ort_fay_mesafesi=("fay_mesafesi_km", "mean"),
    ).sort_values("deprem_sayisi", ascending=False).head(15)

    print("\n--- En Çok Deprem Olan 15 İl (AFAD 12Ay + Kandilli + USGS | GEM/MTA HD) ---")
    print(il_ozet)
    il_ozet.to_csv("outputs/il_ozet.csv")
    df_tr.to_csv("data/temiz_deprem_verisi.csv", index=False)
    try:
        kaydedilen = upsert_depremler(df_tr)
        print(f"SQLite tarihsel arşive (data/depremler.db) {kaydedilen} kayıt işlendi.")
    except Exception as exc:
        print(f"SQLite arşiv uyarısı: {exc}")
    return df_tr


def tum_verileri_cek_ve_isle():
    """AFAD (7g M>=2 + 12ay M>=3), Kandilli (M>=2) ve USGS (12ay M>=3) verilerini çekip birleştirir."""
    dfs = []
    for label, fn, kwargs in [
        ("AFAD 7 Gün", fetch_afad_recent, {"days": 7, "minmag": 2.0}),
        ("AFAD 12 Ay (M>=3.0)", fetch_afad_history, {"months": 12, "minmag": 3.0}),
        ("Kandilli", fetch_kandilli, {"minmag": 2.0}),
        ("EMSC 14 Gün", fetch_emsc_recent, {"days": 14, "minmag": 2.0}),
        ("USGS 12 Ay (M>=3.0)", fetch_usgs_history, {"months": 12, "minmag": 3.0}),
    ]:
        try:
            ham = fn(**kwargs)
            temiz = clean_df(ham)
            if not temiz.empty:
                dfs.append(temiz)
        except Exception as exc:
            print(f"{label} hatası: {exc}")

    if not dfs:
        return pd.DataFrame()
    birlesik = pd.concat(dfs, ignore_index=True)
    print(f"\n4 Akış Birleşik Ham Toplam: {len(birlesik)}")
    tekil = tekillestir(birlesik)
    skorlu = skor_ekle(tekil)
    return analiz_et(skorlu)


if __name__ == "__main__":
    os.makedirs("outputs", exist_ok=True)
    os.makedirs("data", exist_ok=True)
    df_tr_sonuc = tum_verileri_cek_ve_isle()
    if df_tr_sonuc.empty:
        print("Hiç veri gelmedi.")
    else:
        harita_objesi = interaktif_harita_olustur(df_tr_sonuc)
        if harita_objesi is not None:
            print("Harita hazır: outputs/deprem_risk_haritasi.html")
        print("Veri, analiz ve interaktif harita akışı tamamlandı.")
