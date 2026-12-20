"""
Proje 1 - Türkiye 81 İl Canlı Hava Durumu & AFAD/MGM MeteoUYARI Motoru (7 Günlük Tahmin Destekli)
- Veri Kaynağı: Open-Meteo (81 il tek toplu API isteği, API anahtarsız, küresel erişimli)
- Renklendirme Standardı: AFAD / MGM MeteoUYARI (MeteoAlarm) 4 Kademeli Renk Sistemi
"""
import requests
import pandas as pd
import numpy as np

try:
    import folium
    from folium.plugins import Fullscreen
    FOLIUM_VAR = True
except ImportError:
    FOLIUM_VAR = False

from core.geo import GEO_DATA, GEO_NAME_MAP, PROVINCE_POLYGONS

UYARI_RENK = {
    "Kırmızı": "#C62828",
    "Turuncu": "#F57C00",
    "Sarı": "#FBC02D",
    "Yeşil": "#43A047",
}

UYARI_ONCELIK = {"Kırmızı": 3, "Turuncu": 2, "Sarı": 1, "Yeşil": 0}

WMO_DURUM = {
    0: "☀️ Açık",
    1: "🌤️ Az Bulutlu",
    2: "⛅ Parçalı Bulutlu",
    3: "☁️ Çok Bulutlu",
    45: "🌫️ Sisli",
    48: "🌫️ Kırağılı Sis",
    51: "🌦️ Hafif Çiseleme",
    53: "🌦️ Çiseleme",
    55: "🌧️ Yoğun Çiseleme",
    61: "🌧️ Hafif Yağmur",
    63: "🌧️ Orta Yağmur",
    65: "⛈️ Kuvvetli Yağmur",
    71: "🌨️ Hafif Kar",
    73: "🌨️ Orta Kar",
    75: "❄️ Yoğun Kar",
    77: "❄️ Kar Taneleri",
    80: "🌦️ Sağanak Yağış",
    81: "🌧️ Kuvvetli Sağanak",
    82: "⛈️ Şiddetli Sağanak",
    85: "🌨️ Kar Sağanağı",
    86: "❄️ Yoğun Kar Sağanağı",
    95: "⛈️ Gök Gürültülü Fırtına",
    96: "⛈️ Dolu & Fırtına",
    99: "⛈️ Şiddetli Dolu & Fırtına",
}


def il_merkezleri_getir() -> pd.DataFrame:
    """81 ilin yaklaşık merkez koordinatlarını GeoJSON bbox'larından çıkarır."""
    rows = []
    seen = set()
    for p in PROVINCE_POLYGONS:
        il = p["name"]
        if il in seen:
            continue
        seen.add(il)
        min_x, min_y, max_x, max_y = p["bbox"]
        rows.append({
            "il": il,
            "enlem": round((min_y + max_y) / 2.0, 4),
            "boylam": round((min_x + max_x) / 2.0, 4),
        })
    return pd.DataFrame(rows).sort_values("il").reset_index(drop=True)


def meteo_uyari_hesapla(yagis_24s: float, ruzgar_hamle: float, kar_24s: float, min_sicaklik: float, max_sicaklik: float) -> tuple[str, str]:
    seviye = 0
    sebepler = []

    if yagis_24s > 100:
        seviye = max(seviye, 3); sebepler.append(f"Aşırı Yağış/Sel ({yagis_24s:.0f} mm)")
    elif yagis_24s >= 51:
        seviye = max(seviye, 2); sebepler.append(f"Çok Kuvvetli Yağış ({yagis_24s:.0f} mm)")
    elif yagis_24s >= 21:
        seviye = max(seviye, 1); sebepler.append(f"Kuvvetli Yağış ({yagis_24s:.0f} mm)")

    if ruzgar_hamle >= 100:
        seviye = max(seviye, 3); sebepler.append(f"Tam Fırtına ({ruzgar_hamle:.0f} km/sa)")
    elif ruzgar_hamle >= 75:
        seviye = max(seviye, 2); sebepler.append(f"Kuvvetli Fırtına ({ruzgar_hamle:.0f} km/sa)")
    elif ruzgar_hamle >= 50:
        seviye = max(seviye, 1); sebepler.append(f"Fırtına / Kuvvetli Rüzgar ({ruzgar_hamle:.0f} km/sa)")

    if kar_24s >= 50:
        seviye = max(seviye, 3); sebepler.append(f"Afet Boyutunda Kar/Çığ ({kar_24s:.0f} cm)")
    elif kar_24s >= 20:
        seviye = max(seviye, 2); sebepler.append(f"Yoğun Kar ({kar_24s:.0f} cm)")
    elif kar_24s >= 5:
        seviye = max(seviye, 1); sebepler.append(f"Kuvvetli Kar ({kar_24s:.0f} cm)")

    if min_sicaklik <= -12:
        seviye = max(seviye, 2); sebepler.append(f"Şiddetli Don ({min_sicaklik:.1f}°C)")
    elif min_sicaklik <= -5:
        seviye = max(seviye, 1); sebepler.append(f"Buzlanma & Don ({min_sicaklik:.1f}°C)")

    if max_sicaklik >= 42:
        seviye = max(seviye, 2); sebepler.append(f"Ekstrem Sıcak ({max_sicaklik:.1f}°C)")
    elif max_sicaklik >= 38:
        seviye = max(seviye, 1); sebepler.append(f"Yüksek Sıcaklık ({max_sicaklik:.1f}°C)")

    renk = {0: "Yeşil", 1: "Sarı", 2: "Turuncu", 3: "Kırmızı"}[seviye]
    sebep_str = " · ".join(sebepler) if sebepler else "Normal / Uyarı Yok"
    return renk, sebep_str


