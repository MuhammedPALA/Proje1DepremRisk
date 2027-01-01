"""
Proje 1 (V5.1) - API Anahtarsız Akıllı Türkçe Afet Veri Asistanı
Canlı deprem, diri fay, 81 il MeteoUYARI ve Hava Kirliliği (AQI) verileri üzerinden
esnek zaman penceresi (saat/gün/hafta/ay), adet (1-81) ve büyüklük filtreli
doğal Türkçe soruları anında yanıtlar.
"""
import re
import pandas as pd

from core.geo import ILLER_81, en_yakin_fay_bul
from core.weather import il_merkezleri_getir, fetch_turkiye_hava_durumu
from core.hazards import fetch_hava_kalitesi_81il


def _tr_norm(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")
    return text.translate(tr_map).lower().strip()


def _il_bul_metinden(soru: str) -> str | None:
    s_norm = _tr_norm(soru)
    for il in sorted(ILLER_81, key=len, reverse=True):
        if _tr_norm(il) in s_norm:
            return il
    return None


def _zaman_penceresi_bul(q: str) -> tuple[pd.Timedelta | None, str]:
    m_saat = re.search(r"son\s+(\d+)\s*saat", q)
    if m_saat:
        n = max(1, int(m_saat.group(1)))
        return pd.Timedelta(hours=n), f"Son {n} saatte"

    m_gun = re.search(r"son\s+(\d+)\s*gun", q)
    if m_gun:
        n = max(1, int(m_gun.group(1)))
        return pd.Timedelta(days=n), f"Son {n} günde"

    m_hafta = re.search(r"son\s+(\d+)\s*hafta", q)
    if m_hafta:
        n = max(1, int(m_hafta.group(1)))
        return pd.Timedelta(days=n * 7), f"Son {n} haftada"

    m_ay = re.search(r"son\s+(\d+)\s*ay", q)
    if m_ay:
        n = max(1, int(m_ay.group(1)))
        return pd.Timedelta(days=n * 30), f"Son {n} ayda"

    if "bugun" in q:
        return pd.Timedelta(hours=24), "Son 24 saatte"
    if "bu hafta" in q:
        return pd.Timedelta(days=7), "Son 7 günde"
    if "bu ay" in q:
        return pd.Timedelta(days=30), "Son 30 günde"

    return None, "Mevcut katalogda"


def _adet_bul(q: str, varsayilan: int = 5) -> int:
    # "15 ili", "10 sehir", "ilk 12", "20 deprem", "8 tane"
    m1 = re.search(r"(\d{1,2})\s*(?:il(?:i|e|de|in|ler)?|sehir|deprem|fay|tane|adet)", q)
    if m1:
        return max(1, min(81, int(m1.group(1))))
    m2 = re.search(r"(?:ilk|en\s+fazla|top)\s+(\d{1,2})\b", q)
    if m2:
        return max(1, min(81, int(m2.group(1))))
    return varsayilan


def _min_mag_bul(q: str) -> float | None:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m\b|buyuklug|ustu|uzeri|ve\s*uzeri|ve\s*ustu|\+)", q)
    if m:
        try:
            val = float(m.group(1).replace(",", "."))
            if 1.0 <= val <= 9.0:
                return val
        except ValueError:
            pass
    m2 = re.search(r"(?:m\s*>=?|buyukluk\s*>=?)\s*(\d+(?:[.,]\d+)?)", q)
    if m2:
        try:
            return float(m2.group(1).replace(",", "."))
        except ValueError:
            pass
    return None


def _zaman_ve_mag_filtrele(df: pd.DataFrame, q: str) -> tuple[pd.DataFrame, str]:
    sub = df.copy()
    delta, zaman_etiket = _zaman_penceresi_bul(q)
    if delta is not None and "tarih_tr" in sub.columns:
        dt = pd.to_datetime(sub["tarih_tr"], format="mixed", errors="coerce")
        if dt.notna().any():
            ref = dt.max()
            sub = sub[dt >= (ref - delta)]

    min_m = _min_mag_bul(q)
    if min_m is not None and "buyukluk" in sub.columns:
        sub = sub[sub["buyukluk"] >= min_m]
        zaman_etiket = f"{zaman_etiket} (M ≥ {min_m:.1f})"

    return sub, zaman_etiket


