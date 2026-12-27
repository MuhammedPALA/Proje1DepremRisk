"""
Proje 1 - Viral Paylaşım Kartı Üretici (WhatsApp / Instagram Story / X — 1080x1350 PNG)
Harici ek kütüphane gerektirmez; Matplotlib Agg motoru ile koyu lacivert Komuta Merkezi
temasında yüksek çözünürlüklü, paylaşılabilir Konum Risk Karnesi kartı üretir.
"""
import io
import os
import tempfile
from datetime import datetime, timezone

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "matplotlib"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

CANLI_PANEL_URL = "https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app"


def _emoji_temizle(metin: str) -> str:
    """Matplotlib DejaVu Sans'ta olmayan renkli emoji gliflerini temizler."""
    return "".join(ch for ch in str(metin or "") if ord(ch) < 0x1F000).strip()


def _risk_renk(derece: str) -> tuple[str, str]:
    d = str(derece or "").lower()
    if "çok yüksek" in d or "kritik" in d:
        return "#DC2626", "#FEE2E2"
    if "yüksek" in d:
        return "#EA580C", "#FFEDD5"
    if "orta" in d:
        return "#D97706", "#FEF3C7"
    return "#16A34A", "#DCFCE7"


def paylasim_karti_png_uret(
    konum_ad: str,
    karne: dict,
    gmpe_res: dict | None = None,
    zemin_sinifi: str = "ZC",
    senaryo_m: float = 6.5,
    yakin_hastane: str | None = None,
    yakin_toplanma: str | None = None,
    panel_url: str = CANLI_PANEL_URL,
) -> bytes:
    """
    Konum Risk Karnesi için 1080x1350 px (4:5) paylaşılabilir PNG kart baytlarını üretir.
    """
    fig = plt.figure(figsize=(9, 11.25), dpi=120)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 125)
    ax.axis("off")

    # Arka plan (Koyu lacivert komuta merkezi)
    fig.patch.set_facecolor("#0B1120")
    ax.set_facecolor("#0B1120")

    # Üst vurgu şeridi
    ax.add_patch(FancyBboxPatch((0, 122.8), 100, 2.2, boxstyle="square,pad=0", facecolor="#DC2626", edgecolor="none"))

    # Üst marka rozeti
    ax.add_patch(FancyBboxPatch((6, 113.5), 40, 5.4, boxstyle="round,pad=0.3,rounding_size=2.6", facecolor="#172554", edgecolor="#3B82F6", linewidth=1.2))
    ax.text(26, 116.2, "AFETRADAR TR  •  CANLI RİSK KARNESİ", color="#93C5FD", fontsize=10.5, fontweight="bold", ha="center", va="center")

    tarih_str = datetime.now(timezone.utc).strftime("%d.%m.%Y UTC")
    ax.text(94, 116.2, tarih_str, color="#94A3B8", fontsize=10, ha="right", va="center", family="monospace")

    # Ana Konum Başlığı
    baslik = str(konum_ad or karne.get("il", "Türkiye")).strip()
    if len(baslik) > 36:
        baslik = baslik[:34] + "..."
    ax.text(6, 106.5, baslik, color="#FFFFFF", fontsize=22, fontweight="bold", ha="left", va="center")
    ax.text(
        6, 101.2,
        f"İl: {karne.get('il', '-')}   |   4 Kurum Konsensüs (AFAD · Kandilli · EMSC · USGS)",
        color="#CBD5E1", fontsize=10.5, ha="left", va="center",
    )

    # Risk Derecesi Ana Kartı
    risk_txt = _emoji_temizle(karne.get("risk_derecesi", "-"))
    r_col, _ = _risk_renk(risk_txt)
    ax.add_patch(FancyBboxPatch((6, 83), 88, 14.5, boxstyle="round,pad=0.4,rounding_size=2.5", facecolor="#131C31", edgecolor=r_col, linewidth=2.2))
    ax.text(10, 93.2, "YEREL SİSMİK RİSK DERECESİ", color="#94A3B8", fontsize=10, fontweight="bold", ha="left", va="center")
    ax.text(10, 87.2, risk_txt.upper(), color="#FFFFFF", fontsize=21, fontweight="bold", ha="left", va="center")
    # Sağ skor rozeti
    ax.add_patch(FancyBboxPatch((71, 85.4), 19.5, 9.6, boxstyle="round,pad=0.3,rounding_size=2.0", facecolor=r_col, edgecolor="none"))
    ax.text(80.75, 91.5, f"{karne.get('risk_skoru', 0)}/100", color="#FFFFFF", fontsize=15.5, fontweight="bold", ha="center", va="center", family="monospace")
    ax.text(80.75, 87.3, "RİSK SKORU", color="#F8FAFC", fontsize=8.5, fontweight="bold", ha="center", va="center")

    # 4 KPI Kutusu (2x2 Izgara)
    fay_km = karne.get("fay_mesafesi_km", "-")
    fay_ad = str(karne.get("en_yakin_fay", "Bilinmiyor"))
    if len(fay_ad) > 28:
        fay_ad = fay_ad[:26] + "..."
    yakin_n = karne.get("yakin_deprem_sayisi", 0)
    maks_m = f"{karne['maks_buyukluk']:.1f} M" if yakin_n > 0 else "-"
    if gmpe_res:
        sen_val = f"MMI {gmpe_res['mmi']:.1f}  ({gmpe_res['pga_g']:.2f}g)"
        sen_sub = f"Mw {senaryo_m:.1f} · TBDY {zemin_sinifi} ({gmpe_res['siddet_sinifi']})"
    else:
        sen_val = f"MMI {karne.get('maks_mmi', 0):.1f}" if yakin_n > 0 else "-"
        sen_sub = "Çevresel pik şiddet"

    kutular = [
        (6, 63, "#EA580C", "EN YAKIN DİRİ FAY", f"{fay_km} km", fay_ad),
        (52, 63, "#2563EB", "ÇEVRE DEPREM AKTİVİTESİ", f"{yakin_n} Kayıt", f"Çevrede Maks. Büyüklük: {maks_m}"),
        (6, 43.5, "#7C3AED", "SENARYO YER HAREKETİ", sen_val, sen_sub),
        (52, 43.5, "#16A34A", "ACİL ALTYAPI (OSM)", yakin_toplanma or "Haritada İncele", f"Hastane: {yakin_hastane or 'Konumda Taranır'}"),
    ]
    for x, y, renk, lbl, val, sub in kutular:
        ax.add_patch(FancyBboxPatch((x, y), 42, 16.2, boxstyle="round,pad=0.4,rounding_size=2.2", facecolor="#131C31", edgecolor="#334155", linewidth=1.2))
        ax.add_patch(FancyBboxPatch((x, y + 15.1), 42, 1.1, boxstyle="square,pad=0", facecolor=renk, edgecolor="none"))
        ax.text(x + 2.8, y + 12.2, lbl, color="#94A3B8", fontsize=9.2, fontweight="bold", ha="left", va="center")
        val_txt = str(val)
        if len(val_txt) > 22:
            val_txt = val_txt[:20] + "..."
        ax.text(x + 2.8, y + 7.2, val_txt, color="#FFFFFF", fontsize=14.5, fontweight="bold", ha="left", va="center")
        sub_txt = str(sub)
        if len(sub_txt) > 34:
            sub_txt = sub_txt[:32] + "..."
        ax.text(x + 2.8, y + 2.7, sub_txt, color="#CBD5E1", fontsize=8.8, ha="left", va="center")

    # Bilgilendirme / Çağrı (CTA) Bandı
    ax.add_patch(FancyBboxPatch((6, 21.5), 88, 17.8, boxstyle="round,pad=0.4,rounding_size=2.2", facecolor="#1E293B", edgecolor="#475569", linewidth=1.2))
    ax.text(10, 35.0, "SEN DE KENDİ MAHALLENE BAK — ÜCRETSİZ & CANLI", color="#F87171", fontsize=10.5, fontweight="bold", ha="left", va="center")
    ax.text(
        10, 29.8,
        "• 983 GEM/MTA diri fay mesafesi & TBDY-2018 ZA–ZE zemin simülasyonu\n"
        "• 81 il canlı MeteoUYARI, Avrupa Hava Kirliliği (AQI) & toplanma alanları",
        color="#E2E8F0", fontsize=10, ha="left", va="center", linespacing=1.55,
    )

    # Alt Footer + Link
    ax.add_patch(FancyBboxPatch((6, 6), 88, 11.2, boxstyle="round,pad=0.3,rounding_size=2.0", facecolor="#0F172A", edgecolor="#334155", linewidth=1.0))
    ax.text(50, 13.4, "Canlı Harita & Ücretsiz PDF Karne:", color="#94A3B8", fontsize=9.5, ha="center", va="center")
    ax.text(50, 9.2, panel_url.replace("https://", ""), color="#38BDF8", fontsize=10.2, fontweight="bold", ha="center", va="center", family="monospace")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()
