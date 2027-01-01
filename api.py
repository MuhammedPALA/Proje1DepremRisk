"""
AfetRadar TR — Mobil Uygulama & Harici İstemci JSON REST API (V3.1 + Push)

Flutter, React Native (Expo), Swift/Kotlin veya PWA mobil uygulamaların doğrudan
tüketebileceği hafif, CORS destekli, standart JSON ve Expo Push uç noktaları sağlar.

Çalıştırma:
    .venv/bin/uvicorn api:app --host 0.0.0.0 --port 8000 --reload

Uç Noktalar:
    GET    /api/health
    GET    /api/depremler?il=Balıkesir&min_mag=2.5&limit=50
    GET    /api/hava?gun=0
    GET    /api/konum-risk?lat=41.0082&lon=28.9784&yaricap_km=50
    GET    /api/uyarilar?min_mag=3.5
    POST   /api/push/register   {"token": "ExponentPushToken[...]", "iller": [], "min_mag": 3.5, "hava_uyari": true}
    DELETE /api/push/register?token=...
    POST   /api/push/test       {"token": "ExponentPushToken[...]"}
"""
import os
import json
import time
import math
import sqlite3
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape
import requests
import pandas as pd

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from core.embed import embed_widget_html_uret
from core.geo import FAULT_DATA
from core.maps import interaktif_harita_olustur
from core.models import konum_risk_karnesi, deprem_senaryo_simulasyonu
from core.weather import fetch_turkiye_hava_durumu, hava_durumu_haritasi_olustur


CSV_PATH = "data/temiz_deprem_verisi.csv"
PUSH_DB_PATH = "data/push_tokens.db"
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"

# Basit bellek içi önbellek (mobil istemci yoğunluğunda API limitlerini korur)
_HAVA_CACHE: dict[int, tuple[float, pd.DataFrame]] = {}
_HAVA_TTL_SN = 600  # 10 dakika


