"""
Türkiye Çoklu Afet Risk Platformu — Mobil Uygulama & Harici İstemci JSON REST API

Flutter, React Native, Swift/Kotlin veya PWA mobil uygulamaların doğrudan tüketebileceği
hafif, CORS destekli, standart JSON uç noktaları sağlar.

Çalıştırma:
    .venv/bin/uvicorn api:app --host 0.0.0.0 --port 8000 --reload

Uç Noktalar:
    GET /api/health
    GET /api/depremler?il=Balıkesir&min_mag=2.5&limit=50
    GET /api/hava?gun=0
    GET /api/konum-risk?lat=41.0082&lon=28.9784&yaricap_km=50
    GET /api/uyarilar?min_mag=3.5
"""
import os
import time
import math
from datetime import datetime, timezone
import pandas as pd

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from core.models import konum_risk_karnesi, deprem_senaryo_simulasyonu
from core.weather import fetch_turkiye_hava_durumu


CSV_PATH = "data/temiz_deprem_verisi.csv"

# Basit bellek içi önbellek (mobil istemci yoğunluğunda API limitlerini korur)
_HAVA_CACHE: dict[int, tuple[float, pd.DataFrame]] = {}
_HAVA_TTL_SN = 600  # 10 dakika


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
    df = _load_deprem_df()
    return JSONResponse({
        "status": "ok",
        "service": "Turkiye Coklu Afet Risk API",
        "version": "3.0.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "archive_records": int(len(df)),
        "endpoints": [
            "/api/health",
            "/api/depremler",
            "/api/hava",
            "/api/konum-risk",
            "/api/uyarilar",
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
    Mobil uygulama Push Bildirim akışı (FCM / APNs entegrasyonu için):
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
                    "tip": "DEPREM",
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
            for _, r in hava_alarm.iterrows():
                bildirimler.append({
                    "tip": "METEO_UYARI",
                    "seviye": "KIRMIZI" if int(r["uyari_oncelik"]) == 3 else "TURUNCU",
                    "baslik": f"{r['il']} - {r['uyari_kodu']} MeteoUYARI",
                    "mesaj": f"{r['durum']} | {r['uyari_sebebi']} | Rüzgar: {r['hamle_kmh']} km/s",
                    "tarih": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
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


routes = [
    Route("/api/health", health),
    Route("/api/depremler", depremler),
    Route("/api/hava", hava),
    Route("/api/konum-risk", konum_risk),
    Route("/api/uyarilar", uyarilar),
]

middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )
]

app = Starlette(debug=False, routes=routes, middleware=middleware)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=False)
