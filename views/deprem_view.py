"""Sayfa 1: İnteraktif Deprem Haritası + İlk 15 İl Isı Haritası + Güncel+Öncelik Listesi"""
from html import escape
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from streamlit_folium import st_folium

from core.maps import interaktif_harita_olustur
from core.models import sismik_anomali_hesapla
from core.ui import section_header
from core.weather import fetch_turkiye_hava_durumu


@st.cache_data(ttl=900, show_spinner=False)
def _cached_hava_ozet() -> dict:
    try:
        df_h = fetch_turkiye_hava_durumu(gun_index=0)
        if df_h is None or df_h.empty:
            return {}
        return {
            "kirmizi": int((df_h["uyari_oncelik"] == 3).sum()),
            "turuncu": int((df_h["uyari_oncelik"] == 2).sum()),
            "sari": int((df_h["uyari_oncelik"] == 1).sum()),
            "en_riskli": str(df_h.iloc[0]["il"]),
            "sebep": str(df_h.iloc[0]["uyari_sebebi"]),
        }
    except Exception:
        return {}


def _render_gunluk_brifing(df_filtre: pd.DataFrame):
    if df_filtre.empty:
        return
    son_row = df_filtre.sort_values("tarih_tr", ascending=False).iloc[0]
    en_buyuk = df_filtre.sort_values(["buyukluk", "oncelik_skoru"], ascending=False).iloc[0]
    anom = sismik_anomali_hesapla(df_filtre)
    if not anom.empty and float(anom.iloc[0]["Anomali_Kati"]) >= 1.5:
        anom_baslik = f"{escape(str(anom.iloc[0]['İl']))} ({anom.iloc[0]['Anomali_Kati']}x artış)"
        anom_alt = f"Son 7 gün: {int(anom.iloc[0]['Son_7_Gun'])} deprem · Diri faya ≤10 km: {int((df_filtre['fay_mesafesi_km'] <= 10).sum())} kayıt"
    else:
        anom_baslik = "Olağan dışı bölgesel sıçrama yok"
        anom_alt = f"Diri faya ≤10 km mesafede {int((df_filtre['fay_mesafesi_km'] <= 10).sum())} aktif kayıt izleniyor"

    hava_ozet = _cached_hava_ozet()
    if hava_ozet:
        hava_baslik = f"🔴 {hava_ozet['kirmizi']} Kırmızı · 🟠 {hava_ozet['turuncu']} Turuncu · 🟡 {hava_ozet['sari']} Sarı"
        hava_alt = f"Öne çıkan il: {escape(hava_ozet['en_riskli'])} ({escape(hava_ozet['sebep'][:42])})"
    else:
        hava_baslik = "81 İl MeteoUYARI & AQI aktif"
        hava_alt = "Hava & AQI sekmesinden anlık meteorolojik uyarılar izlenebilir"

    st.markdown(
        f"""
        <div class="brief-grid">
          <div class="brief-box">
            <span class="brief-tag" style="background:#FEF2F2;color:#B91C1C;">⚡ SON &amp; PİK SARSINTI</span>
            <div class="brief-main">Son: {escape(str(son_row['il']))} — {son_row['buyukluk']:.1f} M ({escape(str(son_row['tarih_tr'])[:16])})</div>
            <div class="brief-meta">Katalog piki: <b>{escape(str(en_buyuk['il']))} ({en_buyuk['buyukluk']:.1f} M)</b> · Fay: {en_buyuk.get('fay_mesafesi_km', 0):.1f} km</div>
          </div>
          <div class="brief-box">
            <span class="brief-tag" style="background:#FFF7ED;color:#C2410C;">📈 SİSMİK ANOMALİ &amp; FAY ODAK</span>
            <div class="brief-main">{anom_baslik}</div>
            <div class="brief-meta">{anom_alt}</div>
          </div>
          <div class="brief-box">
            <span class="brief-tag" style="background:#EFF6FF;color:#1D4ED8;">🌦️ BUGÜNÜN METEOUYARI ÖZETİ</span>
            <div class="brief-main">{hava_baslik}</div>
            <div class="brief-meta">{hava_alt}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_deprem_view(df_filtre: pd.DataFrame):
    _render_gunluk_brifing(df_filtre)
    section_header(
        "🗺️",
        "İnteraktif Deprem Risk ve Diri Fay Haritası",
        "Sağ üstteki katman menüsünden GEM/MTA Diri Fay Hatlarını, DBSCAN Kümelerini ve Isı Haritasını açıp kapatabilirsiniz.",
        badge=f"{len(df_filtre):,} Nokta",
        accent="#DC2626",
    )

    harita = interaktif_harita_olustur(df_filtre, dosya_adi=None, sessiz=True)
    if harita is not None:
        st_folium(harita, use_container_width=True, height=540, returned_objects=[])

    section_header(
        "🔥",
        "İlk 15 İl — Çok Boyutlu Sismik Risk Isı Haritası & Özet Tablo",
        "Deprem sıklığı, maksimum büyüklük, tahmini şiddet (MMI), insani maruziyet (HEI) ve diri fay yakınlığının karşılaştırmalı matrisi.",
        badge="Top 15 İl",
        accent="#EA580C",
    )

    agg_dict = {
        "Deprem_Sayisi": ("buyukluk", "count"),
        "Ort_Buyukluk": ("buyukluk", "mean"),
        "Maks_Buyukluk": ("buyukluk", "max"),
        "Ort_Derinlik_km": ("derinlik", "mean"),
        "Ort_Risk_Skoru": ("oncelik_skoru", "mean"),
        "Ort_HEI": ("maruziyet_skoru", "mean"),
        "Ort_Fay_km": ("fay_mesafesi_km", "mean"),
        "Kritik_Sayisi": ("oncelik", lambda s: int((s == "Kritik").sum())),
    }
    if "tahmini_mmi" in df_filtre.columns:
        agg_dict["Maks_MMI"] = ("tahmini_mmi", "max")

    ilk15_ozet = (
        df_filtre.groupby("il")
        .agg(**agg_dict)
        .sort_values(["Deprem_Sayisi", "Maks_Buyukluk"], ascending=False)
        .head(15)
        .reset_index()
    )
    ilk15_ozet.rename(columns={
        "il": "İl",
        "Deprem_Sayisi": "Deprem Sayısı",
        "Ort_Buyukluk": "Ort. Büyüklük (M)",
        "Maks_Buyukluk": "Maks. Büyüklük (M)",
        "Ort_Derinlik_km": "Ort. Derinlik (km)",
        "Maks_MMI": "Maks. MMI",
        "Ort_Risk_Skoru": "Ort. Risk Skoru",
        "Ort_HEI": "Ort. Maruziyet (HEI)",
        "Ort_Fay_km": "Ort. Faya Mesafe (km)",
        "Kritik_Sayisi": "Kritik Sayısı",
    }, inplace=True)

    t_heat, t_tbl = st.tabs(["🔥 Çok Boyutlu Risk Isı Haritası", "📊 Sayısal Özet Tablosu"])
    with t_heat:
        heat_cols = [c for c in ["Deprem Sayısı", "Ort. Büyüklük (M)", "Maks. Büyüklük (M)", "Maks. MMI", "Ort. Risk Skoru", "Ort. Maruziyet (HEI)", "Kritik Sayısı", "Ort. Faya Mesafe (km)"] if c in ilk15_ozet.columns]
        heat_raw = ilk15_ozet.set_index("İl")[heat_cols].copy()
        heat_norm = pd.DataFrame(index=heat_raw.index, columns=heat_raw.columns, dtype=float)
        for col_name in heat_cols:
            vals = heat_raw[col_name].astype(float)
            vmin, vmax = vals.min(), vals.max()
            norm_v = pd.Series(50.0, index=vals.index) if vmax == vmin else (vals - vmin) / (vmax - vmin) * 100.0
            if col_name == "Ort. Faya Mesafe (km)":
                norm_v = 100.0 - norm_v
            heat_norm[col_name] = norm_v

        text_matrix = [
            [f"{heat_raw.iloc[r, c]:.0f}" if heat_cols[c] in ("Deprem Sayısı", "Kritik Sayısı") else f"{heat_raw.iloc[r, c]:.1f}"
             for c in range(len(heat_cols))]
            for r in range(len(heat_raw))
        ]
        fig_heat = go.Figure(data=go.Heatmap(
            z=heat_norm.values,
            x=heat_cols,
            y=heat_raw.index.tolist(),
            text=text_matrix,
            texttemplate="%{text}",
            textfont={"size": 11},
            colorscale="YlOrRd",
            colorbar=dict(title="Risk Yoğunluğu<br>(0-100)"),
            hovertemplate="<b>%{y}</b><br>%{x}: <b>%{text}</b><br>Göreceli Risk: %{z:.0f}/100<extra></extra>",
        ))
        fig_heat.update_layout(yaxis=dict(autorange="reversed"), xaxis=dict(side="top"), height=460, margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig_heat, use_container_width=True)

    with t_tbl:
        risk_kolonlari = [c for c in ["Deprem Sayısı", "Maks. Büyüklük (M)", "Maks. MMI", "Ort. Risk Skoru", "Ort. Maruziyet (HEI)", "Kritik Sayısı"] if c in ilk15_ozet.columns]
        styled_ilk15 = (
            ilk15_ozet.style
            .format({
                "Ort. Büyüklük (M)": "{:.2f}",
                "Maks. Büyüklük (M)": "{:.1f}",
                "Ort. Derinlik (km)": "{:.1f}",
                "Maks. MMI": "{:.1f}",
                "Ort. Risk Skoru": "{:.1f}",
                "Ort. Maruziyet (HEI)": "{:.1f}",
                "Ort. Faya Mesafe (km)": "{:.1f}",
            })
            .background_gradient(subset=risk_kolonlari, cmap="YlOrRd")
            .background_gradient(subset=["Ort. Faya Mesafe (km)"], cmap="YlOrRd_r")
        )
        st.dataframe(styled_ilk15, use_container_width=True, hide_index=True)

    # ---------------- ANA SAYFA GRAFİKLERİ: GÜNLÜK TREND & BÜYÜKLÜK/TAMP DAĞILIMI ----------------
    section_header(
        "📈",
        "Sismik Aktivite Trendi & TAMP Büyüklük Dağılımı",
        "Son 30 günlük deprem frekansı/maksimum büyüklük seyri ve TAMP öncelik sınıflarına göre dağılım.",
        badge="30 Günlük Analiz",
        accent="#2563EB",
    )
    dc1, dc2 = st.columns(2)
    with dc1:
        dt_all = pd.to_datetime(df_filtre["tarih_tr"], format="mixed", errors="coerce")
        tmp_g = df_filtre.assign(_dt=dt_all).dropna(subset=["_dt"]).copy()
        if not tmp_g.empty:
            son_t = tmp_g["_dt"].max()
            tmp_30 = tmp_g[tmp_g["_dt"] >= (son_t - pd.Timedelta(days=30))].copy()
            tmp_30["gun"] = tmp_30["_dt"].dt.strftime("%Y-%m-%d")
            gunluk = tmp_30.groupby("gun", as_index=False).agg(Sayi=("buyukluk", "count"), Maks_M=("buyukluk", "max"))
            fig_trend = go.Figure()
            fig_trend.add_trace(go.Bar(x=gunluk["gun"], y=gunluk["Sayi"], name="Günlük Deprem", marker_color="#3B82F6", opacity=0.82))
            fig_trend.add_trace(go.Scatter(x=gunluk["gun"], y=gunluk["Maks_M"], name="Günlük Maks. M", yaxis="y2", mode="lines+markers", line=dict(color="#DC2626", width=2.2)))
            fig_trend.update_layout(
                title="📈 Son 30 Günlük Deprem Aktivitesi & Maks. Büyüklük",
                xaxis_title="Tarih",
                yaxis=dict(title="Deprem Sayısı"),
                yaxis2=dict(title="Maks. M", overlaying="y", side="right", range=[0, max(6.0, float(gunluk["Maks_M"].max()) + 0.8)]),
                height=360,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_trend, use_container_width=True)

    with dc2:
        bins = [0, 2.99, 3.49, 3.99, 4.99, 10.0]
        labels = ["2.0–2.9 M", "3.0–3.4 M", "3.5–3.9 M", "4.0–4.9 M", "5.0+ M"]
        tmp_b = df_filtre.copy()
        tmp_b["Büyüklük Aralığı"] = pd.cut(tmp_b["buyukluk"], bins=bins, labels=labels, right=True)
        dag = tmp_b.groupby(["Büyüklük Aralığı", "oncelik"], observed=False).size().reset_index(name="Sayı")
        fig_mag = px.bar(
            dag, x="Büyüklük Aralığı", y="Sayı", color="oncelik",
            title="📊 Büyüklük & TAMP Öncelik Dağılımı",
            color_discrete_map={"Kritik": "#D32F2F", "Yüksek": "#FF8F00", "Orta": "#F4D03F", "Düşük": "#78909C"},
            category_orders={"Büyüklük Aralığı": labels, "oncelik": ["Kritik", "Yüksek", "Orta", "Düşük"]},
            labels={"oncelik": "Öncelik", "Sayı": "Deprem Sayısı"},
        )
        fig_mag.update_layout(height=360, legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        st.plotly_chart(fig_mag, use_container_width=True)

    ilk15_iller = ilk15_ozet["İl"].tolist()
    df_ilk15 = df_filtre[df_filtre["il"].isin(ilk15_iller)].copy()
    section_header(
        "📑",
        "İlk 15 İle Ait Deprem Kayıtları Listesi",
        "Varsayılan sıralama en güncel depremleri ve TAMP öncelik skorunu birlikte ağırlıklandırır.",
        badge=f"{len(df_ilk15):,} Kayıt",
        accent="#0F172A",
    )

    dt_ilk15 = pd.to_datetime(df_ilk15["tarih_tr"], format="mixed", errors="coerce")
    ref_dt = dt_ilk15.max() if dt_ilk15.notna().any() else pd.Timestamp.now()
    gecen_gun = np.maximum(0.0, (ref_dt - dt_ilk15).dt.total_seconds().fillna(999999.0) / 86400.0)
    df_ilk15["guncel_oncelik"] = ((1.0 / (1.0 + gecen_gun / 3.0)) * (40.0 + df_ilk15["oncelik_skoru"].fillna(0.0))).round(2)

    sira_secenekleri = {
        "Güncel + Öncelik Dengeli (En Son & Kritik Üstte — Varsayılan)": (["guncel_oncelik", "tarih_tr"], [False, False]),
        "Tarih (Saf En Yeniden Eskiye)": (["tarih_tr"], [False]),
        "Öncelik Skoru (Yüksekten Düşüğe)": (["oncelik_skoru", "buyukluk"], [False, False]),
        "Büyüklük (M — En Büyükten Küçüğe)": (["buyukluk", "oncelik_skoru"], [False, False]),
        "İnsani Maruziyet (HEI — En Yüksekten Düşüğe)": (["maruziyet_skoru", "buyukluk"], [False, False]),
        "Faya Mesafe (En Yakından Uzağa)": (["fay_mesafesi_km", "buyukluk"], [True, False]),
    }
    secili_sira = st.selectbox("🔽 Liste Sıralama Kriteri", list(sira_secenekleri.keys()), index=0)
    sira_kol, sira_asc = sira_secenekleri[secili_sira]

    liste_kolonlar = [
        c for c in [
            "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi",
            "oncelik", "tamp_seviye", "oncelik_skoru", "guncel_oncelik", "maruziyet_skoru",
            "en_yakin_fay", "fay_mesafesi_km", "kaynak"
        ] if c in df_ilk15.columns
    ]
    st.dataframe(df_ilk15[liste_kolonlar].sort_values(sira_kol, ascending=sira_asc), use_container_width=True, height=380, hide_index=True)
