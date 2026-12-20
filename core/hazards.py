"""
Proje 1 - AFAD Çoklu Afet Kontrol Planı (Demo Modülü)
1. Hava Kalitesi & Çöl Tozu Taşınımı (Open-Meteo Air Quality API — 81 İl)
2. Sel & Heyelan Tetiklenme Riski (3 Günlük Yağış × AFAD Heyelan Duyarlılık Katsayısı)
3. Orman Yangını Hava Risk İndeksi (Sıcaklık, Nem, Rüzgar Hamlesi & Yağış)
4. Acil Toplanma Alanları & Kritik Altyapı (OpenStreetMap Overpass Canlı Sorgu)
"""
import io
import math
import requests
import pandas as pd
import numpy as np

try:
    import folium
    from folium.plugins import Fullscreen
    FOLIUM_VAR = True
except ImportError:
    FOLIUM_VAR = False

from core.geo import GEO_DATA, GEO_NAME_MAP, koordinattan_il_bul
from core.weather import il_merkezleri_getir

# AFAD Türkiye Heyelan Yoğunluk Haritası referanslı il bazlı duyarlılık katsayıları (1.0 - 2.5)
HEYELAN_KATSAYI = {
    "Rize": 2.5, "Artvin": 2.5, "Trabzon": 2.4, "Giresun": 2.4, "Ordu": 2.3,
    "Bartın": 2.2, "Kastamonu": 2.2, "Zonguldak": 2.2, "Sinop": 2.1, "Samsun": 2.0,
    "Gümüşhane": 2.0, "Bayburt": 1.9, "Erzurum": 1.9, "Bingöl": 1.9, "Bitlis": 1.9,
    "Hakkari": 2.0, "Tunceli": 1.8, "Bolu": 1.8, "Düzce": 1.8, "Karabük": 1.8,
    "Tokat": 1.7, "Amasya": 1.7, "Erzincan": 1.7, "Muş": 1.7, "Şırnak": 1.8,
    "Van": 1.6, "Adıyaman": 1.6, "Kahramanmaraş": 1.6, "Hatay": 1.6, "Antalya": 1.5,
}


def fetch_hava_kalitesi_81il() -> pd.DataFrame:
    """81 il için Open-Meteo Air Quality API üzerinden canlı AQI, PM10, PM2.5 ve Çöl Tozu çeker."""
    merkezler = il_merkezleri_getir()
    if merkezler.empty:
        return pd.DataFrame()
    lats = ",".join(merkezler["enlem"].astype(str).tolist())
    lons = ",".join(merkezler["boylam"].astype(str).tolist())
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": lats,
        "longitude": lons,
        "current": "european_aqi,pm10,pm2_5,dust",
        "timezone": "Europe/Istanbul",
    }
    r = requests.get(url, params=params, timeout=25)
    r.raise_for_status()
    payload = r.json()
    if isinstance(payload, dict):
        payload = [payload]

    rows = []
    for idx, item in enumerate(payload):
        if idx >= len(merkezler):
            break
        il = merkezler.iloc[idx]["il"]
        cur = item.get("current", {})
        aqi = float(cur.get("european_aqi", 0) or 0)
        pm10 = float(cur.get("pm10", 0) or 0)
        pm25 = float(cur.get("pm2_5", 0) or 0)
        dust = float(cur.get("dust", 0) or 0)

        if aqi >= 100 or dust >= 100:
            seviye = "Kırmızı (Çok Kötü / Yoğun Toz)"
        elif aqi >= 60 or dust >= 50:
            seviye = "Turuncu (Hassas / Tozlu)"
        elif aqi >= 40 or dust >= 20:
            seviye = "Sarı (Orta)"
        else:
            seviye = "Yeşil (İyi)"

        rows.append({
            "il": il,
            "aqi": round(aqi, 0),
            "pm10": round(pm10, 1),
            "pm25": round(pm25, 1),
            "toz_ug_m3": round(dust, 1),
            "seviye": seviye,
        })
    return pd.DataFrame(rows).sort_values(["aqi", "toz_ug_m3"], ascending=False).reset_index(drop=True)


