# 🏛️ Türkiye Çoklu Afet ve Sismik Karar Destek Platformu — Kurumsal Tanıtım & Pilot Başvuru Dosyası

**Hedef Kurumlar:** AFAD (Deprem ve Risk Azaltma Genel Müdürlüğü / Bilgi Sistemleri ve Haberleşme Dairesi), İl AFAD Müdürlükleri, Büyükşehir AKOM Merkezleri ve Üniversite–AFAD UDAP Ortak Proje Ekipleri  
**Canlı Demo:** https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app  
**Açık Kaynak Depo:** https://github.com/MuhammedPALA/Proje1DepremRisk  

---

## 1. Yönetici Özeti ve Stratejik Konumlandırma

**Türkiye Çoklu Afet ve Sismik Karar Destek Platformu**, AFAD'ın mevcut ulusal sistemlerinin (**AYDES**, **AFAD-RED**, **TADAS**, **TDTH**) yerine geçmeyi değil; bu ekosistemdeki **4 operasyonel ve bilimsel tamamlayıcı ihtiyacı** uluslararası standartlarla karşılamayı hedefler:

1. **4 Kurumlu Gerçek Zamanlı Konsensüs & Kalite Denetimi:** AFAD, Kandilli Rasathanesi (KOERI), **EMSC** ve USGS akışlarını kronolojik olarak birleştirir; çoklu kurum teyidi ve büyüklük sapması ($\Delta M$) denetimi yapar.
2. **İleri Sismolojik Analitik Katmanı:** Klasik olay izleme ekranlarında yer almayan homojen **Gutenberg-Richter ($b$-değeri)**, **DBSCAN deprem fırtınası kümeleme**, **Omori-Utsu** ve **Reasenberg-Jones (24s/7g/30g) artçı olasılık tahmini** sunar.
3. **Türkiye Mühendislik Standartlarıyla Senaryo & TAMP Karar Matrisi:** **Akkar & Kale (2014/2015)** Türkiye GMPE modeli + **TBDY-2018 Zemin Sınıfları (`ZA–ZE`)** ile yerel PGA/PGV/MMI hesabı yapar ve **TAMP 23 Afet Çalışma Grubu** aktivasyon matrisini otomatik çıkarır.
4. **Tam Kurum İçi (On-Premise) & Standartlara Uyumlu Entegrasyon:** **OASIS CAP v1.2 XML**, **OGC API – Features (TUCBS)**, **PostgreSQL + PostGIS** ve **CBDDO 2019/12** uyumlu **SHA-256 zincirli SIEM Audit Log** altyapısıyla kurum içi Türkiye veri merkezlerinde tek komutla çalışır.

---

## 2. 2020–2023 AFAD-TADAS Bilimsel Doğrulama (Backtesting) Özeti

Modelimizin yer hareketi (Akkar–Kale + TBDY-2018), zemin büyütmesi, artçı tahmini ve TAMP seviye isabeti; Türkiye'nin son yıllardaki 3 büyük depreminde **10 gerçek AFAD-TADAS ivmeölçer istasyonu** üzerinde geriye dönük test edilmiştir (`backtest_dogrulama.py`):

| Doğrulama Metriği | Model Sonucu | Kurumsal Değerlendirme |
| :--- | :---: | :--- |
| **Log10 PGA RMSE** (10 TADAS İstasyonu) | **0.135** | Literatür GMPE standardı ($\sigma \approx 0.25\text{--}0.30$) içinde yüksek tutarlılık |
| **MMI Ortalama Mutlak Hata (MAE)** | **0.50 MMI** | Yarım şiddet derecesi hassasiyet |
| **TAMP Müdahale Seviyesi İsabeti** | **3 / 3 (%100)** | 2023 Kahramanmaraş (`S4`), 2020 İzmir (`S3`), 2020 Elazığ (`S3`) tam isabet |
| **İzmir Bayraklı (`ZE`) / Bornova (`ZB`) Büyütme** | **Model 4.0x** *(Gözlenen 2.44x)* | Alüvyon havza büyütmesini açıkça yakalar |

---

## 3. Kamu Mevzuatı, Standartlar ve Siber Güvenlik Uyum Matrisi