def soruyu_yanitla(
    soru: str,
    df_deprem: pd.DataFrame,
    df_hava: pd.DataFrame | None = None,
    df_aqi: pd.DataFrame | None = None,
) -> str:
    if not soru or not soru.strip():
        return "Lütfen bir soru yazın (ör. *'Son 35 günde en çok deprem olan 15 ili listele'*)."

    q = _tr_norm(soru)
    il = _il_bul_metinden(soru)

    # 1) Diri fay sorusu
    if "fay" in q:
        if il:
            merkezler = il_merkezleri_getir()
            sub = merkezler[merkezler["il"] == il]
            if not sub.empty:
                fay_km, fay_ad = en_yakin_fay_bul(float(sub.iloc[0]["enlem"]), float(sub.iloc[0]["boylam"]))
                return (
                    f"🧭 **{il}** il merkezine en yakın GEM/MTA diri fay hattı: **{fay_ad}** "
                    f"(kuş uçuşu **{fay_km} km**)."
                )
        if not df_deprem.empty and "en_yakin_fay" in df_deprem.columns:
            top_n = _adet_bul(q, varsayilan=5)
            top_fay = df_deprem["en_yakin_fay"].value_counts().head(top_n)
            satirlar = [f"{i}. **{k}** ({v} deprem)" for i, (k, v) in enumerate(top_fay.items(), 1)]
            return f"🧭 En aktif {len(satirlar)} diri fay zonu:\n" + "\n".join(satirlar)

    # 2) Hava durumu veya Hava kirliliği (AQI) sorusu
    if any(k in q for k in ["hava", "aqi", "kirlilik", "kirli", "toz", "yagis", "ruzgar", "meteo", "uyari"]):
        if df_hava is None:
            try:
                df_hava = fetch_turkiye_hava_durumu(gun_index=0)
            except Exception:
                df_hava = pd.DataFrame()
        if df_aqi is None:
            try:
                df_aqi = fetch_hava_kalitesi_81il()
            except Exception:
                df_aqi = pd.DataFrame()

        if il:
            parcalar = [f"🌦️ **{il} — Bugünün Hava & Kirlilik Özeti:**"]
            if df_hava is not None and not df_hava.empty:
                sh = df_hava[df_hava["il"] == il]
                if not sh.empty:
                    r = sh.iloc[0]
                    parcalar.append(
                        f"- **MeteoUYARI:** `{r['uyari_kodu']}` ({r['uyari_sebebi']}) | {r['durum']}, "
                        f"**{r['sicaklik_c']}°C**, Rüzgar Hamlesi: **{r['hamle_kmh']} km/sa**, 24s Yağış: **{r['yagis_24s_mm']} mm**"
                    )
            if df_aqi is not None and not df_aqi.empty:
                sa = df_aqi[df_aqi["il"] == il]
                if not sa.empty:
                    a = sa.iloc[0]
                    parcalar.append(
                        f"- **Hava Kirliliği:** Avrupa AQI **{a['aqi']:.0f}** ({a['seviye']}) | "
                        f"PM2.5: **{a['pm25']} µg/m³**, PM10: **{a['pm10']} µg/m³**, Çöl Tozu: **{a['toz_ug_m3']} µg/m³**"
                    )
            return "\n".join(parcalar)

        if any(k in q for k in ["aqi", "kirlilik", "kirli", "toz"]) and df_aqi is not None and not df_aqi.empty:
            top_n = _adet_bul(q, varsayilan=5)
            top_k = df_aqi.sort_values("aqi", ascending=False).head(top_n)
            satirlar = [f"{i}. **{r['il']}** — AQI **{r['aqi']:.0f}** ({r['seviye']}, PM10: {r['pm10']})" for i, (_, r) in enumerate(top_k.iterrows(), 1)]
            return f"💨 Bugün hava kirliliği (Avrupa AQI) en yüksek {len(satirlar)} il:\n" + "\n".join(satirlar)

        if df_hava is not None and not df_hava.empty:
            k = int((df_hava["uyari_kodu"] == "Kırmızı").sum())
            t = int((df_hava["uyari_kodu"] == "Turuncu").sum())
            s = int((df_hava["uyari_kodu"] == "Sarı").sum())
            return f"🌦️ Bugün 81 ilde **🔴 {k} Kırmızı**, **🟠 {t} Turuncu**, **🟡 {s} Sarı** MeteoUYARI bulunuyor. En riskli il: **{df_hava.iloc[0]['il']}** ({df_hava.iloc[0]['uyari_sebebi']})."

    if df_deprem is None or df_deprem.empty:
        return "Şu anda analiz edilecek deprem verisi bulunamadı."

    sub_filtre, etiket = _zaman_ve_mag_filtrele(df_deprem, q)
    if il:
        sub_filtre = sub_filtre[sub_filtre["il"] == il]

    # 3) En büyük deprem
    if any(k in q for k in ["en buyuk", "maksimum", "en siddetli", "pik"]):
        if sub_filtre.empty:
            return f"{etiket} {'**' + il + '** ilinde ' if il else ''}kayıtlı deprem bulunamadı."
        r = sub_filtre.sort_values(["buyukluk", "tarih_tr"], ascending=False).iloc[0]
        return (
            f"🌋 {etiket} {'**' + il + '** ilindeki ' if il else ''}en büyük deprem: **{r['il']} — {r['buyukluk']:.1f} M** "
            f"({r.get('yer', '')}), Tarih: `{str(r.get('tarih_tr', ''))[:16]}`, "
            f"Derinlik: **{r.get('derinlik', 0):.1f} km**, Fay Uzaklığı: **{r.get('fay_mesafesi_km', 0):.1f} km** ({r.get('kaynak', '')})."
        )

    # 4) Son deprem(ler)
    if any(k in q for k in ["son deprem", "en son", "az once"]):
        if sub_filtre.empty:
            return f"{etiket} {'**' + il + '** ilinde ' if il else ''}güncel deprem kaydı yok."
        top_n = _adet_bul(q, varsayilan=1)
        sonlar = sub_filtre.sort_values("tarih_tr", ascending=False).head(top_n)
        if len(sonlar) == 1:
            r = sonlar.iloc[0]
            return (
                f"⏱️ En son kaydedilen deprem: **{r['il']} — {r['buyukluk']:.1f} M** "
                f"({r.get('yer', '')}), Tarih: `{str(r.get('tarih_tr', ''))[:16]}`, "
                f"Derinlik: **{r.get('derinlik', 0):.1f} km**, Öncelik: **{r.get('oncelik', '-')}**."
            )
        satirlar = [
            f"{i}. **{r['il']} — {r['buyukluk']:.1f} M** ({str(r.get('tarih_tr', ''))[:16]}, {r.get('yer', '')})"
            for i, (_, r) in enumerate(sonlar.iterrows(), 1)
        ]
        return f"⏱️ En son {len(satirlar)} deprem:\n" + "\n".join(satirlar)

    # 5) Kritik deprem sayısı
    if "kritik" in q:
        kritik_df = sub_filtre[sub_filtre["oncelik"] == "Kritik"]
        if kritik_df.empty:
            return f"🟢 {etiket} {'**' + il + '** ilinde ' if il else ''}**Kritik (TAMP S2–S4)** seviyesinde deprem bulunmuyor."
        top = kritik_df.sort_values("buyukluk", ascending=False).head(5)
        liste = ", ".join([f"**{r['il']} {r['buyukluk']:.1f} M**" for _, r in top.iterrows()])
        return f"🚨 {etiket} toplam **{len(kritik_df)}** adet Kritik (TAMP S2–S4) deprem kaydı var. Öne çıkanlar: {liste}."

    # 6) En çok deprem / aktif iller listesi (esnek zaman + esnek adet 1..81)
    if any(k in q for k in ["en cok", "en aktif", "en riskli", "listele", "sirala", "ilk "]):
        top_n = _adet_bul(q, varsayilan=5)
        if sub_filtre.empty:
            return f"{etiket} kayıtlı deprem bulunamadı."
        sayim = (
            sub_filtre.groupby("il")
            .agg(n=("buyukluk", "count"), mx=("buyukluk", "max"))
            .sort_values(["n", "mx"], ascending=False)
            .head(top_n)
        )
        satirlar = [
            f"{idx}. **{il_k}** — {int(row['n'])} deprem (Maks. {row['mx']:.1f} M)"
            for idx, (il_k, row) in enumerate(sayim.iterrows(), 1)
        ]
        return f"📊 **{etiket}** en çok deprem kaydedilen **{len(satirlar)} il** (toplam {len(sub_filtre)} kayıt):\n" + "\n".join(satirlar)

    # 7) "Kaç deprem oldu?" sayım sorusu
    if any(k in q for k in ["kac deprem", "kac tane", "toplam deprem", "deprem sayisi"]):
        if sub_filtre.empty:
            return f"📊 {etiket} {'**' + il + '** ilinde ' if il else ''}kayıtlı deprem bulunmuyor."
        return (
            f"📊 **{etiket}** {'**' + il + '** ilinde ' if il else 'Türkiye genelinde '}toplam **{len(sub_filtre)}** deprem kaydedildi "
            f"(Maks. **{sub_filtre['buyukluk'].max():.1f} M**, Ort. Derinlik: **{sub_filtre['derinlik'].mean():.1f} km**)."
        )

    # 8) Sadece il adı geçtiyse o ilin özeti
    if il:
        if sub_filtre.empty:
            return f"📍 {etiket} **{il}** ilinde kayıtlı deprem bulunmuyor."
        return (
            f"📍 **{il} Özeti ({etiket}):** Toplam **{len(sub_filtre)}** deprem, Maks. Büyüklük: **{sub_filtre['buyukluk'].max():.1f} M**, "
            f"Ort. Derinlik: **{sub_filtre['derinlik'].mean():.1f} km**, Kritik Sayısı: **{int((sub_filtre['oncelik'] == 'Kritik').sum())}**."
        )

    return (
        "🤖 Şu örnek soruları deneyebilirsin:\n"
        "- *Son 35 günde en çok deprem olan 15 ili listele*\n"
        "- *Son 30 günde 4.0 üstü kaç deprem oldu?*\n"
        "- *İstanbul'da bugün hava ve AQI nasıl?*\n"
        "- *İzmir'e en yakın diri fay kaç km?*"
    )