def fetch_hava_kalitesi_trend_14gun(il_adi: str | None = None) -> pd.DataFrame:
    """
    Son 7 gün (geçmiş) + Gelecek 7 gün (tahmin) için günlük ortalama Avrupa AQI, PM10 ve PM2.5 trendi.
    il_adi verilmezse Türkiye'nin 7 coğrafi bölgesini temsil eden 12 büyük ilin ortalamasını hesaplar.
    """
    merkezler = il_merkezleri_getir()
    if merkezler.empty:
        return pd.DataFrame()

    if il_adi and il_adi != "Türkiye Ortalaması (7 Bölge)":
        secim = merkezler[merkezler["il"] == il_adi]
    else:
        temsili = ["İstanbul", "Ankara", "İzmir", "Antalya", "Adana", "Bursa", "Trabzon", "Erzurum", "Diyarbakır", "Konya", "Samsun", "Van"]
        secim = merkezler[merkezler["il"].isin(temsili)]

    if secim.empty:
        return pd.DataFrame()

    lats = ",".join(secim["enlem"].astype(str).tolist())
    lons = ",".join(secim["boylam"].astype(str).tolist())
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": lats,
        "longitude": lons,
        "hourly": "european_aqi,pm10,pm2_5",
        "past_days": 7,
        "forecast_days": 7,
        "timezone": "Europe/Istanbul",
    }
    r = requests.get(url, params=params, timeout=25)
    r.raise_for_status()
    payload = r.json()
    if isinstance(payload, dict):
        payload = [payload]

    frames = []
    for item in payload:
        h = item.get("hourly", {})
        times = h.get("time", [])
        if not times:
            continue
        frames.append(pd.DataFrame({
            "tarih": [str(t)[:10] for t in times],
            "aqi": pd.to_numeric(h.get("european_aqi", []), errors="coerce"),
            "pm10": pd.to_numeric(h.get("pm10", []), errors="coerce"),
            "pm25": pd.to_numeric(h.get("pm2_5", []), errors="coerce"),
        }))

    if not frames:
        return pd.DataFrame()

    birlesik = pd.concat(frames, ignore_index=True)
    gunluk = birlesik.groupby("tarih", as_index=False).agg(
        ort_aqi=("aqi", "mean"),
        ort_pm10=("pm10", "mean"),
        ort_pm25=("pm25", "mean"),
    ).dropna(subset=["ort_aqi"]).sort_values("tarih").reset_index(drop=True)

    gunluk["ort_aqi"] = gunluk["ort_aqi"].round(1)
    gunluk["ort_pm10"] = gunluk["ort_pm10"].round(1)
    gunluk["ort_pm25"] = gunluk["ort_pm25"].round(1)
    bugun_str = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%Y-%m-%d")
    gunluk["donem"] = np.where(gunluk["tarih"] < bugun_str, "Son 7 Gün (Geçmiş)", "Bugün & Gelecek 7 Gün (Tahmin)")
    return gunluk


def sel_heyelan_riski_hesapla(df_hava: pd.DataFrame) -> pd.DataFrame:
    """3 günlük kümülatif yağış × AFAD heyelan duyarlılık katsayısı ile 0-100 risk skoru hesaplar."""
    if df_hava is None or df_hava.empty:
        return pd.DataFrame()
    df = df_hava[["il", "yagis_24s_mm", "yagis_3gun_mm", "kar_24s_cm"]].copy()
    df["heyelan_katsayi"] = df["il"].map(lambda x: HEYELAN_KATSAYI.get(x, 1.1))
    # 3 günlük yağış + kar erimesi potansiyeli * heyelan katsayısı
    etkin_su = df["yagis_3gun_mm"] + df["kar_24s_cm"] * 1.2
    df["risk_skoru"] = np.clip((etkin_su * df["heyelan_katsayi"]) * 0.9, 0.0, 100.0).round(1)
    df["risk_sinifi"] = np.where(
        df["risk_skoru"] >= 70, "Kırmızı (Çok Yüksek)",
        np.where(df["risk_skoru"] >= 45, "Turuncu (Yüksek)",
                 np.where(df["risk_skoru"] >= 20, "Sarı (Orta)", "Yeşil (Düşük)"))
    )
    return df.sort_values("risk_skoru", ascending=False).reset_index(drop=True)


def yangin_hava_riski_hesapla(df_hava: pd.DataFrame) -> pd.DataFrame:
    """Sıcaklık, düşük bağıl nem, rüzgar hamlesi ve yağışsızlıktan 0-100 Yangın Hava Riski hesaplar."""
    if df_hava is None or df_hava.empty:
        return pd.DataFrame()
    df = df_hava[["il", "max_c", "nem_pct", "hamle_kmh", "yagis_24s_mm"]].copy()
    t_puan = np.clip((df["max_c"] - 10.0) * 1.8, 0.0, 45.0)
    nem_puan = np.clip((70.0 - df["nem_pct"]) * 0.7, 0.0, 35.0)
    ruz_puan = np.clip((df["hamle_kmh"] - 15.0) * 0.4, 0.0, 25.0)
    yagis_ceza = np.where(df["yagis_24s_mm"] >= 5.0, 40.0, np.where(df["yagis_24s_mm"] >= 1.0, 15.0, 0.0))
    df["yangin_skoru"] = np.clip(t_puan + nem_puan + ruz_puan - yagis_ceza, 0.0, 100.0).round(1)
    df["yangin_sinifi"] = np.where(
        df["yangin_skoru"] >= 70, "Kırmızı (Ekstrem)",
        np.where(df["yangin_skoru"] >= 45, "Turuncu (Yüksek)",
                 np.where(df["yangin_skoru"] >= 25, "Sarı (Orta)", "Yeşil (Düşük)"))
    )
    return df.sort_values("yangin_skoru", ascending=False).reset_index(drop=True)


