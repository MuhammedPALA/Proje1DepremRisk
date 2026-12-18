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
import requests
import pandas as pd

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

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
        "version": "3.1.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "archive_records": int(len(df)),
        "active_push_devices": int(token_count),
        "endpoints": [
            "/api/health",
            "/api/depremler",
            "/api/hava",
            "/api/konum-risk",
            "/api/uyarilar",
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
        res = res[res["il"].astype(str).str.lower() == il.lower()]
    if oncelik:
        res = res[res["oncelik"].astype(str).str.lower() == oncelik.lower()]
    if min_mag > 0 and "buyukluk" in res.columns:
        res = res[res["buyukluk"] >= min_mag]

    if "tarih_tr" in res.columns:
        sort_cols = ["tarih_tr"] + (["oncelik_skoru"] if "oncelik_skoru" in res.columns else [])
        res = res.sort_values(sort_cols, ascending=False)

    cols = [
        c for c in [
            "tarih_tr", "il", "yer", "buyukluk", "derinlik", "enlem", "boylam",
            "tahmini_mmi", "tamp_seviye", "oncelik", "oncelik_skoru",
            "maruziyet_skoru", "en_yakin_fay", "fay_mesafesi_km", "kaynak", "kurum_sayisi",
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
        res = res[res["il"].astype(str).str.lower() == il.lower()]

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
        tmp["_dt"] = pd.to_datetime(tmp["tarih_tr"], errors="coerce")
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
        res = res[res["il"].astype(str).str.lower() == il.lower()]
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


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/depremler", depremler, methods=["GET"]),
    Route("/api/hava", hava, methods=["GET"]),
    Route("/api/konum-risk", konum_risk, methods=["GET"]),
    Route("/api/uyarilar", uyarilar, methods=["GET"]),
    Route("/api/harita/deprem", harita_deprem, methods=["GET"]),
    Route("/api/harita/hava", harita_hava, methods=["GET"]),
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
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("api:app", host="0.0.0.0", port=port, reload=False)
