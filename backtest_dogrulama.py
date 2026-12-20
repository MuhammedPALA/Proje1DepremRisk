"""
Proje 1 (AFAD Kurumsal Faz 5) - Tarihsel Deprem Doğrulama (Backtesting) Motoru
Referans Olaylar (AFAD-TADAS Resmî İvmeölçer Kayıtları & Gerçekleşen Artçı İstatistikleri):
  1. 6 Şubat 2023 Pazarcık / Kahramanmaraş (Mw 7.7) — TAMP S4
  2. 30 Ekim 2020 Sisam / İzmir (Mw 6.6) — Bayraklı (ZE Alüvyon) vs Bornova (ZB Kaya)
  3. 24 Ocak 2020 Sivrice / Elazığ (Mw 6.8) — TAMP S3

Çıktı:
  - Sayısal Doğrulama Metrikleri (Log10 PGA RMSE, MMI MAE, Zemin Büyütme Oranı, TAMP İsabeti)
  - Kurumsal PDF Teknik Raporu: outputs/AFAD_Bilimsel_Dogrulama_Raporu.pdf
"""
import io
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "matplotlib"))
import math
from datetime import datetime
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from core.gmpe import akkar_kale_pga_pgv
from core.models import reasenberg_jones_artci_olasiligi
from core.tamp import senaryodan_tamp_seviyesi


# AFAD-TADAS literatür/resmî rapor referans ivme istasyonu kayıtları (PGA [g] ve gözlemlenen MMI)
REFERANS_ISTASYONLAR = [
    # 6 Şubat 2023 Pazarcık / Kahramanmaraş (Mw 7.7, h=8.6 km)
    {"olay": "2023 Kahramanmaraş (Mw 7.7)", "mw": 7.7, "derinlik": 8.6, "istasyon": "4614 Pazarcık", "r_km": 10.0, "zemin": "ZC", "gozlenen_pga": 1.15, "gozlenen_mmi": 9.0, "gercek_tamp": "S4"},
    {"olay": "2023 Kahramanmaraş (Mw 7.7)", "mw": 7.7, "derinlik": 8.6, "istasyon": "3126 Antakya", "r_km": 22.0, "zemin": "ZD", "gozlenen_pga": 0.92, "gozlenen_mmi": 8.8, "gercek_tamp": "S4"},
    {"olay": "2023 Kahramanmaraş (Mw 7.7)", "mw": 7.7, "derinlik": 8.6, "istasyon": "2708 Gaziantep", "r_km": 38.0, "zemin": "ZC", "gozlenen_pga": 0.24, "gozlenen_mmi": 7.3, "gercek_tamp": "S4"},
    {"olay": "2023 Kahramanmaraş (Mw 7.7)", "mw": 7.7, "derinlik": 8.6, "istasyon": "0122 Adana", "r_km": 115.0, "zemin": "ZD", "gozlenen_pga": 0.14, "gozlenen_mmi": 6.2, "gercek_tamp": "S4"},

    # 30 Ekim 2020 Sisam / İzmir (Mw 6.6, h=14.9 km) — Zemin büyütme kanıtı (ZE vs ZB)
    {"olay": "2020 Sisam / İzmir (Mw 6.6)", "mw": 6.6, "derinlik": 14.9, "istasyon": "0905 Kuşadası", "r_km": 32.0, "zemin": "ZC", "gozlenen_pga": 0.18, "gozlenen_mmi": 6.6, "gercek_tamp": "S3"},
    {"olay": "2020 Sisam / İzmir (Mw 6.6)", "mw": 6.6, "derinlik": 14.9, "istasyon": "3513 Bayraklı (Alüvyon)", "r_km": 68.0, "zemin": "ZE", "gozlenen_pga": 0.11, "gozlenen_mmi": 6.4, "gercek_tamp": "S3"},
    {"olay": "2020 Sisam / İzmir (Mw 6.6)", "mw": 6.6, "derinlik": 14.9, "istasyon": "3514 Bornova (Kaya)", "r_km": 70.0, "zemin": "ZB", "gozlenen_pga": 0.045, "gozlenen_mmi": 4.9, "gercek_tamp": "S3"},

    # 24 Ocak 2020 Sivrice / Elazığ (Mw 6.8, h=8.1 km)
    {"olay": "2020 Sivrice / Elazığ (Mw 6.8)", "mw": 6.8, "derinlik": 8.1, "istasyon": "2308 Sivrice", "r_km": 23.0, "zemin": "ZC", "gozlenen_pga": 0.29, "gozlenen_mmi": 7.4, "gercek_tamp": "S3"},
    {"olay": "2020 Sivrice / Elazığ (Mw 6.8)", "mw": 6.8, "derinlik": 8.1, "istasyon": "4404 Pütürge", "r_km": 26.0, "zemin": "ZB", "gozlenen_pga": 0.24, "gozlenen_mmi": 7.0, "gercek_tamp": "S3"},
    {"olay": "2020 Sivrice / Elazığ (Mw 6.8)", "mw": 6.8, "derinlik": 8.1, "istasyon": "2301 Elazığ Merkez", "r_km": 42.0, "zemin": "ZD", "gozlenen_pga": 0.15, "gozlenen_mmi": 6.5, "gercek_tamp": "S3"},
]

