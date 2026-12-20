"""
Proje 1 (AFAD Kurumsal Faz 1) - TAMP (Türkiye Afet Müdahale Planı)
23 Afet Çalışma Grubu, Ana Çözüm Ortağı Bakanlıklar ve S1-S4 Müdahale Seviyesi Aktivasyon Matrisi.
"""
import pandas as pd

TAMP_SEVIYELERI = {
    "S1": {
        "baslik": "Seviye 1 (S1) — Yerel Müdahale",
        "kapsam": "Olay il sınırları içindedir; İl AFAD Merkezi ve yerel çalışma gruplarının imkânları yeterlidir.",
        "destek": "İl içi mevcut yerel kapasite",
        "esik": "MMI V–VI veya 4.5 ≤ M < 5.5 (yerel etki)",
        "renk": "#F59E0B",
    },
    "S2": {
        "baslik": "Seviye 2 (S2) — Bölgesel / Destek İller",
        "kapsam": "İl kapasitesi yetersiz kalır; TAMP 1. ve 2. Grup Destek İllerin çalışma grupları bölgeye sevk edilir.",
        "destek": "1. ve 2. Grup Destek İller (Bölgesel takviye)",
        "esik": "MMI VI–VII veya 5.5 ≤ M < 6.3",
        "renk": "#EA580C",
    },
    "S3": {
        "baslik": "Seviye 3 (S3) — Ulusal Müdahale",
        "kapsam": "Birden fazla il etkilenir; AFAD Başkanlığı koordinasyonunda tüm ulusal kapasite seferber edilir.",
        "destek": "Tüm 81 İl & Ulusal Bakanlık Afet Merkezleri",
        "esik": "MMI VII–VIII veya 6.3 ≤ M < 7.0",
        "renk": "#DC2626",
    },
    "S4": {
        "baslik": "Seviye 4 (S4) — Uluslararası Destek",
        "kapsam": "Ülke kapasitesini aşan büyük afet; uluslararası arama-kurtarma (INSARAG / AB) çağrısı yapılır.",
        "destek": "Ulusal Seferberlik + Uluslararası Yardım (BM / INSARAG)",
        "esik": "MMI VIII+ veya M ≥ 7.0 (yüksek nüfuslu alan)",
        "renk": "#7F1D1D",
    },
}

# TAMP Yerel Düzey 23 Afet Çalışma Grubu ve Ana Çözüm Ortakları
TAMP_23_GRUPLAR = [
    (1, "Arama ve Kurtarma", "AFAD / Jandarma / Emniyet", "S1", "Kritik İlk Müdahale"),
    (2, "Sağlık", "Sağlık Bakanlığı (UMKE / 112)", "S1", "Kritik İlk Müdahale"),
    (3, "Güvenlik ve Trafik", "İçişleri Bakanlığı (Emniyet / Jandarma)", "S1", "Kritik İlk Müdahale"),
    (4, "Yangın", "Yerel Yönetimler (İtfaiye) / OGM", "S1", "Kritik İlk Müdahale"),
    (5, "Haberleşme", "Ulaştırma ve Altyapı Bakanlığı / BTK", "S1", "Altyapı & Koordinasyon"),
    (6, "Enerji", "Enerji ve Tabii Kaynaklar Bakanlığı", "S1", "Altyapı & Koordinasyon"),
    (7, "Ulaşım Altyapısı", "Ulaştırma ve Altyapı Bakanlığı", "S1", "Altyapı & Koordinasyon"),
    (8, "Beslenme", "Türk Kızılay", "S1", "İnsani Yardım & Barınma"),
    (9, "Barınma", "AFAD / Çevre, Şehircilik ve İklim Değ. Bak.", "S2", "İnsani Yardım & Barınma"),
    (10, "Psikososyal Destek", "Aile ve Sosyal Hizmetler Bakanlığı", "S2", "İnsani Yardım & Barınma"),
    (11, "Hasar Tespit", "Çevre, Şehircilik ve İklim Değ. Bakanlığı", "S2", "İyileştirme & Teknik"),
    (12, "Enkaz Kaldırma", "Çevre, Şehircilik Bak. / Yerel Yönetimler", "S2", "İyileştirme & Teknik"),
    (13, "Nakliye", "Ulaştırma ve Altyapı Bakanlığı", "S2", "Lojistik"),
    (14, "Ayni Bağış ve Lojistik", "Ticaret Bak. / SYDV / Türk Kızılay", "S2", "Lojistik"),
    (15, "Basın, Enformasyon ve Halkla İlişkiler", "Cumhurbaşkanlığı İletişim Başkanlığı", "S1", "Altyapı & Koordinasyon"),
    (16, "Tehlikeli Atık ve Çevre Sağlığı", "Çevre, Şehircilik Bak. / Sağlık Bak.", "S2", "İyileştirme & Teknik"),
    (17, "KBRN", "AFAD / Sağlık Bak. / NDK", "S2", "Kritik İlk Müdahale"),
    (18, "Defin", "Yerel Yönetimler / İçişleri Bakanlığı", "S2", "İnsani Yardım & Barınma"),
    (19, "Tahliye ve Yerleştirme", "İçişleri Bak. / AFAD", "S3", "İnsani Yardım & Barınma"),
    (20, "Zarar Tespit (Ekonomik/Mali)", "Hazine ve Maliye Bakanlığı", "S3", "İyileştirme & Teknik"),
    (21, "Tarım, Hayvancılık ve Gıda Güvenilirliği", "Tarım ve Orman Bakanlığı", "S3", "İyileştirme & Teknik"),
    (22, "Salgın ve Biyolojik Afetler", "Sağlık Bakanlığı", "S3", "Kritik İlk Müdahale"),
    (23, "Hukuk ve Mevzuat", "Adalet Bakanlığı / İçişleri Bakanlığı", "S3", "Altyapı & Koordinasyon"),
]

_SEV_SIRASI = {"S1": 1, "S2": 2, "S3": 3, "S4": 4}


def senaryodan_tamp_seviyesi(mw: float, mmi: float) -> str:
    if mw >= 7.0 or mmi >= 8.2:
        return "S4"
    if mw >= 6.3 or mmi >= 7.2:
        return "S3"
    if mw >= 5.5 or mmi >= 6.0:
        return "S2"
    return "S1"


def tamp_aktivasyon_tablosu(seviye: str = "S2") -> pd.DataFrame:
    """Seçilen TAMP seviyesinde (S1-S4) devreye giren 23 Afet Çalışma Grubunu durumlarıyla döndürür."""
    hedef_no = _SEV_SIRASI.get(seviye, 2)
    rows = []
    for no, ad, ortak, min_sev, kategori in TAMP_23_GRUPLAR:
        aktif = _SEV_SIRASI[min_sev] <= hedef_no
        rows.append({
            "No": no,
            "Çalışma Grubu": ad,
            "Ana Çözüm Ortağı": ortak,
            "Kategori": kategori,
            "Tetik Eşiği": min_sev,
            "Durum": "🟢 AKTİF / SEVK" if aktif else "⚪ TEYAKKUZ",
        })
    return pd.DataFrame(rows)
