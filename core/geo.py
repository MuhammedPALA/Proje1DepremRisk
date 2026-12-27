"""
Proje 1 - Coğrafi Motor (GeoJSON İl Sınırları + 983 GEM/MTA HD Diri Fay Segmenti)
"""
import os
import json
import math
import requests
import pandas as pd

ILLER_81 = [
    "Adana","Adıyaman","Afyonkarahisar","Ağrı","Aksaray","Amasya","Ankara","Antalya","Ardahan","Artvin",
    "Aydın","Balıkesir","Bartın","Batman","Bayburt","Bilecik","Bingöl","Bitlis","Bolu","Burdur",
    "Bursa","Çanakkale","Çankırı","Çorum","Denizli","Diyarbakır","Düzce","Edirne","Elazığ","Erzincan",
    "Erzurum","Eskişehir","Gaziantep","Giresun","Gümüşhane","Hakkari","Hatay","Iğdır","Isparta","İstanbul",
    "İzmir","Kahramanmaraş","Karabük","Karaman","Kars","Kastamonu","Kayseri","Kırıkkale","Kırklareli","Kırşehir",
    "Kilis","Kocaeli","Konya","Kütahya","Malatya","Manisa","Mardin","Mersin","Muğla","Muş",
    "Nevşehir","Niğde","Ordu","Osmaniye","Rize","Sakarya","Samsun","Siirt","Sinop","Sivas",
    "Şanlıurfa","Şırnak","Tekirdağ","Tokat","Trabzon","Tunceli","Uşak","Van","Yalova","Yozgat","Zonguldak"
]

GEO_NAME_MAP = {"Afyon": "Afyonkarahisar"}


