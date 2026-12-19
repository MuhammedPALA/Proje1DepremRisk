"""Sayfa 6: AFAD Genel Kontrol Planı — Çoklu Afet Demo Laboratuvarı"""
import pandas as pd
import folium
import streamlit as st
from streamlit_folium import st_folium

from core.weather import fetch_turkiye_hava_ham_7gun, parse_hava_gun
from core.hazards import (
    fetch_hava_kalitesi_81il,
    sel_heyelan_riski_hesapla,
    yangin_hava_riski_hesapla,
    il_koroplet_haritasi,
    fetch_acil_altyapi_overpass,
    fetch_nasa_firms_turkiye,
)


@st.cache_data(ttl=300, show_spinner=False)
def _demo_hava_yukle():
    p, _ = fetch_turkiye_hava_ham_7gun()
    return parse_hava_gun(p, gun_index=0)


@st.cache_data(ttl=300, show_spinner=False)
def _demo_aqi_yukle():
    return fetch_hava_kalitesi_81il()


@st.cache_data(ttl=600, show_spinner=False)
def _firms_yukle():
    return fetch_nasa_firms_turkiye()


def render_demo_view():
    st.subheader("🔥 AFAD Çoklu Afet Merkezi — Yangın (NASA FIRMS), Sel, Hava Kalitesi & Altyapı")
    st.caption("NASA FIRMS (VIIRS/MODIS) 24 saatlik uydu termal anomalileri, Open-Meteo sel/heyelan/yangın riski ve Avrupa Hava Kalitesi tek merkezde.")

    t_yangin, t_heyelan, t_aqi, t_altyapi = st.tabs([
        "🔥 Canlı Uydu Yangınları (NASA FIRMS) & Risk",
        "⛰️ Sel & Heyelan Riski",
        "💨 Hava Kalitesi & Çöl Tozu",
        "🏕️ Acil Toplanma & Altyapı",
    ])

    with t_aqi:
        st.markdown("#### 💨 81 İl Canlı Hava Kalitesi (Avrupa AQI) ve Çöl Tozu")
        with st.spinner("81 il hava kalitesi çekiliyor..."):
            try:
                df_aqi = _demo_aqi_yukle()
            except Exception as exc:
                st.error(f"Hava kalitesi hatası: {exc}")
                df_aqi = pd.DataFrame()
        if not df_aqi.empty:
            a1, a2, a3 = st.columns(3)
            a1.metric("En Yüksek AQI", f"{df_aqi['aqi'].max():.0f}", df_aqi.iloc[0]["il"])
            a2.metric("Maks. Çöl Tozu", f"{df_aqi['toz_ug_m3'].max():.1f} µg/m³")
            a3.metric("Hassas / Kötü İl", f"{int((df_aqi['aqi'] >= 60).sum())} İl")
            m_aqi = il_koroplet_haritasi(df_aqi, "aqi", "seviye", "Hava Kalitesi", lambda r: f"AQI: {r['aqi']:.0f} | PM10: {r['pm10']} | Toz: {r['toz_ug_m3']}")
            if m_aqi:
                st_folium(m_aqi, use_container_width=True, height=440, returned_objects=[])
            st.dataframe(df_aqi.head(20), use_container_width=True, height=290, hide_index=True)

    with t_heyelan:
        st.markdown("#### ⛰️ 3 Günlük Yağış × AFAD Heyelan Duyarlılık Risk Haritası")
        with st.spinner("Sel & heyelan riski hesaplanıyor..."):
            try:
                df_hey = sel_heyelan_riski_hesapla(_demo_hava_yukle())
            except Exception as exc:
                st.error(f"Heyelan hesaplama hatası: {exc}")
                df_hey = pd.DataFrame()
        if not df_hey.empty:
            hy1, hy2, hy3 = st.columns(3)
            hy1.metric("En Yüksek Risk", f"{df_hey['risk_skoru'].max():.1f}/100", df_hey.iloc[0]["il"])
            hy2.metric("Yüksek/Çok Yüksek İl", f"{int((df_hey['risk_skoru'] >= 45).sum())} İl")
            hy3.metric("Maks. 3G Yağış", f"{df_hey['yagis_3gun_mm'].max():.1f} mm")
            m_hey = il_koroplet_haritasi(df_hey, "risk_skoru", "risk_sinifi", "Sel & Heyelan", lambda r: f"Skor: {r['risk_skoru']}/100 | 3G Yağış: {r['yagis_3gun_mm']} mm")
            if m_hey:
                st_folium(m_hey, use_container_width=True, height=440, returned_objects=[])
            st.dataframe(df_hey.head(20), use_container_width=True, height=290, hide_index=True)

    with t_yangin:
        st.markdown("#### 🔥 NASA FIRMS Canlı Uydu Termal Noktaları (Son 24 Saat) & 81 İl Yangın Hava Riski")
        with st.spinner("NASA FIRMS uydu noktaları ve 81 il yangın hava riski yükleniyor..."):
            try:
                df_yan = yangin_hava_riski_hesapla(_demo_hava_yukle())
            except Exception as exc:
                st.error(f"Yangın riski hatası: {exc}")
                df_yan = pd.DataFrame()
            try:
                df_firms = _firms_yukle()
            except Exception:
                df_firms = pd.DataFrame()

        y1, y2, y3, y4 = st.columns(4)
        y1.metric("🛰️ Uydu Termal Nokta (24s)", f"{len(df_firms)}", "NASA VIIRS + MODIS")
        y2.metric("Maks. Yangın Riski", f"{df_yan['yangin_skoru'].max():.1f}/100" if not df_yan.empty else "-", df_yan.iloc[0]["il"] if not df_yan.empty else "")
        y3.metric("Yüksek/Ekstrem İl", f"{int((df_yan['yangin_skoru'] >= 45).sum())} İl" if not df_yan.empty else "-")
        y4.metric("Maks. Isı Gücü (FRP)", f"{df_firms['frp_mw'].max():.1f} MW" if not df_firms.empty else "0 MW")

        if not df_yan.empty:
            m_yan = il_koroplet_haritasi(df_yan, "yangin_skoru", "yangin_sinifi", "Yangın Riski", lambda r: f"Skor: {r['yangin_skoru']}/100 | Maks: {r['max_c']}°C | Nem: %{r['nem_pct']}")
            if m_yan and not df_firms.empty:
                fg_firms = folium.FeatureGroup(name="🛰️ NASA FIRMS Canlı Termal Noktalar (24s)", show=True)
                for _, fr in df_firms.head(200).iterrows():
                    frp = float(fr["frp_mw"])
                    folium.CircleMarker(
                        location=[float(fr["enlem"]), float(fr["boylam"])],
                        radius=max(4, min(12, 4 + frp / 12.0)),
                        color="#7F1D1D", weight=1, fill=True, fill_color="#FF3D00", fill_opacity=0.88,
                        tooltip=f"🔥 {fr['il']} | FRP: {frp} MW | {fr['uydu']} ({fr['tarih']} {fr['saat_utc']} UTC)",
                    ).add_to(fg_firms)
                fg_firms.add_to(m_yan)
                folium.LayerControl(collapsed=True).add_to(m_yan)
            if m_yan:
                st_folium(m_yan, use_container_width=True, height=450, returned_objects=[])
            if not df_firms.empty:
                st.markdown("##### 🛰️ Tespit Edilen Uydu Termal Noktaları (En Yüksek Isı Gücü)")
                st.dataframe(df_firms.head(30), use_container_width=True, height=230, hide_index=True)
            else:
                st.info("Son 24 saatte Türkiye sınırları içinde NASA FIRMS (VIIRS/MODIS) termal anomalisi tespit edilmedi.")
            st.markdown("##### 🌡️ 81 İl Yangın Hava Riski Tablosu")
            st.dataframe(df_yan.head(20), use_container_width=True, height=260, hide_index=True)

    with t_altyapi:
        st.markdown("#### 🏕️ Acil Toplanma Alanları, Hastaneler ve İtfaiye (OpenStreetMap)")
        ac1, ac2, ac3 = st.columns(3)
        a_lat = ac1.number_input("Enlem (°N)", 35.0, 42.5, float(st.session_state.get("konum_tik_lat", 41.0082)), step=0.02, format="%.4f", key="demo_alt_lat")
        a_lon = ac2.number_input("Boylam (°E)", 25.5, 45.5, float(st.session_state.get("konum_tik_lon", 28.9784)), step=0.02, format="%.4f", key="demo_alt_lon")
        a_rad = ac3.slider("Tarama Yarıçapı (m)", 1000, 5000, 2500, 500, key="demo_alt_rad")

        if st.button("🔎 Çevredeki Acil Altyapıyı Canlı Sorgula", type="primary"):
            with st.spinner("OpenStreetMap Overpass API sorgulanıyor..."):
                try:
                    st.session_state["demo_alt_df"] = fetch_acil_altyapi_overpass(a_lat, a_lon, yaricap_m=int(a_rad))
                except Exception as exc:
                    st.error(f"Overpass sorgu hatası: {exc}")

        df_alt_res = st.session_state.get("demo_alt_df")
        if df_alt_res is not None:
            if not df_alt_res.empty:
                m_alt = folium.Map(location=[a_lat, a_lon], zoom_start=14, tiles="OpenStreetMap")
                folium.Marker([a_lat, a_lon], tooltip="Seçili Konum", icon=folium.Icon(color="blue", icon="user", prefix="fa")).add_to(m_alt)
                for _, rr in df_alt_res.iterrows():
                    col_i = "red" if "Hastane" in rr["Tür"] else ("orange" if "İtfaiye" in rr["Tür"] else "green")
                    folium.Marker([rr["enlem"], rr["boylam"]], tooltip=f"{rr['Tür']}: {rr['Ad']} ({rr['Mesafe (km)']} km)", icon=folium.Icon(color=col_i)).add_to(m_alt)
                st_folium(m_alt, use_container_width=True, height=390, returned_objects=[])
                st.dataframe(df_alt_res[["Tür", "Ad", "Mesafe (km)"]], use_container_width=True, height=260, hide_index=True)
            else:
                st.warning("Bu yarıçapta kayıtlı tesis bulunamadı; yarıçapı artırmayı deneyin.")
