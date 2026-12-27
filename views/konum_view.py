"""Sayfa 5: Tek Tıkla Konum Risk Karnesi + Deprem Senaryo Simülatörü"""
from urllib.parse import quote
import numpy as np
import pandas as pd
import folium
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from core.geo import FAULT_DATA, adres_ara_turkiye, en_yakin_fay_bul
from core.gmpe import TBDY_ZEMIN_SINIFLARI, akkar_kale_pga_pgv, tbdy_zemin_kiyaslama_tablosu
from core.hazards import fetch_acil_altyapi_overpass, fetch_hava_kalitesi_81il
from core.maps import renk_getir
from core.models import konum_risk_karnesi, deprem_senaryo_simulasyonu
from core.share_card import CANLI_PANEL_URL, paylasim_karti_png_uret
from core.tamp import TAMP_SEVIYELERI, senaryodan_tamp_seviyesi, tamp_aktivasyon_tablosu
from core.ui import render_kpi_cards, section_header
from core.weather import il_merkezleri_getir, fetch_turkiye_hava_durumu
from rapor_uret import il_ozel_pdf_uret


@st.cache_data(ttl=1800, show_spinner=False)
def _cached_acil_altyapi(lat_r: float, lon_r: float, yaricap_m: int) -> pd.DataFrame:
    return fetch_acil_altyapi_overpass(lat_r, lon_r, yaricap_m=yaricap_m)


@st.cache_data(ttl=600, show_spinner=False)
def _cached_hava_ve_aqi():
    df_h = fetch_turkiye_hava_durumu(gun_index=0)
    df_a = fetch_hava_kalitesi_81il()
    return df_h, df_a