def fetch_turkiye_hava_ham_7gun() -> tuple[list, list[str]]:
    """81 il için 7 günlük Open-Meteo ham verisini ve tarih listesini tek istekte çeker."""
    merkezler = il_merkezleri_getir()
    if merkezler.empty:
        return [], []

    lats_str = ",".join(merkezler["enlem"].astype(str).tolist())
    lons_str = ",".join(merkezler["boylam"].astype(str).tolist())
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lats_str,
        "longitude": lons_str,
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m,wind_gusts_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,wind_speed_10m_max,wind_gusts_10m_max",
        "timezone": "Europe/Istanbul",
        "forecast_days": 7,
    }
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    payload = r.json()
    if isinstance(payload, dict):
        payload = [payload]

    tarihler = payload[0].get("daily", {}).get("time", []) if payload else []
    return payload, tarihler


def parse_hava_gun(payload: list, gun_index: int = 0) -> pd.DataFrame:
    """7 günlük ham Open-Meteo verisinden seçilen gün (0=Bugün..6=+6 Gün) için 81 il tablosu üretir."""
    merkezler = il_merkezleri_getir()
    if not payload or merkezler.empty:
        return pd.DataFrame()

    rows = []
    for idx, item in enumerate(payload):
        if idx >= len(merkezler):
            break
        il_row = merkezler.iloc[idx]
        cur = item.get("current", {})
        day = item.get("daily", {})

        def _d(key, default=0.0):
            arr = day.get(key) or []
            if gun_index < len(arr) and arr[gun_index] is not None:
                return float(arr[gun_index])
            return float(default)

        t_min = _d("temperature_2m_min", 0.0)
        t_max = _d("temperature_2m_max", 0.0)
        yagis_24s = _d("precipitation_sum", 0.0)
        kar_24s = _d("snowfall_sum", 0.0)
        hamle = _d("wind_gusts_10m_max", 0.0)
        ruzgar_max = _d("wind_speed_10m_max", 0.0)

        # 3 günlük toplam yağış (Sel & Heyelan Demo modülü için)
        yagis_arr = day.get("precipitation_sum") or []
        yagis_3gun = sum(float(v or 0.0) for v in yagis_arr[:3])

        if gun_index == 0:
            sicaklik = float(cur.get("temperature_2m", t_max) or t_max)
            nem = int(round(float(cur.get("relative_humidity_2m", 50.0) or 50.0)))
            wmo = int(cur.get("weather_code", _d("weather_code", 0)) or 0)
            ruzgar = float(cur.get("wind_speed_10m", ruzgar_max) or ruzgar_max)
        else:
            sicaklik = round((t_min + t_max) / 2.0, 1)
            nem = int(round(float(cur.get("relative_humidity_2m", 50.0) or 50.0)))
            wmo = int(_d("weather_code", 0))
            ruzgar = ruzgar_max

        uyari_renk, uyari_sebep = meteo_uyari_hesapla(yagis_24s, hamle, kar_24s, t_min, t_max)
        rows.append({
            "il": il_row["il"],
            "enlem": il_row["enlem"],
            "boylam": il_row["boylam"],
            "uyari_kodu": uyari_renk,
            "uyari_oncelik": UYARI_ONCELIK[uyari_renk],
            "uyari_sebebi": uyari_sebep,
            "durum": WMO_DURUM.get(wmo, "⛅ Değişken"),
            "sicaklik_c": round(sicaklik, 1),
            "min_c": round(t_min, 1),
            "max_c": round(t_max, 1),
            "nem_pct": nem,
            "ruzgar_kmh": round(ruzgar, 1),
            "hamle_kmh": round(hamle, 1),
            "yagis_24s_mm": round(yagis_24s, 1),
            "yagis_3gun_mm": round(yagis_3gun, 1),
            "kar_24s_cm": round(kar_24s, 1),
        })
    return pd.DataFrame(rows).sort_values(["uyari_oncelik", "hamle_kmh", "yagis_24s_mm"], ascending=False).reset_index(drop=True)