def il_koroplet_haritasi(df: pd.DataFrame, skor_kolon: str, seviye_kolon: str, baslik: str, aciklama_fn):
    """81 il için ortak renkli koroplet Folium haritası (Hava Kalitesi, Heyelan, Yangın için)."""
    if not FOLIUM_VAR or df is None or df.empty or not GEO_DATA:
        return None
    ESRI_LIGHT = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    m = folium.Map(location=[39.0, 35.2], zoom_start=6, tiles=None, control_scale=True)
    folium.TileLayer(tiles=ESRI_LIGHT, attr="Esri", name="Açık Gri Taban").add_to(m)
    Fullscreen().add_to(m)

    il_map = df.set_index("il").to_dict(orient="index")
    enriched = {"type": "FeatureCollection", "features": []}
    for feat in GEO_DATA.get("features", []):
        raw = feat.get("properties", {}).get("name", "")
        if raw == "KKTC":
            continue
        il_adi = GEO_NAME_MAP.get(raw, raw)
        info = il_map.get(il_adi, {})
        sev = str(info.get(seviye_kolon, "Yeşil"))
        enriched["features"].append({
            "type": "Feature",
            "properties": {
                "il_adi": il_adi,
                "seviye": sev,
                "detay": aciklama_fn(info) if info else "-",
            },
            "geometry": feat["geometry"],
        })

    def _renk(sev_str: str) -> str:
        if "Kırmızı" in sev_str: return "#C62828"
        if "Turuncu" in sev_str: return "#F57C00"
        if "Sarı" in sev_str: return "#FBC02D"
        return "#43A047"

    folium.GeoJson(
        enriched,
        name=baslik,
        style_function=lambda f: {
            "fillColor": _renk(f["properties"].get("seviye", "Yeşil")),
            "color": "#1E293B",
            "weight": 0.85,
            "fillOpacity": 0.72,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["il_adi", "seviye", "detay"],
            aliases=["İl:", "Seviye:", "Detay:"],
            sticky=True,
        ),
    ).add_to(m)
    return m


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return round(2 * 6371.0 * math.asin(math.sqrt(min(1.0, a))), 2)


def _fetch_acil_altyapi_photon(lat: float, lon: float, yaricap_m: int = 3000) -> pd.DataFrame:
    """Overpass yoğun olduğunda Photon (OpenStreetMap) üzerinden hızlı yedek acil altyapı sorgusu."""
    deg = max(0.025, (yaricap_m / 111000.0) * 1.4)
    bbox = f"{lon - deg:.5f},{lat - deg:.5f},{lon + deg:.5f},{lat + deg:.5f}"
    headers = {"User-Agent": "TurkiyeDepremRiskPlatformu/4.0"}
    sorgular = [
        ("hastane", "amenity:hospital", "🏥 Hastane"),
        ("itfaiye", "amenity:fire_station", "🚒 İtfaiye"),
        ("park", "leisure:park", "🌳 Park / Açık Alan"),
        ("meydan", "leisure:park", "🏕️ Toplanma Alanı"),
    ]
    rows = []
    seen = set()
    max_km = yaricap_m / 1000.0
    for q, osm_tag, tur in sorgular:
        try:
            r = requests.get(
                "https://photon.komoot.io/api/",
                params={"q": q, "osm_tag": osm_tag, "lat": lat, "lon": lon, "bbox": bbox, "limit": 8},
                headers=headers,
                timeout=8,
            )
            if r.status_code != 200:
                continue
            for feat in r.json().get("features", []):
                coords = feat.get("geometry", {}).get("coordinates", [])
                props = feat.get("properties", {})
                if len(coords) < 2:
                    continue
                e_lon, e_lat = float(coords[0]), float(coords[1])
                km = _haversine_km(lat, lon, e_lat, e_lon)
                if km > max_km * 1.35:
                    continue
                ad = props.get("name") or props.get("street") or tur
                key = (tur, ad)
                if key in seen:
                    continue
                seen.add(key)
                rows.append({"Tür": tur, "Ad": ad, "Mesafe (km)": km, "enlem": e_lat, "boylam": e_lon})
        except Exception:
            continue
    if not rows:
        return pd.DataFrame(columns=["Tür", "Ad", "Mesafe (km)", "enlem", "boylam"])
    return pd.DataFrame(rows).sort_values("Mesafe (km)").reset_index(drop=True)


