"""Sayfa 7: Veri Tablosu, CSV İndirme ve Çoklu Afet PDF/HTML Bülten Dışa Aktarım"""
import os
import pandas as pd
import streamlit as st

from backtest_dogrulama import backtest_pdf_uret
from core.security import audit_log_yaz
from rapor_uret import rapor_olustur


def render_rapor_view(df_filtre: pd.DataFrame):
    st.subheader("📋 Filtrelenmiş Deprem Veri Tablosu ve Çoklu Afet Bülteni")
    gosterilecek_kolonlar = [
        c for c in [
            "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi",
            "oncelik", "tamp_seviye", "oncelik_skoru", "maruziyet_skoru",
            "en_yakin_fay", "fay_mesafesi_km", "konsensus_kaynaklar", "mag_farki_max", "kume_id", "kaynak"
        ] if c in df_filtre.columns
    ]
    st.dataframe(
        df_filtre[gosterilecek_kolonlar].sort_values("oncelik_skoru", ascending=False),
        use_container_width=True,
        height=440,
        hide_index=True,
    )
    dl1, dl2, dl3 = st.columns(3)
    with dl1:
        csv_bytes = df_filtre[gosterilecek_kolonlar].to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Filtrelenmiş CSV İndir",
            data=csv_bytes,
            file_name="deprem_risk_filtrelenmis.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with dl2:
        if st.button("📄 Çoklu Afet PDF/HTML Bülten Üret", use_container_width=True, type="primary"):
            with st.spinner("Deprem + MeteoUYARI Çoklu Afet Bülteni hazırlanıyor..."):
                rapor_olustur(hava_ekle=True)
                audit_log_yaz("bulletin_generated", detail={"records": int(len(df_filtre))})
            st.success("Çoklu Afet Bülteni `outputs/` klasöründe üretildi!")
    with dl3:
        st.download_button(
            label="🏅 AFAD Backtesting Raporu (PDF)",
            data=backtest_pdf_uret(pdf_path=None),
            file_name="AFAD_Bilimsel_Dogrulama_Raporu.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    pdf_file = "outputs/Haftalik_Deprem_Bulteni.pdf"
    if os.path.exists(pdf_file):
        with open(pdf_file, "rb") as f_pdf:
            st.download_button(
                label="📕 Güncel Çoklu Afet Bültenini İndir (PDF)",
                data=f_pdf.read(),
                file_name="Turkiye_Coklu_Afet_Bulteni.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