def fetch_turkiye_hava_durumu(gun_index: int = 0) -> pd.DataFrame:
    """Geriye dönük uyumlu yardımcı: seçilen gün için 81 il hava durumunu döndürür."""
    payload, _ = fetch_turkiye_hava_ham_7gun()
    return parse_hava_gun(payload, gun_index=gun_index)


def hava_durumu_haritasi_olustur(df_hava: pd.DataFrame, df_aqi: pd.DataFrame | None = None):
    """AFAD / MGM MeteoUYARI standart renkleriyle (Yeşil/Sarı/Turuncu/Kırmızı) 81 il Folium haritası üretir (Hava Kirliliği tooltip dahil)."""
    if not FOLIUM_VAR or df_hava is None or df_hava.empty:
        return None

    ESRI_LIGHT = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    ESRI_STREET = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"

    harita = folium.Map(location=[39.0, 35.2], zoom_start=6, tiles=None, control_scale=True)
    folium.TileLayer(tiles=ESRI_LIGHT, attr="Esri", name="Açık Gri Taban", show=True).add_to(harita)
    folium.TileLayer(tiles=ESRI_STREET, attr="Esri", name="Renkli Sokak Haritası", show=False).add_to(harita)
    Fullscreen().add_to(harita)

    il_map = df_hava.set_index("il").to_dict(orient="index")
    aqi_map = df_aqi.set_index("il").to_dict(orient="index") if (df_aqi is not None and not df_aqi.empty and "il" in df_aqi.columns) else {}

    if GEO_DATA:
        enriched = {"type": "FeatureCollection", "features": []}
        for feat in GEO_DATA.get("features", []):
            raw = feat.get("properties", {}).get("name", "")
            if raw == "KKTC":
                continue
            il_adi = GEO_NAME_MAP.get(raw, raw)
            info = il_map.get(il_adi, {})
            aqi_info = aqi_map.get(il_adi, {})
            kod = info.get("uyari_kodu", "Yeşil")
            new_props = dict(feat.get("properties", {}))
            new_props["il_adi"] = il_adi
            new_props["uyari_kodu"] = kod
            new_props["uyari_sebebi"] = info.get("uyari_sebebi", "Normal")
            new_props["ozet"] = (
                f"{info.get('durum', '-')} | {info.get('sicaklik_c', '-')}°C ({info.get('min_c', '-')}..{info.get('max_c', '-')}°C) | "
                f"Hamle: {info.get('hamle_kmh', '-')} km/sa | Yağış: {info.get('yagis_24s_mm', '-')} mm"
            )
            if aqi_info:
                new_props["hava_kirliligi"] = (
                    f"AQI {aqi_info.get('aqi', '-'):.0f} ({aqi_info.get('seviye', '-')}) | "
                    f"PM2.5: {aqi_info.get('pm25', '-')} · PM10: {aqi_info.get('pm10', '-')} · Toz: {aqi_info.get('toz_ug_m3', '-')} µg/m³"
                )
            else:
                new_props["hava_kirliligi"] = "Veri yüklenemedi"
            enriched["features"].append({
                "type": "Feature",
                "properties": new_props,
                "geometry": feat["geometry"],
            })

        def style_fn(feature):
            kod = feature["properties"].get("uyari_kodu", "Yeşil")
            return {
                "fillColor": UYARI_RENK.get(kod, "#43A047"),
                "color": "#1E293B",
                "weight": 0.9,
                "fillOpacity": 0.72,
            }

        folium.GeoJson(
            enriched,
            name="MGM / AFAD MeteoUYARI Renk Haritası",
            style_function=style_fn,
            tooltip=folium.GeoJsonTooltip(
                fields=["il_adi", "uyari_kodu", "uyari_sebebi", "ozet", "hava_kirliligi"],
                aliases=["İl:", "Uyarı Kodu:", "Sebep:", "Hava Durumu:", "Hava Kirliliği:"],
                sticky=True,
            ),
        ).add_to(harita)

    legend_html = """
    <div style="position: fixed; bottom: 40px; left: 40px; width: 240px; background: white; border: 2px solid #475569; z-index: 9999; font-size: 12px; padding: 10px; border-radius: 8px; font-family: Arial;">
    <b>AFAD / MGM MeteoUYARI Kodları</b><br>
    <hr style="margin:5px 0;">
    <span style="color:#C62828; font-size:14px;">■</span> <b>Kırmızı:</b> Çok Tehlikeli<br>
    <span style="color:#F57C00; font-size:14px;">■</span> <b>Turuncu:</b> Tehlikeli<br>
    <span style="color:#FBC02D; font-size:14px;">■</span> <b>Sarı:</b> Potansiyel Tehlikeli<br>
    <span style="color:#43A047; font-size:14px;">■</span> <b>Yeşil:</b> Uyarı Yok (Normal)
    </div>
    """
    harita.get_root().html.add_child(folium.Element(legend_html))
    folium.LayerControl(collapsed=True).add_to(harita)
    return harita
