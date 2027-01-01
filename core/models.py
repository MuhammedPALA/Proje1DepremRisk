"""
Proje 1 - Sismolojik Risk, TAMP/MMI, TÜİK HEI, DBSCAN, Gutenberg-Richter,
Omori-Utsu Artçı Azalım ve Deprem Senaryo Simülasyon Motoru
"""
import os
import math
import pandas as pd
import numpy as np

from core.geo import en_yakin_fay_bul, koordinattan_il_bul


def load_tuik_nufus():
    local_path = "data/tuik_nufus.csv"
    if os.path.exists(local_path):
        return pd.read_csv(local_path)
    return pd.DataFrame(columns=["il", "nufus", "yuzolcumu_km2", "yogunluk"])


def skor_ekle(df):
    """AFAD (TAMP S1-S4) ve USGS (PAGER/ShakeMap MMI) kriterlerine uyumlu mutlak fiziksel risk skoru."""
    if df.empty:
        return df
    df = df.copy()

    fay_mesafeleri = []
    en_yakin_faylar = []
    for _, r in df.iterrows():
        d_km, f_ad = en_yakin_fay_bul(r["enlem"], r["boylam"])
        fay_mesafeleri.append(d_km)
        en_yakin_faylar.append(f_ad)
    df["fay_mesafesi_km"] = fay_mesafeleri
    df["en_yakin_fay"] = en_yakin_faylar

    h_eff = np.maximum(5.0, df["derinlik"].fillna(10.0))
    df["tahmini_mmi"] = np.clip(1.5 * df["buyukluk"] - 3.5 * np.log10(h_eff) + 3.0, 1.0, 10.0).round(2)

    temel_m = np.clip((df["buyukluk"] - 1.5) / 5.5 * 60.0, 0.0, 65.0)
    siglik_bonus = np.where(h_eff <= 10.0, 15.0, np.where(h_eff <= 20.0, 8.0, np.where(h_eff <= 30.0, 3.0, 0.0)))
    fay_bonus = np.where(df["fay_mesafesi_km"] <= 5.0, 15.0, np.where(df["fay_mesafesi_km"] <= 15.0, 8.0, np.where(df["fay_mesafesi_km"] <= 30.0, 3.0, 0.0)))
    df["oncelik_skoru"] = np.clip(temel_m + siglik_bonus + fay_bonus, 0.0, 100.0).round(2)

    def kurumsal_kategori(row):
        m = row["buyukluk"]
        h = row["derinlik"] if pd.notna(row["derinlik"]) else 10.0
        mmi = row["tahmini_mmi"]
        f_km = row["fay_mesafesi_km"]
        if m >= 5.0 or (m >= 4.5 and mmi >= 6.0):
            return "Kritik"
        if m >= 4.0 or (m >= 3.7 and h <= 10.0 and f_km <= 5.0):
            return "Yüksek"
        if m >= 3.0:
            return "Orta"
        return "Düşük"

    def tamp_sinifi(row):
        m = row["buyukluk"]
        h = row["derinlik"] if pd.notna(row["derinlik"]) else 10.0
        mmi = row["tahmini_mmi"]
        f_km = row["fay_mesafesi_km"]
        if m >= 6.0:
            return "TAMP S3-S4 (Ulusal/Uluslararası)"
        if m >= 5.0 or (m >= 4.7 and mmi >= 6.0):
            return "TAMP S2 (Destek İller)"
        if m >= 4.0 or (m >= 3.7 and h <= 10.0 and f_km <= 5.0):
            return "TAMP S1 (Yerel Müdahale)"
        return "İzleme (S0)"

    df["oncelik"] = df.apply(kurumsal_kategori, axis=1)
    df["tamp_seviye"] = df.apply(tamp_sinifi, axis=1)

    tuik_df = load_tuik_nufus()
    if not tuik_df.empty:
        df = df.merge(tuik_df[["il", "nufus", "yogunluk"]], on="il", how="left")
    else:
        df["nufus"] = np.nan
        df["yogunluk"] = 50.0
    df["yogunluk"] = df["yogunluk"].fillna(50.0)
    df["nufus"] = df["nufus"].fillna(0)
    df["maruziyet_skoru"] = (df["oncelik_skoru"] * (1.0 + 0.30 * np.log10(np.maximum(1.0, df["yogunluk"])))).round(2)
    return df


