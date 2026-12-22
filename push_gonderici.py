"""
AfetRadar TR — Anlık Push Bildirim Dağıtıcısı (Expo Push API -> APNs + FCM)

Kayıtlı mobil cihazların tercihlerini (`data/push_tokens.db`) okur,
henüz gönderilmemiş Kritik Deprem ve Kırmızı/Turuncu MeteoUYARI olaylarını
Expo Push Service üzerinden toplu (100'lü paket) olarak gönderir.

Kullanım:
    .venv/bin/python push_gonderici.py
"""
import json
import sqlite3
from datetime import datetime, timezone
import requests
import pandas as pd

from api import CSV_PATH, PUSH_DB_PATH, EXPO_PUSH_URL, _init_push_db, _tr_norm
from core.weather import fetch_turkiye_hava_durumu


def _gonderilmis_mi(conn: sqlite3.Connection, alert_id: str) -> bool:
    row = conn.execute("SELECT 1 FROM sent_alerts WHERE alert_id = ?", (alert_id,)).fetchone()
    return row is not None


def _isaretle_gonderildi(conn: sqlite3.Connection, alert_id: str):
    conn.execute(
        "INSERT OR IGNORE INTO sent_alerts (alert_id, sent_at) VALUES (?, ?)",
        (alert_id, datetime.now(timezone.utc).isoformat()),
    )


def _expo_toplu_gonder(mesajlar: list[dict]) -> int:
    if not mesajlar:
        return 0
    gonderilen = 0
    for i in range(0, len(mesajlar), 100):
        paket = mesajlar[i:i + 100]
        try:
            r = requests.post(
                EXPO_PUSH_URL,
                json=paket,
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=20,
            )
            if r.status_code == 200:
                gonderilen += len(paket)
        except Exception as e:
            print(f"Expo Push paket hatası: {e}")
    return gonderilen


def push_bildirimleri_dagit(dry_run: bool = False) -> dict:
    _init_push_db()
    with sqlite3.connect(PUSH_DB_PATH) as conn:
        cihazlar = conn.execute(
            "SELECT token, iller_json, min_mag, hava_uyari FROM push_tokens WHERE aktif = 1"
        ).fetchall()

        if not cihazlar:
            print("Kayıtlı aktif mobil cihaz yok, push dağıtımı atlandı.")
            return {"devices": 0, "messages_queued": 0, "messages_sent": 0}

        aday_olaylar = []

        # 1) Son 6 saatteki depremler
        try:
            df = pd.read_csv(CSV_PATH)
            if not df.empty and "tarih_tr" in df.columns:
                df["_dt"] = pd.to_datetime(df["tarih_tr"], errors="coerce")
                son_dt = df["_dt"].max()
                if pd.notna(son_dt):
                    yeni_df = df[df["_dt"] >= (son_dt - pd.Timedelta(hours=6))]
                    for _, r in yeni_df.iterrows():
                        mag = float(r["buyukluk"])
                        il = str(r["il"])
                        aid = f"eq_{str(r['tarih_tr'])[:16]}_{il}_{mag:.1f}"
                        if _gonderilmis_mi(conn, aid):
                            continue
                        aday_olaylar.append({
                            "id": aid,
                            "tip": "DEPREM",
                            "il": il,
                            "mag": mag,
                            "kritik": r.get("oncelik") == "Kritik",
                            "title": f"🌋 {il} — {mag:.1f} M Deprem",
                            "body": f"{r.get('yer', '')} | Derinlik: {float(r.get('derinlik', 0)):.1f} km | {r.get('tamp_seviye', '')}",
                            "data": {"screen": "uyari", "tip": "DEPREM", "il": il, "mag": mag},
                        })
        except Exception as e:
            print(f"Deprem tarama hatası: {e}")

        # 2) Bugünün Kırmızı / Turuncu MeteoUYARI illeri
        try:
            df_h = fetch_turkiye_hava_durumu(gun_index=0)
            bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            if df_h is not None and not df_h.empty:
                for _, r in df_h[df_h["uyari_oncelik"] >= 2].iterrows():
                    il = str(r["il"])
                    renk = str(r["uyari_kodu"])
                    aid = f"wx_{bugun}_{il}_{renk}"
                    if _gonderilmis_mi(conn, aid):
                        continue
                    aday_olaylar.append({
                        "id": aid,
                        "tip": "METEO_UYARI",
                        "il": il,
                        "mag": 0.0,
                        "kritik": True,
                        "title": f"🌦️ {il} — {renk} MeteoUYARI",
                        "body": f"{r['durum']} | {r['uyari_sebebi']} | Rüzgar: {r['hamle_kmh']} km/s",
                        "data": {"screen": "hava", "tip": "METEO_UYARI", "il": il},
                    })
        except Exception as e:
            print(f"Hava tarama hatası: {e}")

        mesajlar = []
        isaretlenecek_idler = set()
        for olay in aday_olaylar:
            for token, iller_json, min_mag, hava_uyari in cihazlar:
                try:
                    secili_iller = [_tr_norm(x) for x in json.loads(iller_json or "[]")]
                except Exception:
                    secili_iller = []

                il_uygun = (not secili_iller) or (_tr_norm(olay["il"]) in secili_iller)
                if not il_uygun:
                    continue

                if olay["tip"] == "DEPREM":
                    if olay["mag"] < float(min_mag) and not olay["kritik"]:
                        continue
                elif olay["tip"] == "METEO_UYARI":
                    if not hava_uyari:
                        continue

                if token.startswith("ExponentPushToken["):
                    mesajlar.append({
                        "to": token,
                        "sound": "default",
                        "priority": "high",
                        "title": olay["title"],
                        "body": olay["body"],
                        "data": olay["data"],
                    })
                    isaretlenecek_idler.add(olay["id"])

        gonderilen = 0 if dry_run else _expo_toplu_gonder(mesajlar)
        if not dry_run:
            for aid in isaretlenecek_idler:
                _isaretle_gonderildi(conn, aid)
            conn.commit()

    sonuc = {"devices": len(cihazlar), "messages_queued": len(mesajlar), "messages_sent": gonderilen}
    print(f"Push dağıtım özeti: {sonuc}")
    return sonuc


if __name__ == "__main__":
    push_bildirimleri_dagit()
