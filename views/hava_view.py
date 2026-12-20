"""Sayfa 2: Türkiye 81 İl 7 Günlük Hava Durumu (MeteoUYARI) + Entegre Hava Kirliliği (AQI, Harita & 14 Günlük Trend)"""
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from streamlit_folium import st_folium

from core.weather import (
    fetch_turkiye_hava_ham_7gun,
    parse_hava_gun,
    hava_durumu_haritasi_olustur,
    UYARI_RENK,
)
from core.hazards import (
    fetch_hava_kalitesi_81il,
    fetch_hava_kalitesi_trend_14gun,
    il_koroplet_haritasi,
)


@st.cache_data(ttl=300, show_spinner=False)
def _hava_yukle_7gun():
    return fetch_turkiye_hava_ham_7gun()


@st.cache_data(ttl=300, show_spinner=False)
def _aqi_yukle_81il():
    return fetch_hava_kalitesi_81il()


@st.cache_data(ttl=900, show_spinner=False)
def _aqi_trend_yukle(secili_il: str):
    return fetch_hava_kalitesi_trend_14gun(secili_il)


def render_hava_view():
    st.subheader("🌦️ Türkiye 81 İl Canlı Hava Durumu, MeteoUYARI & Hava Kirliliği (AQI)")
    st.caption(
        "Ana haritada herhangi bir ilin üzerine geldiğinizde **Hava Durumu + MeteoUYARI + Hava Kirliliği (AQI, PM2.5, PM10, Çöl Tozu)** "
        "bilgileri birlikte açılır."
    )

    h_day_col, h_btn_col, _ = st.columns([2, 1.3, 1.4])
    if h_btn_col.button("🔄 Hava & Kirlilik Verilerini Yenile", use_container_width=True):
        _hava_yukle_7gun.clear()
        _aqi_yukle_81il.clear()
        _aqi_trend_yukle.clear()

    with st.spinner("81 ilin 7 günlük meteoroloji ve canlı hava kirliliği verileri çekiliyor..."):
        try:
            hava_payload, hava_tarihler = _hava_yukle_7gun()
        except Exception as exc:
            st.error(f"Hava durumu verisi alınamadı: {exc}")
            hava_payload, hava_tarihler = [], []
        try:
            df_aqi = _aqi_yukle_81il()
        except Exception:
            df_aqi = pd.DataFrame()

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

    if df_hava.empty:
        return

    # 1. ÜST KPI ŞERİDİ (MeteoUYARI + Hava Kirliliği)
    hk1, hk2, hk3, hk4, hk5 = st.columns(5)
    hk1.metric("🔴 Kırmızı Alarm", f"{int((df_hava['uyari_kodu'] == 'Kırmızı').sum())} İl")
    hk2.metric("🟠 Turuncu Alarm", f"{int((df_hava['uyari_kodu'] == 'Turuncu').sum())} İl")
    hk3.metric("🟡 Sarı Uyarı", f"{int((df_hava['uyari_kodu'] == 'Sarı').sum())} İl")
    hk4.metric("💨 Maks. Rüzgar", f"{df_hava['hamle_kmh'].max():.0f} km/sa")
    if not df_aqi.empty:
        hk5.metric("🏭 En Yüksek AQI", f"{df_aqi['aqi'].max():.0f}", str(df_aqi.iloc[0]["il"]))
    else:
        hk5.metric("🌧️ Maks. 24s Yağış", f"{df_hava['yagis_24s_mm'].max():.1f} mm")

    # 2. ANA METEOUYARI HARİTASI (Hava Kirliliği tooltip entegreli)
    h_harita = hava_durumu_haritasi_olustur(df_hava, df_aqi=df_aqi)
    if h_harita is not None:
        st_folium(h_harita, use_container_width=True, height=520, returned_objects=[])

    # 3. 3'LÜ GRAFİKLER: Rüzgar + Yağış + Hava Kirliliği
    st.divider()
    hc1, hc2, hc3 = st.columns(3)
    with hc1:
        top_ruzgar = df_hava.sort_values("hamle_kmh", ascending=False).head(12)
        fig_w = px.bar(
            top_ruzgar, x="hamle_kmh", y="il", orientation="h", color="uyari_kodu",
            color_discrete_map=UYARI_RENK,
            title="💨 En Kuvvetli Rüzgar (km/sa)",
            labels={"hamle_kmh": "Hamle (km/sa)", "il": "İl", "uyari_kodu": "Uyarı"},
        )
        fig_w.update_layout(yaxis={"categoryorder": "total ascending"}, height=380, showlegend=False)
        st.plotly_chart(fig_w, use_container_width=True)

    with hc2:
        top_yagis = df_hava.sort_values("yagis_24s_mm", ascending=False).head(12)
        fig_r = px.bar(
            top_yagis, x="yagis_24s_mm", y="il", orientation="h", color="uyari_kodu",
            color_discrete_map=UYARI_RENK,
            title="🌧️ 24s En Yüksek Yağış (mm)",
            labels={"yagis_24s_mm": "Yağış (mm)", "il": "İl", "uyari_kodu": "Uyarı"},
        )
        fig_r.update_layout(yaxis={"categoryorder": "total ascending"}, height=380, showlegend=False)
        st.plotly_chart(fig_r, use_container_width=True)

    with hc3:
        if not df_aqi.empty:
            top_aqi = df_aqi.sort_values("aqi", ascending=False).head(12)
            fig_aqi = px.bar(
                top_aqi, x="aqi", y="il", orientation="h", color="aqi",
                color_continuous_scale="YlOrRd",
                title="🏭 En Yüksek Hava Kirliliği (AQI)",
                labels={"aqi": "Avrupa AQI", "il": "İl"},
            )
            fig_aqi.update_layout(yaxis={"categoryorder": "total ascending"}, height=380, coloraxis_showscale=False)
            st.plotly_chart(fig_aqi, use_container_width=True)
        else:
            st.info("Hava kirliliği grafiği için veri bekleniyor.")

    # 4. BİRLEŞİK 81 İL TABLOSU (Hava + AQI + PM10)
    st.markdown("#### 📋 81 İl Canlı Meteoroloji, MeteoUYARI & Hava Kirliliği Tablosu")
    uyari_filtre = st.multiselect(
        "Uyarı Koduna Göre Filtrele",
        options=["Kırmızı", "Turuncu", "Sarı", "Yeşil"],
        default=["Kırmızı", "Turuncu", "Sarı", "Yeşil"],
    )
    birlesik_tablo = df_hava.copy()
    if not df_aqi.empty:
        birlesik_tablo = birlesik_tablo.merge(df_aqi[["il", "aqi", "pm25", "pm10", "toz_ug_m3", "seviye"]], on="il", how="left")

    goster_cols = [c for c in [
        "il", "uyari_kodu", "uyari_sebebi", "durum", "sicaklik_c", "min_c", "max_c",
        "hamle_kmh", "yagis_24s_mm", "aqi", "pm25", "pm10", "toz_ug_m3"
    ] if c in birlesik_tablo.columns]
    goster_hava = birlesik_tablo[birlesik_tablo["uyari_kodu"].isin(uyari_filtre)][goster_cols].rename(columns={
        "il": "İl", "uyari_kodu": "Uyarı Kodu", "uyari_sebebi": "Uyarı Sebebi",
        "durum": "Hava Durumu", "sicaklik_c": "Anlık (°C)", "min_c": "Min (°C)",
        "max_c": "Maks (°C)", "hamle_kmh": "Hamle (km/sa)", "yagis_24s_mm": "24s Yağış (mm)",
        "aqi": "Avrupa AQI", "pm25": "PM2.5", "pm10": "PM10", "toz_ug_m3": "Çöl Tozu",
    })
    st.dataframe(goster_hava, use_container_width=True, height=380, hide_index=True)

    # 5. SAYFANIN ALT BÖLÜMÜ: TÜRKİYE HAVA KİRLİLİĞİ HARİTASI + SON 7 GÜN & GELECEK 7 GÜN TRENDİ
    st.divider()
    st.subheader("🗺️ Türkiye 81 İl Hava Kirliliği Haritası (Avrupa AQI, PM2.5, PM10 & Çöl Tozu)")
    if not df_aqi.empty:
        aq1, aq2, aq3, aq4 = st.columns(4)
        aq1.metric("En Kirli İl (AQI)", f"{df_aqi['aqi'].max():.0f}", str(df_aqi.iloc[0]["il"]))
        aq2.metric("Türkiye Ort. AQI", f"{df_aqi['aqi'].mean():.1f}")
        aq3.metric("Maks. PM10", f"{df_aqi['pm10'].max():.1f} µg/m³")
        aq4.metric("Hassas / Kötü İl (AQI≥60)", f"{int((df_aqi['aqi'] >= 60).sum())} İl")

        m_aqi = il_koroplet_haritasi(
            df_aqi, "aqi", "seviye", "Hava Kirliliği (EAQI)",
            lambda r: f"AQI: {r['aqi']:.0f} | PM2.5: {r['pm25']} | PM10: {r['pm10']} | Toz: {r['toz_ug_m3']} µg/m³",
        )
        if m_aqi:
            st_folium(m_aqi, use_container_width=True, height=450, returned_objects=[])

    # 6. SON 7 GÜN & GELECEK 7 GÜN ORTALAMA HAVA KİRLİLİĞİ TREND GRAFİKLERİ
    st.markdown("#### 📈 Son 7 Gün (Geçmiş) & Gelecek 7 Gün (Tahmin) Ortalama Hava Kirliliği Trendi")
    il_secenekleri = ["Türkiye Ortalaması (7 Bölge)"] + (sorted(df_aqi["il"].tolist()) if not df_aqi.empty else [])
    trend_il = st.selectbox("Trend Bölgesi / İl Seçimi", il_secenekleri, index=0)

    try:
        with st.spinner("Son 7 gün ve gelecek 7 gün hava kirliliği trendi hesaplanıyor..."):
            df_trend = _aqi_trend_yukle(trend_il)
    except Exception as exc:
        st.warning(f"14 günlük hava kirliliği trendi alınamadı: {exc}")
        df_trend = pd.DataFrame()

    if not df_trend.empty:
        bugun_str = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%Y-%m-%d")
        tc1, tc2 = st.columns(2)
        with tc1:
            fig_t_aqi = px.bar(
                df_trend, x="tarih", y="ort_aqi", color="donem",
                color_discrete_map={
                    "Son 7 Gün (Geçmiş)": "#3B82F6",
                    "Bugün & Gelecek 7 Gün (Tahmin)": "#EA580C",
                },
                text="ort_aqi",
                title=f"📊 Günlük Ortalama Avrupa AQI — {trend_il}",
                labels={"tarih": "Tarih", "ort_aqi": "Ortalama AQI", "donem": "Dönem"},
            )
            fig_t_aqi.update_traces(textposition="outside")
            fig_t_aqi.update_layout(height=360, legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
            st.plotly_chart(fig_t_aqi, use_container_width=True)

        with tc2:
            fig_t_pm = go.Figure()
            fig_t_pm.add_trace(go.Scatter(
                x=df_trend["tarih"], y=df_trend["ort_pm10"], mode="lines+markers",
                name="Ortalama PM10 (µg/m³)", line=dict(color="#D97706", width=2.5),
            ))
            fig_t_pm.add_trace(go.Scatter(
                x=df_trend["tarih"], y=df_trend["ort_pm25"], mode="lines+markers",
                name="Ortalama PM2.5 (µg/m³)", line=dict(color="#DC2626", width=2.5, dash="dot"),
            ))
            fig_t_pm.add_vline(x=bugun_str, line_dash="dash", line_color="#0F172A", line_width=1.5)
            fig_t_pm.update_layout(
                title=f"🌫️ Günlük Ortalama PM10 & PM2.5 — {trend_il}",
                xaxis_title="Tarih (Çizgi: Bugün)", yaxis_title="Konsantrasyon (µg/m³)",
                height=360, legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_t_pm, use_container_width=True)

    st.markdown(
        '<div class="info-card"><b>ℹ️ AFAD / MGM MeteoUYARI & Avrupa AQI Standardı:</b> '
        '<b>Yağış (24s):</b> Sarı 21–50 · Turuncu 51–100 · Kırmızı &gt;100 mm &nbsp;|&nbsp; '
        '<b>Rüzgar:</b> Sarı 50–74 · Turuncu 75–99 · Kırmızı ≥100 km/sa &nbsp;|&nbsp; '
        '<b>Avrupa AQI:</b> 0–39 İyi (Yeşil) · 40–59 Orta (Sarı) · 60–99 Hassas (Turuncu) · ≥100 Çok Kötü (Kırmızı).</div>',
        unsafe_allow_html=True,
    )