def fetch_acil_altyapi_overpass(lat: float, lon: float, yaricap_m: int = 3000) -> pd.DataFrame:
    """OpenStreetMap Overpass (hızlı Photon OSM yedekli) ile Hastane, İtfaiye ve Park/Toplanma alanlarını çeker."""
    query = f"""
    [out:json][timeout:10];
    (
      node["amenity"="hospital"](around:{yaricap_m},{lat},{lon});
      way["amenity"="hospital"](around:{yaricap_m},{lat},{lon});
      node["amenity"="fire_station"](around:{yaricap_m},{lat},{lon});
      way["amenity"="fire_station"](around:{yaricap_m},{lat},{lon});
      node["emergency"="assembly_point"](around:{yaricap_m},{lat},{lon});
      way["leisure"="park"]["name"](around:{min(yaricap_m, 2500)},{lat},{lon});
    );
    out center 40;
    """
    headers = {"User-Agent": "TurkiyeDepremRiskPlatformu/4.0"}
    elements = None
    for endpoint in [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ]:
        try:
            r = requests.post(endpoint, data={"data": query}, headers=headers, timeout=8)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                elements = r.json().get("elements", [])
                break
        except Exception:
            continue

    if not elements:
        return _fetch_acil_altyapi_photon(lat, lon, yaricap_m=yaricap_m)

    rows = []
    seen = set()
    for el in elements:
        tags = el.get("tags", {})
        ad = tags.get("name") or tags.get("amenity") or tags.get("leisure") or "İsimsiz Alan"
        e_lat = el.get("lat") or el.get("center", {}).get("lat")
        e_lon = el.get("lon") or el.get("center", {}).get("lon")
        if e_lat is None or e_lon is None:
            continue
        if tags.get("amenity") == "hospital":
            tur = "🏥 Hastane"
        elif tags.get("amenity") == "fire_station":
            tur = "🚒 İtfaiye"
        elif tags.get("emergency") == "assembly_point":
            tur = "🏕️ Toplanma Alanı"
        else:
            tur = "🌳 Park / Açık Alan"

        key = (tur, ad)
        if key in seen:
            continue
        seen.add(key)
        km = _haversine_km(lat, lon, float(e_lat), float(e_lon))
        rows.append({"Tür": tur, "Ad": ad, "Mesafe (km)": km, "enlem": float(e_lat), "boylam": float(e_lon)})

    if not rows:
        return _fetch_acil_altyapi_photon(lat, lon, yaricap_m=yaricap_m)
    return pd.DataFrame(rows).sort_values("Mesafe (km)").reset_index(drop=True)


def fetch_nasa_firms_turkiye() -> pd.DataFrame:
    """
    NASA FIRMS (VIIRS Suomi-NPP & MODIS) açık 24 saatlik Avrupa akışından
    Türkiye sınırları içindeki canlı termal anomali / uydu yangın noktalarını çeker.
    """
    urls = [
        ("VIIRS-SNPP", "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Europe_24h.csv"),
        ("MODIS-C6.1", "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Europe_24h.csv"),
    ]
    frames = []
    for uydu, url in urls:
        try:
            r = requests.get(url, timeout=20)
            if r.status_code != 200 or "latitude" not in r.text[:200]:
                continue
            df_u = pd.read_csv(io.StringIO(r.text))
            df_u = df_u[
                (df_u["latitude"] >= 35.8) & (df_u["latitude"] <= 42.2)
                & (df_u["longitude"] >= 25.8) & (df_u["longitude"] <= 45.0)
            ].copy()
            if df_u.empty:
                continue
            df_u["uydu"] = uydu
            frames.append(df_u)
        except Exception:
            continue

    if not frames:
        return pd.DataFrame(columns=["il", "enlem", "boylam", "frp_mw", "guven", "tarih", "saat_utc", "uydu"])

    raw = pd.concat(frames, ignore_index=True)
    raw["il"] = [koordinattan_il_bul(float(la), float(lo)) for la, lo in zip(raw["latitude"], raw["longitude"])]
    raw = raw[raw["il"] != "Bilinmiyor / Yurt Dışı"].copy()
    if raw.empty:
        return pd.DataFrame(columns=["il", "enlem", "boylam", "frp_mw", "guven", "tarih", "saat_utc", "uydu"])

    out = pd.DataFrame({
        "il": raw["il"],
        "enlem": raw["latitude"].round(4),
        "boylam": raw["longitude"].round(4),
        "frp_mw": pd.to_numeric(raw.get("frp", 0.0), errors="coerce").fillna(0.0).round(1),
        "guven": raw.get("confidence", "nominal").astype(str),
        "tarih": raw.get("acq_date", "").astype(str),
        "saat_utc": raw.get("acq_time", "").astype(str).str.zfill(4).apply(lambda s: f"{s[:2]}:{s[2:]}" if len(s) >= 4 else s),
        "uydu": raw["uydu"],
    })
    return out.sort_values("frp_mw", ascending=False).reset_index(drop=True)
