"""
Proje 1 - Veri Çekme, Temizleme ve 3 Kurumlu Çapraz Doğrulama Motoru
Kaynaklar: AFAD (Son 7 Gün M>=2.0 + Son 12 Ay M>=3.0), Kandilli (KOERI), USGS (Son 12 Ay M>=3.0)
"""
import math
from datetime import datetime, timedelta, timezone
import requests
import pandas as pd
import numpy as np

from core.geo import ILLER_81, koordinattan_il_bul


def safe_series(df, candidates, default=""):
    for col in candidates:
        if col in df.columns:
            return df[col].astype(str)
    return pd.Series([default] * len(df), index=df.index, dtype=object)


def safe_numeric(df, candidates):
    for col in candidates:
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce")
    return pd.Series([float("nan")] * len(df), index=df.index, dtype=float)


def fetch_afad_recent(days=7, minmag=2.0):
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    url = "https://deprem.afad.gov.tr/apiv2/event/filter"
    params = {
        "start": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "end": end.strftime("%Y-%m-%dT%H:%M:%S"),
        "minmag": minmag,
        "limit": 10000,
        "format": "json",
        "orderby": "timedesc",
    }
    try:
        print(f"AFAD (Son {days} gün, M>={minmag}): {params['start']} -> {params['end']} çekiliyor...")
    except OSError:
        pass
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    data = r.json()
    events = data if isinstance(data, list) else data.get("events", data.get("result", []))
    try:
        print(f"AFAD ham kayıt: {len(events)}")
    except OSError:
        pass
    df = pd.DataFrame(events)
    df["kaynak"] = "AFAD"
    return df


def fetch_afad_history(months=12, minmag=3.0):
    """Homojen 12 aylık M>=3.0 Türkiye tamlığı için AFAD 12 aylık geçmiş verisini çeker."""
    return fetch_afad_recent(days=30 * months, minmag=minmag)


def fetch_usgs_history(months=12, minmag=3.0):
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=30 * months)
    url = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    params = {
        "format": "geojson",
        "starttime": start.strftime("%Y-%m-%d"),
        "endtime": end.strftime("%Y-%m-%d"),
        "minmagnitude": minmag,
        "minlatitude": 35.0,
        "maxlatitude": 42.5,
        "minlongitude": 26.0,
        "maxlongitude": 45.0,
        "orderby": "time",
        "limit": 20000,
    }
    try:
        print(f"USGS (Son {months} ay, M>={minmag}): {params['starttime']} -> {params['endtime']} çekiliyor...")
    except OSError:
        pass
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    feats = r.json().get("features", [])
    try:
        print(f"USGS ham kayıt: {len(feats)}")
    except OSError:
        pass
    rows = []
    for f in feats:
        p = f.get("properties", {})
        g = f.get("geometry", {})
        coords = g.get("coordinates", [None, None, None])
        rows.append({
            "date": p.get("time"),
            "magnitude": p.get("mag"),
            "latitude": coords[1] if len(coords) > 1 else None,
            "longitude": coords[0] if len(coords) > 0 else None,
            "depth": coords[2] if len(coords) > 2 else None,
            "location": p.get("place", ""),
            "province": "",
        })
    df = pd.DataFrame(rows)
    df["kaynak"] = "USGS"
    return df


