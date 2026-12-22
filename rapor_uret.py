"""
Proje 1 (V3) - Otomatik Çoklu Afet Durum Bülteni Motoru (PDF & HTML)
Deprem (AFAD + Kandilli + USGS) + 81 İl MeteoUYARI Hava Özeti

Kullanım: .venv/bin/python rapor_uret.py
Çıktılar:
  - outputs/Haftalik_Deprem_Bulteni.pdf (Çok sayfalı kurumsal PDF bülteni)
  - outputs/Haftalik_Deprem_Bulteni.html (Yazdırılabilir/paylaşılabilir HTML bülteni)
"""
import io
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "matplotlib"))
from datetime import datetime
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages

from core.models import gutenberg_richter_b_degeri
from core.weather import fetch_turkiye_hava_durumu


def rapor_olustur(
    csv_path: str = "data/temiz_deprem_verisi.csv",
    pdf_path: str = "outputs/Haftalik_Deprem_Bulteni.pdf",
    html_path: str = "outputs/Haftalik_Deprem_Bulteni.html",
    hava_ekle: bool = True,
):
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"{csv_path} bulunamadı. Önce `proje1_deprem_risk.py` çalıştırılmalıdır."
        )

    df = pd.read_csv(csv_path)
    if df.empty:
        raise ValueError("Raporlanacak deprem verisi boş.")

    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    tarih_damgasi = datetime.now().strftime("%d.%m.%Y %H:%M")

    # Temel KPI'lar
    toplam = len(df)
    max_mag = df["buyukluk"].max()
    kritik_n = int((df["oncelik"] == "Kritik").sum())
    fay_yakin_n = int((df["fay_mesafesi_km"] <= 10.0).sum()) if "fay_mesafesi_km" in df.columns else 0
    en_aktif_il = df["il"].value_counts().index[0]
    en_aktif_il_n = int(df["il"].value_counts().iloc[0])
    b_val, b_err, n_b = gutenberg_richter_b_degeri(df, mc=3.0)
    b_str = f"{b_val:.3f} ± {b_err:.3f} (N={n_b})" if b_val is not None else "Yetersiz Veri"
    n_kume = int(df[df["kume_id"] >= 0]["kume_id"].nunique()) if "kume_id" in df.columns else 0

    # En büyük 10 deprem
    top10_deprem = df.sort_values(["buyukluk", "oncelik_skoru"], ascending=False).head(10)
    # İl özeti
    il_ozet = (
        df.groupby("il")
        .agg(
            Deprem=("buyukluk", "count"),
            Max_M=("buyukluk", "max"),
            Ort_Skor=("oncelik_skoru", "mean"),
            Ort_HEI=("maruziyet_skoru", "mean"),
            Fay_km=("fay_mesafesi_km", "mean"),
        )
        .sort_values("Deprem", ascending=False)
        .head(10)
        .reset_index()
    )

    # 81 İl MeteoUYARI Hava Durumu (isteğe bağlı, hata olursa bülteni bozmaz)
    df_hava = pd.DataFrame()
    if hava_ekle:
        try:
            df_hava = fetch_turkiye_hava_durumu(gun_index=0)
        except Exception as e:
            print(f"Hava durumu bültene eklenemedi (devam ediliyor): {e}")
            df_hava = pd.DataFrame()

    # ---------------- 1. ÇOK SAYFALI KURUMSAL PDF ÜRETİMİ ----------------
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
    with PdfPages(pdf_path) as pdf:
        # SAYFA 1: KAPAK, YÖNETİCİ ÖZETİ & KPI TABLOSU
        fig = plt.figure(figsize=(11.69, 8.27), facecolor="white")  # A4 Yatay
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")

        # Üst Başlık Bandı
        ax.add_patch(plt.Rectangle((0, 0.85), 1, 0.15, color="#0F172A", transform=ax.transAxes))
        ax.text(0.04, 0.93, "TÜRKİYE ÇOKLU AFET (DEPREM & METEOUYARI) DURUM BÜLTENİ",
                fontsize=18.5, weight="bold", color="white", va="center")
        ax.text(0.04, 0.88, f"Kaynaklar: AFAD + Kandilli + EMSC + USGS + Open-Meteo (MeteoUYARI)  |  983 GEM/MTA Fay + TÜİK HEI  |  Rapor Tarihi: {tarih_damgasi}",
                fontsize=10, color="#CBD5E1", va="center")

        # KPI Kutuları
        kpis = [
            ("Toplam Türkiye Depremi", f"{toplam}", "#1E3A8A"),
            ("Maksimum Büyüklük", f"{max_mag:.1f} M", "#B91C1C"),
            ("Kritik Öncelikli", f"{kritik_n}", "#DC2626"),
            ("Faya Yakın (≤10 km)", f"{fay_yakin_n}", "#D97706"),
            ("Aktif DBSCAN Kümesi", f"{n_kume}", "#6A1B9A"),
        ]
        box_w = 0.17
        for idx, (lbl, val, col) in enumerate(kpis):
            x0 = 0.04 + idx * 0.188
            ax.add_patch(plt.Rectangle((x0, 0.69), box_w, 0.12, facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.2))
            ax.text(x0 + box_w / 2, 0.77, val, fontsize=18, weight="bold", color=col, ha="center", va="center")
            ax.text(x0 + box_w / 2, 0.72, lbl, fontsize=8.5, color="#475569", ha="center", va="center")

        # Yönetici Özeti Metni
        gerilim_yorum = "Yüksek tektonik gerilim (b < 1.0)" if (b_val is not None and b_val < 1.0) else "Normal dağılım"
        ozet_metni = (
            f"• En Aktif İl: {en_aktif_il} ({en_aktif_il_n} deprem)  |  "
            f"Gutenberg-Richter b-değeri (Mc=3.0): {b_str} -> {gerilim_yorum}"
        )
        ax.text(0.04, 0.64, ozet_metni, fontsize=10.5, weight="bold", color="#1E293B")

        # Sol Tablo: En Büyük 10 Deprem
        ax.text(0.04, 0.59, "En Yüksek Büyüklüklü İlk 10 Deprem (TAMP / MMI)", fontsize=12, weight="bold", color="#0F172A")
        t1_rows = []
        for _, r in top10_deprem.iterrows():
            t1_rows.append([
                str(r.get("tarih_tr", ""))[:16],
                str(r.get("il", "")),
                f"{r['buyukluk']:.1f} M",
                f"{r.get('tahmini_mmi', 0):.1f}",
                f"{r.get('fay_mesafesi_km', 0):.1f} km",
                str(r.get("oncelik", "")),
                str(r.get("kaynak", "")),
            ])
        tbl1 = ax.table(
            cellText=t1_rows,
            colLabels=["Tarih (TSİ)", "İl", "Büyüklük", "MMI", "Fay Uz.", "Öncelik", "Kaynak"],
            loc="center",
            bbox=[0.04, 0.10, 0.54, 0.47],
        )
        tbl1.auto_set_font_size(False)
        tbl1.set_fontsize(8)
        for (row_i, col_i), cell in tbl1.get_celld().items():
            if row_i == 0:
                cell.set_facecolor("#1E293B")
                cell.set_text_props(color="white", weight="bold")
            elif row_i % 2 == 0:
                cell.set_facecolor("#F8FAFC")

        # Sağ Tablo: En Çok Deprem Olan 10 İl
        ax.text(0.61, 0.59, "İl Bazlı Risk & Maruziyet Özeti (İlk 10)", fontsize=12, weight="bold", color="#0F172A")
        t2_rows = []
        for _, r in il_ozet.iterrows():
            t2_rows.append([
                str(r["il"]),
                str(int(r["Deprem"])),
                f"{r['Max_M']:.1f}",
                f"{r['Ort_Skor']:.1f}",
                f"{r['Ort_HEI']:.1f}",
            ])
        tbl2 = ax.table(
            cellText=t2_rows,
            colLabels=["İl", "Sayı", "Max M", "Risk", "HEI"],
            loc="center",
            bbox=[0.61, 0.10, 0.35, 0.47],
        )
        tbl2.auto_set_font_size(False)
        tbl2.set_fontsize(8.5)
        for (row_i, col_i), cell in tbl2.get_celld().items():
            if row_i == 0:
                cell.set_facecolor("#B91C1C")
                cell.set_text_props(color="white", weight="bold")
            elif row_i % 2 == 0:
                cell.set_facecolor("#FEF2F2")

        ax.text(0.04, 0.04, "Not: HEI (İnsani Maruziyet Endeksi), sismik öncelik skorunun TÜİK il nüfus yoğunluğu ile ağırlıklandırılmasıyla hesaplanır.",
                fontsize=8.5, color="#64748B", style="italic")
        pdf.savefig(fig)
        plt.close(fig)

        # SAYFA 2: 81 İL METEOUYARI HAVA DURUMU ÖZETİ (varsa)
        if not df_hava.empty:
            fig_h = plt.figure(figsize=(11.69, 8.27), facecolor="white")
            ax_h = fig_h.add_axes([0, 0, 1, 1])
            ax_h.axis("off")

            ax_h.add_patch(plt.Rectangle((0, 0.87), 1, 0.13, color="#1E3A8A", transform=ax_h.transAxes))
            ax_h.text(0.04, 0.945, "81 İL AFAD / MGM METEOUYARI HAVA DURUMU ÖZETİ",
                      fontsize=17, weight="bold", color="white", va="center")
            ax_h.text(0.04, 0.895, f"Tarih: {tarih_damgasi[:10]}  |  Eşikler: Yeşil (Normal) · Sarı (Potansiyel) · Turuncu (Tehlikeli) · Kırmızı (Çok Tehlikeli)",
                      fontsize=10, color="#DBEAFE", va="center")

            kirmizi_n = int((df_hava["uyari_oncelik"] == 3).sum())
            turuncu_n = int((df_hava["uyari_oncelik"] == 2).sum())
            sari_n = int((df_hava["uyari_oncelik"] == 1).sum())
            yesil_n = int((df_hava["uyari_oncelik"] == 0).sum())
            h_kpis = [
                ("Kırmızı Uyarı", str(kirmizi_n), "#DC2626"),
                ("Turuncu Uyarı", str(turuncu_n), "#EA580C"),
                ("Sarı Uyarı", str(sari_n), "#CA8A04"),
                ("Yeşil (Normal)", str(yesil_n), "#16A34A"),
            ]
            for idx, (lbl, val, col) in enumerate(h_kpis):
                x0 = 0.04 + idx * 0.235
                ax_h.add_patch(plt.Rectangle((x0, 0.72), 0.21, 0.11, facecolor="#F8FAFC", edgecolor=col, lw=1.6))
                ax_h.text(x0 + 0.105, 0.795, val, fontsize=19, weight="bold", color=col, ha="center", va="center")
                ax_h.text(x0 + 0.105, 0.745, lbl, fontsize=9, color="#334155", ha="center", va="center")

            ax_h.text(0.04, 0.67, "En Yüksek Meteorolojik Riskli İlk 12 İl", fontsize=12, weight="bold", color="#0F172A")
            top_hava = df_hava.sort_values(
                ["uyari_oncelik", "hamle_kmh", "yagis_24s_mm"], ascending=[False, False, False]
            ).head(12)
            th_rows = []
            for _, r in top_hava.iterrows():
                th_rows.append([
                    str(r["il"]),
                    str(r["uyari_kodu"]),
                    str(r["durum"])[:24],
                    f"{r['sicaklik_c']} °C",
                    f"{r['hamle_kmh']} km/s",
                    f"{r['yagis_24s_mm']} mm",
                    str(r["uyari_sebebi"])[:34],
                ])
            tbl_h = ax_h.table(
                cellText=th_rows,
                colLabels=["İl", "Uyarı", "Hava Durumu", "Sıcaklık", "Rüzgar Hamle", "24s Yağış", "Uyarı Nedeni"],
                loc="center",
                bbox=[0.04, 0.08, 0.92, 0.56],
            )
            tbl_h.auto_set_font_size(False)
            tbl_h.set_fontsize(8.5)
            for (row_i, col_i), cell in tbl_h.get_celld().items():
                if row_i == 0:
                    cell.set_facecolor("#1E3A8A")
                    cell.set_text_props(color="white", weight="bold")
                elif row_i % 2 == 0:
                    cell.set_facecolor("#F8FAFC")

            pdf.savefig(fig_h)
            plt.close(fig_h)

        # SONRAKİ SAYFALAR: ÜRETİLMİŞ YÜKSEK ÇÖZÜNÜRLÜKLÜ HARİTA VE ANALİZ GRAFİKLERİ
        gorsel_sayfalari = [
            ("outputs/05_turkiye_statik_risk_haritasi.png", "Türkiye Deprem Risk ve MTA Diri Fay Hatları Haritası"),
            ("outputs/09_dbscan_deprem_kumeleri.png", "DBSCAN Deprem Fırtınası Kümeleri Haritası"),
            ("outputs/08_nufus_maruziyet_ve_b_degeri.png", "İnsani Maruziyet (HEI) ve Gutenberg-Richter b-Değeri Analizi"),
            ("outputs/07_deprem_analiz_panosu.png", "Master Sismik Analiz İnfografik Panosu"),
        ]
        for img_path, baslik in gorsel_sayfalari:
            if os.path.exists(img_path):
                fig_img = plt.figure(figsize=(11.69, 8.27), facecolor="white")
                ax_img = fig_img.add_axes([0.03, 0.04, 0.94, 0.88])
                ax_img.imshow(mpimg.imread(img_path))
                ax_img.axis("off")
                fig_img.suptitle(baslik, fontsize=14, weight="bold", color="#0F172A", y=0.96)
                pdf.savefig(fig_img)
                plt.close(fig_img)

    # ---------------- 2. KURUMSAL HTML BÜLTEN ÜRETİMİ ----------------
    top10_html = top10_deprem[[
        c for c in ["tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi", "tamp_seviye", "en_yakin_fay", "fay_mesafesi_km", "oncelik", "maruziyet_skoru", "kaynak"]
        if c in top10_deprem.columns
    ]].to_html(index=False, classes="data-table", float_format=lambda x: f"{x:.1f}")

    il_html = il_ozet.to_html(index=False, classes="data-table", float_format=lambda x: f"{x:.1f}")

    hava_section_html = ""
    if not df_hava.empty:
        kirmizi_n = int((df_hava["uyari_oncelik"] == 3).sum())
        turuncu_n = int((df_hava["uyari_oncelik"] == 2).sum())
        sari_n = int((df_hava["uyari_oncelik"] == 1).sum())
        yesil_n = int((df_hava["uyari_oncelik"] == 0).sum())
        top_hava_html = df_hava.sort_values(
            ["uyari_oncelik", "hamle_kmh", "yagis_24s_mm"], ascending=[False, False, False]
        ).head(12)[[
            "il", "uyari_kodu", "durum", "sicaklik_c", "hamle_kmh", "yagis_24s_mm", "uyari_sebebi"
        ]].to_html(index=False, classes="data-table", float_format=lambda x: f"{x:.1f}")
        hava_section_html = f"""
  <h2>🌦️ 81 İl AFAD / MGM MeteoUYARI Hava Durumu Özeti</h2>
  <div class="info-box" style="background:#EFF6FF; border-color:#BFDBFE;">
    <b>Uyarı Dağılımı:</b> 🔴 Kırmızı: <b>{kirmizi_n}</b> | 🟠 Turuncu: <b>{turuncu_n}</b> | 🟡 Sarı: <b>{sari_n}</b> | 🟢 Yeşil: <b>{yesil_n}</b>
  </div>
  {top_hava_html}
"""

    html_content = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>Türkiye Çoklu Afet Risk Bülteni - {tarih_damgasi}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; margin: 0; padding: 30px; background: #F8FAFC; color: #0F172A; }}
  .container {{ max-width: 1100px; margin: auto; background: white; padding: 32px; border-radius: 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.06); }}
  .header {{ background: #0F172A; color: white; padding: 24px; border-radius: 10px; margin-bottom: 24px; }}
  .header h1 {{ margin: 0 0 6px 0; font-size: 24px; }}
  .header p {{ margin: 0; color: #CBD5E1; font-size: 13px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 24px; }}
  .kpi {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px; text-align: center; }}
  .kpi .val {{ font-size: 24px; font-weight: 700; color: #B91C1C; }}
  .kpi .lbl {{ font-size: 12px; color: #475569; margin-top: 4px; }}
  h2 {{ border-left: 4px solid #B91C1C; padding-left: 10px; margin-top: 28px; font-size: 18px; }}
  .data-table {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 10px; }}
  .data-table th {{ background: #1E293B; color: white; padding: 8px 10px; text-align: left; }}
  .data-table td {{ padding: 7px 10px; border-bottom: 1px solid #E2E8F0; }}
  .data-table tr:nth-child(even) {{ background: #F8FAFC; }}
  .info-box {{ background: #FEF2F2; border: 1px solid #FECACA; padding: 12px 16px; border-radius: 8px; font-size: 14px; margin-bottom: 12px; }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>🌋 Türkiye Çoklu Afet (Deprem & MeteoUYARI) Durum Bülteni</h1>
    <p>Kaynaklar: AFAD + Kandilli Rasathanesi + USGS + Open-Meteo (MeteoUYARI) | MTA Diri Faylar & TÜİK HEI | Tarih: {tarih_damgasi}</p>
  </div>
  <div class="kpi-grid">
    <div class="kpi"><div class="val">{toplam}</div><div class="lbl">Toplam Deprem</div></div>
    <div class="kpi"><div class="val">{max_mag:.1f} M</div><div class="lbl">Maks. Büyüklük</div></div>
    <div class="kpi"><div class="val">{kritik_n}</div><div class="lbl">Kritik Öncelikli</div></div>
    <div class="kpi"><div class="val">{fay_yakin_n}</div><div class="lbl">Faya Yakın (≤10 km)</div></div>
    <div class="kpi"><div class="val">{n_kume}</div><div class="lbl">DBSCAN Kümesi</div></div>
  </div>
  <div class="info-box">
    <b>Sismolojik Özet:</b> En aktif il <b>{en_aktif_il}</b> ({en_aktif_il_n} deprem).
    Gutenberg-Richter (Mc=3.0) değeri: <b>{b_str}</b>.
  </div>
  <h2>🚨 En Büyük 10 Deprem</h2>
  {top10_html}
  <h2>📍 İl Bazlı Risk ve İnsani Maruziyet Özeti (İlk 10)</h2>
  {il_html}
  {hava_section_html}
</div>
</body>
</html>"""

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"PDF bülteni oluşturuldu: {pdf_path}")
    print(f"HTML bülteni oluşturuldu: {html_path}")
    return pdf_path, html_path


def il_ozel_pdf_uret(
    il_adi: str,
    df_ham: pd.DataFrame,
    fay_km: float = 0.0,
    fay_ad: str = "-",
    hava_row: dict | None = None,
    aqi_row: dict | None = None,
) -> bytes:
    """Seçili tek bir il için kurumsal 1 sayfalık A4 Yatay Çoklu Afet Risk Karnesi PDF'i (bytes) üretir."""
    tarih_damgasi = datetime.now().strftime("%d.%m.%Y %H:%M")
    df_il = df_ham[df_ham["il"] == il_adi].copy() if (df_ham is not None and not df_ham.empty) else pd.DataFrame()
    toplam = len(df_il)
    max_m = float(df_il["buyukluk"].max()) if toplam > 0 else 0.0
    kritik = int((df_il["oncelik"] == "Kritik").sum()) if (toplam > 0 and "oncelik" in df_il.columns) else 0

    hava_etiket = f"{hava_row.get('uyari_kodu', 'Yeşil')} ({hava_row.get('sicaklik_c', '-')}°C)" if hava_row else "Veri Yok"
    aqi_etiket = f"AQI {float(aqi_row.get('aqi', 0)):.0f} ({aqi_row.get('seviye', '-')})" if aqi_row else "Veri Yok"

    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(11.69, 8.27), facecolor="white")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")

        ax.add_patch(plt.Rectangle((0, 0.85), 1, 0.15, color="#0F172A", transform=ax.transAxes))
        ax.text(0.04, 0.935, f"{il_adi.upper()} — İL ÖZEL ÇOKLU AFET RİSK KARNESİ",
                fontsize=20, weight="bold", color="white", va="center")
        ax.text(0.04, 0.885, f"AFAD + Kandilli + USGS + GEM/MTA Diri Fay + Open-Meteo MeteoUYARI & AQI  |  Rapor: {tarih_damgasi}",
                fontsize=10, color="#CBD5E1", va="center")

        kpis = [
            ("Kayıtlı Deprem", f"{toplam}", "#1E3A8A"),
            ("Maks. Büyüklük", f"{max_m:.1f} M" if toplam > 0 else "-", "#B91C1C"),
            ("Kritik (S2-S4)", f"{kritik}", "#DC2626"),
            ("En Yakın Diri Fay", f"{fay_km:.1f} km", "#D97706"),
            ("Hava & AQI", f"{hava_etiket}", "#0F766E"),
        ]
        box_w = 0.172
        for idx, (lbl, val, col) in enumerate(kpis):
            x0 = 0.04 + idx * 0.188
            ax.add_patch(plt.Rectangle((x0, 0.69), box_w, 0.12, facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.2))
            ax.text(x0 + box_w / 2, 0.77, val, fontsize=14.5 if idx == 4 else 17, weight="bold", color=col, ha="center", va="center")
            ax.text(x0 + box_w / 2, 0.72, lbl, fontsize=8.5, color="#475569", ha="center", va="center")

        ozet_satir = f"En Yakın Fay Hattı: {fay_ad} ({fay_km:.1f} km)   |   Hava Kirliliği: {aqi_etiket}"
        if hava_row:
            ozet_satir += f"   |   Rüzgar Hamlesi: {hava_row.get('hamle_kmh', '-')} km/s   |   24s Yağış: {hava_row.get('yagis_24s_mm', '-')} mm"
        ax.text(0.04, 0.64, ozet_satir, fontsize=10, weight="bold", color="#1E293B")

        ax.text(0.04, 0.59, f"{il_adi} — En Önemli / Güncel Deprem Kayıtları (İlk 12)", fontsize=12, weight="bold", color="#0F172A")
        if not df_il.empty:
            top_il = df_il.sort_values(["buyukluk", "tarih_tr"], ascending=False).head(12)
            rows = []
            for _, r in top_il.iterrows():
                rows.append([
                    str(r.get("tarih_tr", ""))[:16],
                    str(r.get("yer", ""))[:32],
                    f"{float(r['buyukluk']):.1f} M",
                    f"{float(r.get('derinlik', 0)):.1f} km",
                    f"{float(r.get('fay_mesafesi_km', 0)):.1f} km",
                    str(r.get("oncelik", "-")),
                    str(r.get("kaynak", "-")),
                ])
            tbl = ax.table(
                cellText=rows,
                colLabels=["Tarih (TSİ)", "Yer", "Büyüklük", "Derinlik", "Fay Uz.", "Öncelik", "Kaynak"],
                loc="center",
                bbox=[0.04, 0.11, 0.92, 0.45],
            )
            tbl.auto_set_font_size(False)
            tbl.set_fontsize(8.5)
            for (ri, ci), cell in tbl.get_celld().items():
                if ri == 0:
                    cell.set_facecolor("#1E293B")
                    cell.set_text_props(color="white", weight="bold")
                elif ri % 2 == 0:
                    cell.set_facecolor("#F8FAFC")
        else:
            ax.text(0.04, 0.45, f"{il_adi} ilinde mevcut katalog penceresinde kayıtlı deprem bulunmamaktadır.", fontsize=11, color="#475569")

        ax.text(
            0.04, 0.04,
            "Not: Bu karne bilgilendirme amaçlıdır. Acil durumlarda AFAD, MGM ve Valilik resmi duyuruları esas alınmalıdır.",
            fontsize=8.5, color="#64748B", style="italic",
        )
        pdf.savefig(fig)
        plt.close(fig)

    buf.seek(0)
    return buf.getvalue()


if __name__ == "__main__":
    rapor_olustur()