def haversine_matrix(lats, lons):
    R = 6371.0
    lat_r = np.radians(lats)[:, None]
    lon_r = np.radians(lons)[:, None]
    dlat = lat_r - lat_r.T
    dlon = lon_r - lon_r.T
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat_r) * np.cos(lat_r.T) * np.sin(dlon / 2.0) ** 2
    return 2.0 * R * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def dbscan_kumele(df, eps_km=30.0, min_samples=5):
    if df.empty:
        df["kume_id"] = -1
        return df
    df = df.copy()
    dist = haversine_matrix(df["enlem"].values, df["boylam"].values)
    n = len(df)
    labels = np.full(n, -1, dtype=int)
    visited = np.zeros(n, dtype=bool)
    cluster_id = 0
    for i in range(n):
        if visited[i]:
            continue
        visited[i] = True
        neighbors = np.where(dist[i] <= eps_km)[0]
        if len(neighbors) < min_samples:
            continue
        labels[i] = cluster_id
        queue = list(neighbors)
        idx = 0
        while idx < len(queue):
            nb = queue[idx]
            idx += 1
            if not visited[nb]:
                visited[nb] = True
                nb_neighbors = np.where(dist[nb] <= eps_km)[0]
                if len(nb_neighbors) >= min_samples:
                    for x in nb_neighbors:
                        if x not in queue:
                            queue.append(x)
            if labels[nb] == -1:
                labels[nb] = cluster_id
        cluster_id += 1
    df["kume_id"] = labels
    return df


def gutenberg_richter_b_degeri(df, mc=3.0, pencere_gun=None):
    """
    Aki (1965) MLE ile Gutenberg-Richter b-değeri hesaplar.
    pencere_gun verilirse (ör. 7 gün veya 365 gün) yalnızca o homojen zaman penceresini kullanır.
    """
    if df is None or df.empty:
        return None, None, 0
    sub = df
    if pencere_gun is not None and "tarih_tr" in df.columns:
        dt = pd.to_datetime(df["tarih_tr"], format="mixed", errors="coerce")
        if dt.notna().any():
            max_dt = dt.max()
            sub = df[dt >= (max_dt - pd.Timedelta(days=pencere_gun))]
    mags = sub[sub["buyukluk"] >= mc]["buyukluk"].values
    if len(mags) < 10:
        return None, None, len(mags)
    mean_m = float(np.mean(mags))
    denom = mean_m - (mc - 0.05)
    if denom <= 0:
        return None, None, len(mags)
    b_val = math.log10(math.e) / denom
    b_err = b_val / math.sqrt(len(mags))
    return round(b_val, 3), round(b_err, 3), len(mags)


def _mmi_aciklama(mmi: float) -> tuple[str, str]:
    if mmi >= 8.5:
        return "IX–X (Yıkıcı)", "🔴 Ağır yapısal hasar ve çökme riski"
    if mmi >= 7.5:
        return "VIII (Çok Şiddetli)", "🔴 Eski/zayıf yapılarda ağır, modern yapılarda orta hasar"
    if mmi >= 6.5:
        return "VII (Şiddetli)", "🟠 Sıva/duvar çatlakları, zayıf binalarda hasar"
    if mmi >= 5.5:
        return "VI (Kuvvetli)", "🟠 Herkes hisseder, hafif yapısal olmayan hasar"
    if mmi >= 4.5:
        return "V (Orta-Kuvvetli)", "🟡 Eşyalar sallanır, yapısal hasar beklenmez"
    if mmi >= 3.5:
        return "IV (Orta)", "🟢 İç mekânda belirgin hissedilir, hasarsız"
    return "I–III (Hafif)", "🟢 Çok hafif hissedilir veya hissedilmez"


