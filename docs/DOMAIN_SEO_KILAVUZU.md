# AfetRadar TR — Özel Alan Adı, SEO & Gömülebilir Widget Yayın Kılavuzu

## 1. 81 İl SEO Açılış Sayfalarını Yayınlama (Ücretsiz — GitHub Pages / Cloudflare Pages)
Projedeki `seo_sayfa_uret.py` scripti `site/` klasörüne **81 ilin tamamı için Google SEO uyumlu HTML sayfaları**, `index.html`, `sitemap.xml` ve `robots.txt` üretir.

```bash
# Özel alan adınız varsa AFETRADAR_SITE_URL ile üretin:
AFETRADAR_SITE_URL="https://afetradar.org" .venv/bin/python seo_sayfa_uret.py
```

### Cloudflare Pages ile 2 Dakikada Özel Domain Bağlama (Önerilen)
1. Cloudflare Pages → **Connect to Git** → `MuhammedPALA/Proje1DepremRisk` reposunu seçin.
2. Build output directory: `site` (Build command: boş bırakılabilir veya `python seo_sayfa_uret.py`).
3. Custom Domains bölümünden kendi alan adınızı (ör. `afetradar.org`) ekleyin; SSL otomatik aktif olur.
4. Google Search Console'a `https://afetradar.org/sitemap.xml` adresini gönderin.

## 2. Gömülebilir (Embed) Haber & Belediye Widget'ı (`api.py`)
`api.py` servisini Render / Railway / Fly.io üzerinde yayınladığınızda aşağıdaki iframe uç noktaları anında çalışır:
- Türkiye Geneli: `https://<api-adresiniz>/embed/turkiye?tema=light&limit=5`
- İl Özel (81 İl): `https://<api-adresiniz>/embed/il/İzmir?tema=dark&limit=5`

Canlı Streamlit panelindeki **📋 Rapor** sekmesinden herhangi bir il için `<iframe>` kodunu önizleyip tek tıkla kopyalayabilirsiniz.

## 3. Viral Mahalle Risk Karnesi & Paylaşım Linkleri
- Doğrudan koordinat linki: `https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app/?sayfa=konum&lat=41.0082&lon=28.9784&ad=Kadikoy`
- Doğrudan 81 İl Karne linki: `https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app/?sayfa=konum&il=İzmir`