| Kurumsal Standart / Mevzuat | Platform Desteği | Teknik Karşılık |
| :--- | :---: | :--- |
| **TBDY-2018 (Bina Deprem Yönetmeliği)** | ✅ Hazır | `ZA, ZB, ZC, ZD, ZE` zemin sınıfları, $V_{s30}$ ve $F_S$ büyütme (`core/gmpe.py`) |
| **TAMP (Türkiye Afet Müdahale Planı)** | ✅ Hazır | S1–S4 eşikleri + 23 Afet Çalışma Grubu & Ana Çözüm Ortağı Bakanlıklar (`core/tamp.py`) |
| **OASIS CAP v1.2 (CAP-TR)** | ✅ Hazır | `GET /api/uyarilar.cap.xml` — standart XML acil uyarı akışı (`api.py`) |
| **OGC API – Features & TUCBS** | ✅ Hazır | `GET /api/ogc/collections/depremler/items` & `faylar/items` (QGIS/ArcGIS/AYDES uyumlu) |
| **CBDDO 2019/12 Bilgi Güvenliği Rehberi** | ✅ Hazır | GitHub Actions **Bandit SAST (0 Orta/Yüksek bulgu)**, `pip-audit` CVE taraması, 16/16 birim testi |
| **SIEM Denetim İzi & RBAC** | ✅ Hazır | SHA-256 hash-zincirli JSON Lines denetim logu + 4 rollü opsiyonel RBAC (`core/security.py`) |
| **Veri Egemenliği (Yerli Sunucu / On-Prem)** | ✅ Hazır | `docker-compose.enterprise.yml` + **PostgreSQL/PostGIS 16** (`init_postgis.sql`) |
| **KVKK (6698 Sayılı Kanun)** | ✅ Hazır | Kişisel kimlik verisi toplamaz; anonim konum/token politikası (`PRIVACY_POLICY.md`) |

---

## 4. 12 Haftalık İl AFAD / Büyükşehir AKOM Pilot Kurulum Planı

| Dönem | Hedef & Teslimat |
| :--- | :--- |
| **Hafta 1–2 (Kurulum)** | Kurum içi sunucuda `docker-compose.enterprise.yml` (PostGIS + API + Web) kurulumu, kurum içi SIEM log bağlantısı ve RBAC hesaplarının tanımlanması. |
| **Hafta 3–6 (CBS & Veri Entegrasyonu)** | OGC API – Features katmanlarının kurumun mevcut QGIS/ArcGIS/AYDES ekranlarına bağlanması; ilin yerel İRAP ve toplanma alanı GeoJSON katmanlarının eklenmesi. |
| **Hafta 7–10 (Operasyonel Test)** | Nöbetçi operatörlerle canlı 4 kurum konsensüsü, 7 günlük MeteoUYARI + AQI, 81 İl PDF Afet Karnesi ve CAP v1.2 XML akışının paralel izlenmesi. |
| **Hafta 11–12 (Değerlendirme)** | Performans, doğruluk ve kullanıcı geri bildirim raporunun sunulması; kalıcı kurumsal devreye alma veya TÜBİTAK–UDAP genişletme kararı. |

---

## 5. TÜBİTAK 1001 – AFAD UDAP Ortak Çağrısı Proje Özeti Taslağı

* **Önerilen Proje Başlığı:** *Çoklu Kurum Sismik Konsensüs, Türkiye'ye Özgü GMPE/TBDY-2018 Zemin Büyütme ve Artçı Olasılık Modellerini Birleştiren Açık Kaynaklı, TUCBS/CAP Uyumlu Karar Destek Platformu*
* **Amaç:** Türkiye'deki çoklu sismolojik ağlardan (AFAD, KOERI, EMSC, USGS) gelen verilerin gerçek zamanlı çapraz doğrulanması, TBDY-2018 zemin sınıflarına duyarlı hızlı yer hareketi (PGA/PGV/MMI) ve Reasenberg-Jones artçı olasılığı üretimi ile yerel afet yönetim birimlerine (İl AFAD / AKOM) açık standartlı (OGC / CAP v1.2) karar destek altyapısı kazandırılması.
* **Özgün Değer:** Mevcut kapalı sistemlerin yanında tamamen şeffaf, yeniden üretilebilir, 4 kurumlu konsensüs denetimli, 2020–2023 TADAS verileriyle doğrulanmış (`Log10 PGA RMSE = 0.135`) ve meteorolojik/çevresel risklerle (MeteoUYARI + AQI) bütünleşik ilk açık kaynaklı Türkiye afet analitiği çekirdeğidir.
* **Yaygın Etki:** 81 İl AFAD Müdürlüğü, yerel yönetimler, üniversiteler ve araştırmacılar tarafından lisans maliyeti olmaksızın doğrudan kurulabilir ve geliştirilebilir.
