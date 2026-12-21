# 🌋 Türkiye Çoklu Afet (Deprem, Diri Fay & MeteoUYARI) Risk Platformu

[![Canlı Demo](https://img.shields.io/badge/🌐%20Canlı%20Demo-Streamlit%20App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app)

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org)
[![Veri Kaynakları](https://img.shields.io/badge/Veri-AFAD%20%7C%20Kandilli%20%7C%20USGS%20%7C%20Open--Meteo-0F172A)](#mimari-ve-modüller)
[![Fay Verisi](https://img.shields.io/badge/Faylar-983%20GEM%2FMTA%20Segmenti-B91C1C)](#mimari-ve-modüller)
[![Bulut Arşiv](https://img.shields.io/badge/Arşiv-GitHub%20Actions%206%20Saatte%20Bir-16A34A)](#kalıcı-bulut-arşivi)

🔗 **Canlı Uygulama:** https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app

**AFAD**, **Boğaziçi Üniversitesi Kandilli Rasathanesi (KOERI)**, **USGS** ve **Open-Meteo (AFAD/MGM MeteoUYARI eşikleri)** veri akışlarını gerçek zamanlı birleştiren; **983 yüksek çözünürlüklü GEM/MTA diri fay segmenti**, **TÜİK 81 il nüfus maruziyeti (HEI)**, **AFAD TAMP (S1–S4) / USGS MMI** kurumsal risk skorlaması, **7 günlük 81 il MeteoUYARI haritası**, **4 sekmeli AFAD Çoklu Afet Demo Laboratuvarı**, **GitHub Actions kalıcı bulut arşivi** ve **mobil uygulama uyumlu JSON REST API (`api.py`)** sunan uçtan uca karar destek platformu.

---

## ✨ Öne Çıkan Özellikler

* **📡 4 Kurumlu Çapraz Doğrulama (AFAD + Kandilli + EMSC + USGS):** 4 ulusal/uluslararası kurumun verilerini kronolojik olarak tekilleştirir; çoklu kurum teyidi ve büyüklük sapması ($\Delta M$) denetimi yapar.
* **🔬 Türkiye Akkar–Kale GMPE, TBDY-2018 (`ZA–ZE`) & TAMP 23 Çalışma Grubu:** Türkiye'ye özgü PGA/PGV/MMI azalım modeli (`core/gmpe.py`), 5 zemin sınıfı kıyaslaması ve resmî TAMP 23 Afet Çalışma Grubu aktivasyon matrisi (`core/tamp.py`).
* **🏅 2020–2023 AFAD-TADAS Bilimsel Doğrulama (Backtesting):** 2023 Kahramanmaraş, 2020 İzmir ve 2020 Elazığ gerçek TADAS istasyon kayıtlarıyla doğrulanmış (`Log10 PGA RMSE = 0.135`, `MMI MAE = 0.50`, `TAMP 3/3 %100`) teknik PDF raporu (`backtest_dogrulama.py`).
* **🏛️ AFAD Kurumsal Standartlar & CBDDO 2019/12 Güvenlik:** OASIS CAP v1.2 XML (`/api/uyarilar.cap.xml`), OGC API – Features / TUCBS (`/api/ogc/collections/...`), SHA-256 zincirli SIEM Audit Log & RBAC (`core/security.py`), PostgreSQL/PostGIS (`docker-compose.enterprise.yml`), Bandit SAST CI ve kurumsal tanıtım dosyası (`docs/AFAD_KURUMSAL_TANITIM_DOSYASI.md`).
* **☁️ Kalıcı Bulut Arşivi (GitHub Actions):** `.github/workflows/daily_sync.yml` her 6 saatte bir `bulut_arsiv_guncelle.py` betiğini çalıştırarak yeni kayıtları `data/temiz_deprem_verisi.csv` ile birleştirip depoya işler; Streamlit Cloud yeniden başlasa dahi tarihsel arşiv sıfırlanmaz.
* **🌦️ 7 Günlük 81 İl MeteoUYARI & 💨 Hava Kirliliği (AQI):** Varsayılan olarak **Bugün** seçili gün seçici ile 7 günlük resmi 4 renkli (`Yeşil`, `Sarı`, `Turuncu`, `Kırmızı`) hava haritası + aynı sekmede 81 il canlı **Avrupa AQI, PM2.5, PM10 ve Çöl Tozu** kirlilik haritası.
* **🏙️ 81 İl Tek Ekran Afet Karnesi & İl Özel PDF:** Herhangi bir il için deprem, diri fay, MeteoUYARI ve hava kirliliği özetini tek ekranda gösterir ve tek tıkla **İl Özel A4 PDF Risk Karnesi** üretir.
* **🏥 Acil Altyapı & 🧭 Günlük Yönetici Brifingi:** Haritada tıklanan noktanın çevresindeki en yakın **Hastane, İtfaiye ve Toplanma Alanlarını** (Overpass + hızlı Photon OSM yedekli) haritada gösterir; ana sayfa üstünde günlük çoklu afet brifingi sunar.
* **🤖 İleri Sismolojik Modeller & 5 Yıllık Kıyaslama:** Homojen Gutenberg-Richter ($b$-değeri), DBSCAN Deprem Fırtınası, Omori-Utsu, **Reasenberg-Jones (1989) 24s / 7g / 30g Artçı Olasılık Modeli** ve **USGS 5 Yıllık ($M \ge 4.0$) Uzun Dönem Tarihsel Kıyaslama**.
* **💬 Türkçe Afet Veri Asistanı (`core/assistant.py`):** API anahtarı gerektirmeden canlı deprem, fay, hava ve AQI verilerine doğal Türkçe sorularla anında yanıt verir.
* **🗺️ Koordinat Tabanlı İl Tespiti & 983 GEM/MTA Diri Fay:** Point-in-Polygon il tanıma ve bounding-box hızlandırmalı en yakın diri fay mesafesi (km) hesabı.
* **🚨 Kurumsal Mutlak Risk Modeli (TAMP & MMI) & HEI:** Fiziksel odak derinliği, fay yakınlığı ve tahmini merkez üssü şiddetine ($I_0$ MMI) dayalı 4 kademeli sınıflandırma + TÜİK nüfus yoğunluğu ağırlıklı İnsani Maruziyet Endeksi.
* **📍 Tek Tıkla Konum Risk Karnesi & Senaryo Simülatörü:** Haritada tıklanan noktanın diri faya uzaklığını ve $5.5\text{--}7.5\text{ M}$ kırılma senaryolarını anında hesaplar.
* **📱 Mobil UX & JSON REST API (`api.py`):** Responsive mobil arayüz + Flutter / React Native / PWA mobil uygulamalarının ve anlık push bildirimlerinin doğrudan tüketebileceği Starlette/Uvicorn JSON API.
* **📄 Çoklu Afet PDF & HTML Bülteni:** Deprem KPI'ları + 81 il MeteoUYARI özet sayfasını içeren çok sayfalı A4 PDF ve paylaşılabilir HTML bülteni.

---

## 🏗️ Mimari ve Modüller

```mermaid
flowchart LR
    A["AFAD + Kandilli + USGS"] --> B["core/fetcher.py\n(Çapraz Doğrulama)"]
    M["Open-Meteo + OSM"] --> W["core/weather.py & hazards.py\n(MeteoUYARI & Çoklu Afet)"]
    B --> C["core/geo.py\n(81 İl + 983 GEM/MTA Fay)"]
    C --> D["core/models.py\n(TAMP/MMI, HEI, DBSCAN, b-değeri, Omori)"]
    D --> E["bulut_arsiv_guncelle.py\n(GitHub Actions + SQLite/CSV)"]
    D & W --> F["views/* + app.py\n(Modüler Streamlit Web + Mobil UX)"]
    D & W --> API["api.py\n(Mobil JSON REST API)"]
    D & W --> H["rapor_uret.py\n(Çoklu Afet PDF & HTML Bülten)"]
```

| Dosya / Klasör | Görev |
| :--- | :--- |
| `core/geo.py` | 81 il GeoJSON poligon eşleştirme + 983 GEM/MTA HD fay bbox mesafe motoru |
| `core/fetcher.py` | AFAD (7g + 12ay), Kandilli, USGS veri çekme, temizleme ve konsensüs tekilleştirme |
| `core/models.py` | TAMP/MMI skorlama, TÜİK HEI, DBSCAN, Gutenberg-Richter, Omori-Utsu, Senaryo Simülatörü |
| `core/maps.py` | Esri tabanlı, diri fay + DBSCAN katmanlı interaktif Folium harita motoru |
| `core/weather.py` | 81 il 7 günlük Open-Meteo + AFAD/MGM MeteoUYARI 4 renkli harita motoru |
| `core/hazards.py` | Hava kalitesi/toz, sel/heyelan, yangın riski ve OSM acil altyapı modülleri |
| `views/` | `deprem_view.py`, `hava_view.py`, `analiz_view.py`, `sismik_view.py`, `konum_view.py`, `demo_view.py`, `rapor_view.py` |
| `app.py` | Mobil uyumlu CSS ve otomatik canlı senkronizasyonlu modüler Streamlit orkestratörü |
| `api.py` | Mobil uygulama (Flutter/RN/PWA) için CORS destekli Starlette JSON REST API |
| `bulut_arsiv_guncelle.py` | GitHub Actions tarafından 6 saatte bir çalıştırılan kalıcı arşiv birleştirme betiği |
| `.github/workflows/daily_sync.yml` | 6 saatlik otomatik bulut arşiv güncelleme iş akışı |
| `db_engine.py` | Yerel SQLite (`data/depremler.db`) `UPSERT` arşiv motoru |
| `rapor_uret.py` | Deprem + MeteoUYARI çok sayfalı A4 PDF ve HTML durum bülteni üretici |
| `tests/test_core.py` | Çapraz doğrulama, TAMP skorlama, fay mesafesi, Omori, senaryo ve SQLite birim testleri |

---

## 📱 Mobil Uygulama JSON API Uç Noktaları (`api.py`)

```bash
uvicorn api:app --host 0.0.0.0 --port 8000
```

| Uç Nokta | Açıklama |
| :--- | :--- |
| `GET /api/health` | Servis durumu ve arşiv kayıt sayısı |
| `GET /api/depremler?il=Balıkesir&min_mag=2.5&limit=50` | Filtrelenebilir, en yeni + öncelik sıralı deprem JSON listesi |
| `GET /api/hava?gun=0&il=` | 81 il için 0–6 gün arası MeteoUYARI hava durumu JSON'ı |
| `GET /api/konum-risk?lat=41.0082&lon=28.9784&yaricap_km=50` | Konum risk karnesi + fay kırılma senaryo simülasyonu JSON'ı |
| `GET /api/uyarilar?min_mag=3.5` | Mobil push bildirimleri için birleşik Kritik Deprem + Kırmızı/Turuncu MeteoUYARI akışı |

---

## 🚀 Kurulum ve Çalıştırma

### 1. Yerel Ortam (Python 3.12+)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1) Verileri canlı çek, arşivi ve haritaları üret:
python proje1_deprem_risk.py

# 2) Canlı Web Panelini başlat (http://localhost:8501):
streamlit run app.py

# 3) Mobil JSON API sunucusunu başlat (http://localhost:8000/api/health):
uvicorn api:app --host 0.0.0.0 --port 8000

# 4) Çoklu Afet PDF & HTML bülten üret:
python rapor_uret.py
```

### 2. Docker ile Çalıştırma
```bash
docker compose up --build
# Tarayıcıdan aç: http://localhost:8501
```

### 3. Birim Testlerini Çalıştırma
```bash
python tests/test_core.py
```
