"""
Proje 1 - 81 İl SEO Açılış Sayfaları + sitemap.xml + robots.txt Üretici
GitHub Pages, Cloudflare Pages veya özel alan adı (örn. afetradar.org) altında
sıfır maliyetle yayınlanabilen, Google aramalarına uyumlu 81 il statik SEO merkezi üretir.

Çalıştırma:
    .venv/bin/python seo_sayfa_uret.py
"""
import json
import os
from datetime import datetime, timezone
from html import escape
from urllib.parse import quote
import pandas as pd

from core.geo import ILLER_81, en_yakin_fay_bul
from core.share_card import CANLI_PANEL_URL
from core.weather import il_merkezleri_getir

SITE_DIR = "site"
DEFAULT_SEO_BASE_URL = os.environ.get(
    "AFETRADAR_SITE_URL",
    "https://muhammedpala.github.io/Proje1DepremRisk",
).rstrip("/")

_SLUG_MAP = str.maketrans("çğıöşüÇĞİIÖŞÜ ", "cgiosucgiiosu-")


def il_slug(il_adi: str) -> str:
    return str(il_adi).strip().translate(_SLUG_MAP).lower()


def _ortak_css() -> str:
    return """
    :root { --bg:#F1F5F9; --card:#FFFFFF; --ink:#0F172A; --sub:#475569; --line:#E2E8F0; --red:#DC2626; --blue:#2563EB; }
    * { box-sizing:border-box; margin:0; padding:0; }
    body { font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:var(--bg); color:var(--ink); line-height:1.55; }
    .container { max-width:1120px; margin:0 auto; padding:24px 18px 56px; }
    .hero {
      background:linear-gradient(135deg,#0B1120 0%,#131C31 60%,#1E1B2E 100%);
      color:#F8FAFC; border-radius:20px; padding:28px 30px; margin-bottom:22px;
      box-shadow:0 14px 34px rgba(15,23,42,0.22);
    }
    .pill { display:inline-block; background:rgba(16,185,129,0.16); border:1px solid rgba(52,211,153,0.4); color:#6EE7B7; font-size:12px; font-weight:700; padding:4px 11px; border-radius:999px; margin-bottom:10px; }
    .hero h1 { font-size:clamp(1.45rem,2.8vw,2.1rem); font-weight:800; margin-bottom:8px; }
    .hero p { color:#CBD5E1; font-size:0.95rem; max-width:780px; }
    .cta-row { display:flex; flex-wrap:wrap; gap:10px; margin-top:16px; }
    .btn { display:inline-block; padding:10px 16px; border-radius:11px; font-weight:700; font-size:0.9rem; text-decoration:none; }
    .btn-red { background:#DC2626; color:#FFFFFF; }
    .btn-red:hover { background:#B91C1C; }
    .btn-ghost { background:rgba(255,255,255,0.10); color:#FFFFFF; border:1px solid rgba(255,255,255,0.22); }
    .kpi-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; margin-bottom:20px; }
    .card { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:18px; box-shadow:0 4px 14px rgba(15,23,42,0.04); margin-bottom:18px; }
    .kpi-lbl { font-size:12px; font-weight:700; color:var(--sub); text-transform:uppercase; }
    .kpi-val { font-size:1.55rem; font-weight:800; margin-top:4px; }
    .kpi-sub { font-size:12.5px; color:var(--sub); margin-top:2px; }
    .search { width:100%; padding:12px 16px; border:1px solid #CBD5E1; border-radius:12px; font-size:0.96rem; margin-bottom:16px; }
    .il-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(175px,1fr)); gap:10px; }
    .il-card { display:block; text-decoration:none; color:var(--ink); background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 14px; transition:transform .12s ease,border-color .12s ease; }
    .il-card:hover { transform:translateY(-2px); border-color:var(--red); }
    .il-card b { font-size:0.95rem; display:block; }
    .il-card span { font-size:12px; color:var(--sub); }
    table { width:100%; border-collapse:collapse; font-size:0.9rem; }
    th, td { padding:10px 12px; border-bottom:1px solid var(--line); text-align:left; }
    th { background:#F8FAFC; font-size:12px; text-transform:uppercase; color:var(--sub); }
    .crumb { font-size:13px; color:var(--sub); margin-bottom:12px; }
    .crumb a { color:var(--blue); text-decoration:none; font-weight:600; }
    footer { text-align:center; font-size:12.5px; color:var(--sub); margin-top:28px; }
    """