def _render_il_afet_karnesi(df_ham: pd.DataFrame):
    section_header(
        "🏙️",
        "81 İl Tek Ekran Çoklu Afet Karnesi & İl Özel PDF Raporu",
        "Herhangi bir ili seçin; o ilin deprem geçmişi, en yakın GEM/MTA diri fayı, anlık MeteoUYARI hava durumu ve Hava Kirliliği (AQI) tek kartta birleşsin.",
        badge="81 İl PDF Karne",
        accent="#2563EB",
    )

    merkezler = il_merkezleri_getir()
    iller_81 = sorted(merkezler["il"].tolist()) if not merkezler.empty else sorted(df_ham["il"].dropna().unique().tolist())
    _dl_il = st.session_state.get("deep_link_il", "")
    _varsayilan_idx = iller_81.index(_dl_il) if _dl_il in iller_81 else (iller_81.index("İstanbul") if "İstanbul" in iller_81 else 0)
    secili_il = st.selectbox("📍 İl Seçin (81 İl)", iller_81, index=_varsayilan_idx)

    il_row = merkezler[merkezler["il"] == secili_il]
    il_lat = float(il_row.iloc[0]["enlem"]) if not il_row.empty else 39.0
    il_lon = float(il_row.iloc[0]["boylam"]) if not il_row.empty else 35.0
    fay_km, fay_ad = en_yakin_fay_bul(il_lat, il_lon)

    df_il = df_ham[df_ham["il"] == secili_il].copy()
    hava_row, aqi_row = None, None
    try:
        df_h, df_a = _cached_hava_ve_aqi()
        if df_h is not None and not df_h.empty:
            sub_h = df_h[df_h["il"] == secili_il]
            if not sub_h.empty:
                hava_row = sub_h.iloc[0].to_dict()
        if df_a is not None and not df_a.empty:
            sub_a = df_a[df_a["il"] == secili_il]
            if not sub_a.empty:
                aqi_row = sub_a.iloc[0].to_dict()
    except Exception:
        pass

    render_kpi_cards([
        {
            "label": "Kayıtlı Deprem",
            "value": f"{len(df_il):,}",
            "sub": f"{secili_il} aktif katalog",
            "icon": "🌋",
            "color": "#2563EB",
            "bg": "#EFF6FF",
        },
        {
            "label": "Maks. Büyüklük",
            "value": f"{df_il['buyukluk'].max():.1f} M" if not df_il.empty else "-",
            "sub": "Kaydedilen en büyük sarsıntı",
            "icon": "📈",
            "color": "#DC2626",
            "bg": "#FEF2F2",
        },
        {
            "label": "En Yakın Diri Fay",
            "value": f"{fay_km} km",
            "sub": fay_ad[:30],
            "icon": "🧭",
            "color": "#EA580C",
            "bg": "#FFF7ED",
        },
        {
            "label": "MeteoUYARI Durumu",
            "value": hava_row["uyari_kodu"] if hava_row else "-",
            "sub": f"{hava_row['sicaklik_c']}°C · Rüzgar {hava_row['hamle_kmh']} km/s" if hava_row else "Veri bekleniyor",
            "icon": "🌦️",
            "color": "#0284C7",
            "bg": "#F0F9FF",
        },
        {
            "label": "Hava Kirliliği (EAQI)",
            "value": f"AQI {aqi_row['aqi']:.0f}" if aqi_row else "-",
            "sub": f"{aqi_row['seviye']} · PM10: {aqi_row['pm10']}" if aqi_row else "Veri bekleniyor",
            "icon": "💨",
            "color": "#7C3AED",
            "bg": "#F5F3FF",
        },
    ])

    pdf_bytes = il_ozel_pdf_uret(secili_il, df_ham, fay_km=fay_km, fay_ad=fay_ad, hava_row=hava_row, aqi_row=aqi_row)
    st.download_button(
        label=f"📄 {secili_il} — İl Özel Çoklu Afet Risk Karnesi (PDF İndir)",
        data=pdf_bytes,
        file_name=f"{secili_il}_Afet_Risk_Karnesi.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )

    if not df_il.empty:
        st.markdown(f"#### 📋 {secili_il} — Son Deprem Kayıtları")
        cols = [c for c in ["tarih_tr", "yer", "buyukluk", "derinlik", "tahmini_mmi", "fay_mesafesi_km", "oncelik", "kaynak"] if c in df_il.columns]
        st.dataframe(df_il.sort_values("tarih_tr", ascending=False)[cols].head(25), use_container_width=True, height=280, hide_index=True)
    else:
        st.info(f"{secili_il} ilinde mevcut katalog penceresinde kayıtlı deprem bulunmamaktadır.")


SEHIR_KOORD = {
    "Haritada Tıklanan Nokta": None,
    "İstanbul (Merkez)": (41.0082, 28.9784),
    "İzmir (Konak)": (38.4192, 27.1287),
    "Ankara (Çankaya)": (39.9208, 32.8541),
    "Balıkesir (Sındırgı)": (39.2400, 28.1800),
    "Adana (Kozan)": (37.4550, 35.8150),
    "Kahramanmaraş": (37.5858, 36.9371),
    "Hatay (Antakya)": (36.2023, 36.1613),
    "Malatya": (38.3552, 38.3095),
    "Van": (38.4891, 43.4089),
    "Bursa": (40.1885, 29.0610),
    "Muğla": (37.2153, 28.3636),
    "Erzincan": (39.7500, 39.5000),
}


def render_konum_view(df_ham: pd.DataFrame):
    section_header(
        "📍",
        "Konum Risk Karnesi, 81 İl Afet Profili & Senaryo Simülatörü",
        "Nokta bazlı sismik tehlike, TBDY-2018 ZA–ZE zemin simülasyonu, TAMP 23 grup aktivasyonu ve yakın plan toplanma alanları.",
        badge="CBS & TBDY-2018",
        accent="#DC2626",
    )
    _alt_secenekler = ["📍 Nokta / Harita Tıklaması & Acil Altyapı", "🏙️ 81 İl Tek Ekran Afet Karnesi + İl Özel PDF"]
    _alt_idx = 1 if st.session_state.get("konum_alt_mod") == _alt_secenekler[1] else 0
    konum_mod = st.radio(
        "Konum Modu",
        _alt_secenekler,
        index=_alt_idx,
        horizontal=True,
        label_visibility="collapsed",
    )
    st.session_state["konum_alt_mod"] = konum_mod
    if konum_mod.startswith("🏙️"):
        _render_il_afet_karnesi(df_ham)
        return

    if "konum_tik_lat" not in st.session_state:
        st.session_state["konum_tik_lat"] = 41.0082
        st.session_state["konum_tik_lon"] = 28.9784
    if "konum_mod" not in st.session_state:
        st.session_state["konum_mod"] = "İstanbul (Merkez)"

    # ---------------- ADRES / MAHALLE / İLÇE ARAMA KUTUSU ----------------
    with st.container(border=True):
        with st.form("adres_arama_form", clear_on_submit=False):
            ar1, ar2 = st.columns([4, 1])
            adres_sorgu = ar1.text_input(
                "🔍 Evin, Mahallen veya İlçeni Ara",
                placeholder="Örn: Kadıköy Moda, Karşıyaka İzmir, Çankaya Ankara, Sındırgı Balıkesir...",
                label_visibility="collapsed",
            )
            ara_tik = ar2.form_submit_button("🔍 Adres Bul", use_container_width=True, type="primary")
        if ara_tik and adres_sorgu.strip():
            with st.spinner("Türkiye adres veri tabanında aranıyor..."):
                bulunanlar = adres_ara_turkiye(adres_sorgu.strip(), limit=6)
            st.session_state["adres_sonuclari"] = bulunanlar
            if bulunanlar:
                st.session_state["konum_tik_lat"] = bulunanlar[0]["lat"]
                st.session_state["konum_tik_lon"] = bulunanlar[0]["lon"]
                st.session_state["konum_mod"] = "Haritada Tıklanan Nokta"
                st.session_state["konum_etiket"] = bulunanlar[0]["ad"]
                st.rerun()
            else:
                st.warning("Bu arama için Türkiye içinde eşleşen adres bulunamadı. İlçe veya il adı ekleyerek tekrar deneyin.")

        if st.session_state.get("adres_sonuclari"):
            sonuc_list = st.session_state["adres_sonuclari"]
            if len(sonuc_list) > 1:
                sec_adres = st.selectbox(
                    "📍 Bulunan Konumlar (Değiştirmek için seçin)",
                    options=range(len(sonuc_list)),
                    format_func=lambda i: f"{sonuc_list[i]['ad']} ({sonuc_list[i]['lat']}, {sonuc_list[i]['lon']})",
                    key="adres_sonuc_sec",
                )
                if (
                    abs(st.session_state["konum_tik_lat"] - sonuc_list[sec_adres]["lat"]) > 1e-4
                    or abs(st.session_state["konum_tik_lon"] - sonuc_list[sec_adres]["lon"]) > 1e-4
                ):
                    st.session_state["konum_tik_lat"] = sonuc_list[sec_adres]["lat"]
                    st.session_state["konum_tik_lon"] = sonuc_list[sec_adres]["lon"]
                    st.session_state["konum_mod"] = "Haritada Tıklanan Nokta"
                    st.session_state["konum_etiket"] = sonuc_list[sec_adres]["ad"]
                    st.rerun()

        kc1, kc2, kc3, kc4 = st.columns([1.4, 1, 1, 1.2])
        sehir_listesi = list(SEHIR_KOORD.keys())
        secili_nokta = kc1.selectbox(
            "🏙️ Hazır Konum / Harita Tıklaması",
            sehir_listesi,
            index=sehir_listesi.index(st.session_state["konum_mod"]) if st.session_state["konum_mod"] in sehir_listesi else 1,
        )
        if secili_nokta != st.session_state["konum_mod"]:
            st.session_state["konum_mod"] = secili_nokta
            if SEHIR_KOORD[secili_nokta] is not None:
                st.session_state["konum_tik_lat"], st.session_state["konum_tik_lon"] = SEHIR_KOORD[secili_nokta]
                st.session_state["konum_etiket"] = secili_nokta

        def_lat = float(np.clip(st.session_state["konum_tik_lat"], 35.0, 42.5))
        def_lon = float(np.clip(st.session_state["konum_tik_lon"], 25.5, 45.5))
        k_lat = kc2.number_input("Enlem (°N)", 35.0, 42.5, def_lat, step=0.05, format="%.4f")
        k_lon = kc3.number_input("Boylam (°E)", 25.5, 45.5, def_lon, step=0.05, format="%.4f")
        k_yaricap = kc4.slider("Tarama Yarıçapı (km)", 20, 150, 50, step=10)

    karne = konum_risk_karnesi(k_lat, k_lon, df_ham, yaricap_km=float(k_yaricap))

    render_kpi_cards([
        {
            "label": "Yerel Risk Derecesi",
            "value": karne["risk_derecesi"],
            "sub": f"Bileşik risk skoru: {karne['risk_skoru']}/100",
            "icon": "🛡️",
            "color": "#DC2626",
            "bg": "#FEF2F2",
        },
        {
            "label": "En Yakın Diri Fay",
            "value": f"{karne['fay_mesafesi_km']} km",
            "sub": karne["en_yakin_fay"][:28],
            "icon": "🧭",
            "color": "#EA580C",
            "bg": "#FFF7ED",
        },
        {
            "label": f"{k_yaricap} km Çevrede Deprem",
            "value": f"{karne['yakin_deprem_sayisi']}",
            "sub": f"Konum ili: {karne['il']}",
            "icon": "📡",
            "color": "#2563EB",
            "bg": "#EFF6FF",
        },
        {
            "label": "Çevrede Maks. Büyüklük",
            "value": f"{karne['maks_buyukluk']:.1f} M" if karne["yakin_deprem_sayisi"] > 0 else "-",
            "sub": "Yarıçap içi pik büyüklük",
            "icon": "🌋",
            "color": "#991B1B",
            "bg": "#FEF2F2",
        },
        {
            "label": "Tahmini Maks. Şiddet",
            "value": f"MMI {karne['maks_mmi']:.1f}" if karne["yakin_deprem_sayisi"] > 0 else "-",
            "sub": "Worden (2012) sarsıntı şiddeti",
            "icon": "📊",
            "color": "#7C3AED",
            "bg": "#F5F3FF",
        },
    ])

    ESRI_STREET = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"

    # ---------------- 1. HARİTA (YUKARIDA): KONUM RİSK KARNESİ HARİTASI ----------------
    section_header(
        "🗺️",
        "Konum Risk Karnesi Haritası (Diri Faylar & Çevre Depremleri)",
        "Harita üzerinde herhangi bir noktaya tek tıkla basarak anında yeni risk karnesi ve toplanma alanları hesaplayın.",
        badge=f"{karne['il']} · {k_yaricap} km",
        accent="#2563EB",
    )
    m_konum = folium.Map(location=[k_lat, k_lon], zoom_start=8, tiles=None)
    folium.TileLayer(tiles=ESRI_STREET, attr="Esri", name="Esri Sokak").add_to(m_konum)
    if FAULT_DATA:
        folium.GeoJson(FAULT_DATA, name="GEM/MTA Diri Faylar", style_function=lambda _: {"color": "#B71C1C", "weight": 2.4, "opacity": 0.8}).add_to(m_konum)
    folium.Circle(location=[k_lat, k_lon], radius=k_yaricap * 1000, color="#1D4ED8", fill=True, fill_color="#3B82F6", fill_opacity=0.08).add_to(m_konum)
    folium.Marker(location=[k_lat, k_lon], popup=f"<b>{karne['il']}</b><br>Risk: {karne['risk_derecesi']}", icon=folium.Icon(color="blue", icon="crosshairs", prefix="fa")).add_to(m_konum)
    for _, r in karne["yakin_df"].iterrows():
        folium.CircleMarker(
            location=[float(r["enlem"]), float(r["boylam"])],
            radius=4 + max(0, float(r["buyukluk"]) - 2.0) * 3.0,
            color="black", weight=1, fill=True, fill_color=renk_getir(r.get("oncelik", "Düşük")), fill_opacity=0.88,
            tooltip=f"{r['yer']} — {r['buyukluk']:.1f} M ({r['uzaklik_km']} km)",
        ).add_to(m_konum)
    folium.LayerControl(collapsed=True).add_to(m_konum)

    map_out = st_folium(m_konum, use_container_width=True, height=430, returned_objects=["last_clicked"], key="harita_konum_risk")
    if map_out and map_out.get("last_clicked"):
        clk = map_out["last_clicked"]
        new_lat = round(float(np.clip(clk["lat"], 35.0, 42.5)), 4)
        new_lon = round(float(np.clip(clk["lng"], 25.5, 45.5)), 4)
        if (abs(st.session_state["konum_tik_lat"] - new_lat) > 1e-4) or (abs(st.session_state["konum_tik_lon"] - new_lon) > 1e-4):
            st.session_state["konum_tik_lat"] = new_lat
            st.session_state["konum_tik_lon"] = new_lon
            st.session_state["konum_mod"] = "Haritada Tıklanan Nokta"
            st.rerun()

    with st.expander("🎯 TBDY-2018 & Akkar–Kale GMPE Senaryo Simülatörü + TAMP 23 Grup Matrisi", expanded=True):
        sc1, sc2, sc3 = st.columns(3)
        sen_derinlik = sc1.slider("Senaryo Odak Derinliği (km)", 5, 25, 10, 1)
        sen_ozel_m = sc2.slider("Senaryo Büyüklüğü (Mw)", 5.0, 7.8, 6.5, 0.1)
        zemin_kodlari = list(TBDY_ZEMIN_SINIFLARI.keys())
        secili_zemin = sc3.selectbox(
            "🏗️ TBDY-2018 Zemin Sınıfı",
            options=zemin_kodlari,
            index=2,
            format_func=lambda k: TBDY_ZEMIN_SINIFLARI[k]["ad"],
        )
        gmpe_res = akkar_kale_pga_pgv(
            mw=float(sen_ozel_m),
            r_epi_km=float(karne["fay_mesafesi_km"]),
            derinlik_km=float(sen_derinlik),
            zemin_sinifi=secili_zemin,
        )
        tamp_kod = senaryodan_tamp_seviyesi(float(sen_ozel_m), gmpe_res["mmi"])
        tamp_info = TAMP_SEVIYELERI[tamp_kod]

        g1, g2, g3, g4 = st.columns(4)
        g1.metric("Tahmini PGA", f"{gmpe_res['pga_g']:.3f} g", f"TBDY {secili_zemin} (Fs={gmpe_res['fs_tbdy']})")
        g2.metric("Tahmini PGV", f"{gmpe_res['pgv_cms']:.1f} cm/sn", f"Vs30 ≈ {gmpe_res['vs30_ms']} m/sn")
        g3.metric("Yerel Şiddet (MMI)", f"{gmpe_res['mmi']:.2f}", gmpe_res["siddet_sinifi"])
        g4.metric("TAMP Müdahale Seviyesi", tamp_kod, tamp_info["destek"][:28])

        st.caption(
            f"Referans Fay: **{karne['en_yakin_fay']}** ({karne['fay_mesafesi_km']} km, h = {sen_derinlik} km) · "
            f"**Beklenen Etki:** {gmpe_res['beklenen_etki']}"
        )

        tab_zemin, tab_tamp, tab_klasik = st.tabs([
            "🏗️ ZA–ZE Zemin Büyütme Kıyaslaması (PGA & MMI)",
            f"🚨 TAMP {tamp_kod} — 23 Afet Çalışma Grubu Matrisi",
            "📊 Çoklu Büyüklük Tablosu (5.5–7.5 M)",
        ])
        with tab_zemin:
            df_zem = tbdy_zemin_kiyaslama_tablosu(float(sen_ozel_m), float(karne["fay_mesafesi_km"]), float(sen_derinlik))
            zc1, zc2 = st.columns([1.15, 1])
            with zc1:
                st.dataframe(df_zem.drop(columns=["Kod"]), use_container_width=True, hide_index=True)
            with zc2:
                fig_z = px.bar(
                    df_zem, x="Kod", y="Tahmini PGA (g)", color="Tahmini MMI",
                    color_continuous_scale="YlOrRd", text="Tahmini PGA (g)",
                    title=f"Aynı Deprem (Mw {sen_ozel_m:.1f}) — Sert Kaya (ZA) vs Alüvyon (ZE)",
                )
                fig_z.update_traces(texttemplate="%{text:.3f}g", textposition="outside")
                fig_z.update_layout(height=280, margin=dict(t=40, b=10))
                st.plotly_chart(fig_z, use_container_width=True)
        with tab_tamp:
            st.markdown(f"**{tamp_info['baslik']}** — {tamp_info['kapsam']}")
            df_tamp = tamp_aktivasyon_tablosu(tamp_kod)
            aktif_n = int((df_tamp["Durum"] == "🟢 AKTİF / SEVK").sum())
            st.caption(f"Bu senaryoda 23 TAMP Çalışma Grubundan **{aktif_n}** grup doğrudan aktif/sevk, **{23 - aktif_n}** grup teyakkuz durumundadır.")
            st.dataframe(df_tamp, use_container_width=True, height=300, hide_index=True)
        with tab_klasik:
            sen_m_list = tuple(sorted(set([5.5, 6.0, 6.5, 7.0, round(float(sen_ozel_m), 1)])))
            sen_df = deprem_senaryo_simulasyonu(karne["fay_mesafesi_km"], derinlik_km=float(sen_derinlik), buyuklukler=sen_m_list)
            st.dataframe(sen_df, use_container_width=True, hide_index=True)

    if not karne["yakin_df"].empty:
        st.markdown(f"#### 📋 {k_yaricap} km Yarıçapındaki Deprem Kayıtları")
        k_cols = [c for c in ["uzaklik_km", "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi", "oncelik", "kaynak"] if c in karne["yakin_df"].columns]
        st.dataframe(karne["yakin_df"][k_cols], use_container_width=True, height=260, hide_index=True)

    # ---------------- 2. HARİTA (AŞAĞIDA): TOPLANMA ALANLARI & ACİL ALTYAPI HARİTASI ----------------
    section_header(
        "🏕️",
        "Toplanma Alanları, Hastane & İtfaiye Haritası (Yakın Plan)",
        "Seçili koordinatın yakın çevresindeki OpenStreetMap acil müdahale tesisleri ve açık toplanma alanları.",
        badge="Yakın Plan CBS",
        accent="#16A34A",
    )
    with st.container(border=True):
        ac1, ac2 = st.columns([1.4, 1])
        altyapi_aktif = ac1.checkbox("🗺️ Seçili noktanın çevresindeki toplanma alanları ve acil tesisleri göster (OSM)", value=True)
        altyapi_m = ac2.select_slider("Acil Tesis Tarama Mesafesi", options=[1500, 2500, 3000, 3500, 5000], value=3000, format_func=lambda x: f"{x/1000:.1f} km")
    df_altyapi = pd.DataFrame()
    if altyapi_aktif:
        try:
            with st.spinner("En yakın hastane, itfaiye ve toplanma alanları taranıyor..."):
                df_altyapi = _cached_acil_altyapi(round(k_lat, 3), round(k_lon, 3), int(altyapi_m))
        except Exception as e:
            st.warning(f"Acil altyapı verisi anlık alınamadı: {e}")

    if not df_altyapi.empty:
        hastaneler = df_altyapi[df_altyapi["Tür"] == "🏥 Hastane"]
        itfaiyeler = df_altyapi[df_altyapi["Tür"] == "🚒 İtfaiye"]
        toplanma = df_altyapi[df_altyapi["Tür"].isin(["🏕️ Toplanma Alanı", "🌳 Park / Açık Alan"])]
        render_kpi_cards([
            {
                "label": "En Yakın Hastane",
                "value": f"{hastaneler.iloc[0]['Mesafe (km)']} km" if not hastaneler.empty else "Bulunamadı",
                "sub": str(hastaneler.iloc[0]["Ad"])[:32] if not hastaneler.empty else f"{altyapi_m/1000:.1f} km içinde yok",
                "icon": "🏥",
                "color": "#DC2626",
                "bg": "#FEF2F2",
            },
            {
                "label": "En Yakın İtfaiye",
                "value": f"{itfaiyeler.iloc[0]['Mesafe (km)']} km" if not itfaiyeler.empty else "Bulunamadı",
                "sub": str(itfaiyeler.iloc[0]["Ad"])[:32] if not itfaiyeler.empty else f"{altyapi_m/1000:.1f} km içinde yok",
                "icon": "🚒",
                "color": "#EA580C",
                "bg": "#FFF7ED",
            },
            {
                "label": "En Yakın Toplanma / Park",
                "value": f"{toplanma.iloc[0]['Mesafe (km)']} km" if not toplanma.empty else "Bulunamadı",
                "sub": str(toplanma.iloc[0]["Ad"])[:32] if not toplanma.empty else f"{altyapi_m/1000:.1f} km içinde yok",
                "icon": "🏕️",
                "color": "#16A34A",
                "bg": "#F0FDF4",
            },
        ])

        m_toplanma = folium.Map(location=[k_lat, k_lon], zoom_start=14, tiles=None, control_scale=True)
        folium.TileLayer(tiles=ESRI_STREET, attr="Esri", name="Esri Sokak (Yakın Plan)").add_to(m_toplanma)
        folium.Circle(location=[k_lat, k_lon], radius=int(altyapi_m), color="#15803D", fill=True, fill_color="#22C55E", fill_opacity=0.07).add_to(m_toplanma)
        folium.Marker(
            location=[k_lat, k_lon],
            tooltip="Seçili Konumunuz",
            popup=f"<b>Seçili Konum ({karne['il']})</b><br>{k_lat:.4f}, {k_lon:.4f}",
            icon=folium.Icon(color="blue", icon="user", prefix="fa"),
        ).add_to(m_toplanma)
        for _, ar in df_altyapi.head(30).iterrows():
            tur = ar["Tür"]
            ico_color = "red" if "Hastane" in tur else ("orange" if "İtfaiye" in tur else "green")
            ico_name = "plus-square" if "Hastane" in tur else ("fire-extinguisher" if "İtfaiye" in tur else "tree")
            folium.Marker(
                location=[float(ar["enlem"]), float(ar["boylam"])],
                tooltip=f"{tur}: {ar['Ad']} ({ar['Mesafe (km)']} km)",
                popup=f"<b>{tur}</b><br>{ar['Ad']}<br>Mesafe: {ar['Mesafe (km)']} km",
                icon=folium.Icon(color=ico_color, icon=ico_name, prefix="fa"),
            ).add_to(m_toplanma)
        st_folium(m_toplanma, use_container_width=True, height=420, returned_objects=[], key="harita_toplanma_altyapi")
        st.dataframe(df_altyapi[["Tür", "Ad", "Mesafe (km)"]].head(20), use_container_width=True, height=240, hide_index=True)
    elif altyapi_aktif:
        st.info("Bu yarıçapta OpenStreetMap kaydı bulunamadı — tarama mesafesini artırabilirsiniz.")

    # ---------------- PAYLAŞILABİLİR MAHALLE RİSK KARTI (PNG) & DİREKT LİNK ----------------
    section_header(
        "📲",
        "Konum Risk Karnesini Paylaş (WhatsApp / Instagram Story Kartı & Direkt Link)",
        "Seçili mahalle veya adres için yüksek çözünürlüklü PNG özet kartı indirin veya doğrudan bu koordinatı açan linki paylaşın.",
        badge="Viral Paylaşım",
        accent="#7C3AED",
    )
    konum_baslik = st.session_state.get("konum_etiket") or (
        secili_nokta if secili_nokta != "Haritada Tıklanan Nokta" else f"{karne['il']} ({k_lat:.3f}, {k_lon:.3f})"
    )
    yakin_hast_str = None
    yakin_top_str = None
    if not df_altyapi.empty:
        _h = df_altyapi[df_altyapi["Tür"] == "🏥 Hastane"]
        _t = df_altyapi[df_altyapi["Tür"].isin(["🏕️ Toplanma Alanı", "🌳 Park / Açık Alan"])]
        if not _h.empty:
            yakin_hast_str = f"{_h.iloc[0]['Mesafe (km)']} km ({str(_h.iloc[0]['Ad'])[:18]})"
        if not _t.empty:
            yakin_top_str = f"{_t.iloc[0]['Mesafe (km)']} km ({str(_t.iloc[0]['Ad'])[:18]})"

    paylas_url = (
        f"{CANLI_PANEL_URL}/?sayfa=konum&lat={k_lat:.4f}&lon={k_lon:.4f}"
        f"&ad={quote(str(konum_baslik)[:48])}"
    )
    wa_mesaj = (
        f"🌋 {konum_baslik} Deprem Risk Karnesi (AfetRadar TR)\n"
        f"• Risk Derecesi: {karne['risk_derecesi']} ({karne['risk_skoru']}/100)\n"
        f"• En Yakın Diri Fay: {karne['fay_mesafesi_km']} km ({karne['en_yakin_fay']})\n"
        f"• Mw {sen_ozel_m:.1f} ({secili_zemin}) Senaryo: MMI {gmpe_res['mmi']:.1f} / {gmpe_res['pga_g']:.2f}g\n"
        f"Sen de mahallene bak: {paylas_url}"
    )
    wa_link = f"https://wa.me/?text={quote(wa_mesaj)}"

    with st.container(border=True):
        sh1, sh2 = st.columns([1.2, 1.8])
        with sh1:
            png_bytes = paylasim_karti_png_uret(
                konum_ad=konum_baslik,
                karne=karne,
                gmpe_res=gmpe_res,
                zemin_sinifi=secili_zemin,
                senaryo_m=float(sen_ozel_m),
                yakin_hastane=yakin_hast_str,
                yakin_toplanma=yakin_top_str,
            )
            st.download_button(
                label="🖼️ WhatsApp / Story Kartı İndir (PNG)",
                data=png_bytes,
                file_name=f"AfetRadar_{karne['il']}_Risk_Karti.png",
                mime="image/png",
                type="primary",
                use_container_width=True,
            )
            st.link_button(
                "💬 WhatsApp'ta Direkt Paylaş",
                wa_link,
                use_container_width=True,
            )
        with sh2:
            st.markdown("**🔗 Bu Konumu Doğrudan Açan Paylaşım Linki:**")
            st.code(paylas_url, language=None)
            st.caption("Bu linke tıklayan kişi doğrudan seçtiğiniz koordinatın haritası ve risk karnesiyle açılır.")
