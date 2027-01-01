"""
GitHub Actions Kalıcı Bulut Arşivi Güncelleyici
Mevcut data/temiz_deprem_verisi.csv arşivini yeni canlı AFAD+Kandilli+USGS kayıtlarıyla
kronolojik tekilleştirme yaparak birleştirir; böylece geçmiş kayıtlar asla kaybolmaz.
"""
import os
import pandas as pd

from core.fetcher import (
    fetch_afad_recent,
    fetch_afad_history,
    fetch_kandilli,
    fetch_emsc_recent,
    fetch_usgs_history,
    clean_df,
    tekillestir,
)
from core.models import skor_ekle, dbscan_kumele
from db_engine import upsert_depremler

CSV_PATH = "data/temiz_deprem_verisi.csv"


def arsivi_guncelle():
    os.makedirs("data", exist_ok=True)
    os.makedirs("outputs", exist_ok=True)

    dfs = []
    # 1. Mevcut kalıcı CSV arşivini yükle (varsa)
    if os.path.exists(CSV_PATH):
        try:
            eski = pd.read_csv(CSV_PATH)
            if not eski.empty:
                eski["tarih"] = pd.to_datetime(eski["tarih"], format="mixed", utc=True, errors="coerce")
                eski = eski.dropna(subset=["tarih", "buyukluk", "enlem", "boylam"])
                dfs.append(eski)
                print(f"Mevcut kalıcı arşiv yüklendi: {len(eski)} kayıt")
        except Exception as exc:
            print(f"Mevcut arşiv okuma uyarısı: {exc}")

    # 2. Yeni canlı verileri çek
    for label, fn, kwargs in [
        ("AFAD 7g", fetch_afad_recent, {"days": 7, "minmag": 2.0}),
        ("AFAD 12ay", fetch_afad_history, {"months": 12, "minmag": 3.0}),
        ("Kandilli", fetch_kandilli, {"minmag": 2.0}),
        ("EMSC 14g", fetch_emsc_recent, {"days": 14, "minmag": 2.0}),
        ("USGS 12ay", fetch_usgs_history, {"months": 12, "minmag": 3.0}),
    ]:
        try:
            ham = fn(**kwargs)
            temiz = clean_df(ham)
            if not temiz.empty:
                dfs.append(temiz)
        except Exception as exc:
            print(f"{label} hatası: {exc}")

    if not dfs:
        print("Hiç veri bulunamadı.")
        return

    birlesik = pd.concat(dfs, ignore_index=True)
    tekil = tekillestir(birlesik)
    # Eski sütunlardan kalan hesaplanmış kolonları temizleyip güncel modelle yeniden hesapla
    temel_kolonlar = [
        c for c in [
            "tarih", "tarih_tr", "buyukluk", "derinlik", "enlem", "boylam",
            "yer", "il", "saat", "ay", "kaynak",
            "konsensus_kurum_sayisi", "konsensus_kaynaklar", "mag_farki_max",
        ] if c in tekil.columns
    ]
    skorlu = skor_ekle(tekil[temel_kolonlar])
    df_tr = skorlu[skorlu["il"] != "Bilinmiyor / Yurt Dışı"].copy()
    df_tr = dbscan_kumele(df_tr, eps_km=30.0, min_samples=5)
    df_tr = df_tr.sort_values("tarih", ascending=False).reset_index(drop=True)

    df_tr.to_csv(CSV_PATH, index=False)
    upsert_depremler(df_tr)

    il_ozet = df_tr.groupby("il").agg(
        deprem_sayisi=("buyukluk", "count"),
        ort_buyukluk=("buyukluk", "mean"),
        max_buyukluk=("buyukluk", "max"),
        ort_skor=("oncelik_skoru", "mean"),
        ort_maruziyet=("maruziyet_skoru", "mean"),
        ort_fay_mesafesi=("fay_mesafesi_km", "mean"),
    ).sort_values("deprem_sayisi", ascending=False).head(15)
    il_ozet.to_csv("outputs/il_ozet.csv")
    print(f"Kalıcı bulut arşivi güncellendi: {len(df_tr)} tekil Türkiye depremi.")


if __name__ == "__main__":
    arsivi_guncelle()