def load_turkey_geojson():
    local_path = "data/tr-cities.json"
    if os.path.exists(local_path):
        try:
            with open(local_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    for url in [
        "https://raw.githubusercontent.com/ugurkgs/meraloji-engine/main/tr-cities.json",
        "https://raw.githubusercontent.com/alpers/Turkey-Maps-GeoJSON/master/tr-cities.json",
    ]:
        try:
            r = requests.get(url, timeout=12)
            if r.status_code == 200 and "Feature" in r.text:
                data = r.json()
                os.makedirs("data", exist_ok=True)
                with open(local_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                return data
        except Exception:
            continue
    return None


def load_fault_lines():
    for local_path in ["data/tr_diri_faylar_hd.geojson", "data/tr_diri_faylar.geojson"]:
        if os.path.exists(local_path):
            try:
                with open(local_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
    return None


GEO_DATA = load_turkey_geojson()
FAULT_DATA = load_fault_lines()


def point_in_polygon(x, y, ring):
    inside = False
    p1x, p1y = ring[0]
    n = len(ring)
    for i in range(1, n + 1):
        p2x, p2y = ring[i % n]
        if y > min(p1y, p2y) and y <= max(p1y, p2y) and x <= max(p1x, p2x):
            if p1y != p2y:
                xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
            if p1x == p2x or x <= xinters:
                inside = not inside
        p1x, p1y = p2x, p2y
    return inside


PROVINCE_POLYGONS = []
if GEO_DATA:
    for feat in GEO_DATA.get("features", []):
        raw_name = feat.get("properties", {}).get("name", "")
        if raw_name == "KKTC":
            continue
        name = GEO_NAME_MAP.get(raw_name, raw_name)
        geom = feat.get("geometry", {})
        coords = [geom["coordinates"]] if geom["type"] == "Polygon" else geom.get("coordinates", [])
        rings = [r for poly in coords for r in poly]
        all_pts = [pt for r in rings for pt in r]
        if not all_pts:
            continue
        min_x = min(pt[0] for pt in all_pts); max_x = max(pt[0] for pt in all_pts)
        min_y = min(pt[1] for pt in all_pts); max_y = max(pt[1] for pt in all_pts)
        PROVINCE_POLYGONS.append({
            "name": name,
            "bbox": (min_x, min_y, max_x, max_y),
            "rings": rings,
        })

FAULT_INDEX = []
if FAULT_DATA:
    for feat in FAULT_DATA.get("features", []):
        geom = feat.get("geometry", {})
        gtype = geom.get("type")
        raw_coords = geom.get("coordinates", [])
        lines = [raw_coords] if gtype == "LineString" else (raw_coords if gtype == "MultiLineString" else [])
        all_pts = [pt for line in lines for pt in line if len(pt) >= 2]
        if not all_pts:
            continue
        min_x = min(pt[0] for pt in all_pts); max_x = max(pt[0] for pt in all_pts)
        min_y = min(pt[1] for pt in all_pts); max_y = max(pt[1] for pt in all_pts)
        fname = feat.get("properties", {}).get("name", "Diri Fay Segmenti")
        FAULT_INDEX.append({"name": fname, "bbox": (min_x, min_y, max_x, max_y), "lines": lines})


def koordinattan_il_bul(lat, lon, max_kiyi_mesafesi=0.35):
    if pd.isna(lat) or pd.isna(lon):
        return "Bilinmiyor / Yurt Dışı"
    for p in PROVINCE_POLYGONS:
        min_x, min_y, max_x, max_y = p["bbox"]
        if min_x <= lon <= max_x and min_y <= lat <= max_y:
            for ring in p["rings"]:
                if point_in_polygon(lon, lat, ring):
                    return p["name"]
    best_dist = 999.0
    best_prov = None
    for p in PROVINCE_POLYGONS:
        min_x, min_y, max_x, max_y = p["bbox"]
        dx = max(0.0, min_x - lon, lon - max_x)
        dy = max(0.0, min_y - lat, lat - max_y)
        d = math.hypot(dx, dy)
        if d < best_dist:
            best_dist = d
            best_prov = p["name"]
    if best_dist <= max_kiyi_mesafesi:
        return best_prov
    return "Bilinmiyor / Yurt Dışı"


def dist_point_to_segment(p_lat, p_lon, a_lat, a_lon, b_lat, b_lon):
    lat_mid = math.radians((a_lat + b_lat) / 2.0)
    kx = 111.32 * math.cos(lat_mid)
    ky = 110.57
    px, py = p_lon * kx, p_lat * ky
    ax, ay = a_lon * kx, a_lat * ky
    bx, by = b_lon * kx, b_lat * ky
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def en_yakin_fay_bul(lat, lon):
    if not FAULT_INDEX or pd.isna(lat) or pd.isna(lon):
        return 999.0, "Bilinmiyor"
    min_dist = 9999.0
    closest_fault = "Bilinmiyor"
    for item in FAULT_INDEX:
        min_x, min_y, max_x, max_y = item["bbox"]
        dx_deg = max(0.0, min_x - lon, lon - max_x)
        dy_deg = max(0.0, min_y - lat, lat - max_y)
        if math.hypot(dx_deg * 85.0, dy_deg * 110.0) > min_dist:
            continue
        for line in item["lines"]:
            for i in range(len(line) - 1):
                p1_lon, p1_lat = line[i][0], line[i][1]
                p2_lon, p2_lat = line[i + 1][0], line[i + 1][1]
                d = dist_point_to_segment(lat, lon, p1_lat, p1_lon, p2_lat, p2_lon)
                if d < min_dist:
                    min_dist = d
                    closest_fault = item["name"]
    return round(min_dist, 1), closest_fault


def adres_ara_turkiye(sorgu: str, limit: int = 6) -> list[dict]:
    """
    Türkiye sınırları içinde ücretsiz adres / mahalle / ilçe arama (OSM Photon + Nominatim yedek).
    Dönüş: [{"ad": str, "lat": float, "lon": float, "detay": str}, ...]
    """
    q = str(sorgu or "").strip()
    if len(q) < 2:
        return []
    headers = {"User-Agent": "AfetRadarTR/6.0 (https://github.com/MuhammedPALA/Proje1DepremRisk)"}
    sonuclar = []

    # 1. Hızlı Photon (Komoot OSM) sorgusu — Türkiye bbox
    try:
        r = requests.get(
            "https://photon.komoot.io/api/",
            params={"q": q, "limit": limit, "bbox": "25.5,35.0,45.5,42.5"},
            headers=headers,
            timeout=10,
        )
        if r.status_code == 200:
            for feat in r.json().get("features", []):
                coords = feat.get("geometry", {}).get("coordinates", [])
                props = feat.get("properties", {})
                if len(coords) < 2:
                    continue
                lon, lat = float(coords[0]), float(coords[1])
                if not (35.0 <= lat <= 42.5 and 25.5 <= lon <= 45.5):
                    continue
                parcalar = [
                    props.get("name"),
                    props.get("district") or props.get("locality"),
                    props.get("city") or props.get("county"),
                    props.get("state"),
                ]
                temiz_p = []
                for p in parcalar:
                    if p and str(p).strip() and str(p).strip() not in temiz_p:
                        temiz_p.append(str(p).strip())
                etiket = ", ".join(temiz_p) if temiz_p else f"{lat:.4f}, {lon:.4f}"
                sonuclar.append({
                    "ad": etiket,
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "detay": str(props.get("osm_value", "")),
                })
    except Exception:
        pass

    if sonuclar:
        return sonuclar[:limit]

    # 2. Yedek: OSM Nominatim (Türkiye sınırlı)
    try:
        r2 = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": q, "countrycodes": "tr", "format": "json", "limit": limit, "accept-language": "tr"},
            headers=headers,
            timeout=10,
        )
        if r2.status_code == 200:
            for item in r2.json():
                lat = float(item.get("lat", 0))
                lon = float(item.get("lon", 0))
                if not (35.0 <= lat <= 42.5 and 25.5 <= lon <= 45.5):
                    continue
                sonuclar.append({
                    "ad": str(item.get("display_name", f"{lat:.4f}, {lon:.4f}"))[:95],
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "detay": str(item.get("type", "")),
                })
    except Exception:
        pass

    return sonuclar[:limit]
