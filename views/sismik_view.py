"""Sayfa 4: İleri Sismolojik Modeller (b-Değeri, DBSCAN, Anomali, Çapraz Doğrulama, Animasyon, Omori-Utsu)"""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from backtest_dogrulama import backtest_calistir, backtest_pdf_uret
from core.models import sismik_anomali_hesapla, omori_artci_analizi, reasenberg_jones_artci_olasiligi
from core.ui import render_kpi_cards, section_header


def render_sismik_view(df_filtre: pd.DataFrame, df_ham: pd.DataFrame, b_val, b_err, n_b, b7_val, b7_err, n_b7):
    section_header(
        "🧮",
        "İleri Düzey Sismolojik Modeller ve Tektonik Yorum",
        "Gutenberg-Richter frekans–büyüklük yasası, DBSCAN 30 km deprem fırtınası kümeleri, Omori-Utsu ve Reasenberg-Jones artçı modelleri.",
        badge="Sismoloji & İstatistik",
        accent="#7C3AED",
    )

    sig_orani = (df_filtre["derinlik"] <= 15.0).mean() * 100.0
    max_m = float(df_filtre["buyukluk"].max())
    enerji_tnt = (10 ** (4.8 + 1.5 * max_m)) / 4.184e9

    kumeli_all = df_filtre[df_filtre["kume_id"] >= 0] if "kume_id" in df_filtre.columns else pd.DataFrame()
    kume_sayisi = int(kumeli_all["kume_id"].nunique()) if not kumeli_all.empty else 0
    kume_orani = (len(kumeli_all) / len(df_filtre) * 100.0) if len(df_filtre) > 0 else 0.0

    if b_val is None:
        gerilim_etiket = "Yetersiz Veri"
        gerilim_aciklama = "b-değeri hesabı için M ≥ 3.0 büyüklüğünde en az 10 deprem gereklidir."
    elif b_val < 0.8:
        gerilim_etiket = "🔴 Yüksek Tektonik Gerilim"
        gerilim_aciklama = f"Hesaplanan <b>b = {b_val:.2f} ± {b_err:.2f}</b> (N={n_b}) değeri 1.0 eşiğinin altındadır; büyük büyüklüklü depremlerin görece payı yüksektir."
    elif b_val <= 1.2:
        gerilim_etiket = "🟡 Normal Sismik Denge"
        gerilim_aciklama = f"Hesaplanan <b>b = {b_val:.2f} ± {b_err:.2f}</b> (N={n_b}) değeri küresel ortalama (~1.0) civarındadır."
    else:
        gerilim_etiket = "🟢 Küçük Deprem Ağırlıklı"
        gerilim_aciklama = f"Hesaplanan <b>b = {b_val:.2f} ± {b_err:.2f}</b> (N={n_b}) değeri 1.2'nin üzerindedir; ağırlıklı olarak mikro sarsıntılar görülmektedir."

    render_kpi_cards([
        {
            "label": "Tektonik Gerilim (12 Ay)",
            "value": gerilim_etiket,
            "sub": f"Mc=3.0 · b = {b_val:.2f} ± {b_err:.2f} (N={n_b})" if b_val else "Mc=3.0 için veri yetersiz",
            "icon": "🧭",
            "color": "#DC2626" if (b_val is not None and b_val < 0.8) else "#2563EB",
            "bg": "#FEF2F2" if (b_val is not None and b_val < 0.8) else "#EFF6FF",
        },
        {
            "label": "Kısa Vadeli b-Değeri (7G)",
            "value": f"{b7_val:.2f} ± {b7_err:.2f}" if b7_val else "Veri Az",
            "sub": f"Mc=2.0 homojen 7 gün (N={n_b7})",
            "icon": "📈",
            "color": "#7C3AED",
            "bg": "#F5F3FF",
        },
        {
            "label": "DBSCAN Deprem Fırtınası",
            "value": f"{kume_sayisi} Küme",
            "sub": f"Kayıtların %{kume_orani:.0f}'i 30 km küme içinde",
            "icon": "⚡",
            "color": "#EA580C",
            "bg": "#FFF7ED",
        },
        {
            "label": f"Pik Sarsıntı ({max_m:.1f} M) Enerji",
            "value": f"~{enerji_tnt:,.0f} t TNT",
            "sub": f"Sığ odak (≤15 km) oranı: %{sig_orani:.0f}",
            "icon": "💥",
            "color": "#0D9488",
            "bg": "#F0FDFA",
        },
    ])

    c_gr, c_db = st.columns(2)
    with c_gr:
        st.markdown("#### 📈 Gutenberg-Richter Frekans–Büyüklük Analizi")
        mags_all = df_filtre["buyukluk"].values
        mag_bins = np.arange(2.0, np.ceil(mags_all.max() * 10) / 10 + 0.1, 0.2)
        cum_counts = [np.sum(mags_all >= m) for m in mag_bins]
        valid = [i for i, c in enumerate(cum_counts) if c > 0]
        fig_gr = go.Figure()
        fig_gr.add_trace(go.Scatter(x=mag_bins[valid], y=np.log10(np.array(cum_counts)[valid]), mode="markers", name="Gözlemlenen log10(N ≥ M)", marker=dict(color="#C0392B", size=9)))
        if b_val is not None:
            mc = 3.0
            a_val = np.log10(len(mags_all[mags_all >= mc])) + b_val * mc
            x_line = np.linspace(mc, mag_bins[valid].max(), 40)
            fig_gr.add_trace(go.Scatter(x=x_line, y=a_val - b_val * x_line, mode="lines", name=f"b = {b_val:.2f} ± {b_err:.2f}", line=dict(color="#1B4F72", dash="dash", width=2.5)))
            fig_gr.add_vline(x=mc, line_dash="dot", line_color="#64748B", annotation_text="Mc=3.0")
        fig_gr.update_layout(xaxis_title="Büyüklük (M)", yaxis_title="log10(N ≥ M)", height=400, legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        st.plotly_chart(fig_gr, use_container_width=True)
        card_cls = "warn-card" if (b_val is not None and b_val < 0.8) else "info-card"
        st.markdown(f'<div class="{card_cls}"><b>💡 Bu Grafik Ne Anlatıyor?</b><br>{gerilim_aciklama}</div>', unsafe_allow_html=True)

    with c_db:
        st.markdown("#### ⚡ DBSCAN Deprem Fırtınası Kümeleri (30 km Yarıçap)")
        if not kumeli_all.empty:
            kume_ozet = (
                kumeli_all.groupby("kume_id")
                .agg(Odak_Il=("il", lambda x: x.mode()[0]), Deprem_Sayisi=("buyukluk", "count"), Max_Buyukluk=("buyukluk", "max"), Ort_HEI=("maruziyet_skoru", "mean"), Ort_Fay_km=("fay_mesafesi_km", "mean"))
                .sort_values("Deprem_Sayisi", ascending=False).reset_index()
            )
            kume_ozet["Durum"] = kume_ozet.apply(lambda r: "🔴 Yoğun Fırtına" if r["Deprem_Sayisi"] >= 20 else ("🟠 Aktif Küme" if r["Max_Buyukluk"] >= 4.5 else "🟡 Lokal Küme"), axis=1)
            kume_ozet["Etiket"] = kume_ozet.apply(lambda r: f"#{r['kume_id']} {r['Odak_Il']}", axis=1)
            fig_db = px.bar(kume_ozet.head(10), x="Deprem_Sayisi", y="Etiket", orientation="h", color="Max_Buyukluk", color_continuous_scale="YlOrRd", text="Deprem_Sayisi", title="En Yoğun Kümeler (Renk = Maks. M)")
            fig_db.update_layout(yaxis={"categoryorder": "total ascending"}, height=270, margin=dict(t=35, b=20))
            st.plotly_chart(fig_db, use_container_width=True)
            st.dataframe(kume_ozet[["kume_id", "Odak_Il", "Durum", "Deprem_Sayisi", "Max_Buyukluk", "Ort_Fay_km", "Ort_HEI"]].rename(columns={"kume_id": "Küme", "Odak_Il": "Odak İli", "Deprem_Sayisi": "Sayı", "Max_Buyukluk": "Maks. M", "Ort_Fay_km": "Fay (km)", "Ort_HEI": "Ort. HEI"}), use_container_width=True, height=220, hide_index=True)
        else:
            st.info("Seçili filtrelerde DBSCAN kümesi (30 km içinde ≥ 5 deprem) bulunmuyor.")

    section_header(
        "📡",
        "Bölgesel Sismik Anomali & 4 Kurum Çapraz Doğrulama",
        "Son 7 günde haftalık baz ortalamasını aşan iller ve AFAD / Kandilli / EMSC / USGS konsensüs tutarlılığı.",
        badge="Anomali & Konsensüs",
        accent="#2563EB",
    )
    c_anom, c_kons = st.columns(2)
    with c_anom:
        st.markdown("#### 🚨 Sismik Anomali Skoru (Son 7 Gün vs Haftalık Ortalama)")
        anom_df = sismik_anomali_hesapla(df_filtre)
        if not anom_df.empty:
            st.dataframe(anom_df.head(12).style.format({"Haftalik_Ort": "{:.2f}", "Anomali_Kati": "{:.1f}x", "Son7_Max_M": "{:.1f}"}), use_container_width=True, height=300, hide_index=True)
        else:
            st.info("Anomali hesabı için yeterli tarih verisi yok.")

    with c_kons:
        st.markdown("#### 📡 Kurumlar Arası Çapraz Doğrulama (AFAD / Kandilli / EMSC / USGS)")
        if "konsensus_kurum_sayisi" in df_filtre.columns:
            coklu = df_filtre[df_filtre["konsensus_kurum_sayisi"] >= 2]
            m1, m2 = st.columns(2)
            m1.metric("Çoklu Kurum Teyitli", f"{len(coklu)}")
            m2.metric("Ort. Fark (ΔM)", f"{float(coklu['mag_farki_max'].mean()) if not coklu.empty else 0.0:.2f} M")
            if not coklu.empty:
                st.dataframe(coklu[["tarih_tr", "il", "buyukluk", "konsensus_kaynaklar", "mag_farki_max"]].sort_values("mag_farki_max", ascending=False).head(10), use_container_width=True, height=215, hide_index=True)

    section_header(
        "⏱️",
        "Zaman Çizelgesi Animasyonu (Depremlerin Günlük Yayılımı)",
        "Katalogdaki depremlerin gün gün coğrafi göç ve kümelenme hareketini oynatın.",
        badge="Animasyon",
        accent="#0284C7",
    )
    df_anim = df_filtre.copy()
    df_anim["gun_str"] = pd.to_datetime(df_anim["tarih_tr"], format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")
    df_anim = df_anim.dropna(subset=["gun_str"]).sort_values("gun_str")
    if not df_anim.empty:
        fig_anim = px.scatter_geo(
            df_anim, lat="enlem", lon="boylam", color="oncelik", size="buyukluk", animation_frame="gun_str",
            hover_name="il", hover_data=["yer", "buyukluk", "derinlik", "en_yakin_fay"],
            color_discrete_map={"Kritik": "#D32F2F", "Yüksek": "#FF8F00", "Orta": "#F4D03F", "Düşük": "#78909C"},
            projection="mercator",
        )
        fig_anim.update_geos(lataxis_range=[35.5, 42.5], lonaxis_range=[25.5, 45.0], showcountries=True, showland=True, landcolor="#F1F5F9", countrycolor="#64748B")
        fig_anim.update_layout(height=460, margin=dict(l=0, r=0, t=20, b=0))
        st.plotly_chart(fig_anim, use_container_width=True)

    section_header(
        "📉",
        "Omori-Utsu Artçı Sönümlenme Modeli (M ≥ 4.2 Ana Şoklar)",
        "Seçilen ana şok çevresindeki günlük gözlemlenen artçı sayıları ile teorik Omori-Utsu eğrisinin uyumu.",
        badge="Omori-Utsu",
        accent="#EA580C",
    )
    ana_soklar = df_filtre[df_filtre["buyukluk"] >= 4.2].sort_values(["buyukluk", "tarih_tr"], ascending=False)
    if not ana_soklar.empty:
        om1, om2, om3 = st.columns([2, 1, 1])
        sok_etiketleri = [f"{r['il']} — {r['buyukluk']:.1f} M ({str(r['tarih_tr'])[:16]})" for _, r in ana_soklar.head(12).iterrows()]
        secili_idx = om1.selectbox("Ana Şok Seçimi", range(len(sok_etiketleri)), format_func=lambda i: sok_etiketleri[i])
        om_yaricap = om2.slider("Artçı Yarıçapı (km)", 30, 100, 60, 10)
        om_gun = om3.slider("Pencere (Gün)", 7, 60, 30, 7)
        secili_sok = ana_soklar.iloc[secili_idx]
        om_res = omori_artci_analizi(df_ham, secili_sok, yaricap_km=float(om_yaricap), pencere_gun=int(om_gun))
        gunluk_df = om_res["gunluk_df"]
        fig_omori = go.Figure()
        fig_omori.add_trace(go.Bar(x=gunluk_df["Gun"], y=gunluk_df["Gozlenen"], name=f"Gözlemlenen ({om_yaricap} km)", marker_color="#EF4444", opacity=0.78))
        fig_omori.add_trace(go.Scatter(x=gunluk_df["Gun"], y=gunluk_df["Omori_Tahmin"], mode="lines+markers", name=f"Omori-Utsu (K={om_res['K']}, p={om_res['p']})", line=dict(color="#1E3A8A", width=2.5, dash="dash")))
        fig_omori.update_layout(xaxis_title="Ana Şoktan Sonraki Gün (t)", yaxis_title="Günlük Artçı n(t)", height=340, legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        st.plotly_chart(fig_omori, use_container_width=True)
    else:
        st.info("Omori-Utsu modeli için filtrelerde M ≥ 4.2 büyüklüğünde en az bir ana şok bulunmalıdır.")

    section_header(
        "🤖",
        "Artçı Deprem Olasılık Tahmini (Reasenberg-Jones / USGS Modeli)",
        "Ana şok büyüklüğü ve güncel b-değeri kullanılarak 24 saat, 7 gün ve 30 gün içinde en az bir artçı oluşma Poisson olasılığı hesaplanır.",
        badge="Poisson Olasılık",
        accent="#DC2626",
    )
    varsayilan_m = round(float(df_ham["buyukluk"].max()), 1) if not df_ham.empty else 5.0
    varsayilan_m = float(np.clip(varsayilan_m, 4.0, 7.8))
    varsayilan_b = float(b_val) if b_val is not None else 1.0

    with st.container(border=True):
        rj1, rj2, rj3 = st.columns(3)
        rj_m = rj1.slider("Ana Şok Büyüklüğü (M)", 4.0, 7.8, varsayilan_m, 0.1)
        rj_gecen = rj2.slider("Ana Şoktan Geçen Süre (Gün)", 0.0, 14.0, 0.0, 0.5)
        rj_b = rj3.slider("Bölgesel b-Değeri (Katalogdan)", 0.6, 1.4, round(varsayilan_b, 2), 0.05)

    df_rj = reasenberg_jones_artci_olasiligi(m_ana=rj_m, b_degeri=rj_b, gecen_gun=rj_gecen)
    r_m4 = df_rj[df_rj["m_val"] == 4.0].iloc[0]
    r_m5 = df_rj[df_rj["m_val"] == 5.0].iloc[0]
    render_kpi_cards([
        {
            "label": "24 Saat İçinde M ≥ 4.0",
            "value": f"%{r_m4['24 Saat Olasılık (%)']}",
            "sub": f"Beklenen adet: {r_m4['24 Saat Beklenen Sayı']}",
            "icon": "⏰",
            "color": "#DC2626",
            "bg": "#FEF2F2",
        },
        {
            "label": "7 Gün İçinde M ≥ 4.0",
            "value": f"%{r_m4['7 Gün Olasılık (%)']}",
            "sub": f"Beklenen adet: {r_m4['7 Gün Beklenen Sayı']}",
            "icon": "📅",
            "color": "#EA580C",
            "bg": "#FFF7ED",
        },
        {
            "label": "7 Gün İçinde M ≥ 5.0",
            "value": f"%{r_m5['7 Gün Olasılık (%)']}",
            "sub": f"Beklenen adet: {r_m5['7 Gün Beklenen Sayı']}",
            "icon": "🌋",
            "color": "#7C3AED",
            "bg": "#F5F3FF",
        },
    ])

    fig_rj = go.Figure()
    fig_rj.add_trace(go.Bar(name="24 Saat (%)", x=df_rj["Hedef Büyüklük"], y=df_rj["24 Saat Olasılık (%)"], marker_color="#DC2626"))
    fig_rj.add_trace(go.Bar(name="7 Gün (%)", x=df_rj["Hedef Büyüklük"], y=df_rj["7 Gün Olasılık (%)"], marker_color="#EA580C"))
    fig_rj.add_trace(go.Bar(name="30 Gün (%)", x=df_rj["Hedef Büyüklük"], y=df_rj["30 Gün Olasılık (%)"], marker_color="#2563EB"))
    fig_rj.update_layout(barmode="group", yaxis_title="En Az 1 Artçı Olasılığı (%)", yaxis_range=[0, 105], height=330)
    st.plotly_chart(fig_rj, use_container_width=True)
    st.dataframe(df_rj.drop(columns=["m_val"]), use_container_width=True, hide_index=True)

    with st.expander("🏅 AFAD-TADAS Bilimsel Doğrulama (2020–2023 Tarihsel Backtesting)", expanded=False):
        st.caption(
            "Modelimizin **6 Şubat 2023 Kahramanmaraş (Mw 7.7)**, **30 Ekim 2020 İzmir (Mw 6.6)** ve "
            "**24 Ocak 2020 Elazığ (Mw 6.8)** gerçek AFAD-TADAS ivmeölçer kayıtlarıyla kıyaslaması."
        )
        bt = backtest_calistir()
        bk1, bk2, bk3, bk4 = st.columns(4)
        bk1.metric("Log10 PGA RMSE", f"{bt['log10_pga_rmse']}")
        bk2.metric("MMI Ort. Hata (MAE)", f"{bt['mmi_mae']} MMI")
        bk3.metric("İzmir Zemin Büyütme", f"{bt['izmir_model_buyutme']}x", f"Gerçek: {bt['izmir_gozlenen_buyutme']}x")
        bk4.metric("TAMP Seviye İsabeti", bt["tamp_isabet_str"])

        st.markdown("##### 📡 AFAD-TADAS İstasyon Bazlı PGA & MMI Kıyaslaması")
        st.dataframe(bt["istasyon_df"], use_container_width=True, hide_index=True)
        st.markdown("##### 🚨 7 Günlük Artçı Tahmini & TAMP Seviye Doğrulaması")
        st.dataframe(bt["olay_df"], use_container_width=True, hide_index=True)
        st.download_button(
            label="📄 AFAD Bilimsel Doğrulama Teknik Raporunu İndir (PDF)",
            data=backtest_pdf_uret(pdf_path=None),
            file_name="AFAD_Bilimsel_Dogrulama_Raporu.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
