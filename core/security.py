"""
Proje 1 (AFAD Kurumsal Faz 4) - CBDDO 2019/12 Güvenlik Katmanı
1. SIEM Uyumlu Değiştirilemez JSON Denetim İzi (Audit Log — SHA-256 zincirli)
2. Kurum İçi Opsiyonel RBAC (Rol Tabanlı Erişim Kontrolü)
   Varsayılan: AFETRADAR_RBAC_ENABLED=false (halka açık demo modu)
   Kurum içi:  AFETRADAR_RBAC_ENABLED=true  (İzleyici / Analist / Operatör / Yönetici)
"""
import os
import json
import hashlib
from datetime import datetime, timezone

AUDIT_LOG_PATH = os.environ.get("AFETRADAR_AUDIT_LOG", "outputs/audit_siem.jsonl")

ROLLER = {
    "izleyici": {"ad": "İzleyici", "yetkiler": ["harita", "hava", "analiz"]},
    "analist": {"ad": "Sismoloji Analisti", "yetkiler": ["harita", "hava", "analiz", "sismik", "konum", "tablo"]},
    "operator": {"ad": "Nöbetçi AFAD Operatörü", "yetkiler": ["harita", "hava", "analiz", "sismik", "konum", "tablo", "push", "cap"]},
    "yonetici": {"ad": "Kurum Yöneticisi", "yetkiler": ["*"]},
}


def _son_hash_oku(log_path: str) -> str:
    if not os.path.exists(log_path):
        return "GENESIS"
    try:
        with open(log_path, "rb") as f:
            lines = f.read().splitlines()
            if not lines:
                return "GENESIS"
            last = json.loads(lines[-1].decode("utf-8"))
            return str(last.get("chain_sha256", "GENESIS"))
    except Exception:
        return "GENESIS"


def audit_log_yaz(
    event: str,
    actor: str = "anonymous",
    role: str = "public",
    detail: dict | None = None,
    severity: str = "INFO",
    log_path: str = AUDIT_LOG_PATH,
) -> dict:
    """
    CBDDO 2019/12 & SIEM (Elastic/Splunk/Wazuh) uyumlu JSON Lines denetim kaydı yazar.
    Her kayıt bir önceki kaydın SHA-256 özetini içerir (tamper-evident hash chain).
    """
    os.makedirs(os.path.dirname(log_path) if os.path.dirname(log_path) else ".", exist_ok=True)
    prev_hash = _son_hash_oku(log_path)
    kayit = {
        "@timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "afetradar-tr",
        "event": event,
        "severity": severity.upper(),
        "actor": actor,
        "role": role,
        "detail": detail or {},
        "prev_sha256": prev_hash,
    }
    raw_str = json.dumps(kayit, sort_keys=True, ensure_ascii=False)
    kayit["chain_sha256"] = hashlib.sha256(raw_str.encode("utf-8")).hexdigest()

    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return kayit


def audit_zincir_dogrula(log_path: str = AUDIT_LOG_PATH) -> tuple[bool, int]:
    """SIEM denetim log dosyasının değiştirilmediğini SHA-256 zinciri üzerinden doğrular."""
    if not os.path.exists(log_path):
        return True, 0
    prev = "GENESIS"
    sayac = 0
    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if obj.get("prev_sha256") != prev:
                return False, sayac
            recorded_hash = obj.pop("chain_sha256", "")
            expected = hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
            if recorded_hash != expected:
                return False, sayac
            prev = recorded_hash
            sayac += 1
    return True, sayac


def rbac_yetkili_mi(role: str, kaynak: str) -> bool:
    info = ROLLER.get(role)
    if not info:
        return False
    yetkiler = info["yetkiler"]
    return ("*" in yetkiler) or (kaynak in yetkiler)