REFERANS_ARTCI_OLAYLAR = [
    {"olay": "2023 Kahramanmaraş (Mw 7.7)", "mw": 7.7, "gercek_7g_m4": 195, "gercek_tamp": "S4"},
    {"olay": "2020 Sivrice / Elazığ (Mw 6.8)", "mw": 6.8, "gercek_7g_m4": 42, "gercek_tamp": "S3"},
    {"olay": "2020 Sisam / İzmir (Mw 6.6)", "mw": 6.6, "gercek_7g_m4": 38, "gercek_tamp": "S3"},
]


def backtest_calistir() -> dict:
    """Akkar-Kale GMPE, TBDY-2018 Zemin Büyütme, TAMP Seviye ve Reasenberg-Jones doğrulamasını çalıştırır."""
    ist_rows = []
    log_pga_hatalar = []
    mmi_hatalar = []

    for ref in REFERANS_ISTASYONLAR:
        pred = akkar_kale_pga_pgv(
            mw=ref["mw"],
            r_epi_km=ref["r_km"],
            derinlik_km=ref["derinlik"],
            zemin_sinifi=ref["zemin"],
        )
        log_err = math.log10(max(0.001, pred["pga_g"])) - math.log10(max(0.001, ref["gozlenen_pga"]))
        mmi_err = pred["mmi"] - ref["gozlenen_mmi"]
        log_pga_hatalar.append(log_err ** 2)
        mmi_hatalar.append(abs(mmi_err))
        ist_rows.append({
            "Olay": ref["olay"],
            "İstasyon (TADAS)": ref["istasyon"],
            "Mesafe (km)": ref["r_km"],
            "Zemin": ref["zemin"],
            "Gözlenen PGA (g)": ref["gozlenen_pga"],
            "Model PGA (g)": pred["pga_g"],
            "Gözlenen MMI": ref["gozlenen_mmi"],
            "Model MMI": pred["mmi"],
            "MMI Sapma": round(mmi_err, 2),
        })

    df_ist = pd.DataFrame(ist_rows)
    log10_pga_rmse = round(float(math.sqrt(np.mean(log_pga_hatalar))), 3)
    mmi_mae = round(float(np.mean(mmi_hatalar)), 2)

    # İzmir Bayraklı (ZE) vs Bornova (ZB) zemin büyütme oranı
    bayrakli = df_ist[df_ist["İstasyon (TADAS)"].str.contains("Bayraklı")].iloc[0]
    bornova = df_ist[df_ist["İstasyon (TADAS)"].str.contains("Bornova")].iloc[0]
    gozlenen_buyutme = round(float(bayrakli["Gözlenen PGA (g)"] / bornova["Gözlenen PGA (g)"]), 2)
    model_buyutme = round(float(bayrakli["Model PGA (g)"] / bornova["Model PGA (g)"]), 2)

    # Reasenberg-Jones 7 günlük M>=4.0 artçı ve TAMP seviye isabeti
    olay_rows = []
    tamp_isabet = 0
    for ev in REFERANS_ARTCI_OLAYLAR:
        rj = reasenberg_jones_artci_olasiligi(m_ana=ev["mw"], b_degeri=1.0)
        m4_row = rj[rj["m_val"] == 4.0].iloc[0]
        max_mmi_ev = float(df_ist[df_ist["Olay"] == ev["olay"]]["Model MMI"].max())
        pred_tamp = senaryodan_tamp_seviyesi(ev["mw"], max_mmi_ev)
        eslesti = pred_tamp == ev["gercek_tamp"]
        if eslesti:
            tamp_isabet += 1
        olay_rows.append({
            "Deprem Olayı": ev["olay"],
            "Gerçekleşen 7G Artçı (M≥4)": ev["gercek_7g_m4"],
            "Model Beklenen (7G M≥4)": round(float(m4_row["7 Gün Beklenen Sayı"]), 1),
            "Model 7G M≥4 Olasılık (%)": f"%{m4_row['7 Gün Olasılık (%)']}",
            "Gerçek TAMP": ev["gercek_tamp"],
            "Model TAMP": pred_tamp,
            "İsabet": "✅ Doğru" if eslesti else "⚠️ Farklı",
        })
    df_olay = pd.DataFrame(olay_rows)

    return {
        "istasyon_df": df_ist,
        "olay_df": df_olay,
        "log10_pga_rmse": log10_pga_rmse,
        "mmi_mae": mmi_mae,
        "izmir_gozlenen_buyutme": gozlenen_buyutme,
        "izmir_model_buyutme": model_buyutme,
        "tamp_isabet_str": f"{tamp_isabet}/{len(REFERANS_ARTCI_OLAYLAR)} (%{int(100 * tamp_isabet / len(REFERANS_ARTCI_OLAYLAR))})",
    }


