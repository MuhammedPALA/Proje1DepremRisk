"""
Proje 1 (AFAD Kurumsal Faz 6) - Kurumsal Tanıtım & Pilot Başvuru Dosyası PDF Üretici
AFAD, İl AFAD Müdürlükleri, Büyükşehir AKOM ve TÜBİTAK 1001-UDAP sunumları için
2 sayfalık A4 Yatay kurumsal yönetici dosyası üretir.
"""
import io
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "matplotlib"))
from datetime import datetime
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from backtest_dogrulama import backtest_calistir


def kurumsal_tanitim_pdf_uret(pdf_path: str | None = "outputs/AFAD_Kurumsal_Tanitim_Dosyasi.pdf") -> bytes:
    bt = backtest_calistir()
    tarih = datetime.now().strftime("%d.%m.%Y")
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        # SAYFA 1: YÖNETİCİ ÖZETİ, MİMARİ VE KURUMSAL UYUM MATRİSİ
        fig1 = plt.figure(figsize=(11.69, 8.27), facecolor="white")
        ax1 = fig1.add_axes([0, 0, 1, 1])
        ax1.axis("off")

        ax1.add_patch(plt.Rectangle((0, 0.84), 1, 0.16, color="#0F172A", transform=ax1.transAxes))
        ax1.text(0.04, 0.94, "TÜRKİYE ÇOKLU AFET VE SİSMİK KARAR DESTEK PLATFORMU",
                 fontsize=19, weight="bold", color="white", va="center")
        ax1.text(0.04, 0.885, f"AFAD · İl AFAD · Büyükşehir AKOM · TÜBİTAK 1001-UDAP Kurumsal Tanıtım & Pilot Dosyası  |  {tarih}",
                 fontsize=10, color="#CBD5E1", va="center")

        kpis = [
            ("4 Kurum Konsensüs", "AFAD·KOERI·EMSC·USGS", "#1E3A8A"),
            ("Log10 PGA RMSE", f"{bt['log10_pga_rmse']} (10 TADAS)", "#0F766E"),
            ("TAMP İsabeti", bt["tamp_isabet_str"], "#16A34A"),
            ("CBDDO SAST", "0 Orta/Yüksek Bulgu", "#B91C1C"),
        ]
        for i, (lbl, val, col) in enumerate(kpis):
            x0 = 0.04 + i * 0.235
            ax1.add_patch(plt.Rectangle((x0, 0.70), 0.215, 0.11, facecolor="#F8FAFC", edgecolor=col, lw=1.6))
            ax1.text(x0 + 0.107, 0.77, val, fontsize=11.5 if i == 0 else 13.5, weight="bold", color=col, ha="center", va="center")
            ax1.text(x0 + 0.107, 0.725, lbl, fontsize=8.5, color="#334155", ha="center", va="center")

        ax1.text(0.04, 0.65, "1. Stratejik Konumlandırma (AYDES & AFAD-RED Tamamlayıcısı)", fontsize=12, weight="bold", color="#0F172A")
        ozet = (
            "• 4 Kurumlu Çapraz Doğrulama: AFAD, Kandilli, EMSC ve USGS verilerinin anlık tekilleştirme ve ΔM kalite denetimi.\n"
            "• İleri Sismolojik Modeller: Homojen b-değeri (12ay/7g), DBSCAN deprem fırtınası, Omori-Utsu ve Reasenberg-Jones (24s/7g/30g) artçı olasılığı.\n"
            "• Mühendislik & TAMP: Akkar–Kale (2014/2015) Türkiye GMPE + TBDY-2018 Zemin Sınıfları (ZA–ZE) + TAMP 23 Afet Çalışma Grubu matrisi.\n"
            "• Çoklu Afet: 7 Günlük 81 İl MeteoUYARI + Avrupa AQI Hava Kirliliği & 14 Günlük Trend + Acil Altyapı (Hastane/İtfaiye/Toplanma)."
        )
        ax1.text(0.04, 0.51, ozet, fontsize=9.5, color="#1E293B", va="bottom", linespacing=1.55)

        ax1.text(0.04, 0.455, "2. Kamu Standartları & CBDDO 2019/12 Siber Güvenlik Uyum Matrisi", fontsize=12, weight="bold", color="#0F172A")
        uyum_rows = [
            ["TBDY-2018", "ZA, ZB, ZC, ZD, ZE yerel zemin sınıfları, Vs30 ve Fs büyütme (core/gmpe.py)", "HAZIR"],
            ["TAMP (23 Grup)", "S1–S4 müdahale seviyeleri + 23 Çalışma Grubu & Ana Çözüm Ortağı matrisi (core/tamp.py)", "HAZIR"],
            ["OASIS CAP v1.2", "GET /api/uyarilar.cap.xml — Uluslararası & AFAD uyumlu XML acil uyarı akışı", "HAZIR"],
            ["OGC API & TUCBS", "GET /api/ogc/collections/depremler/items & faylar/items (QGIS/ArcGIS/AYDES)", "HAZIR"],
            ["CBDDO 2019/12", "GitHub Actions Bandit SAST (0 bulgu), pip-audit CVE, 16/16 birim testi", "HAZIR"],
            ["SIEM & RBAC", "SHA-256 hash-zincirli JSON Lines denetim logu + 4 rollü opsiyonel RBAC", "HAZIR"],
            ["On-Prem / PostGIS", "docker-compose.enterprise.yml + PostgreSQL/PostGIS 16 (Türkiye içi sunucu)", "HAZIR"],
        ]
        tbl1 = ax1.table(
            cellText=uyum_rows,
            colLabels=["Standart / Mevzuat", "Teknik Karşılık & Modül", "Durum"],
            loc="center",
            bbox=[0.04, 0.08, 0.92, 0.35],
        )
        tbl1.auto_set_font_size(False)
        tbl1.set_fontsize(8.5)
        for (ri, ci), cell in tbl1.get_celld().items():
            if ri == 0:
                cell.set_facecolor("#1E293B")
                cell.set_text_props(color="white", weight="bold")
            elif ri % 2 == 0:
                cell.set_facecolor("#F8FAFC")
            if ci == 2 and ri > 0:
                cell.set_text_props(color="#15803D", weight="bold")

        ax1.text(0.04, 0.03, "Canlı Demo: https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app  |  GitHub: github.com/MuhammedPALA/Proje1DepremRisk",
                 fontsize=8.5, color="#475569")
        pdf.savefig(fig1)
        plt.close(fig1)

        # SAYFA 2: 2020-2023 DOĞRULAMA, 12 HAFTALIK PİLOT PLANI & UDAP ÖZETİ
        fig2 = plt.figure(figsize=(11.69, 8.27), facecolor="white")
        ax2 = fig2.add_axes([0, 0, 1, 1])
        ax2.axis("off")

        ax2.add_patch(plt.Rectangle((0, 0.88), 1, 0.12, color="#1E3A8A", transform=ax2.transAxes))
        ax2.text(0.04, 0.94, "BİLİMSEL DOĞRULAMA (BACKTESTING), 12 HAFTALIK PİLOT PLANI & UDAP ÖZETİ",
                 fontsize=15.5, weight="bold", color="white", va="center")

        ax2.text(0.04, 0.83, "3. 2020–2023 Gerçek Depremler Üzerinde AFAD-TADAS Doğrulama Özeti", fontsize=11.5, weight="bold", color="#0F172A")
        olay_rows = [
            [r["Deprem Olayı"], str(r["Gerçekleşen 7G Artçı (M≥4)"]), str(r["Model Beklenen (7G M≥4)"]), r["Model 7G M≥4 Olasılık (%)"], r["Gerçek TAMP"], r["Model TAMP"]]
            for _, r in bt["olay_df"].iterrows()
        ]
        tbl2 = ax2.table(
            cellText=olay_rows,
            colLabels=["Deprem Olayı", "Gözl. 7G Artçı (M≥4)", "Model 7G Beklenen", "7G M≥4 Olasılık", "Gerçek TAMP", "Model TAMP"],
            loc="center",
            bbox=[0.04, 0.64, 0.92, 0.16],
        )
        tbl2.auto_set_font_size(False)
        tbl2.set_fontsize(8.5)
        for (ri, ci), cell in tbl2.get_celld().items():
            if ri == 0:
                cell.set_facecolor("#B91C1C")
                cell.set_text_props(color="white", weight="bold")
            elif ri % 2 == 0:
                cell.set_facecolor("#FEF2F2")

        ax2.text(0.04, 0.585, "4. 12 Haftalık İl AFAD / Büyükşehir AKOM Ücretsiz Pilot Kurulum Takvimi", fontsize=11.5, weight="bold", color="#0F172A")
        pilot_rows = [
            ["Hafta 1–2", "Kurum İçi Kurulum", "PostGIS + API + Web Docker kurulumu, SIEM log bağlantısı, RBAC rollerinin tanımlanması"],
            ["Hafta 3–6", "CBS & İRAP Entegrasyonu", "OGC API katmanlarının QGIS/ArcGIS/AYDES'e bağlanması, yerel toplanma alanlarının eklenmesi"],
            ["Hafta 7–10", "Paralel Operasyonel Test", "4 kurum konsensüsü, CAP v1.2 XML ve 81 İl PDF karne çıktılarının nöbetçi operatörlerce testi"],
            ["Hafta 11–12", "Değerlendirme & Karar", "Performans/doğruluk raporu, kalıcı devreye alma veya TÜBİTAK 1001–UDAP genişletme başvurusu"],
        ]
        tbl3 = ax2.table(
            cellText=pilot_rows,
            colLabels=["Dönem", "Aşama", "Teslimat ve Hedefler"],
            loc="center",
            bbox=[0.04, 0.34, 0.92, 0.22],
        )
        tbl3.auto_set_font_size(False)
        tbl3.set_fontsize(8.5)
        for (ri, ci), cell in tbl3.get_celld().items():
            if ri == 0:
                cell.set_facecolor("#0F172A")
                cell.set_text_props(color="white", weight="bold")
            elif ri % 2 == 0:
                cell.set_facecolor("#F8FAFC")

        ax2.text(0.04, 0.28, "5. TÜBİTAK 1001 – AFAD UDAP Ortak Çağrısı Özet Çerçevesi", fontsize=11.5, weight="bold", color="#0F172A")
        udap_txt = (
            "• Başlık: Çoklu Kurum Sismik Konsensüs, TBDY-2018 Zemin Büyütme ve Artçı Olasılık Modellerini Birleştiren Açık Kaynaklı TUCBS/CAP Karar Destek Platformu\n"
            "• Özgün Değer: 4 kurumlu canlı konsensüs + Akkar-Kale/TBDY-2018 + Reasenberg-Jones + 2020–2023 TADAS doğrulamalı (RMSE=0.135) ilk açık kaynaklı Türkiye çekirdeği.\n"
            "• Yaygın Etki: 81 İl AFAD Müdürlüğü, belediyeler ve üniversiteler tarafından lisans maliyeti olmaksızın doğrudan kurulup geliştirilebilir."
        )
        ax2.text(0.04, 0.13, udap_txt, fontsize=9, color="#1E293B", va="bottom", linespacing=1.6)
        ax2.text(0.04, 0.04, "İletişim & Kaynak Kod: https://github.com/MuhammedPALA/Proje1DepremRisk  |  Lisans & İş Birliği: Açık Kaynak / Kamu Pilotuna Hazır",
                 fontsize=8.5, color="#64748B", style="italic")
        pdf.savefig(fig2)
        plt.close(fig2)

    pdf_bytes = buf.getvalue()
    if pdf_path:
        os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
    return pdf_bytes


if __name__ == "__main__":
    kurumsal_tanitim_pdf_uret()
    print("Kurumsal Tanıtım PDF oluşturuldu: outputs/AFAD_Kurumsal_Tanitim_Dosyasi.pdf")
