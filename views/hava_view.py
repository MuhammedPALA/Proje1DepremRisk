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
from core.ui import render_kpi_cards, section_header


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
    section_header(
        "🌦️",
        "Türkiye 81 İl Canlı Hava Durumu, MeteoUYARI & Hava Kirliliği (AQI)",
        "Ana haritada herhangi bir ilin üzerine geldiğinizde Hava Durumu + MeteoUYARI + Hava Kirliliği (AQI, PM2.5, PM10, Çöl Tozu) bilgileri birlikte açılır.",
        badge="81 İl Canlı",
        accent="#0284C7",
    )

    with st.container(border=True):
        h_day_col, h_btn_col = st.columns([2.4, 1.2])
        if h_btn_col.button("🔄 Hava & Kirlilik Verilerini Yenile", use_container_width=True, type="primary"):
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
            key="hava_tahmin_gunu",
            format_func=lambda idx: gun_etiketleri[idx],
        )
        df_hava = parse_hava_gun(hava_payload, gun_index=secili_gun_idx)
    else:
        df_hava = pd.DataFrame()

    if df_hava.empty:
        return

    # 1. ÜST KPI ŞERİDİ (MeteoUYARI + Hava Kirliliği)
    _ruzgar_pik_il = str(df_hava.sort_values("hamle_kmh", ascending=False).iloc[0]["il"])
    render_kpi_cards([
        {
            "label": "Kırmızı Alarm",
            "value": f"{int((df_hava['uyari_kodu'] == 'Kırmızı').sum())} İl",
            "sub": "Çok kuvvetli meteorolojik risk",
            "icon": "🔴",
            "color": "#DC2626",
            "bg": "#FEF2F2",
        },
        {
            "label": "Turuncu Alarm",
            "value": f"{int((df_hava['uyari_kodu'] == 'Turuncu').sum())} İl",
            "sub": "Tehlikeli hava hadisesi",
            "icon": "🟠",
            "color": "#EA580C",
            "bg": "#FFF7ED",
        },
        {
            "label": "Sarı Uyarı",
            "value": f"{int((df_hava['uyari_kodu'] == 'Sarı').sum())} İl",
            "sub": "Potansiyel dikkat gerektiren",
            "icon": "🟡",
            "color": "#CA8A04",
            "bg": "#FEFCE8",
        },
        {
            "label": "Maks. Rüzgar Hamlesi",
            "value": f"{df_hava['hamle_kmh'].max():.0f} km/sa",
            "sub": f"En yüksek: {_ruzgar_pik_il}",
            "icon": "💨",
            "color": "#0284C7",
            "bg": "#F0F9FF",
        },
        (
            {
                "label": "En Yüksek Hava Kirliliği",
                "value": f"AQI {df_aqi['aqi'].max():.0f}",
                "sub": f"Odak ili: {df_aqi.iloc[0]['il']}",
                "icon": "🏭",
                "color": "#7C3AED",
                "bg": "#F5F3FF",
            }
            if not df_aqi.empty
            else {
                "label": "Maks. 24s Yağış",
                "value": f"{df_hava['yagis_24s_mm'].max():.1f} mm",
                "sub": "Günlük toplam yağış piki",
                "icon": "🌧️",
                "color": "#2563EB",
                "bg": "#EFF6FF",
            }
        ),
    ])

    # 2. ANA METEOUYARI HARİTASI (Hava Kirliliği tooltip entegreli)
    h_harita = hava_durumu_haritasi_olustur(df_hava, df_aqi=df_aqi)
    if h_harita is not None:
        st_folium(h_harita, use_container_width=True, height=520, returned_objects=[])

    # 3. 3'LÜ GRAFİKLER: Rüzgar + Yağış + Hava Kirliliği
    section_header(
        "📊",
        "İl Bazlı Kuvvetli Rüzgar, 24s Yağış ve Hava Kirliliği (AQI) Sıralaması",
        "Seçili tahmin günü için en yüksek rüzgar hamlesi, yağış ve Avrupa Hava Kalitesi İndeksi kaydedilen ilk 12 il.",
        badge="Top 12 İl",
        accent="#2563EB",
    )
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
    section_header(
        "📋",
        "81 İl Canlı Meteoroloji, MeteoUYARI & Hava Kirliliği Tablosu",
        "Uyarı koduna göre filtreleyerek 81 ilin sıcaklık, rüzgar, yağış, Avrupa AQI, PM2.5, PM10 ve çöl tozu verilerini inceleyin.",
        badge="81 İl Birleşik",
        accent="#0F172A",
    )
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
    section_header(
        "🗺️",
        "Türkiye 81 İl Hava Kirliliği Haritası (Avrupa AQI, PM2.5, PM10 & Çöl Tozu)",
        "CAMS / Open-Meteo atmosferik model verileriyle il bazlı canlı hava kirliliği koroplet haritası.",
        badge="EAQI Koroplet",
        accent="#7C3AED",
    )
    if not df_aqi.empty:
        render_kpi_cards([
            {
                "label": "En Kirli İl (EAQI)",
                "value": f"{df_aqi['aqi'].max():.0f}",
                "sub": f"İl: {df_aqi.iloc[0]['il']}",
                "icon": "🏭",
                "color": "#DC2626",
                "bg": "#FEF2F2",
            },
            {
                "label": "Türkiye Ort. AQI",
                "value": f"{df_aqi['aqi'].mean():.1f}",
                "sub": "81 il anlık ortalaması",
                "icon": "🌬️",
                "color": "#2563EB",
                "bg": "#EFF6FF",
            },
            {
                "label": "Maks. PM10 Partikül",
                "value": f"{df_aqi['pm10'].max():.1f} µg/m³",
                "sub": "Kaba partikül yoğunluğu",
                "icon": "🌫️",
                "color": "#EA580C",
                "bg": "#FFF7ED",
            },
            {
                "label": "Hassas / Kötü (AQI ≥ 60)",
                "value": f"{int((df_aqi['aqi'] >= 60).sum())} İl",
                "sub": "Solunum hassasiyeti eşiği",
                "icon": "⚠️",
                "color": "#7C3AED",
                "bg": "#F5F3FF",
            },
        ])

        m_aqi = il_koroplet_haritasi(
            df_aqi, "aqi", "seviye", "Hava Kirliliği (EAQI)",
            lambda r: f"AQI: {r['aqi']:.0f} | PM2.5: {r['pm25']} | PM10: {r['pm10']} | Toz: {r['toz_ug_m3']} µg/m³",
        )
        if m_aqi:
            st_folium(m_aqi, use_container_width=True, height=450, returned_objects=[])

    # 6. SON 7 GÜN & GELECEK 7 GÜN ORTALAMA HAVA KİRLİLİĞİ TREND GRAFİKLERİ
    section_header(
        "📈",
        "Son 7 Gün (Geçmiş) & Gelecek 7 Gün (Tahmin) Ortalama Hava Kirliliği Trendi",
        "Türkiye geneli veya seçilen il için 14 günlük kesintisiz Avrupa AQI ve PM10 / PM2.5 partikül eğilimi.",
        badge="14 Günlük Trend",
        accent="#EA580C",
    )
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
