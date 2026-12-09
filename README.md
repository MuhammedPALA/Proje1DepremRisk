# 🌋 Türkiye Deprem Risk, Diri Fay ve İnsani Maruziyet Platformu

[![Canlı Demo](https://img.shields.io/badge/🌐%20Canlı%20Demo-Streamlit%20App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app)

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org)
[![Veri Kaynakları](https://img.shields.io/badge/Veri-AFAD%20%7C%20Kandilli%20%7C%20USGS-0F172A)](#veri-kaynakları)
[![Fay Verisi](https://img.shields.io/badge/Faylar-983%20GEM%2FMTA%20Segmenti-B91C1C)](#mimari-ve-modüller)

🔗 **Canlı Uygulama:** https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app

**AFAD**, **Boğaziçi Üniversitesi Kandilli Rasathanesi (KOERI)** ve **USGS** sismik veri akışlarını gerçek zamanlı birleştiren; **983 yüksek çözünürlüklü GEM/MTA diri fay segmenti**, **TÜİK 81 il nüfus maruziyeti (HEI)**, **AFAD TAMP (S1–S4) / USGS MMI** kurumsal risk skorlaması, **DBSCAN deprem fırtınası tespiti**, **Gutenberg-Richter ($b$-değeri)**, **Omori-Utsu artçı sönümlenmesi** ve **Deprem Senaryo Simülatörü** sunan uçtan uca karar destek platformu.

---

## ✨ Öne Çıkan Özellikler

* **📡 3 Kurumlu Çapraz Doğrulama (Konsensüs):** AFAD (7 gün $M \ge 2.0$ + 12 ay $M \ge 3.0$), Kandilli ($M \ge 2.0$) ve USGS (12 ay $M \ge 3.0$) verilerini kronolojik olarak tekilleştirir; birden fazla kurumun ortak yakaladığı depremlerde kurum sayısını ve büyüklük sapmasını ($\Delta M$) raporlar.
* **🗺️ Koordinat Tabanlı İl Tespiti & 983 GEM/MTA Diri Fay:** Metin tabanlı yanlış eşleşmeleri sıfırlayan Point-in-Polygon il tanıma ve bounding-box hızlandırmalı en yakın diri fay mesafesi (km) hesabı.
* **🚨 Kurumsal Mutlak Risk Modeli (TAMP & MMI):** Göreceli Min-Max yerine fiziksel odak derinliği, fay yakınlığı ve tahmini merkez üssü şiddetine ($I_0$ MMI) dayalı 4 kademeli sınıflandırma (`Kritik / TAMP S2–S4`, `Yüksek / TAMP S1`, `Orta`, `Düşük`).
* **👥 İnsani Maruziyet Endeksi (HEI):** Sismik öncelik skorunu TÜİK il nüfus yoğunluğuyla ($\text{kişi/km}^2$) ağırlıklandırarak acil müdahale önceliğini belirler.
* **🧮 İleri Sismolojik Modeller:**
  * **Homojen Gutenberg-Richter ($b$-değeri):** 12 aylık ($M_c = 3.0$) ve son 7 günlük ($M_c = 2.0$) pencerelerde ayrı ayrı tektonik gerilim analizi.
  * **DBSCAN Deprem Fırtınası Kümeleme:** Haversine mesafesiyle ($30\text{ km}$, $\ge 5$ deprem) aktif kümeleri otomatik yakalar.
  * **Omori-Utsu Artçı Azalım Eğrisi:** $M \ge 4.2$ ana şok sonrası gerçek artçılara $n(t) = K / (t + c)^p$ uyumu.
  * **Sismik Anomali Skoru & Zaman Animasyonu:** İl bazlı 7 günlük aktivite sıçramaları ve günlük yayılım animasyonu.
* **📍 Tek Tıkla Konum Risk Karnesi & Senaryo Simülatörü:** Haritada tıklanan herhangi bir noktanın diri faya uzaklığını, $50\text{ km}$ çevresindeki depremleri ve en yakın fayın $5.5\text{--}7.5\text{ M}$ kırılması durumunda oluşacak yerel MMI şiddetini anında simüle eder.
* **🗄️ SQLite Tarihsel Arşiv & 📄 Otomatik PDF/HTML Bülten:** `data/depremler.db` ile kalıcı arşiv ve tek tıkla çok sayfalı kurumsal PDF/HTML bülten üretimi.

---

## 🏗️ Mimari ve Modüller

```mermaid
flowchart LR
    A["AFAD + Kandilli + USGS"] --> B["core/fetcher.py\n(Çapraz Doğrulama)"]
    B --> C["core/geo.py\n(81 İl + 983 GEM/MTA Fay)"]
    C --> D["core/models.py\n(TAMP/MMI, HEI, DBSCAN, b-değeri, Omori)"]
    D --> E["db_engine.py\n(SQLite Arşiv)"]
    D --> F["core/maps.py\n(Esri + Folium)"]
    E & F --> G["app.py\n(Streamlit Web Paneli)"]
    E --> H["rapor_uret.py\n(PDF & HTML Bülten)"]
```

| Dosya / Klasör | Görev |
| :--- | :--- |
| `core/geo.py` | 81 il GeoJSON poligon eşleştirme + 983 GEM/MTA HD fay bbox mesafe motoru |
| `core/fetcher.py` | AFAD (7g + 12ay), Kandilli, USGS veri çekme, temizleme ve konsensüs tekilleştirme |
| `core/models.py` | TAMP/MMI skorlama, TÜİK HEI, DBSCAN, Gutenberg-Richter, Omori-Utsu, Senaryo Simülatörü |
| `core/maps.py` | Esri tabanlı, diri fay + DBSCAN katmanlı interaktif Folium harita motoru |
| `db_engine.py` | Kalıcı SQLite (`data/depremler.db`) `UPSERT` arşiv motoru |
| `app.py` | 5 sayfalı interaktif Streamlit + Plotly + Folium canlı web arayüzü |
| `rapor_uret.py` | Çok sayfalı A4 PDF ve paylaşılabilir HTML durum bülteni üretici |
| `proje1_deprem_risk.py` | Terminalden uçtan uca veri çekme, arşivleme ve harita üretim giriş noktası |
| `proje1_deprem_risk.ipynb` | Google Colab / Jupyter uyumlu etkileşimli analiz defteri |
| `tests/test_core.py` | Çapraz doğrulama, TAMP skorlama, fay mesafesi, Omori, senaryo ve SQLite birim testleri |

---

## 📊 Örnek Analiz Çıktıları

| Master İnfografik Panosu | Diri Fay & Risk Haritası |
| :---: | :---: |
| ![Master Dashboard](outputs/07_deprem_analiz_panosu.png) | ![Diri Fay Haritası](outputs/05_turkiye_statik_risk_haritasi.png) |

| İnsani Maruziyet (HEI) & b-Değeri | DBSCAN Deprem Kümeleri |
| :---: | :---: |
| ![HEI ve b-değeri](outputs/08_nufus_maruziyet_ve_b_degeri.png) | ![DBSCAN Kümeleri](outputs/09_dbscan_deprem_kumeleri.png) |

---

## 🚀 Kurulum ve Çalıştırma

### 1. Yerel Ortam (Python 3.12+)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1) Verileri canlı çek, SQLite arşivi ve haritayı üret:
python proje1_deprem_risk.py

# 2) Canlı Web Panelini başlat (http://localhost:8501):
streamlit run app.py

# 3) Kurumsal PDF & HTML bülten üret:
python rapor_uret.py
```

### 2. Docker ile Çalıştırma
```bash
docker compose up --build
# Tarayıcıdan aç: http://localhost:8501
```

### 3. Streamlit Community Cloud (Ücretsiz Canlı Yayın)
1. Bu klasörü bir GitHub deposuna yükleyin (`git init && git add . && git commit -m "Initial release"`).
2. [share.streamlit.io](https://share.streamlit.io) adresinde **New app** seçin.
3. Ana dosya olarak `app.py` dosyasını gösterip **Deploy** tuşuna basın (`.streamlit/config.toml` ve `requirements.txt` otomatik tanınır).

### 4. Birim Testlerini Çalıştırma
```bash
python tests/test_core.py
```
