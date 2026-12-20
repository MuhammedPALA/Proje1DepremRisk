"""
Proje 1 (AFAD Kurumsal Faz 1) - Türkiye Yer Hareketi Azalım Modeli (GMPE) & TBDY-2018 Zemin Sınıfları
Referanslar:
- Akkar, Sandıkkaya & Bommer (2014) / Kale, Akkar, Ansari & Hamzehloo (2015) — Türkiye & Orta Doğu GMPE
- TBDY-2018 (Türkiye Bina Deprem Yönetmeliği) — ZA, ZB, ZC, ZD, ZE Yerel Zemin Sınıfları & Fs Büyütme
- Worden et al. (2012) — PGA/PGV -> Modifiye Mercalli Şiddeti (MMI) dönüşümü
"""
import math
import numpy as np
import pandas as pd

# TBDY-2018 Tablo 16.1 Yerel Zemin Sınıfları (temsili Vs30 ve kısa periyot büyütme katsayısı Fs)
TBDY_ZEMIN_SINIFLARI = {
    "ZA": {"ad": "ZA — Sağlam, Sert Kaya", "vs30": 1600.0, "fs": 0.80, "aciklama": "Vs30 > 1500 m/sn (En düşük sarsıntı büyütmesi)"},
    "ZB": {"ad": "ZB — Az Ayrışmış Kaya", "vs30": 1000.0, "fs": 0.90, "aciklama": "760 < Vs30 ≤ 1500 m/sn"},
    "ZC": {"ad": "ZC — Çok Sıkı Kum/Çakıl/Sert Kil", "vs30": 520.0, "fs": 1.20, "aciklama": "360 < Vs30 ≤ 760 m/sn (Referans mühendislik zemini)"},
    "ZD": {"ad": "ZD — Orta Sıkı Kum/Katı Kil", "vs30": 260.0, "fs": 1.45, "aciklama": "180 ≤ Vs30 ≤ 360 m/sn (Belirgin zemin büyütmesi)"},
    "ZE": {"ad": "ZE — Gevşek Kum / Alüvyon / Yumuşak Kil", "vs30": 140.0, "fs": 1.85, "aciklama": "Vs30 < 180 m/sn (Yüksek büyütme & sıvılaşma riski)"},
}


def _mmi_sinif(mmi: float) -> tuple[str, str]:
    if mmi >= 8.5:
        return "IX+ (Yıkıcı)", "Çok ağır yapısal hasar; yüksek can kaybı riski"
    if mmi >= 7.5:
        return "VIII (Çok Şiddetli)", "Yığma ve zayıf binalarda ağır hasar/göçme"
    if mmi >= 6.5:
        return "VII (Çok Güçlü)", "Zayıf yapılarda orta-ağır hasar, sıva/duvar çatlakları"
    if mmi >= 5.5:
        return "VI (Güçlü)", "Herkes hisseder, eşyalar devrilir, hafif yapısal hasar"
    if mmi >= 4.5:
        return "V (Orta-Güçlü)", "Pencere/kapı sarsılır, uykudan uyandırır"
    if mmi >= 3.5:
        return "IV (Hafif-Orta)", "İç mekânlarda belirgin sarsıntı, hasarsız"
    return "II–III (Zayıf)", "Üst katlarda hafif hissedilir, hasarsız"