def seo_sayfalari_uret(
    csv_path: str = "data/temiz_deprem_verisi.csv",
    site_dir: str = SITE_DIR,
    base_url: str = DEFAULT_SEO_BASE_URL,
) -> dict:
    """81 il statik SEO sayfası, ana dizin, sitemap.xml ve robots.txt üretir."""
    os.makedirs(os.path.join(site_dir, "il"), exist_ok=True)
    df = pd.read_csv(csv_path) if os.path.exists(csv_path) else pd.DataFrame()
    merkezler = il_merkezleri_getir()
    merkez_map = {
        str(r["il"]): (float(r["enlem"]), float(r["boylam"]))
        for _, r in merkezler.iterrows()
    } if not merkezler.empty else {}

    now_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now_iso = datetime.now(timezone.utc).strftime("%d.%m.%Y UTC")
    css = _ortak_css()

    sitemap_urls = [(f"{base_url}/", "1.0")]
    il_kartlari_html = []

    for il in ILLER_81:
        slug = il_slug(il)
        lat, lon = merkez_map.get(il, (39.0, 35.0))
        fay_km, fay_ad = en_yakin_fay_bul(lat, lon)

        sub = df[df["il"] == il].copy() if (not df.empty and "il" in df.columns) else pd.DataFrame()
        deprem_n = int(len(sub))
        maks_m = f"{float(sub['buyukluk'].max()):.1f} M" if deprem_n > 0 else "-"
        kritik_n = int((sub["oncelik"] == "Kritik").sum()) if (deprem_n > 0 and "oncelik" in sub.columns) else 0

        panel_il_url = f"{CANLI_PANEL_URL}/?sayfa=konum&il={quote(il)}"
        panel_nokta_url = f"{CANLI_PANEL_URL}/?sayfa=konum&lat={lat:.4f}&lon={lon:.4f}&ad={quote(il)}"
        canonical = f"{base_url}/il/{slug}.html"
        sitemap_urls.append((canonical, "0.8"))

        # Son 10 deprem tablosu
        rows_html = []
        if deprem_n > 0:
            sub_s = sub.sort_values("tarih_tr", ascending=False).head(10)
            for _, r in sub_s.iterrows():
                rows_html.append(
                    f"<tr><td>{escape(str(r.get('tarih_tr', ''))[:16])}</td>"
                    f"<td><b>{float(r.get('buyukluk', 0)):.1f} M</b></td>"
                    f"<td>{float(r.get('derinlik', 0)):.1f} km</td>"
                    f"<td>{escape(str(r.get('yer', '-')))}</td>"
                    f"<td>{escape(str(r.get('kaynak', 'AFAD')))}</td></tr>"
                )
        else:
            rows_html.append("<tr><td colspan='5'>Mevcut katalog penceresinde kayıtlı deprem bulunmamaktadır.</td></tr>")

        faq_jsonld = json.dumps({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f"{il} iline en yakın diri fay hattı hangisidir?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": f"GEM/MTA diri fay veri tabanına göre {il} il merkezine en yakın diri fay {fay_ad} olup kuş uçuşu yaklaşık {fay_km} km mesafededir.",
                    },
                },
                {
                    "@type": "Question",
                    "name": f"{il} son depremleri ve hava kalitesi nereden canlı izlenir?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": f"AfetRadar TR canlı panelinde {il} için AFAD, Kandilli, EMSC ve USGS 4 kurum konsensüs deprem verileri, TBDY-2018 zemin simülasyonu ve 7 günlük MeteoUYARI + AQI birlikte izlenebilir.",
                    },
                },
            ],
        }, ensure_ascii=False)

        page_title = f"{il} Son Depremler, Diri Fay Mesafesi ({fay_km} km) & Hava Durumu — AfetRadar TR"
        meta_desc = (
            f"{il} canlı son depremler ({deprem_n} kayıt, maks. {maks_m}), en yakın diri fay "
            f"({fay_ad}, {fay_km} km), TBDY-2018 zemin simülasyonu ve MeteoUYARI + AQI hava kalitesi."
        )

        il_html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>{escape(page_title)}</title>
  <meta name="description" content="{escape(meta_desc)}" />
  <link rel="canonical" href="{escape(canonical)}" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{escape(page_title)}" />
  <meta property="og:description" content="{escape(meta_desc)}" />
  <meta property="og:url" content="{escape(canonical)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <script type="application/ld+json">{faq_jsonld}</script>
  <style>{css}</style>