def deprem_senaryo_simulasyonu(fay_mesafesi_km: float, derinlik_km: float = 10.0, buyuklukler=(5.5, 6.0, 6.5, 7.0)) -> pd.DataFrame:
    """
    En yakın diri fay hattında farklı büyüklüklerde kırılma olması durumunda
    seçili noktadaki tahmini yerel sarsıntı şiddetini (MMI azalım bağıntısı) simüle eder.
    """
    r_hyp = math.hypot(max(0.0, float(fay_mesafesi_km)), max(5.0, float(derinlik_km)))
    rows = []
    for m in buyuklukler:
        mmi = float(np.clip(1.5 * m - 3.5 * math.log10(max(5.0, r_hyp)) + 3.0, 1.0, 10.0))
        sinif, etki = _mmi_aciklama(mmi)
        rows.append({
            "Senaryo Büyüklüğü (M)": round(float(m), 1),
            "Hiposantr Mesafesi (km)": round(r_hyp, 1),
            "Tahmini Yerel MMI": round(mmi, 2),
            "Şiddet Sınıfı": sinif,
            "Beklenen Etki": etki,
        })
    return pd.DataFrame(rows)


def konum_risk_karnesi(lat: float, lon: float, df: pd.DataFrame, yaricap_km: float = 50.0) -> dict:
    fay_km, fay_ad = en_yakin_fay_bul(lat, lon)
    il_adi = koordinattan_il_bul(lat, lon)

    if df is None or df.empty:
        yakin_df = pd.DataFrame()
    else:
        R = 6371.0
        lat1 = math.radians(lat); lon1 = math.radians(lon)
        lats_r = np.radians(df["enlem"].values)
        lons_r = np.radians(df["boylam"].values)
        dlat = lats_r - lat1
        dlon = lons_r - lon1
        a = np.sin(dlat / 2.0) ** 2 + math.cos(lat1) * np.cos(lats_r) * np.sin(dlon / 2.0) ** 2
        dists = 2.0 * R * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
        yakin_df = df.copy()
        yakin_df["uzaklik_km"] = np.round(dists, 1)
        yakin_df = yakin_df[yakin_df["uzaklik_km"] <= yaricap_km].sort_values("uzaklik_km")

    yakin_sayi = len(yakin_df)
    max_mag = float(yakin_df["buyukluk"].max()) if yakin_sayi > 0 else 0.0
    max_mmi = float(yakin_df["tahmini_mmi"].max()) if (yakin_sayi > 0 and "tahmini_mmi" in yakin_df.columns) else 0.0

    fay_puan = 50.0 if fay_km <= 5 else (38.0 if fay_km <= 15 else (25.0 if fay_km <= 30 else (12.0 if fay_km <= 60 else 5.0)))
    akt_puan = min(25.0, yakin_sayi * 1.5)
    mag_puan = min(25.0, max(0.0, (max_mag - 2.0) * 6.5))
    toplam_skor = round(min(100.0, fay_puan + akt_puan + mag_puan), 1)

    if toplam_skor >= 75:
        derece = "🔴 Çok Yüksek Risk (A+)"
    elif toplam_skor >= 55:
        derece = "🟠 Yüksek Risk (B)"
    elif toplam_skor >= 35:
        derece = "🟡 Orta Risk (C)"
    else:
        derece = "🟢 Düşük Risk (D)"

    return {
        "il": il_adi,
        "en_yakin_fay": fay_ad,
        "fay_mesafesi_km": fay_km,
        "yaricap_km": yaricap_km,
        "yakin_deprem_sayisi": yakin_sayi,
        "maks_buyukluk": max_mag,
        "maks_mmi": max_mmi,
        "risk_skoru": toplam_skor,
        "risk_derecesi": derece,
        "yakin_df": yakin_df,
    }