def akkar_kale_pga_pgv(
    mw: float,
    r_epi_km: float,
    derinlik_km: float = 10.0,
    zemin_sinifi: str = "ZC",
    fay_tipi: str = "dogrultu",
) -> dict:
    """
    Türkiye sığ kabuksal depremleri için Akkar-Kale (2014/2015) fonksiyonel formuna
    kalibre edilmiş PGA (g), PGV (cm/sn) ve TBDY-2018 zemin büyütmeli MMI tahmini.
    """
    z_info = TBDY_ZEMIN_SINIFLARI.get(zemin_sinifi, TBDY_ZEMIN_SINIFLARI["ZC"])
    vs30 = z_info["vs30"]
    fs_tbdy = z_info["fs"]

    r_hyp = math.hypot(max(0.5, float(r_epi_km)), max(5.0, float(derinlik_km)))
    r_eff = math.hypot(r_hyp, 6.5)  # Yakın alan doygunluk terimi (h_eff = 6.5 km)

    # Fay mekanizması düzeltmesi (ters fay +0.06, normal fay -0.04, doğrultu 0.0)
    f_mech = 0.06 if fay_tipi == "ters" else (-0.04 if fay_tipi == "normal" else 0.0)

    # Referans kaya (Vs30 = 760 m/sn) için log10(PGA [g]) — Akkar & Kale (2014/2015) Türkiye trendi
    m = float(mw)
    c_mag = 0.56 * (m - 6.0) - 0.045 * ((m - 6.0) ** 2)
    c_dist = (-1.18 + 0.095 * (m - 6.0)) * math.log10(r_eff / 10.0) - 0.0022 * (r_eff - 10.0)
    log10_pga_rock = -0.58 + c_mag + c_dist + f_mech

    # Doğrusal olmayan zemin büyütmesi (Vs30 + TBDY-2018 Fs harmanı)
    site_term = -0.32 * math.log10(vs30 / 760.0)
    pga_rock = 10.0 ** log10_pga_rock
    # Yüksek ivmede zemin sönümlemesi (non-linear soil damping)
    nl_factor = 1.0 / (1.0 + 0.35 * pga_rock) if vs30 < 360.0 else 1.0
    pga_g = float(np.clip(pga_rock * (10.0 ** site_term) * (fs_tbdy / 1.15) * nl_factor, 0.001, 1.85))

    # PGV (cm/sn) tahmini (Akkar-Kale PGV/PGA ölçeklemesi, büyük M'de uzun periyot baskınlığı)
    pgv_cms = float(np.clip(pga_g * 981.0 * (0.065 * (10.0 ** (0.14 * (m - 5.5)))) * ((760.0 / vs30) ** 0.28), 0.1, 220.0))

    # Worden vd. (2012) PGA (cm/sn^2) -> MMI dönüşümü
    pga_cms2 = pga_g * 981.0
    if pga_cms2 <= 37.0:
        mmi = 1.78 + 1.55 * math.log10(max(0.5, pga_cms2))
    else:
        mmi = -1.60 + 3.70 * math.log10(pga_cms2)
    mmi = float(np.clip(mmi, 1.0, 10.0))
    sinif, etki = _mmi_sinif(mmi)

    return {
        "mw": round(m, 1),
        "r_hyp_km": round(r_hyp, 1),
        "zemin_sinifi": zemin_sinifi,
        "vs30_ms": int(vs30),
        "fs_tbdy": fs_tbdy,
        "pga_g": round(pga_g, 3),
        "pgv_cms": round(pgv_cms, 1),
        "mmi": round(mmi, 2),
        "siddet_sinifi": sinif,
        "beklenen_etki": etki,
    }


def tbdy_zemin_kiyaslama_tablosu(mw: float, r_epi_km: float, derinlik_km: float = 10.0) -> pd.DataFrame:
    """Aynı senaryo depreminin ZA'dan ZE'ye 5 farklı TBDY-2018 zemin sınıfındaki PGA, PGV ve MMI etkisini kıyaslar."""
    rows = []
    for kod in ["ZA", "ZB", "ZC", "ZD", "ZE"]:
        res = akkar_kale_pga_pgv(mw=mw, r_epi_km=r_epi_km, derinlik_km=derinlik_km, zemin_sinifi=kod)
        rows.append({
            "Zemin Sınıfı": TBDY_ZEMIN_SINIFLARI[kod]["ad"],
            "Kod": kod,
            "Vs30 (m/sn)": res["vs30_ms"],
            "TBDY Fs": res["fs_tbdy"],
            "Tahmini PGA (g)": res["pga_g"],
            "Tahmini PGV (cm/sn)": res["pgv_cms"],
            "Tahmini MMI": res["mmi"],
            "Şiddet Sınıfı": res["siddet_sinifi"],
        })
    return pd.DataFrame(rows)
