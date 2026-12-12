"""Sayfa 5: Tek Tıkla Konum Risk Karnesi + Deprem Senaryo Simülatörü"""
import numpy as np
import pandas as pd
import folium
import streamlit as st
from streamlit_folium import st_folium

from core.geo import FAULT_DATA
from core.maps import renk_getir
from core.models import konum_risk_karnesi, deprem_senaryo_simulasyonu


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
    st.subheader("📍 Konum Bazlı Deprem Risk Karnesi & Senaryo Simülatörü")
    st.caption("Bir şehir seçin veya harita üzerinde herhangi bir noktaya tek tıkla basarak diri fay mesafesini ve yerel risk karnesini anında hesaplayın.")

    if "konum_tik_lat" not in st.session_state:
        st.session_state["konum_tik_lat"] = 41.0082
        st.session_state["konum_tik_lon"] = 28.9784
    if "konum_mod" not in st.session_state:
        st.session_state["konum_mod"] = "İstanbul (Merkez)"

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

    def_lat = float(np.clip(st.session_state["konum_tik_lat"], 35.0, 42.5))
    def_lon = float(np.clip(st.session_state["konum_tik_lon"], 25.5, 45.5))
    k_lat = kc2.number_input("Enlem (°N)", 35.0, 42.5, def_lat, step=0.05, format="%.4f")
    k_lon = kc3.number_input("Boylam (°E)", 25.5, 45.5, def_lon, step=0.05, format="%.4f")
    k_yaricap = kc4.slider("Tarama Yarıçapı (km)", 20, 150, 50, step=10)

    karne = konum_risk_karnesi(k_lat, k_lon, df_ham, yaricap_km=float(k_yaricap))

    r1, r2, r3, r4, r5 = st.columns(5)
    r1.metric("Risk Derecesi", karne["risk_derecesi"], f"Skor: {karne['risk_skoru']}/100")
    r2.metric("En Yakın Diri Fay", f"{karne['fay_mesafesi_km']} km", karne["en_yakin_fay"][:26])
    r3.metric(f"{k_yaricap} km Çevrede", f"{karne['yakin_deprem_sayisi']}")
    r4.metric("Çevrede Maks. M", f"{karne['maks_buyukluk']:.1f} M" if karne["yakin_deprem_sayisi"] > 0 else "-")
    r5.metric("Tahmini Maks. MMI", f"MMI {karne['maks_mmi']:.1f}" if karne["yakin_deprem_sayisi"] > 0 else "-")

    with st.expander("🎯 Deprem Senaryo Simülatörü — En Yakın Diri Fay Kırılırsa Ne Olur?", expanded=True):
        sc1, sc2 = st.columns(2)
        sen_derinlik = sc1.slider("Senaryo Odak Derinliği (km)", 5, 25, 10, 1)
        sen_ozel_m = sc2.slider("Özel Senaryo Büyüklüğü (M)", 5.0, 7.8, 6.5, 0.1)
        sen_m_list = tuple(sorted(set([5.5, 6.0, 6.5, 7.0, round(float(sen_ozel_m), 1)])))
        sen_df = deprem_senaryo_simulasyonu(karne["fay_mesafesi_km"], derinlik_km=float(sen_derinlik), buyuklukler=sen_m_list)
        st.caption(f"Simülasyon Referansı: **{karne['en_yakin_fay']}** ({karne['fay_mesafesi_km']} km, h = {sen_derinlik} km)")
        st.dataframe(sen_df, use_container_width=True, hide_index=True)

    ESRI_STREET = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
    m_konum = folium.Map(location=[k_lat, k_lon], zoom_start=8, tiles=None)
    folium.TileLayer(tiles=ESRI_STREET, attr="Esri", name="Esri Sokak").add_to(m_konum)
    if FAULT_DATA:
        folium.GeoJson(FAULT_DATA, name="GEM/MTA Diri Faylar", style_function=lambda _: {"color": "#B71C1C", "weight": 2.4, "opacity": 0.8}).add_to(m_konum)
    folium.Circle(location=[k_lat, k_lon], radius=k_yaricap * 1000, color="#1D4ED8", fill=True, fill_color="#3B82F6", fill_opacity=0.10).add_to(m_konum)
    folium.Marker(location=[k_lat, k_lon], popup=f"<b>{karne['il']}</b><br>Risk: {karne['risk_derecesi']}", icon=folium.Icon(color="blue", icon="crosshairs", prefix="fa")).add_to(m_konum)
    for _, r in karne["yakin_df"].iterrows():
        folium.CircleMarker(
            location=[float(r["enlem"]), float(r["boylam"])],
            radius=4 + max(0, float(r["buyukluk"]) - 2.0) * 3.0,
            color="black", weight=1, fill=True, fill_color=renk_getir(r.get("oncelik", "Düşük")), fill_opacity=0.88,
            tooltip=f"{r['yer']} — {r['buyukluk']:.1f} M ({r['uzaklik_km']} km)",
        ).add_to(m_konum)

    st.caption("🎯 Harita üzerinde herhangi bir noktaya **tek tıkla** basarak anında yeni risk karnesi hesaplayın.")
    map_out = st_folium(m_konum, use_container_width=True, height=430, returned_objects=["last_clicked"])
    if map_out and map_out.get("last_clicked"):
        clk = map_out["last_clicked"]
        new_lat = round(float(np.clip(clk["lat"], 35.0, 42.5)), 4)
        new_lon = round(float(np.clip(clk["lng"], 25.5, 45.5)), 4)
        if (abs(st.session_state["konum_tik_lat"] - new_lat) > 1e-4) or (abs(st.session_state["konum_tik_lon"] - new_lon) > 1e-4):
            st.session_state["konum_tik_lat"] = new_lat
            st.session_state["konum_tik_lon"] = new_lon
            st.session_state["konum_mod"] = "Haritada Tıklanan Nokta"
            st.rerun()

    if not karne["yakin_df"].empty:
        st.markdown(f"#### 📋 {k_yaricap} km Yarıçapındaki Deprem Kayıtları")
        k_cols = [c for c in ["uzaklik_km", "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi", "oncelik", "kaynak"] if c in karne["yakin_df"].columns]
        st.dataframe(karne["yakin_df"][k_cols], use_container_width=True, height=290, hide_index=True)