def sismik_anomali_hesapla(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "tarih_tr" not in df.columns:
        return pd.DataFrame()
    tmp = df.copy()
    tmp["dt"] = pd.to_datetime(tmp["tarih_tr"], format="mixed", errors="coerce")
    tmp = tmp.dropna(subset=["dt"])
    if tmp.empty:
        return pd.DataFrame()

    son_tarih = tmp["dt"].max()
    son7_baslangic = son_tarih - pd.Timedelta(days=7)
    toplam_gun = max(7.0, (son_tarih - tmp["dt"].min()).total_seconds() / 86400.0)
    toplam_hafta = max(1.0, toplam_gun / 7.0)

    son7 = tmp[tmp["dt"] >= son7_baslangic].groupby("il").size().rename("Son_7_Gun")
    toplam = tmp.groupby("il").size().rename("Toplam_Kayit")
    max_m = tmp[tmp["dt"] >= son7_baslangic].groupby("il")["buyukluk"].max().rename("Son7_Max_M")

    res = pd.concat([son7, toplam, max_m], axis=1).fillna(0)
    res["Haftalik_Ort"] = (res["Toplam_Kayit"] / toplam_hafta).round(2)
    res["Anomali_Kati"] = np.where(res["Haftalik_Ort"] > 0, (res["Son_7_Gun"] / res["Haftalik_Ort"]).round(2), 0.0)
    res["Durum"] = np.where(
        (res["Son_7_Gun"] >= 5) & (res["Anomali_Kati"] >= 2.5), "🔴 Yüksek Anomali",
        np.where((res["Son_7_Gun"] >= 3) & (res["Anomali_Kati"] >= 1.5), "🟠 Artış Var", "🟢 Normal"),
    )
    return res.reset_index().rename(columns={"il": "İl"}).sort_values(["Anomali_Kati", "Son_7_Gun"], ascending=False)


def omori_artci_analizi(df: pd.DataFrame, ana_sok: pd.Series, yaricap_km: float = 50.0, pencere_gun: int = 30) -> dict:
    if df is None or df.empty or ana_sok is None:
        return {"artci_sayisi": 0, "gunluk_df": pd.DataFrame(), "K": 0.0, "p": 1.0, "c": 0.5}

    tmp = df.copy()
    tmp["dt"] = pd.to_datetime(tmp["tarih_tr"], format="mixed", errors="coerce")
    t0 = pd.to_datetime(ana_sok["tarih_tr"], format="mixed", errors="coerce")
    if pd.isna(t0):
        return {"artci_sayisi": 0, "gunluk_df": pd.DataFrame(), "K": 0.0, "p": 1.0, "c": 0.5}

    lat0 = math.radians(float(ana_sok["enlem"]))
    lon0 = math.radians(float(ana_sok["boylam"]))
    lats_r = np.radians(tmp["enlem"].values)
    lons_r = np.radians(tmp["boylam"].values)
    dlat = lats_r - lat0
    dlon = lons_r - lon0
    a = np.sin(dlat / 2.0) ** 2 + math.cos(lat0) * np.cos(lats_r) * np.sin(dlon / 2.0) ** 2
    tmp["uzaklik_km"] = 2.0 * 6371.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    tmp["gecen_gun"] = (tmp["dt"] - t0).dt.total_seconds() / 86400.0

    artcilar = tmp[(tmp["gecen_gun"] > 0.0) & (tmp["gecen_gun"] <= pencere_gun) & (tmp["uzaklik_km"] <= yaricap_km)].copy()
    artci_n = len(artcilar)

    gun_araligi = np.arange(1, pencere_gun + 1, dtype=float)
    if artci_n == 0:
        gunluk_df = pd.DataFrame({"Gun": gun_araligi, "Gozlenen": np.zeros(pencere_gun), "Omori_Tahmin": np.zeros(pencere_gun)})
        return {"artci_sayisi": 0, "gunluk_df": gunluk_df, "K": 0.0, "p": 1.0, "c": 0.5, "artcilar_df": artcilar}

    artcilar["gun_bin"] = np.ceil(artcilar["gecen_gun"]).astype(int).clip(1, pencere_gun)
    counts = artcilar.groupby("gun_bin").size().reindex(range(1, pencere_gun + 1), fill_value=0).values.astype(float)

    c_val = 0.5
    best_sse = float("inf")
    best_p, best_K = 1.0, 0.0
    for p_cand in np.linspace(0.5, 1.8, 66):
        w = (gun_araligi + c_val) ** (-p_cand)
        denom = float(np.dot(w, w))
        K_cand = float(np.dot(counts, w)) / denom if denom > 0 else 0.0
        pred = K_cand * w
        sse = float(np.sum((counts - pred) ** 2))
        if sse < best_sse:
            best_sse = sse
            best_p, best_K = float(p_cand), float(K_cand)

    omori_pred = best_K * ((gun_araligi + c_val) ** (-best_p))
    gunluk_df = pd.DataFrame({
        "Gun": gun_araligi.astype(int),
        "Gozlenen": counts,
        "Omori_Tahmin": np.round(omori_pred, 2),
    })
    return {
        "artci_sayisi": artci_n,
        "gunluk_df": gunluk_df,
        "K": round(best_K, 2),
        "p": round(best_p, 2),
        "c": c_val,
        "artcilar_df": artcilar.sort_values("gecen_gun"),
    }


def reasenberg_jones_artci_olasiligi(
    m_ana: float,
    b_degeri: float = 1.0,
    p_degeri: float = 1.08,
    c_gun: float = 0.05,
    a_degeri: float = -1.67,
    gecen_gun: float = 0.0,
    hedef_buyuklukler=(3.0, 4.0, 5.0, 6.0),
) -> pd.DataFrame:
    """
    Reasenberg & Jones (1989) — USGS standart artçı deprem olasılık modeli.
    Belirli bir ana şok büyüklüğü (m_ana) sonrasında önümüzdeki 24 saat, 7 gün ve 30 gün içinde
    en az 1 adet M >= M_hedef artçı oluşma Poisson olasılığını (%) ve beklenen sayıyı hesaplar.
    """
    t0 = max(0.0, float(gecen_gun))
    b = max(0.5, min(1.6, float(b_degeri)))
    p = max(0.6, min(1.8, float(p_degeri)))
    c = max(0.005, float(c_gun))

    def _integral_t(t_start: float, t_end: float) -> float:
        if abs(p - 1.0) < 1e-4:
            return math.log((t_end + c) / (t_start + c))
        return (((t_end + c) ** (1.0 - p)) - ((t_start + c) ** (1.0 - p))) / (1.0 - p)

    pencereler = [("24 Saat", 1.0), ("7 Gün", 7.0), ("30 Gün", 30.0)]
    rows = []
    for m_h in hedef_buyuklukler:
        rate_scale = 10.0 ** (a_degeri + b * (float(m_ana) - float(m_h)))
        row = {"Hedef Büyüklük": f"M ≥ {float(m_h):.1f}", "m_val": float(m_h)}
        for lbl, dt in pencereler:
            beklenen = max(0.0, rate_scale * _integral_t(t0, t0 + dt))
            olasilik_pct = (1.0 - math.exp(-beklenen)) * 100.0
            row[f"{lbl} Olasılık (%)"] = round(min(99.9, olasilik_pct), 1)
            row[f"{lbl} Beklenen Sayı"] = round(beklenen, 2)
        rows.append(row)
    return pd.DataFrame(rows)
