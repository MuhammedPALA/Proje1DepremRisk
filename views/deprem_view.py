"""Sayfa 1: İnteraktif Deprem Haritası + İlk 15 İl Isı Haritası + Güncel+Öncelik Listesi"""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from streamlit_folium import st_folium

from core.maps import interaktif_harita_olustur


def render_deprem_view(df_filtre: pd.DataFrame):
    st.subheader("🗺️ İnteraktif Deprem Risk ve Diri Fay Haritası")
    st.caption("Sağ üstteki katman simgesinden GEM/MTA Diri Fay Hatlarını, DBSCAN Kümelerini ve Isı Haritasını açıp kapatabilirsiniz.")

    harita = interaktif_harita_olustur(df_filtre, dosya_adi=None, sessiz=True)
    if harita is not None:
        st_folium(harita, use_container_width=True, height=540, returned_objects=[])

    st.divider()
    st.subheader("📍 İlk 15 İl — Özet Değerler ve Sismik Risk Tablosu")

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

    st.markdown("#### 🔥 İlk 15 İl — Çok Boyutlu Sismik Risk Isı Haritası")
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

    st.subheader("📑 İlk 15 İle Ait Deprem Kayıtları Listesi")
    ilk15_iller = ilk15_ozet["İl"].tolist()
    df_ilk15 = df_filtre[df_filtre["il"].isin(ilk15_iller)].copy()

    dt_ilk15 = pd.to_datetime(df_ilk15["tarih_tr"], errors="coerce")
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
