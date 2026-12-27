"""
Proje 1 - Gömülebilir (Embed) Haber Sitesi & Belediye Widget Üretici
Sıfır dış bağımlılıklı, responsive, Açık/Koyu temalı iframe HTML bileşeni üretir.
"""
from html import escape
from urllib.parse import quote
import pandas as pd

from core.share_card import CANLI_PANEL_URL


def _mag_badge_renk(mag: float) -> tuple[str, str]:
    if mag >= 4.5:
        return "#DC2626", "#FFFFFF"
    if mag >= 3.5:
        return "#EA580C", "#FFFFFF"
    if mag >= 2.8:
        return "#D97706", "#FFFFFF"
    return "#2563EB", "#FFFFFF"


def embed_widget_html_uret(
    df_deprem: pd.DataFrame,
    il_adi: str = "",
    tema: str = "light",
    limit: int = 5,
    hava_row: dict | None = None,
    panel_url: str = CANLI_PANEL_URL,
) -> str:
    """Haber siteleri, belediye portalları ve bloglar için gömülebilir canlı deprem/hava widget HTML'i."""
    dark = str(tema).strip().lower() == "dark"
    bg = "#0B1120" if dark else "#FFFFFF"
    card_bg = "#131C31" if dark else "#F8FAFC"
    border = "#1E293B" if dark else "#E2E8F0"
    txt = "#F8FAFC" if dark else "#0F172A"
    sub = "#94A3B8" if dark else "#64748B"

    baslik = f"{il_adi} Canlı Deprem & Afet Akışı" if il_adi else "Türkiye Canlı Deprem & Afet Akışı"
    hedef_url = f"{panel_url}/?sayfa=konum&il={quote(il_adi)}" if il_adi else panel_url

    satirlar_html = []
    if df_deprem is not None and not df_deprem.empty:
        sub_df = df_deprem.copy()
        if "tarih_tr" in sub_df.columns:
            sub_df = sub_df.sort_values("tarih_tr", ascending=False)
        for _, r in sub_df.head(max(1, min(15, int(limit)))).iterrows():
            mag = float(r.get("buyukluk", 0.0))
            m_bg, m_fg = _mag_badge_renk(mag)
            yer = escape(str(r.get("yer", r.get("il", "-")))[:48])
            il_lbl = escape(str(r.get("il", "")))
            der = float(r.get("derinlik", 0.0))
            tarih = escape(str(r.get("tarih_tr", ""))[:16])
            kaynak = escape(str(r.get("kaynak", "AFAD")))
            satirlar_html.append(
                f'<div class="row">'
                f'<span class="mag" style="background:{m_bg};color:{m_fg};">{mag:.1f} M</span>'
                f'<div class="info"><div class="loc">{il_lbl} · {yer}</div>'
                f'<div class="meta">{tarih} · {der:.1f} km · {kaynak}</div></div>'
                f'</div>'
            )
    else:
        satirlar_html.append(f'<div class="empty">Bu kapsamda güncel deprem kaydı bulunmuyor.</div>')

    hava_pill = ""
    if hava_row:
        uk = escape(str(hava_row.get("uyari_kodu", "Yeşil")))
        sic = escape(str(hava_row.get("sicaklik_c", "-")))
        hava_pill = f'<span class="wx-pill">🌦️ {uk} · {sic}°C</span>'

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{escape(baslik)} — AfetRadar TR</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: {bg}; color: {txt}; padding: 12px;
  }}
  .wrap {{
    border: 1px solid {border}; border-radius: 14px; overflow: hidden;
    background: {bg}; box-shadow: 0 6px 18px rgba(15,23,42,0.08);
  }}
  .hdr {{
    background: linear-gradient(135deg, #0F172A 0%, #1E1B4B 100%);
    color: #FFFFFF; padding: 12px 14px; display: flex;
    justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;
  }}
  .hdr-title {{ font-size: 14px; font-weight: 800; display: flex; align-items: center; gap: 8px; }}
  .dot {{
    width: 8px; height: 8px; border-radius: 50%; background: #10B981;
    box-shadow: 0 0 0 3px rgba(16,185,129,0.28); display: inline-block;
  }}
  .wx-pill {{
    background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.22);
    color: #F8FAFC; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 999px;
  }}
  .list {{ padding: 8px 10px; display: flex; flex-direction: column; gap: 6px; }}
  .row {{
    display: flex; align-items: center; gap: 10px; padding: 8px 10px;
    background: {card_bg}; border: 1px solid {border}; border-radius: 10px;
  }}
  .mag {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px; font-weight: 800; padding: 5px 8px; border-radius: 8px;
    min-width: 56px; text-align: center; flex-shrink: 0;
  }}
  .info {{ min-width: 0; flex: 1; }}
  .loc {{ font-size: 12.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .meta {{ font-size: 11px; color: {sub}; margin-top: 2px; }}
  .empty {{ font-size: 12.5px; color: {sub}; text-align: center; padding: 18px 8px; }}
  .ftr {{
    border-top: 1px solid {border}; padding: 9px 14px; display: flex;
    justify-content: space-between; align-items: center; font-size: 11.5px; color: {sub};
  }}
  .ftr a {{
    color: #DC2626; font-weight: 700; text-decoration: none;
  }}
  .ftr a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="hdr">
      <div class="hdr-title"><span class="dot"></span> {escape(baslik)}</div>
      {hava_pill}
    </div>
    <div class="list">
      {''.join(satirlar_html)}
    </div>
    <div class="ftr">
      <span>4 Kurum Konsensüs · AFAD · Kandilli · EMSC · USGS</span>
      <a href="{escape(hedef_url)}" target="_blank" rel="noopener">AfetRadar Canlı Harita ↗</a>
    </div>
  </div>
</body>
</html>
"""
