"""
Proje 1 (V5) - API Anahtarsız Türkçe Afet Veri Asistanı
Canlı deprem, diri fay, 81 il MeteoUYARI ve Hava Kirliliği (AQI) verileri üzerinden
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


def soruyu_yanitla(
    soru: str,
    df_deprem: pd.DataFrame,
    df_hava: pd.DataFrame | None = None,
    df_aqi: pd.DataFrame | None = None,
) -> str:
    if not soru or not soru.strip():
        return "Lütfen bir soru yazın (ör. *'Son 7 günde en çok deprem olan 3 il?'* veya *'İzmir'e en yakın diri fay?'*)."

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
            top_fay = df_deprem["en_yakin_fay"].value_counts().head(3)
            liste = ", ".join([f"**{k}** ({v} deprem)" for k, v in top_fay.items()])
            return f"🧭 Mevcut katalogda en aktif 3 diri fay zonu: {liste}."

    # 2) Hava durumu veya Hava kirliliği (AQI) sorusu
    if any(k in q for k in ["hava", "aqi", "kirlilik", "toz", "yagis", "ruzgar", "meteo", "uyari"]):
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
                        f"PM2.5: **{a['pm2_5']} µg/m³**, PM10: **{a['pm10']} µg/m³**, Çöl Tozu: **{a['toz_ug_m3']} µg/m³**"
                    )
            return "\n".join(parcalar)

        if any(k in q for k in ["aqi", "kirlilik", "toz"]) and df_aqi is not None and not df_aqi.empty:
            top3 = df_aqi.sort_values("aqi", ascending=False).head(3)
            satir = ", ".join([f"**{r['il']}** (AQI {r['aqi']:.0f}, {r['seviye']})" for _, r in top3.iterrows()])
            return f"💨 Bugün Türkiye'de hava kirliliği (Avrupa AQI) en yüksek 3 il: {satir}."

        if df_hava is not None and not df_hava.empty:
            k = int((df_hava["uyari_kodu"] == "Kırmızı").sum())
            t = int((df_hava["uyari_kodu"] == "Turuncu").sum())
            s = int((df_hava["uyari_kodu"] == "Sarı").sum())
            return f"🌦️ Bugün 81 ilde **🔴 {k} Kırmızı**, **🟠 {t} Turuncu**, **🟡 {s} Sarı** MeteoUYARI bulunuyor. En riskli il: **{df_hava.iloc[0]['il']}** ({df_hava.iloc[0]['uyari_sebebi']})."

    if df_deprem is None or df_deprem.empty:
        return "Şu anda analiz edilecek deprem verisi bulunamadı."

    # 3) En büyük deprem
    if any(k in q for k in ["en buyuk", "maksimum", "en siddetli", "pik"]):
        sub = df_deprem[df_deprem["il"] == il] if il else df_deprem
        if sub.empty:
            return f"**{il}** ilinde kayıtlı deprem bulunamadı."
        r = sub.sort_values(["buyukluk", "tarih_tr"], ascending=False).iloc[0]
        return (
            f"🌋 {'**' + il + '** ilindeki ' if il else ''}En büyük deprem: **{r['il']} — {r['buyukluk']:.1f} M** "
            f"({r.get('yer', '')}), Tarih: `{str(r.get('tarih_tr', ''))[:16]}`, "
            f"Derinlik: **{r.get('derinlik', 0):.1f} km**, Fay Uzaklığı: **{r.get('fay_mesafesi_km', 0):.1f} km** ({r.get('kaynak', '')})."
        )

    # 4) Son deprem
    if any(k in q for k in ["son deprem", "en son", "az once"]):
        sub = df_deprem[df_deprem["il"] == il] if il else df_deprem
        if sub.empty:
            return f"**{il}** ilinde güncel deprem kaydı yok."
        r = sub.sort_values("tarih_tr", ascending=False).iloc[0]
        return (
            f"⏱️ En son kaydedilen deprem: **{r['il']} — {r['buyukluk']:.1f} M** "
            f"({r.get('yer', '')}), Tarih: `{str(r.get('tarih_tr', ''))[:16]}`, "
            f"Derinlik: **{r.get('derinlik', 0):.1f} km**, Öncelik: **{r.get('oncelik', '-')}**."
        )

    # 5) Kritik deprem sayısı
    if "kritik" in q:
        sub = df_deprem[df_deprem["il"] == il] if il else df_deprem
        kritik_df = sub[sub["oncelik"] == "Kritik"]
        if kritik_df.empty:
            return f"🟢 {'**' + il + '** ilinde ' if il else ''}Mevcut katalogda **Kritik (TAMP S2–S4)** seviyesinde deprem bulunmuyor."
        top = kritik_df.sort_values("buyukluk", ascending=False).head(3)
        liste = ", ".join([f"**{r['il']} {r['buyukluk']:.1f} M**" for _, r in top.iterrows()])
        return f"🚨 Toplam **{len(kritik_df)}** adet Kritik (TAMP S2–S4) deprem kaydı var. Öne çıkanlar: {liste}."

    # 6) En çok deprem / aktif iller (son 7 gün veya genel)
    if any(k in q for k in ["en cok", "en aktif", "en riskli", "ilk 3", "ilk 5", "son 7"]):
        m_n = re.search(r"\b([1-9])\b", q)
        top_n = int(m_n.group(1)) if m_n else 3
        sub = df_deprem.copy()
        etiket = "Mevcut katalogda"
        if "7" in q and "tarih_tr" in sub.columns:
            dt = pd.to_datetime(sub["tarih_tr"], errors="coerce")
            if dt.notna().any():
                sub = sub[dt >= (dt.max() - pd.Timedelta(days=7))]
                etiket = "Son 7 günde"
        if sub.empty:
            return f"{etiket} kayıtlı deprem bulunamadı."
        sayim = sub.groupby("il").agg(n=("buyukluk", "count"), mx=("buyukluk", "max")).sort_values(["n", "mx"], ascending=False).head(top_n)
        satirlar = [f"**{idx}. {il_k}** ({int(row['n'])} deprem, Maks. {row['mx']:.1f} M)" for idx, (il_k, row) in enumerate(sayim.iterrows(), 1)]
        return f"📊 {etiket} en çok deprem kaydedilen {len(satirlar)} il: " + " · ".join(satirlar) + "."

    # 7) Sadece il adı geçtiyse o ilin özeti
    if il:
        sub = df_deprem[df_deprem["il"] == il]
        if sub.empty:
            return f"📍 **{il}** ilinde mevcut katalog penceresinde kayıtlı deprem bulunmuyor."
        return (
            f"📍 **{il} Özeti:** Toplam **{len(sub)}** deprem, Maks. Büyüklük: **{sub['buyukluk'].max():.1f} M**, "
            f"Ort. Derinlik: **{sub['derinlik'].mean():.1f} km**, Kritik Sayısı: **{int((sub['oncelik'] == 'Kritik').sum())}**."
        )

    return (
        "🤖 Şu örnek soruları deneyebilirsin:\n"
        "- *Son 7 günde en çok deprem olan 3 il?*\n"
        "- *Balıkesir'de bugün hava ve AQI nasıl?*\n"
        "- *İzmir'e en yakın diri fay kaç km?*\n"
        "- *En büyük deprem hangisi?*"
    )
