"""Sayfa 2: Türkiye 81 İl 7 Günlük Canlı Hava Durumu (MeteoUYARI) + Hava Kalitesi (AQI & Çöl Tozu)"""
import pandas as pd
import streamlit as st
import plotly.express as px
from streamlit_folium import st_folium

from core.weather import (
    fetch_turkiye_hava_ham_7gun,
    parse_hava_gun,
    hava_durumu_haritasi_olustur,
    UYARI_RENK,
)
from core.hazards import fetch_hava_kalitesi_81il, il_koroplet_haritasi


@st.cache_data(ttl=300, show_spinner=False)
def _hava_yukle_7gun():
    return fetch_turkiye_hava_ham_7gun()


@st.cache_data(ttl=300, show_spinner=False)
def _aqi_yukle_81il():
    return fetch_hava_kalitesi_81il()


def render_hava_view():
    st.subheader("🌦️ Türkiye 81 İl Hava Durumu (MeteoUYARI) & 💨 Hava Kirliliği (AQI)")

    hava_mod = st.radio(
        "Görünüm Seçimi",
        ["🌦️ 7 Günlük MeteoUYARI & Hava Durumu", "💨 81 İl Hava Kirliliği (AQI, PM2.5, PM10 & Çöl Tozu)"],
        horizontal=True,
        label_visibility="collapsed",
    )

    if hava_mod.startswith("🌦️"):
        st.caption(
            "AFAD ve Meteoroloji Genel Müdürlüğü (MGM) 4 kademeli MeteoAlarm/MeteoUYARI "
            "renk standartlarına (Yeşil · Sarı · Turuncu · Kırmızı) göre 81 ilin 7 günlük risk haritası."
        )

        h_day_col, h_btn_col, _ = st.columns([2, 1.2, 1.5])
        if h_btn_col.button("🔄 81 İl Hava Verisini Yenile", use_container_width=True):
            _hava_yukle_7gun.clear()

        with st.spinner("81 ilin 7 günlük canlı meteoroloji verileri çekiliyor (Open-Meteo)..."):
            try:
                hava_payload, hava_tarihler = _hava_yukle_7gun()
            except Exception as exc:
                st.error(f"Hava durumu verisi alınamadı: {exc}")
                hava_payload, hava_tarihler = [], []

        gun_etiketleri = [
            f"{'Bugün' if i == 0 else ('Yarın' if i == 1 else f'+{i} Gün')} ({t_str})"
            for i, t_str in enumerate(hava_tarihler[:7])
        ]
        if gun_etiketleri:
            secili_gun_idx = h_day_col.selectbox(
                "📅 Tahmin Günü Seçimi (Varsayılan: Bugün)",
                options=list(range(len(gun_etiketleri))),
                index=0,
                format_func=lambda idx: gun_etiketleri[idx],
            )
            df_hava = parse_hava_gun(hava_payload, gun_index=secili_gun_idx)
        else:
            df_hava = pd.DataFrame()

        if not df_hava.empty:
            hk1, hk2, hk3, hk4, hk5 = st.columns(5)
            hk1.metric("🔴 Kırmızı Alarm", f"{int((df_hava['uyari_kodu'] == 'Kırmızı').sum())} İl")
            hk2.metric("🟠 Turuncu Alarm", f"{int((df_hava['uyari_kodu'] == 'Turuncu').sum())} İl")
            hk3.metric("🟡 Sarı Uyarı", f"{int((df_hava['uyari_kodu'] == 'Sarı').sum())} İl")
            hk4.metric("💨 Maks. Rüzgar Hamlesi", f"{df_hava['hamle_kmh'].max():.0f} km/sa")
            hk5.metric("🌧️ Maks. 24s Yağış", f"{df_hava['yagis_24s_mm'].max():.1f} mm")

            h_harita = hava_durumu_haritasi_olustur(df_hava)
            if h_harita is not None:
                st_folium(h_harita, use_container_width=True, height=520, returned_objects=[])

            st.divider()
            hc1, hc2 = st.columns(2)
            with hc1:
                top_ruzgar = df_hava.sort_values("hamle_kmh", ascending=False).head(12)
                fig_w = px.bar(
                    top_ruzgar, x="hamle_kmh", y="il", orientation="h", color="uyari_kodu",
                    color_discrete_map=UYARI_RENK,
                    title="💨 En Kuvvetli Rüzgar Hamlesi Beklenen 12 İl (km/sa)",
                    labels={"hamle_kmh": "Maks. Hamle (km/sa)", "il": "İl", "uyari_kodu": "Uyarı"},
                )
                fig_w.update_layout(yaxis={"categoryorder": "total ascending"}, height=380)
                st.plotly_chart(fig_w, use_container_width=True)

            with hc2:
                top_yagis = df_hava.sort_values("yagis_24s_mm", ascending=False).head(12)
                fig_r = px.bar(
                    top_yagis, x="yagis_24s_mm", y="il", orientation="h", color="uyari_kodu",
                    color_discrete_map=UYARI_RENK,
                    title="🌧️ 24 Saatlik En Yüksek Yağış Beklenen 12 İl (mm)",
                    labels={"yagis_24s_mm": "24s Toplam Yağış (mm)", "il": "İl", "uyari_kodu": "Uyarı"},
                )
                fig_r.update_layout(yaxis={"categoryorder": "total ascending"}, height=380)
                st.plotly_chart(fig_r, use_container_width=True)

            st.markdown("#### 📋 81 İl Canlı Meteoroloji & MeteoUYARI Tablosu")
            uyari_filtre = st.multiselect(
                "Uyarı Koduna Göre Filtrele",
                options=["Kırmızı", "Turuncu", "Sarı", "Yeşil"],
                default=["Kırmızı", "Turuncu", "Sarı", "Yeşil"],
            )
            goster_hava = df_hava[df_hava["uyari_kodu"].isin(uyari_filtre)][[
                "il", "uyari_kodu", "uyari_sebebi", "durum", "sicaklik_c", "min_c", "max_c",
                "nem_pct", "ruzgar_kmh", "hamle_kmh", "yagis_24s_mm", "kar_24s_cm"
            ]].rename(columns={
                "il": "İl", "uyari_kodu": "Uyarı Kodu", "uyari_sebebi": "Uyarı Sebebi",
                "durum": "Hava Durumu", "sicaklik_c": "Anlık (°C)", "min_c": "Min (°C)",
                "max_c": "Maks (°C)", "nem_pct": "Nem (%)", "ruzgar_kmh": "Rüzgar (km/sa)",
                "hamle_kmh": "Hamle (km/sa)", "yagis_24s_mm": "24s Yağış (mm)", "kar_24s_cm": "24s Kar (cm)",
            })
            st.dataframe(goster_hava, use_container_width=True, height=400, hide_index=True)

            st.markdown(
                '<div class="info-card"><b>ℹ️ AFAD / MGM MeteoUYARI Eşik Standardı:</b> '
                '<b>Yağış (24s):</b> Sarı 21–50 mm · Turuncu 51–100 mm · Kırmızı &gt;100 mm &nbsp;|&nbsp; '
                '<b>Rüzgar Hamlesi:</b> Sarı 50–74 · Turuncu 75–99 · Kırmızı ≥100 km/sa &nbsp;|&nbsp; '
                '<b>Kar (24s):</b> Sarı 5–19 · Turuncu 20–49 · Kırmızı ≥50 cm &nbsp;|&nbsp; '
                '<b>Don/Sıcak:</b> Sarı ≤-5°C / ≥38°C · Turuncu ≤-12°C / ≥42°C.</div>',
                unsafe_allow_html=True,
            )

    else:
        st.markdown("#### 💨 81 İl Canlı Hava Kirliliği (Avrupa AQI, PM2.5, PM10) ve Çöl Tozu")
        st.caption("Open-Meteo Air Quality (Copernicus CAMS) üzerinden 81 ilin anlık hava kirliliği indeksi, partikül madde (PM2.5/PM10) ve Sahra/çöl tozu verileri.")
        if st.button("🔄 Hava Kirliliği Verisini Yenile"):
            _aqi_yukle_81il.clear()
        with st.spinner("81 il hava kirliliği ve toz verileri çekiliyor..."):
            try:
                df_aqi = _aqi_yukle_81il()
            except Exception as exc:
                st.error(f"Hava kirliliği verisi alınamadı: {exc}")
                df_aqi = pd.DataFrame()
        if not df_aqi.empty:
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("En Kirli İl (AQI)", f"{df_aqi['aqi'].max():.0f}", str(df_aqi.iloc[0]["il"]))
            a2.metric("Maks. PM10", f"{df_aqi['pm10'].max():.1f} µg/m³")
            a3.metric("Maks. PM2.5", f"{df_aqi['pm2_5'].max():.1f} µg/m³")
            a4.metric("Hassas / Kötü İl (AQI≥60)", f"{int((df_aqi['aqi'] >= 60).sum())} İl")

            m_aqi = il_koroplet_haritasi(
                df_aqi, "aqi", "seviye", "Hava Kirliliği (EAQI)",
                lambda r: f"AQI: {r['aqi']:.0f} | PM2.5: {r['pm2_5']} | PM10: {r['pm10']} | Toz: {r['toz_ug_m3']} µg/m³",
            )
            if m_aqi:
                st_folium(m_aqi, use_container_width=True, height=460, returned_objects=[])

            ac_l, ac_r = st.columns(2)
            with ac_l:
                top_aqi = df_aqi.sort_values("aqi", ascending=False).head(12)
                fig_aqi = px.bar(
                    top_aqi, x="aqi", y="il", orientation="h", color="aqi",
                    color_continuous_scale="YlOrRd",
                    title="🏭 Hava Kirliliği En Yüksek 12 İl (Avrupa AQI)",
                    labels={"aqi": "Avrupa AQI", "il": "İl"},
                )
                fig_aqi.update_layout(yaxis={"categoryorder": "total ascending"}, height=360)
                st.plotly_chart(fig_aqi, use_container_width=True)
            with ac_r:
                top_pm = df_aqi.sort_values("pm10", ascending=False).head(12)
                fig_pm = px.bar(
                    top_pm, x="pm10", y="il", orientation="h", color="toz_ug_m3",
                    color_continuous_scale="Oranges",
                    title="🌫️ PM10 & Çöl Tozu En Yüksek 12 İl (µg/m³)",
                    labels={"pm10": "PM10 (µg/m³)", "il": "İl", "toz_ug_m3": "Çöl Tozu"},
                )
                fig_pm.update_layout(yaxis={"categoryorder": "total ascending"}, height=360)
                st.plotly_chart(fig_pm, use_container_width=True)

            st.dataframe(
                df_aqi.rename(columns={
                    "il": "İl", "aqi": "Avrupa AQI", "seviye": "Durum",
                    "pm2_5": "PM2.5 (µg/m³)", "pm10": "PM10 (µg/m³)", "toz_ug_m3": "Çöl Tozu (µg/m³)",
                }),
                use_container_width=True,
                height=360,
                hide_index=True,
            )