def backtest_pdf_uret(pdf_path: str | None = "outputs/AFAD_Bilimsel_Dogrulama_Raporu.pdf") -> bytes:
    """AFAD / TÜBİTAK UDAP sunumuna hazır 1 sayfalık A4 Yatay Bilimsel Doğrulama Raporu (PDF bytes) üretir."""
    res = backtest_calistir()
    df_ist = res["istasyon_df"]
    df_olay = res["olay_df"]
    tarih = datetime.now().strftime("%d.%m.%Y %H:%M")

    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(11.69, 8.27), facecolor="white")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")

        ax.add_patch(plt.Rectangle((0, 0.86), 1, 0.14, color="#0F172A", transform=ax.transAxes))
        ax.text(0.04, 0.945, "AFAD-TADAS GERİYE DÖNÜK BİLİMSEL DOĞRULAMA (BACKTESTING) RAPORU",
                fontsize=16.5, weight="bold", color="white", va="center")
        ax.text(0.04, 0.895, f"2023 Kahramanmaraş (Mw 7.7) · 2020 İzmir (Mw 6.6) · 2020 Elazığ (Mw 6.8)  |  Tarih: {tarih}",
                fontsize=10, color="#CBD5E1", va="center")

        kpis = [
            ("Log10 PGA RMSE", f"{res['log10_pga_rmse']}", "#1E3A8A"),
            ("MMI Ort. Hata (MAE)", f"{res['mmi_mae']} MMI", "#0F766E"),
            ("İzmir Zemin Büyütme", f"{res['izmir_model_buyutme']}x (Gerçek: {res['izmir_gozlenen_buyutme']}x)", "#D97706"),
            ("TAMP Seviye İsabeti", res["tamp_isabet_str"], "#16A34A"),
        ]
        for idx, (lbl, val, col) in enumerate(kpis):
            x0 = 0.04 + idx * 0.235
            ax.add_patch(plt.Rectangle((x0, 0.72), 0.215, 0.11, facecolor="#F8FAFC", edgecolor=col, lw=1.5))
            ax.text(x0 + 0.107, 0.79, val, fontsize=13.5 if idx == 2 else 16, weight="bold", color=col, ha="center", va="center")
            ax.text(x0 + 0.107, 0.742, lbl, fontsize=8.5, color="#334155", ha="center", va="center")

        ax.text(0.04, 0.675, "1. AFAD-TADAS İvme İstasyonları — Gözlenen vs Akkar–Kale + TBDY-2018 Model Tahmini", fontsize=11, weight="bold", color="#0F172A")
        t1_rows = [
            [r["Olay"][:24], r["İstasyon (TADAS)"], f"{r['Mesafe (km)']:.0f}", r["Zemin"], f"{r['Gözlenen PGA (g)']:.3f}", f"{r['Model PGA (g)']:.3f}", f"{r['Gözlenen MMI']:.1f}", f"{r['Model MMI']:.1f}"]
            for _, r in df_ist.iterrows()
        ]
        tbl1 = ax.table(
            cellText=t1_rows,
            colLabels=["Olay", "İstasyon", "R (km)", "Zemin", "Gözl. PGA", "Model PGA", "Gözl. MMI", "Model MMI"],
            loc="center",
            bbox=[0.04, 0.29, 0.92, 0.36],
        )
        tbl1.auto_set_font_size(False)
        tbl1.set_fontsize(8)
        for (ri, ci), cell in tbl1.get_celld().items():
            if ri == 0:
                cell.set_facecolor("#1E293B")
                cell.set_text_props(color="white", weight="bold")
            elif ri % 2 == 0:
                cell.set_facecolor("#F8FAFC")

        ax.text(0.04, 0.24, "2. Reasenberg-Jones 7 Günlük Artçı Tahmini & TAMP Müdahale Seviyesi Doğrulaması", fontsize=11, weight="bold", color="#0F172A")
        t2_rows = [
            [r["Deprem Olayı"], str(r["Gerçekleşen 7G Artçı (M≥4)"]), str(r["Model Beklenen (7G M≥4)"]), r["Model 7G M≥4 Olasılık (%)"], r["Gerçek TAMP"], r["Model TAMP"]]
            for _, r in df_olay.iterrows()
        ]
        tbl2 = ax.table(
            cellText=t2_rows,
            colLabels=["Deprem Olayı", "Gözl. 7G Artçı (M≥4)", "Model 7G Beklenen", "7G M≥4 Olasılık", "Gerçek TAMP", "Model TAMP"],
            loc="center",
            bbox=[0.04, 0.08, 0.92, 0.14],
        )
        tbl2.auto_set_font_size(False)
        tbl2.set_fontsize(8.5)
        for (ri, ci), cell in tbl2.get_celld().items():
            if ri == 0:
                cell.set_facecolor("#B91C1C")
                cell.set_text_props(color="white", weight="bold")
            elif ri % 2 == 0:
                cell.set_facecolor("#FEF2F2")

        ax.text(0.04, 0.03, "Yöntem: Akkar & Kale (2014/2015) GMPE + TBDY-2018 ZA-ZE Zemin Büyütmesi + Worden (2012) MMI + Reasenberg & Jones (1989).",
                fontsize=8, color="#64748B", style="italic")
        pdf.savefig(fig)
        plt.close(fig)

    pdf_bytes = buf.getvalue()
    if pdf_path:
        os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
    return pdf_bytes


if __name__ == "__main__":
    sonuc = backtest_calistir()
    print(f"Log10 PGA RMSE: {sonuc['log10_pga_rmse']} | MMI MAE: {sonuc['mmi_mae']} | TAMP: {sonuc['tamp_isabet_str']}")
    print(f"Izmir Bayrakli(ZE)/Bornova(ZB) -> Gozlenen: {sonuc['izmir_gozlenen_buyutme']}x | Model: {sonuc['izmir_model_buyutme']}x")
    backtest_pdf_uret()
    print("PDF kaydedildi: outputs/AFAD_Bilimsel_Dogrulama_Raporu.pdf")
