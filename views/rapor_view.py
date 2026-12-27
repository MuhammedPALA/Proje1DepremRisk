"""Sayfa 7: Veri Tablosu, CSV İndirme ve Çoklu Afet PDF/HTML Bülten Dışa Aktarım"""
import os
from urllib.parse import quote
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from backtest_dogrulama import backtest_pdf_uret
from core.embed import embed_widget_html_uret
from core.geo import ILLER_81
from core.security import audit_log_yaz
from core.ui import section_header
from kurumsal_dosya_pdf import kurumsal_tanitim_pdf_uret
from rapor_uret import rapor_olustur


def render_rapor_view(df_filtre: pd.DataFrame):
    section_header(
        "📋",
        "Filtrelenmiş Deprem Veri Tablosu & Kurumsal Dışa Aktarım Merkezi",
        "Aktif filtrelerinize uyan deprem kataloğunu CSV olarak dışa aktarın veya resmi AFAD formatında PDF bülten ve doğrulama dosyaları indirin.",
        badge=f"{len(df_filtre):,} Kayıt",
        accent="#0F172A",
    )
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
    section_header(
        "📦",
        "Raporlama, PDF Bülten & Kurumsal Dosya İndirme",
        "UTF-8 CSV veri seti, haftalık Çoklu Afet Bülteni, AFAD-TADAS Backtesting Teknik Raporu ve Kurumsal Tanıtım Dosyası.",
        badge="Dışa Aktarım",
        accent="#DC2626",
    )
    with st.container(border=True):
        dl1, dl2, dl3, dl4 = st.columns(4)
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
            if st.button("📄 Çoklu Afet Bülteni Üret", use_container_width=True, type="primary"):
                with st.spinner("Deprem + MeteoUYARI Çoklu Afet Bülteni hazırlanıyor..."):
                    rapor_olustur(hava_ekle=True)
                    audit_log_yaz("bulletin_generated", detail={"records": int(len(df_filtre))})
                st.success("Çoklu Afet Bülteni `outputs/` klasöründe üretildi!")
        with dl3:
            st.download_button(
                label="🏅 AFAD Backtesting (PDF)",
                data=backtest_pdf_uret(pdf_path=None),
                file_name="AFAD_Bilimsel_Dogrulama_Raporu.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        with dl4:
            st.download_button(
                label="🏛️ AFAD Kurumsal Dosya (PDF)",
                data=kurumsal_tanitim_pdf_uret(pdf_path=None),
                file_name="AFAD_Kurumsal_Tanitim_Dosyasi.pdf",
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

    # ---------------- GÖMÜLEBİLİR (EMBED) HABER & BELEDİYE WİDGET OLUŞTURUCU ----------------
    section_header(
        "🌐",
        "Sitene Ekle — Haber Siteleri & Belediyeler İçin Gömülebilir (Embed) Widget",
        "Yerel haber siteleri, belediye portalları veya bloglar için tek satırlık canlı deprem akışı iframe kodu üretin.",
        badge="B2B & Backlink",
        accent="#2563EB",
    )
    with st.container(border=True):
        ec1, ec2, ec3 = st.columns([1.6, 1.0, 1.0])
        emb_il = ec1.selectbox("📍 Widget Kapsamı", ["Türkiye Geneli"] + list(ILLER_81), index=0)
        emb_tema_lbl = ec2.selectbox("🎨 Tema", ["Açık (Light)", "Koyu (Dark)"], index=0)
        emb_limit = ec3.slider("Kayıt Sayısı", 3, 10, 5, 1)
        emb_tema = "dark" if "Koyu" in emb_tema_lbl else "light"

        api_base = os.environ.get("AFETRADAR_API_PUBLIC_URL", "https://api.afetradar.org").rstrip("/")
        if emb_il == "Türkiye Geneli":
            sub_emb = df_filtre
            il_param = ""
            embed_src = f"{api_base}/embed/turkiye?tema={emb_tema}&limit={emb_limit}"
        else:
            sub_emb = df_filtre[df_filtre["il"] == emb_il]
            il_param = emb_il
            embed_src = f"{api_base}/embed/il/{quote(emb_il)}?tema={emb_tema}&limit={emb_limit}"

        widget_html = embed_widget_html_uret(sub_emb, il_adi=il_param, tema=emb_tema, limit=emb_limit)
        iframe_kodu = (
            f'<iframe src="{embed_src}" width="100%" height="{165 + emb_limit * 56}" '
            f'style="border:0;border-radius:14px;overflow:hidden;" loading="lazy" '
            f'title="AfetRadar TR Canlı Deprem Akışı"></iframe>'
        )

        ev1, ev2 = st.columns([1.25, 1.0])
        with ev1:
            st.markdown("**👁️ Canlı Widget Önizlemesi**")
            components.html(widget_html, height=min(520, 145 + emb_limit * 54), scrolling=True)
        with ev2:
            st.markdown("**📋 Sitenize Yapıştıracağınız `<iframe>` Kodu**")
            st.code(iframe_kodu, language="html")
            st.download_button(
                label="⬇️ Bağımsız HTML Widget Dosyasını İndir",
                data=widget_html.encode("utf-8"),
                file_name=f"afetradar_widget_{emb_il.lower().replace(' ', '_')}.html",
                mime="text/html",
                use_container_width=True,
            )
            st.caption("Kendi API sunucunuzu (`api.py`) Render/Railway'de yayınladığınızda `src` adresini alan adınızla güncelleyebilirsiniz.")