</head>
<body>
  <div class="container">
    <div class="crumb"><a href="../index.html">← 81 İl Afet Rehberi</a> / <b>{escape(il)}</b></div>
    <section class="hero">
      <span class="pill">CANLI 4 KURUM KONSENSÜS · {escape(now_iso)}</span>
      <h1>{escape(il)} Deprem Riski, Diri Fay ve Çoklu Afet Karnesi</h1>
      <p>AFAD, Kandilli, EMSC ve USGS konsensüs verileriyle {escape(il)} ili için güncel sismik aktivite, GEM/MTA diri fay mesafesi ve TBDY-2018 senaryo analizine anında erişin.</p>
      <div class="cta-row">
        <a class="btn btn-red" href="{escape(panel_il_url)}" target="_blank" rel="noopener">📄 {escape(il)} Canlı Afet Karnesini &amp; PDF'ini Aç ↗</a>
        <a class="btn btn-ghost" href="{escape(panel_nokta_url)}" target="_blank" rel="noopener">📍 {escape(il)} Harita &amp; Toplanma Alanları</a>
      </div>
    </section>

    <div class="kpi-grid">
      <div class="card"><div class="kpi-lbl">Katalog Deprem Sayısı</div><div class="kpi-val">{deprem_n}</div><div class="kpi-sub">4 Kurum Konsensüs</div></div>
      <div class="card"><div class="kpi-lbl">Maks. Büyüklük</div><div class="kpi-val">{escape(maks_m)}</div><div class="kpi-sub">Kritik (S2–S4): {kritik_n}</div></div>
      <div class="card"><div class="kpi-lbl">En Yakın Diri Fay</div><div class="kpi-val">{fay_km} km</div><div class="kpi-sub">{escape(fay_ad)}</div></div>
      <div class="card"><div class="kpi-lbl">İl Merkezi Koordinat</div><div class="kpi-val">{lat:.2f}°N, {lon:.2f}°E</div><div class="kpi-sub">TBDY-2018 &amp; TAMP Hazır</div></div>
    </div>

    <div class="card">
      <h2 style="font-size:1.1rem;margin-bottom:12px;">📋 {escape(il)} — Son Deprem Kayıtları</h2>
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>Tarih (TSİ)</th><th>Büyüklük</th><th>Derinlik</th><th>Yer</th><th>Kaynak</th></tr></thead>
          <tbody>{''.join(rows_html)}</tbody>
        </table>
      </div>
    </div>

    <footer>AfetRadar TR · Açık Bilim &amp; Çoklu Afet Karar Destek Platformu · Güncelleme: {escape(now_iso)}</footer>
  </div>