def _init_push_db():
    os.makedirs(os.path.dirname(PUSH_DB_PATH), exist_ok=True)
    with sqlite3.connect(PUSH_DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS push_tokens (
                token TEXT PRIMARY KEY,
                iller_json TEXT NOT NULL DEFAULT '[]',
                min_mag REAL NOT NULL DEFAULT 3.5,
                hava_uyari INTEGER NOT NULL DEFAULT 1,
                aktif INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sent_alerts (
                alert_id TEXT PRIMARY KEY,
                sent_at TEXT NOT NULL
            )
        """)
        conn.commit()


_TR_MAP = str.maketrans("çğıöşüÇĞİIÖŞÜ", "cgiosucgiiosu")


def _tr_norm(val: str) -> str:
    return str(val).translate(_TR_MAP).lower().strip()


def _clean_records(df: pd.DataFrame) -> list[dict]:
    """NaN / Inf değerlerini JSON uyumlu None'a çevirir."""
    if df is None or df.empty:
        return []
    out = []
    for rec in df.to_dict(orient="records"):
        clean = {}
        for k, v in rec.items():
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                clean[k] = None
            elif pd.isna(v):
                clean[k] = None
            else:
                clean[k] = v
        out.append(clean)
    return out


def _load_deprem_df() -> pd.DataFrame:
    if not os.path.exists(CSV_PATH):
        return pd.DataFrame()
    df = pd.read_csv(CSV_PATH)
    if "tarih_tr" in df.columns:
        df["tarih_tr"] = df["tarih_tr"].astype(str)
    return df


def _get_hava_df(gun_index: int = 0) -> pd.DataFrame:
    gun_index = max(0, min(6, int(gun_index)))
    now = time.time()
    cached = _HAVA_CACHE.get(gun_index)
    if cached and (now - cached[0]) < _HAVA_TTL_SN:
        return cached[1]
    df_h = fetch_turkiye_hava_durumu(gun_index=gun_index)
    if df_h is not None and not df_h.empty:
        _HAVA_CACHE[gun_index] = (now, df_h)
    return df_h if df_h is not None else pd.DataFrame()


async def health(request: Request) -> JSONResponse:
    _init_push_db()
    df = _load_deprem_df()
    with sqlite3.connect(PUSH_DB_PATH) as conn:
        token_count = conn.execute("SELECT COUNT(*) FROM push_tokens WHERE aktif = 1").fetchone()[0]
    return JSONResponse({
        "status": "ok",
        "service": "AfetRadar TR — Coklu Afet Risk API",
        "version": "6.0.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "archive_records": int(len(df)),
        "active_push_devices": int(token_count),
        "endpoints": [
            "/api/health",
            "/api/depremler",
            "/api/hava",
            "/api/konum-risk",
            "/api/uyarilar",
            "/api/uyarilar.cap.xml",
            "/api/ogc/collections",
            "/api/ogc/collections/depremler/items",
            "/api/ogc/collections/faylar/items",
            "/api/harita/deprem",
            "/api/harita/hava",
            "/embed/turkiye",
            "/embed/il/{il_adi}",
            "/api/push/register",
            "/api/push/test",
        ],
    })


async def depremler(request: Request) -> JSONResponse:
    df = _load_deprem_df()
    if df.empty:
        return JSONResponse({"count": 0, "items": []})

    il = request.query_params.get("il", "").strip()
    oncelik = request.query_params.get("oncelik", "").strip()
    try:
        min_mag = float(request.query_params.get("min_mag", "0.0"))
    except ValueError:
        min_mag = 0.0
    try:
        limit = max(1, min(500, int(request.query_params.get("limit", "100"))))
    except ValueError:
        limit = 100

    res = df.copy()
    if il:
        il_n = _tr_norm(il)
        res = res[res["il"].astype(str).map(_tr_norm) == il_n]
    if oncelik:
        onc_n = _tr_norm(oncelik)
        res = res[res["oncelik"].astype(str).map(_tr_norm) == onc_n]
    if min_mag > 0 and "buyukluk" in res.columns:
        res = res[res["buyukluk"] >= min_mag]

    if "tarih_tr" in res.columns:
        sort_cols = ["tarih_tr"] + (["oncelik_skoru"] if "oncelik_skoru" in res.columns else [])
        res = res.sort_values(sort_cols, ascending=False)

    if "konsensus_kurum_sayisi" in res.columns and "kurum_sayisi" not in res.columns:
        res["kurum_sayisi"] = res["konsensus_kurum_sayisi"]

    cols = [
        c for c in [
            "tarih_tr", "il", "yer", "buyukluk", "derinlik", "enlem", "boylam",
            "tahmini_mmi", "tamp_seviye", "oncelik", "oncelik_skoru",
            "maruziyet_skoru", "en_yakin_fay", "fay_mesafesi_km", "kaynak",
            "konsensus_kurum_sayisi", "konsensus_kaynaklar", "kurum_sayisi",
        ]
        if c in res.columns
    ]
    res = res[cols].head(limit)

    return JSONResponse({
        "count": int(len(res)),
        "filters": {"il": il or None, "oncelik": oncelik or None, "min_mag": min_mag, "limit": limit},
        "items": _clean_records(res),
    })


async def hava(request: Request) -> JSONResponse:
    try:
        gun = max(0, min(6, int(request.query_params.get("gun", "0"))))
    except ValueError:
        gun = 0
    il = request.query_params.get("il", "").strip()

    try:
        df_h = _get_hava_df(gun)
    except Exception as e:
        return JSONResponse({"error": f"Hava verisi alınamadı: {e}", "count": 0, "items": []}, status_code=503)

    if df_h.empty:
        return JSONResponse({"gun": gun, "count": 0, "items": []})

    res = df_h.copy()
    if il:
        il_n = _tr_norm(il)
        res = res[res["il"].astype(str).map(_tr_norm) == il_n]

    res = res.sort_values(["uyari_oncelik", "hamle_kmh"], ascending=[False, False])
    ozet = {
        "kirmizi": int((df_h["uyari_oncelik"] == 3).sum()),
        "turuncu": int((df_h["uyari_oncelik"] == 2).sum()),
        "sari": int((df_h["uyari_oncelik"] == 1).sum()),
        "yesil": int((df_h["uyari_oncelik"] == 0).sum()),
    }
    return JSONResponse({
        "gun": gun,
        "ozet": ozet,
        "count": int(len(res)),
        "items": _clean_records(res),
    })


async def konum_risk(request: Request) -> JSONResponse:
    try:
        lat = float(request.query_params.get("lat", "41.0082"))
        lon = float(request.query_params.get("lon", "28.9784"))
        yaricap_km = max(5.0, min(250.0, float(request.query_params.get("yaricap_km", "50.0"))))
    except ValueError:
        return JSONResponse({"error": "Geçersiz lat/lon/yaricap_km parametresi"}, status_code=400)

    df = _load_deprem_df()
    karne = konum_risk_karnesi(lat, lon, df, yaricap_km=yaricap_km)
    yakin_df = karne.pop("yakin_df", pd.DataFrame())
    senaryo_df = deprem_senaryo_simulasyonu(karne["fay_mesafesi_km"], derinlik_km=10.0)

    return JSONResponse({
        "koordinat": {"lat": lat, "lon": lon},
        "karne": karne,
        "senaryo": _clean_records(senaryo_df),
        "yakin_depremler": _clean_records(yakin_df.head(20)) if not yakin_df.empty else [],
    })


async def uyarilar(request: Request) -> JSONResponse:
    """
    Mobil uygulama Push Bildirim akışı (Expo Push / FCM / APNs):
    - Son 48 saatteki M >= min_mag veya Kritik/TAMP S2+ depremler
    - Bugünün Kırmızı ve Turuncu MeteoUYARI illeri
    """
    try:
        min_mag = float(request.query_params.get("min_mag", "3.5"))
    except ValueError:
        min_mag = 3.5

    bildirimler = []
    df = _load_deprem_df()
    if not df.empty and "tarih_tr" in df.columns:
        tmp = df.copy()
        tmp["_dt"] = pd.to_datetime(tmp["tarih_tr"], format="mixed", errors="coerce")
        son_dt = tmp["_dt"].max()
        if pd.notna(son_dt):
            pencere = tmp[tmp["_dt"] >= (son_dt - pd.Timedelta(hours=48))]
            kritik_d = pencere[(pencere["buyukluk"] >= min_mag) | (pencere["oncelik"] == "Kritik")]
            kritik_d = kritik_d.sort_values(["_dt", "buyukluk"], ascending=False).head(15)
            for _, r in kritik_d.iterrows():
                bildirimler.append({
                    "id": f"eq_{str(r.get('tarih_tr', ''))[:16]}_{r['il']}_{float(r['buyukluk']):.1f}",
                    "tip": "DEPREM",
                    "il": str(r["il"]),
                    "buyukluk": float(r["buyukluk"]),
                    "seviye": "KRITIK" if r.get("oncelik") == "Kritik" or float(r["buyukluk"]) >= 4.5 else "YUKSEK",
                    "baslik": f"{r['il']} - {float(r['buyukluk']):.1f} M Deprem",
                    "mesaj": f"{r.get('yer', '')} | Derinlik: {float(r.get('derinlik', 0)):.1f} km | {r.get('tamp_seviye', '')}",
                    "tarih": str(r.get("tarih_tr", ""))[:19],
                    "lat": float(r["enlem"]),
                    "lon": float(r["boylam"]),
                    "kaynak": str(r.get("kaynak", "")),
                })

    try:
        df_h = _get_hava_df(0)
        if not df_h.empty:
            hava_alarm = df_h[df_h["uyari_oncelik"] >= 2].sort_values("uyari_oncelik", ascending=False).head(20)
            bugun_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            for _, r in hava_alarm.iterrows():
                bildirimler.append({
                    "id": f"wx_{bugun_str}_{r['il']}_{r['uyari_kodu']}",
                    "tip": "METEO_UYARI",
                    "il": str(r["il"]),
                    "seviye": "KIRMIZI" if int(r["uyari_oncelik"]) == 3 else "TURUNCU",
                    "baslik": f"{r['il']} - {r['uyari_kodu']} MeteoUYARI",
                    "mesaj": f"{r['durum']} | {r['uyari_sebebi']} | Rüzgar: {r['hamle_kmh']} km/s",
                    "tarih": bugun_str,
                    "lat": float(r["enlem"]),
                    "lon": float(r["boylam"]),
                    "kaynak": "AFAD/MGM MeteoUYARI (Open-Meteo)",
                })
    except Exception:
        pass

    return JSONResponse({
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_alerts": len(bildirimler),
        "alerts": bildirimler,
    })


async def push_register(request: Request) -> JSONResponse:
    """Mobil cihazın Expo Push Token'ını ve bildirim tercihlerini kaydeder veya siler."""
    _init_push_db()
    if request.method == "DELETE":
        token = request.query_params.get("token", "").strip()
        if not token:
            return JSONResponse({"error": "token parametresi gerekli"}, status_code=400)
        with sqlite3.connect(PUSH_DB_PATH) as conn:
            conn.execute("UPDATE push_tokens SET aktif = 0 WHERE token = ?", (token,))
            conn.commit()
        return JSONResponse({"status": "unregistered", "token": token})

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Geçersiz JSON gövdesi"}, status_code=400)

    token = str(body.get("token", "")).strip()
    if not token or len(token) < 10:
        return JSONResponse({"error": "Geçerli bir Expo Push Token gerekli"}, status_code=400)

    iller = body.get("iller", [])
    if not isinstance(iller, list):
        iller = []
    try:
        min_mag = max(2.0, min(7.0, float(body.get("min_mag", 3.5))))
    except (TypeError, ValueError):
        min_mag = 3.5
    hava_uyari = 1 if body.get("hava_uyari", True) else 0
    aktif = 1 if body.get("aktif", True) else 0
    now_iso = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(PUSH_DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO push_tokens (token, iller_json, min_mag, hava_uyari, aktif, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(token) DO UPDATE SET
                iller_json = excluded.iller_json,
                min_mag = excluded.min_mag,
                hava_uyari = excluded.hava_uyari,
                aktif = excluded.aktif,
                updated_at = excluded.updated_at
            """,
            (token, json.dumps(iller, ensure_ascii=False), min_mag, hava_uyari, aktif, now_iso),
        )
        conn.commit()

    return JSONResponse({
        "status": "registered",
        "token": token,
        "iller": iller,
        "min_mag": min_mag,
        "hava_uyari": bool(hava_uyari),
        "aktif": bool(aktif),
    })


async def push_test(request: Request) -> JSONResponse:
    """Belirtilen Expo Push Token'a anında test bildirimi gönderir."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Geçersiz JSON gövdesi"}, status_code=400)

    token = str(body.get("token", "")).strip()
    if not token.startswith("ExponentPushToken["):
        return JSONResponse(
            {"error": "Gerçek test bildirimi için 'ExponentPushToken[...]' formatında token gerekli"},
            status_code=400,
        )

    payload = {
        "to": token,
        "sound": "default",
        "title": "🌋 AfetRadar TR — Test Bildirimi",
        "body": "Anlık deprem ve MeteoUYARI bildirimleriniz başarıyla aktif edildi!",
        "data": {"screen": "uyari", "tip": "TEST"},
    }
    try:
        resp = requests.post(
            EXPO_PUSH_URL,
            json=payload,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            timeout=15,
        )
        return JSONResponse({"status": "sent", "expo_status": resp.status_code, "expo_response": resp.json()})
    except Exception as e:
        return JSONResponse({"error": f"Expo Push isteği başarısız: {e}"}, status_code=502)


async def harita_deprem(request: Request) -> HTMLResponse:
    """Mobil uygulama & Web önizleme için interaktif Esri + 983 GEM/MTA Diri Fay Folium haritası."""
    df = _load_deprem_df()
    if df.empty:
        return HTMLResponse("<html><body style='font-family:sans-serif;padding:24px;'>Deprem verisi bulunamadı.</body></html>")

    il = request.query_params.get("il", "").strip()
    try:
        min_mag = float(request.query_params.get("min_mag", "0.0"))
    except ValueError:
        min_mag = 0.0

    res = df.copy()
    if il:
        il_n = _tr_norm(il)
        res = res[res["il"].astype(str).map(_tr_norm) == il_n]
    if min_mag > 0 and "buyukluk" in res.columns:
        res = res[res["buyukluk"] >= min_mag]

    if res.empty:
        return HTMLResponse("<html><body style='font-family:sans-serif;padding:24px;'>Seçili filtreye uygun deprem bulunamadı.</body></html>")

    harita = interaktif_harita_olustur(res, dosya_adi=None, sessiz=True)
    if harita is None:
        return HTMLResponse("<html><body style='font-family:sans-serif;padding:24px;'>Harita oluşturulamadı.</body></html>")
    return HTMLResponse(harita.get_root().render())


async def harita_hava(request: Request) -> HTMLResponse:
    """Mobil uygulama & Web önizleme için 81 İl AFAD/MGM MeteoUYARI 4 renkli Folium haritası."""
    try:
        gun = max(0, min(6, int(request.query_params.get("gun", "0"))))
    except ValueError:
        gun = 0

    try:
        df_h = _get_hava_df(gun)
    except Exception as e:
        return HTMLResponse(f"<html><body style='font-family:sans-serif;padding:24px;'>Hava verisi alınamadı: {e}</body></html>")

    harita = hava_durumu_haritasi_olustur(df_h)
    if harita is None:
        return HTMLResponse("<html><body style='font-family:sans-serif;padding:24px;'>Hava haritası oluşturulamadı.</body></html>")
    return HTMLResponse(harita.get_root().render())


async def uyarilar_cap_xml(request: Request) -> Response:
    """
    OASIS Common Alerting Protocol (CAP v1.2 — CAP-TR uyumlu) XML acil uyarı akışı.
    AFAD, MGM ve uluslararası erken uyarı sistemleriyle doğrudan birlikte çalışabilir.
    """
    resp_json = await uyarilar(request)
    data = json.loads(resp_json.body)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    alert_id = f"urn:tr:afetradar:cap:{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    info_blocks = []
    for item in data.get("alerts", [])[:25]:
        tip = item.get("tip", "DEPREM")
        cat = "Geo" if tip == "DEPREM" else "Met"
        event = "Deprem Uyarısı" if tip == "DEPREM" else "Meteorolojik Uyarı (MeteoUYARI)"
        sev = "Severe" if item.get("seviye") in ("KRITIK", "KIRMIZI") else "Moderate"
        urg = "Immediate" if sev == "Severe" else "Expected"
        headline = xml_escape(str(item.get("baslik", "")))
        desc = xml_escape(str(item.get("mesaj", "")))
        il_ad = xml_escape(str(item.get("il", "Türkiye")))
        lat = float(item.get("lat", 39.0))
        lon = float(item.get("lon", 35.0))
        info_blocks.append(f"""  <info>
    <language>tr-TR</language>
    <category>{cat}</category>
    <event>{event}</event>
    <urgency>{urg}</urgency>
    <severity>{sev}</severity>
    <certainty>Observed</certainty>
    <senderName>AfetRadar TR (AFAD + Kandilli + USGS + Open-Meteo)</senderName>
    <headline>{headline}</headline>
    <description>{desc}</description>
    <area>
      <areaDesc>{il_ad}</areaDesc>
      <circle>{lat:.4f},{lon:.4f} 25.0</circle>
    </area>
  </info>""")

    if not info_blocks:
        info_blocks.append("""  <info>
    <language>tr-TR</language>
    <category>Geo</category>
    <event>Normal İzleme Durumu</event>
    <urgency>Past</urgency>
    <severity>Minor</severity>
    <certainty>Observed</certainty>
    <headline>Aktif Kritik Deprem veya Kırmızı/Turuncu MeteoUYARI Bulunmuyor</headline>
    <description>Türkiye genelinde rutin izleme sürmektedir.</description>
  </info>""")

    xml_str = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">\n'
        f"  <identifier>{alert_id}</identifier>\n"
        "  <sender>afetradar-tr@platform.local</sender>\n"
        f"  <sent>{now_iso}</sent>\n"
        "  <status>Actual</status>\n"
        "  <msgType>Alert</msgType>\n"
        "  <scope>Public</scope>\n"
        + "\n".join(info_blocks)
        + "\n</alert>\n"
    )
    return Response(content=xml_str, media_type="application/xml; charset=utf-8")


async def ogc_collections(request: Request) -> JSONResponse:
    """OGC API - Features koleksiyon dizini (QGIS / ArcGIS / AYDES / TUCBS uyumlu)."""
    return JSONResponse({
        "collections": [
            {
                "id": "depremler",
                "title": "Türkiye Deprem Kataloğu (TUCBS Doğal Risk Bölgeleri)",
                "description": "AFAD + Kandilli + USGS konsensüs doğrulamalı, TAMP/MMI ve HEI skorlu deprem kayıtları (EPSG:4326).",
                "crs": ["http://www.opengis.net/def/crs/OGC/1.3/CRS84"],
                "links": [{"rel": "items", "type": "application/geo+json", "href": "/api/ogc/collections/depremler/items"}],
            },
            {
                "id": "faylar",
                "title": "Türkiye Diri Fay Segmentleri (983 GEM/MTA Segmenti)",
                "description": "Yüksek çözünürlüklü Türkiye diri fay hatları (EPSG:4326).",
                "crs": ["http://www.opengis.net/def/crs/OGC/1.3/CRS84"],
                "links": [{"rel": "items", "type": "application/geo+json", "href": "/api/ogc/collections/faylar/items"}],
            },
        ]
    })


async def ogc_depremler_items(request: Request) -> JSONResponse:
    """OGC API - Features: Depremler koleksiyonunu standart GeoJSON FeatureCollection olarak döndürür."""
    df = _load_deprem_df()
    try:
        min_mag = float(request.query_params.get("min_mag", "2.0"))
    except ValueError:
        min_mag = 2.0
    try:
        limit = max(1, min(1000, int(request.query_params.get("limit", "250"))))
    except ValueError:
        limit = 250

    features = []
    if not df.empty:
        sub = df[df["buyukluk"] >= min_mag].sort_values("tarih_tr", ascending=False).head(limit)
        for idx, rec in enumerate(_clean_records(sub), 1):
            lat, lon = rec.get("enlem"), rec.get("boylam")
            if lat is None or lon is None:
                continue
            features.append({
                "type": "Feature",
                "id": f"tr_eq_{idx}",
                "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                "properties": {
                    "tucbs_tema": "DogalRiskBolgeleri",
                    "tarih_tr": rec.get("tarih_tr"),
                    "il": rec.get("il"),
                    "yer": rec.get("yer"),
                    "buyukluk_mw": rec.get("buyukluk"),
                    "derinlik_km": rec.get("derinlik"),
                    "tahmini_mmi": rec.get("tahmini_mmi"),
                    "tamp_seviye": rec.get("tamp_seviye"),
                    "oncelik": rec.get("oncelik"),
                    "fay_mesafesi_km": rec.get("fay_mesafesi_km"),
                    "en_yakin_fay": rec.get("en_yakin_fay"),
                    "kaynak": rec.get("kaynak"),
                },
            })
    return JSONResponse(
        {
            "type": "FeatureCollection",
            "timeStamp": datetime.now(timezone.utc).isoformat(),
            "numberReturned": len(features),
            "features": features,
        },
        media_type="application/geo+json",
    )


async def ogc_faylar_items(request: Request) -> JSONResponse:
    """OGC API - Features: 983 GEM/MTA Diri Fay segmentini GeoJSON FeatureCollection olarak döndürür."""
    fc = FAULT_DATA if isinstance(FAULT_DATA, dict) else {"type": "FeatureCollection", "features": []}
    return JSONResponse(fc, media_type="application/geo+json")


async def embed_turkiye(request: Request) -> HTMLResponse:
    """Haber siteleri ve belediye portalları için gömülebilir Türkiye canlı deprem widget'ı."""
    df = _load_deprem_df()
    tema = request.query_params.get("tema", "light")
    try:
        limit = max(1, min(15, int(request.query_params.get("limit", "5"))))
    except ValueError:
        limit = 5
    html_str = embed_widget_html_uret(df, il_adi="", tema=tema, limit=limit)
    return HTMLResponse(html_str)


async def embed_il(request: Request) -> HTMLResponse:
    """Belirli bir il için gömülebilir canlı deprem + MeteoUYARI iframe widget'ı."""
    il_adi = str(request.path_params.get("il_adi", "")).strip()
    tema = request.query_params.get("tema", "light")
    try:
        limit = max(1, min(15, int(request.query_params.get("limit", "5"))))
    except ValueError:
        limit = 5

    df = _load_deprem_df()
    il_n = _tr_norm(il_adi)
    sub = df[df["il"].astype(str).map(_tr_norm) == il_n] if (not df.empty and il_n) else df
    gercek_il = str(sub.iloc[0]["il"]) if not sub.empty else il_adi

    hava_row = None
    try:
        df_h = _get_hava_df(0)
        if not df_h.empty and il_n:
            sh = df_h[df_h["il"].astype(str).map(_tr_norm) == il_n]
            if not sh.empty:
                hava_row = sh.iloc[0].to_dict()
                gercek_il = str(sh.iloc[0]["il"])
    except Exception:
        pass

    html_str = embed_widget_html_uret(sub, il_adi=gercek_il, tema=tema, limit=limit, hava_row=hava_row)
    return HTMLResponse(html_str)


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/depremler", depremler, methods=["GET"]),
    Route("/api/hava", hava, methods=["GET"]),
    Route("/api/konum-risk", konum_risk, methods=["GET"]),
    Route("/api/uyarilar", uyarilar, methods=["GET"]),
    Route("/api/uyarilar.cap.xml", uyarilar_cap_xml, methods=["GET"]),
    Route("/api/ogc/collections", ogc_collections, methods=["GET"]),
    Route("/api/ogc/collections/depremler/items", ogc_depremler_items, methods=["GET"]),
    Route("/api/ogc/collections/faylar/items", ogc_faylar_items, methods=["GET"]),
    Route("/api/harita/deprem", harita_deprem, methods=["GET"]),
    Route("/api/harita/hava", harita_hava, methods=["GET"]),
    Route("/embed/turkiye", embed_turkiye, methods=["GET"]),
    Route("/embed/il/{il_adi}", embed_il, methods=["GET"]),
    Route("/api/push/register", push_register, methods=["POST", "DELETE"]),
    Route("/api/push/test", push_test, methods=["POST"]),
]

middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
]

app = Starlette(debug=False, routes=routes, middleware=middleware)


if __name__ == "__main__":
    import uvicorn
    host = os.environ.get("API_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("api:app", host=host, port=port, reload=False)