def fetch_emsc_recent(days: int = 14, minmag: float = 2.0) -> pd.DataFrame:
    """EMSC (Avrupa-Akdeniz Sismoloji Merkezi — SeismicPortal FDSN) canlı Türkiye depremlerini çeker."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=int(days))
    url = "https://www.seismicportal.eu/fdsnws/event/1/query"
    params = {
        "format": "json",
        "start": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "end": end.strftime("%Y-%m-%dT%H:%M:%S"),
        "minmag": float(minmag),
        "minlat": 35.0,
        "maxlat": 42.5,
        "minlon": 26.0,
        "maxlon": 45.0,
        "limit": 2000,
    }
    try:
        print(f"EMSC (Son {days} gün, M>={minmag}): {params['start']} -> {params['end']} çekiliyor...")
    except OSError:
        pass
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    feats = r.json().get("features", [])
    try:
        print(f"EMSC ham kayıt: {len(feats)}")
    except OSError:
        pass
    rows = []
    for f in feats:
        p = f.get("properties", {})
        g = f.get("geometry", {})
        coords = g.get("coordinates", [None, None, None])
        raw_depth = p.get("depth")
        if raw_depth is None and len(coords) > 2 and coords[2] is not None:
            raw_depth = abs(float(coords[2]))
        rows.append({
            "date": p.get("time"),
            "magnitude": p.get("mag"),
            "latitude": p.get("lat", coords[1] if len(coords) > 1 else None),
            "longitude": p.get("lon", coords[0] if len(coords) > 0 else None),
            "depth": abs(float(raw_depth)) if raw_depth is not None else 10.0,
            "location": p.get("flynn_region", ""),
            "province": "",
        })
    df = pd.DataFrame(rows)
    df["kaynak"] = "EMSC"
    return df


def fetch_usgs_tarihsel_5yil(yil_sayisi: int = 5, minmag: float = 4.0) -> pd.DataFrame:
    """USGS FDSN üzerinden son N yılın (varsayılan 5 yıl) M >= 4.0 Türkiye tarihsel kataloğunu çeker."""
    ham = fetch_usgs_history(months=int(yil_sayisi) * 12, minmag=float(minmag))
    temiz = clean_df(ham)
    if temiz.empty:
        return temiz
    tr = temiz[temiz["il"] != "Bilinmiyor / Yurt Dışı"].copy()
    tr["yil"] = pd.to_datetime(tr["tarih_tr"], format="mixed", errors="coerce").dt.year
    return tr.dropna(subset=["yil"]).copy()


def fetch_kandilli(minmag=2.0):
    url = "http://www.koeri.boun.edu.tr/scripts/lst0.asp"
    try:
        print("Kandilli Rasathanesi son 500 deprem çekiliyor...")
    except OSError:
        pass
    r = requests.get(url, timeout=25)
    r.raise_for_status()
    lines = r.content.decode("windows-1254", errors="ignore").splitlines()
    in_data = False
    rows = []
    for line in lines:
        if "--------------" in line:
            in_data = True
            continue
        if in_data and line.strip().startswith("</pre>"):
            break
        if in_data and len(line) >= 60:
            parts = line.split()
            if len(parts) >= 8:
                date_str = parts[0].replace(".", "-") + " " + parts[1]
                try:
                    lat, lon, depth = float(parts[2]), float(parts[3]), float(parts[4])
                except ValueError:
                    continue
                mags = []
                for p in parts[5:8]:
                    try:
                        mags.append(float(p))
                    except ValueError:
                        pass
                mag = max(mags) if mags else float("nan")
                if math.isnan(mag) or mag < minmag:
                    continue
                loc_str = " ".join(parts[8:-1]) if len(parts) > 9 else parts[8]
                rows.append({
                    "date": date_str,
                    "magnitude": mag,
                    "latitude": lat,
                    "longitude": lon,
                    "depth": depth,
                    "location": loc_str,
                    "province": "",
                    "kaynak": "Kandilli",
                })
    df = pd.DataFrame(rows)
    try:
        print(f"Kandilli M>={minmag} kayıt sayısı: {len(df)}")
    except OSError:
        pass
    return df


def clean_df(df):
    if df is None or df.empty:
        return pd.DataFrame(columns=["tarih","tarih_tr","buyukluk","derinlik","enlem","boylam","yer","il","saat","ay","kaynak"])
    df = df.copy()
    if "kaynak" not in df.columns:
        df["kaynak"] = "Bilinmiyor"

    date_col = next((c for c in df.columns if c.lower() in ["date", "time", "eventdate"]), None)
    if date_col:
        if df["kaynak"].iloc[0] == "Kandilli":
            df["tarih_tr"] = pd.to_datetime(df[date_col], format="mixed", errors="coerce")
            df["tarih"] = df["tarih_tr"].dt.tz_localize("Europe/Istanbul", ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
        else:
            try:
                sample = pd.to_numeric(df[date_col].iloc[0], errors="coerce")
                if pd.notna(sample) and sample > 1e12:
                    df["tarih"] = pd.to_datetime(df[date_col], unit="ms", utc=True, errors="coerce")
                else:
                    df["tarih"] = pd.to_datetime(df[date_col], format="mixed", utc=True, errors="coerce")
            except Exception:
                df["tarih"] = pd.to_datetime(df[date_col], utc=True, errors="coerce")
            df["tarih_tr"] = df["tarih"].dt.tz_convert("Europe/Istanbul").dt.tz_localize(None)
    else:
        df["tarih"] = pd.NaT
        df["tarih_tr"] = pd.NaT

    df["buyukluk"] = safe_numeric(df, ["magnitude", "mag"])
    df["derinlik"] = safe_numeric(df, ["depth"])
    df["enlem"] = safe_numeric(df, ["latitude", "lat"])
    df["boylam"] = safe_numeric(df, ["longitude", "lon", "lng"])
    df["yer"] = safe_series(df, ["location", "place"], default="")

    df = df.dropna(subset=["tarih", "buyukluk", "enlem", "boylam"])
    df["saat"] = df["tarih_tr"].dt.hour
    df["ay"] = df["tarih_tr"].dt.to_period("M").astype(str)

    iller = []
    for _, row in df.iterrows():
        lat, lon, prov = row["enlem"], row["boylam"], str(row.get("province", ""))
        if prov and prov in ILLER_81:
            iller.append(prov)
        else:
            iller.append(koordinattan_il_bul(lat, lon))
    df["il"] = iller
    return df


def tekillestir(df):
    if df.empty:
        return df
    df = df.copy()
    priority_map = {"AFAD": 0, "Kandilli": 1, "EMSC": 2, "USGS": 3}
    df["kaynak_oncelik"] = df["kaynak"].map(lambda x: priority_map.get(x, 4))
    df = df.sort_values(["tarih", "kaynak_oncelik"]).reset_index(drop=True)

    n = len(df)
    tutulacak = [True] * n
    # Timezone-aware series -> UTC nanosecond numpy array (Pandas 4 uyumlu)
    times = df["tarih"].dt.tz_convert("UTC").dt.tz_localize(None).to_numpy()
    lats = df["enlem"].values
    lons = df["boylam"].values
    mags = df["buyukluk"].values
    srcs = df["kaynak"].values
    prios = df["kaynak_oncelik"].values

    kurum_setleri = []
    prev_mag_diffs = []
    has_prev_kons = "konsensus_kaynaklar" in df.columns
    has_prev_diff = "mag_farki_max" in df.columns
    for i in range(n):
        s = {str(srcs[i])}
        if has_prev_kons:
            pk = df["konsensus_kaynaklar"].iloc[i]
            if pd.notna(pk) and str(pk).strip():
                s.update(k.strip() for k in str(pk).split("+") if k.strip())
        kurum_setleri.append(s)
        pdiff = float(df["mag_farki_max"].iloc[i]) if (has_prev_diff and pd.notna(df["mag_farki_max"].iloc[i])) else 0.0
        prev_mag_diffs.append(pdiff)

    mag_listeleri = [[float(mags[i])] for i in range(n)]

    for i in range(n):
        if not tutulacak[i]:
            continue
        t1, lat1, lon1, p1 = times[i], lats[i], lons[i], prios[i]
        for j in range(i + 1, min(i + 40, n)):
            if not tutulacak[j]:
                continue
            dt_sec = abs((times[j] - t1) / np.timedelta64(1, "s"))
            if dt_sec > 180:
                break
            if abs(lats[j] - lat1) < 0.25 and abs(lons[j] - lon1) < 0.25:
                if prios[j] < p1:
                    kurum_setleri[j].update(kurum_setleri[i])
                    mag_listeleri[j].extend(mag_listeleri[i])
                    prev_mag_diffs[j] = max(prev_mag_diffs[j], prev_mag_diffs[i])
                    tutulacak[i] = False
                    break
                else:
                    kurum_setleri[i].update(kurum_setleri[j])
                    mag_listeleri[i].extend(mag_listeleri[j])
                    prev_mag_diffs[i] = max(prev_mag_diffs[i], prev_mag_diffs[j])
                    tutulacak[j] = False

    df["konsensus_kurum_sayisi"] = [len(s) for s in kurum_setleri]
    df["konsensus_kaynaklar"] = ["+".join(sorted(s)) for s in kurum_setleri]
    df["mag_farki_max"] = [
        round(max(prev_mag_diffs[i], (max(ml) - min(ml)) if len(ml) > 1 else 0.0), 2)
        for i, ml in enumerate(mag_listeleri)
    ]

    before = len(df)
    df = df[tutulacak].drop(columns=["kaynak_oncelik"]).reset_index(drop=True)
    try:
        print(f"Tekilleştirme: {before} -> {len(df)} (çift kayıt {before - len(df)} birleştirildi; çoklu kurum teyidi: {(df['konsensus_kurum_sayisi'] >= 2).sum()})")
    except OSError:
        pass
    return df
