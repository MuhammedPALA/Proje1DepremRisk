"""Sayfa 3: İl & Maruziyet Analizi + 0-30 km 4x Derinlik Grafiği + İki İli Karşılaştır"""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


def derinlik_olcekle_kademeli(d_series: pd.Series) -> np.ndarray:
    d = np.maximum(0.0, pd.to_numeric(d_series, errors="coerce").fillna(0.0).values)
    return np.where(d <= 30.0, d * 4.0, np.where(d <= 50.0, 120.0 + (d - 30.0) * 2.0, 160.0 + (d - 50.0)))


def render_analiz_view(df_filtre: pd.DataFrame):
    st.subheader("📊 İl Bazlı Risk, Maruziyet ve Derinlik–Büyüklük Analizi")
    col1, col2 = st.columns(2)

    with col1:
        il_grp = (
            df_filtre.groupby("il")
            .agg(deprem_sayisi=("buyukluk", "count"), ort_skor=("oncelik_skoru", "mean"), ort_hei=("maruziyet_skoru", "mean"))
            .sort_values("deprem_sayisi", ascending=False).head(15).reset_index()
        )
        fig_il = px.bar(
            il_grp, x="deprem_sayisi", y="il", orientation="h", color="ort_hei",
            color_continuous_scale="Reds",
            title="En Çok Deprem Olan İlk 15 İl (Renk = İnsani Maruziyet HEI)",
            labels={"deprem_sayisi": "Deprem Sayısı", "il": "İl", "ort_hei": "Ort. HEI"},
        )
        fig_il.update_layout(yaxis={"categoryorder": "total ascending"}, height=470)
        st.plotly_chart(fig_il, use_container_width=True)

    with col2:
        df_plot = df_filtre.copy()
        df_plot["derinlik_temiz"] = df_plot["derinlik"].clip(lower=0.0)
        df_plot["derinlik_x"] = derinlik_olcekle_kademeli(df_plot["derinlik_temiz"])
        df_plot["boyut"] = df_plot["maruziyet_skoru"].fillna(10.0).clip(lower=6.0)

        max_d = max(50.0, float(df_plot["derinlik_temiz"].max()))
        real_ticks = [0, 5, 10, 15, 20, 25, 30, 40, 50]
        next_t = 100
        while next_t <= max_d + 50:
            real_ticks.append(next_t)
            next_t += 50
        tick_vals = [float(derinlik_olcekle_kademeli(pd.Series([t]))[0]) for t in real_ticks]
        x_max_axis = float(derinlik_olcekle_kademeli(pd.Series([max_d]))[0]) + 12.0

        renk_paleti = {"Kritik": "#D32F2F", "Yüksek": "#FF8F00", "Orta": "#F4D03F", "Düşük": "#78909C"}
        fig_scat = go.Figure()
        for seviye in ["Kritik", "Yüksek", "Orta", "Düşük"]:
            sub = df_plot[df_plot["oncelik"] == seviye]
            if sub.empty:
                continue
            mmi_col = sub["tahmini_mmi"] if "tahmini_mmi" in sub.columns else pd.Series([0.0] * len(sub), index=sub.index)
            tamp_col = sub["tamp_seviye"] if "tamp_seviye" in sub.columns else pd.Series(["-"] * len(sub), index=sub.index)
            custom_data = np.stack([
                sub["il"].astype(str), sub["yer"].astype(str), sub["derinlik_temiz"].round(1),
                mmi_col.round(1), tamp_col.astype(str), sub["maruziyet_skoru"].round(1),
                sub["en_yakin_fay"].astype(str), sub["fay_mesafesi_km"].round(1), sub["kaynak"].astype(str),
            ], axis=-1)
            fig_scat.add_trace(go.Scatter(
                x=sub["derinlik_x"], y=sub["buyukluk"], mode="markers", name=seviye, customdata=custom_data,
                marker=dict(size=np.clip(sub["boyut"] / 4.2, 7, 21), color=renk_paleti[seviye], opacity=0.88, line=dict(color="#1E293B", width=0.8)),
                hovertemplate=(
                    "<b>%{customdata[0]}</b> — %{customdata[1]}<br>"
                    "Büyüklük: <b>%{y:.1f} M</b> | Derinlik: <b>%{customdata[2]} km</b><br>"
                    "MMI: %{customdata[3]} | %{customdata[4]}<br>"
                    "HEI: %{customdata[5]} | Fay: %{customdata[6]} (%{customdata[7]} km)<br>"
                    "Kaynak: %{customdata[8]}<extra></extra>"
                ),
            ))

        fig_scat.add_vrect(x0=0, x1=40, fillcolor="red", opacity=0.08, line_width=0, annotation_text="Kritik Sığ (0-10 km)", annotation_position="top left")
        fig_scat.add_vline(x=120, line_dash="dot", line_color="#1D4ED8", line_width=1.4, annotation_text="30 km (0-30: 4x)", annotation_position="top right")
        fig_scat.add_vline(x=160, line_dash="dot", line_color="#64748B", line_width=1.2, annotation_text="50 km", annotation_position="bottom right")
        fig_scat.update_layout(
            title="Derinlik vs Büyüklük (0–30 km Ekstra 2x Genişletilmiş)",
            xaxis=dict(title="Odak Derinliği (km) — [0–30: 4x | 30–50: 2x | 50+: 1x]", tickmode="array", tickvals=tick_vals, ticktext=[str(t) for t in real_ticks], range=[0, x_max_axis]),
            yaxis=dict(title="Büyüklük (M)"), legend_title="Öncelik Seviyesi", height=470, hovermode="closest",
        )
        st.plotly_chart(fig_scat, use_container_width=True)

    col3, col4 = st.columns(2)
    with col3:
        fay_df = df_filtre["en_yakin_fay"].value_counts().head(10).rename_axis("Fay Zonu").reset_index(name="Deprem Sayısı")
        fig_fay = px.bar(fay_df, x="Deprem Sayısı", y="Fay Zonu", orientation="h", title="En Aktif Diri Fay Zonları", color_discrete_sequence=["#8E44AD"])
        fig_fay.update_layout(yaxis={"categoryorder": "total ascending"}, height=390)
        st.plotly_chart(fig_fay, use_container_width=True)

    with col4:
        fig_kaynak = px.pie(df_filtre, names="kaynak", hole=0.45, title="Veri Kaynağı Dağılımı (AFAD / Kandilli / USGS)", color_discrete_map={"AFAD": "#3498DB", "Kandilli": "#E67E22", "USGS": "#9B59B6"})
        fig_kaynak.update_layout(height=390)
        st.plotly_chart(fig_kaynak, use_container_width=True)

    st.divider()
    st.subheader("⚖️ İki İli Yan Yana Karşılaştır")
    aktif_iller = df_filtre["il"].value_counts().index.tolist()
    if len(aktif_iller) >= 2:
        ic1, ic2 = st.columns(2)
        il_a = ic1.selectbox("1. İl", aktif_iller, index=0, key="karsilastir_il_a")
        il_b = ic2.selectbox("2. İl", aktif_iller, index=1, key="karsilastir_il_b")
        df_a, df_b = df_filtre[df_filtre["il"] == il_a], df_filtre[df_filtre["il"] == il_b]

        def _il_m(sub):
            return {
                "Deprem Sayısı": len(sub),
                "Ort. Büyüklük (M)": round(float(sub["buyukluk"].mean()), 2),
                "Maks. Büyüklük (M)": round(float(sub["buyukluk"].max()), 1),
                "Ort. Derinlik (km)": round(float(sub["derinlik"].mean()), 1),
                "Ort. Fay Mesafesi (km)": round(float(sub["fay_mesafesi_km"].mean()), 1),
                "Ort. Risk Skoru": round(float(sub["oncelik_skoru"].mean()), 1),
                "Ort. Maruziyet (HEI)": round(float(sub["maruziyet_skoru"].mean()), 1),
                "Kritik Sayısı": int((sub["oncelik"] == "Kritik").sum()),
            }

        m_a, m_b = _il_m(df_a), _il_m(df_b)
        k_df = pd.DataFrame({"Metrik": list(m_a.keys()), il_a: list(m_a.values()), il_b: list(m_b.values())})
        kc_left, kc_right = st.columns([1, 1.3])
        with kc_left:
            st.dataframe(k_df, use_container_width=True, hide_index=True, height=325)
        with kc_right:
            saat_a = df_a["saat"].value_counts().reindex(range(24), fill_value=0)
            saat_b = df_b["saat"].value_counts().reindex(range(24), fill_value=0)
            fig_cmp = go.Figure()
            fig_cmp.add_trace(go.Bar(x=list(range(24)), y=saat_a.values, name=il_a, marker_color="#DC2626", opacity=0.8))
            fig_cmp.add_trace(go.Bar(x=list(range(24)), y=saat_b.values, name=il_b, marker_color="#2563EB", opacity=0.8))
            fig_cmp.update_layout(title=f"24 Saatlik Aktivite: {il_a} vs {il_b}", xaxis_title="Saat (TSİ)", yaxis_title="Deprem Sayısı", barmode="group", height=325, margin=dict(t=40, b=25))
            st.plotly_chart(fig_cmp, use_container_width=True)
    else:
        st.info("İl karşılaştırması için filtrelerde en az 2 farklı il bulunmalıdır.")