</body>
</html>
"""
        with open(os.path.join(site_dir, "il", f"{slug}.html"), "w", encoding="utf-8") as f:
            f.write(il_html)

        il_kartlari_html.append(
            f'<a class="il-card" data-il="{escape(il.lower())}" href="il/{slug}.html">'
            f'<b>{escape(il)}</b>'
            f'<span>{deprem_n} deprem · Fay: {fay_km} km</span></a>'
        )

    # Ana Dizin Sayfası (site/index.html)
    toplam_d = int(len(df)) if not df.empty else 0
    index_html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>AfetRadar TR — Türkiye 81 İl Canlı Deprem, Diri Fay ve MeteoUYARI Rehberi</title>
  <meta name="description" content="Türkiye'nin 81 ili için AFAD, Kandilli, EMSC ve USGS konsensüs son depremler, 983 GEM/MTA diri fay mesafesi, TBDY-2018 zemin simülasyonu ve canlı hava kalitesi." />
  <link rel="canonical" href="{escape(base_url)}/" />
  <style>{css}</style>
</head>
<body>
  <div class="container">
    <section class="hero">
      <span class="pill">81 İL CANLI SEO REHBERİ · {escape(now_iso)}</span>
      <h1>AfetRadar TR — Türkiye 81 İl Deprem &amp; Afet Rehberi</h1>
      <p>Kendi ilinizi veya mahallenizi seçin; 4 kurum konsensüs deprem geçmişi, en yakın diri fay mesafesi, TBDY-2018 zemin büyütmesi, MeteoUYARI ve toplanma alanlarına tek tıkla ulaşın.</p>
      <div class="cta-row">
        <a class="btn btn-red" href="{escape(CANLI_PANEL_URL)}" target="_blank" rel="noopener">🌋 Canlı Komuta Merkezini Aç ↗</a>
        <a class="btn btn-ghost" href="{escape(CANLI_PANEL_URL)}/?sayfa=konum" target="_blank" rel="noopener">📍 Evimin / Mahallemin Risk Karnesini Çıkar</a>
      </div>
    </section>

    <div class="kpi-grid">
      <div class="card"><div class="kpi-lbl">Aktif Katalog</div><div class="kpi-val">{toplam_d:,}</div><div class="kpi-sub">AFAD · Kandilli · EMSC · USGS</div></div>
      <div class="card"><div class="kpi-lbl">Diri Fay Segmenti</div><div class="kpi-val">983</div><div class="kpi-sub">GEM / MTA Yüksek Çözünürlük</div></div>
      <div class="card"><div class="kpi-lbl">Kapsam</div><div class="kpi-val">81 İl</div><div class="kpi-sub">Deprem + MeteoUYARI + AQI</div></div>
    </div>

    <div class="card">
      <h2 style="font-size:1.15rem;margin-bottom:10px;">🏙️ İl Bazlı Deprem &amp; Diri Fay Sayfaları (81 İl)</h2>
      <input class="search" id="ilAra" type="search" placeholder="İl adı yazın (örn: İstanbul, İzmir, Balıkesir, Kahramanmaraş)..." />
      <div class="il-grid" id="ilGrid">{''.join(il_kartlari_html)}</div>
    </div>

    <footer>AfetRadar TR · <a href="sitemap.xml" style="color:#2563EB;">Sitemap</a> · Güncelleme: {escape(now_iso)}</footer>
  </div>
  <script>
    const inp = document.getElementById('ilAra');
    const cards = Array.from(document.querySelectorAll('.il-card'));
    inp.addEventListener('input', () => {{
      const q = inp.value.trim().toLowerCase();
      cards.forEach(c => {{ c.style.display = c.dataset.il.includes(q) ? 'block' : 'none'; }});
    }});
  </script>
</body>
</html>
"""
    with open(os.path.join(site_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    # sitemap.xml
    sm_entries = [
        f"  <url><loc>{escape(u)}</loc><lastmod>{now_date}</lastmod><priority>{prio}</priority></url>"
        for u, prio in sitemap_urls
    ]
    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(sm_entries)
        + "\n</urlset>\n"
    )
    with open(os.path.join(site_dir, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    # robots.txt
    robots_txt = f"User-agent: *\nAllow: /\nSitemap: {base_url}/sitemap.xml\n"
    with open(os.path.join(site_dir, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(robots_txt)

    return {"site_dir": site_dir, "il_sayisi": len(ILLER_81), "toplam_url": len(sitemap_urls)}


if __name__ == "__main__":
    res = seo_sayfalari_uret()
    print(f"SEO hub üretildi: {res['il_sayisi']} il + ana sayfa ({res['toplam_url']} URL) -> {res['site_dir']}/")
