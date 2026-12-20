"""
Proje 1 - Türkiye Çoklu Afet Risk, Diri Fay ve MeteoUYARI Canlı Web Paneli (Modüler & Mobil Uyumlu)
Çalıştırmak için: .venv/bin/streamlit run app.py
"""
import os
import sys

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)
os.chdir(_APP_DIR)

import pandas as pd
import streamlit as st

from core.assistant import soruyu_yanitla
from core.fetcher import (
    fetch_afad_recent,
    fetch_afad_history,
    fetch_kandilli,
    fetch_usgs_history,
    clean_df,
    tekillestir,
)
from core.models import skor_ekle, dbscan_kumele, gutenberg_richter_b_degeri
from db_engine import upsert_depremler, load_arsiv_depremler

from views.deprem_view import render_deprem_view
from views.hava_view import render_hava_view
from views.analiz_view import render_analiz_view
from views.sismik_view import render_sismik_view
from views.konum_view import render_konum_view
from views.rapor_view import render_rapor_view

st.set_page_config(
    page_title="Türkiye Çoklu Afet ve Deprem Risk Paneli",
    page_icon="🌋",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Masaüstü & Mobil Duyarlı (Responsive) CSS
st.markdown(
    """
    <style>
    .main-header {
        font-size: 1.85rem;
        font-weight: 700;
        color: #0F172A;
        margin-bottom: 0.1rem;
    }
    .sub-header {
        font-size: 0.9rem;
        color: #475569;
        margin-bottom: 0.85rem;
    }
    div[data-testid="metric-container"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        padding: 10px 14px;
        border-radius: 10px;
    }
    .info-card {
        background: #F8FAFC;
        border-left: 4px solid #1E3A8A;
        padding: 12px 16px;
        border-radius: 8px;
        font-size: 0.9rem;
        color: #1E293B;
        margin-top: 8px;
    }
    .warn-card {
        background: #FEF2F2;
        border-left: 4px solid #DC2626;
        padding: 12px 16px;
        border-radius: 8px;
        font-size: 0.9rem;
        color: #7F1D1D;
        margin-top: 8px;
    }
    @media (max-width: 768px) {
        .main-header { font-size: 1.3rem !important; }
        .sub-header { font-size: 0.78rem !important; }
        div[data-testid="metric-container"] { padding: 8px 10px !important; }
        div[data-testid="stHorizontalBlock"] { gap: 0.4rem !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=300, show_spinner="AFAD, Kandilli ve USGS canlı verileri kontrol ediliyor...")
def canli_deprem_verisi_cek():
    """Sayfa açıldığında ve her 5 dakikada bir AFAD+Kandilli+USGS'ten canlı veri çeker ve kalıcı CSV arşiviyle birleştirir."""
    csv_path = "data/temiz_deprem_verisi.csv"
    guncelleme_zamani = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y %H:%M TSİ")
    dfs = []
    uyarilar = []

    # Kalıcı GitHub/yerel CSV arşivini dahil et (geçmiş kayıtların kaybolmaması için)
    if os.path.exists(csv_path):
        try:
            eski = pd.read_csv(csv_path)
            if not eski.empty:
                eski["tarih"] = pd.to_datetime(eski["tarih"], utc=True, errors="coerce")
                eski = eski.dropna(subset=["tarih", "buyukluk", "enlem", "boylam"])
                dfs.append(eski)
        except Exception:
            pass

    for fn, args in [
        (fetch_afad_recent, {"days": 7, "minmag": 2.0}),
        (fetch_afad_history, {"months": 12, "minmag": 3.0}),
        (fetch_kandilli, {"minmag": 2.0}),
        (fetch_usgs_history, {"months": 12, "minmag": 3.0}),
    ]:
        try:
            ham = fn(**args)
            temiz = clean_df(ham)
            if not temiz.empty:
                dfs.append(temiz)
        except Exception as exc:
            uyarilar.append(f"{fn.__name__}: {exc}")

    if not dfs:
        return pd.DataFrame(), guncelleme_zamani, uyarilar

    birlesik = pd.concat(dfs, ignore_index=True)
    tekil = tekillestir(birlesik)
    temel_kolonlar = [
        c for c in [
            "tarih", "tarih_tr", "buyukluk", "derinlik", "enlem", "boylam",
            "yer", "il", "saat", "ay", "kaynak",
            "konsensus_kurum_sayisi", "konsensus_kaynaklar", "mag_farki_max",
        ] if c in tekil.columns
    ]
    skorlu = skor_ekle(tekil[temel_kolonlar])
    df_tr = skorlu[skorlu["il"] != "Bilinmiyor / Yurt Dışı"].copy()
    df_tr = dbscan_kumele(df_tr, eps_km=30.0, min_samples=5)

    os.makedirs("data", exist_ok=True)
    try:
        df_tr.to_csv(csv_path, index=False)
        upsert_depremler(df_tr)
    except Exception:
        pass
    return df_tr, guncelleme_zamani, uyarilar


# ---------------- SOL PANEL: VERİ & FİLTRELER ----------------
st.sidebar.markdown("### ⚙️ Veri & Filtreler")
arsiv_kullan = st.sidebar.toggle("🗄️ SQLite Tarihsel Arşivi Dahil Et", value=True)

if st.sidebar.button("🔄 Tüm Ekranları Şimdi Yenile", use_container_width=True, type="primary"):
    st.cache_data.clear()
    st.rerun()

df_canli, son_guncelleme, kaynak_uyarilari = canli_deprem_verisi_cek()
if kaynak_uyarilari:
    with st.sidebar.expander("⚠️ Kaynak Uyarıları", expanded=False):
        for u in kaynak_uyarilari:
            st.caption(u)

if arsiv_kullan and os.path.exists("data/depremler.db"):
    df_arsiv = load_arsiv_depremler()
    df_ham = df_arsiv if not df_arsiv.empty else df_canli
else:
    df_ham = df_canli

st.sidebar.caption(f"🟢 Canlı Senkron (5 dk) · Son: **{son_guncelleme}**")

if df_ham.empty:
    st.error("Gösterilecek deprem verisi bulunamadı.")
    st.stop()

iller_liste = ["Tümü"] + sorted(df_ham["il"].dropna().unique().tolist())
secili_il = st.sidebar.selectbox("📍 İl Seçimi", iller_liste, index=0)

min_m_val, max_m_val = float(df_ham["buyukluk"].min()), float(df_ham["buyukluk"].max())
min_mag = st.sidebar.slider("🌋 Minimum Büyüklük (M)", round(min_m_val, 1), round(max_m_val, 1), round(min_m_val, 1), 0.1)

oncelik_secenekleri = ["Kritik", "Yüksek", "Orta", "Düşük"]
secili_oncelikler = st.sidebar.multiselect("🚨 Öncelik Seviyesi (TAMP)", oncelik_secenekleri, default=oncelik_secenekleri)

kaynak_secenekleri = sorted(df_ham["kaynak"].dropna().unique().tolist())
secili_kaynaklar = st.sidebar.multiselect("📡 Veri Kaynağı", kaynak_secenekleri, default=kaynak_secenekleri)

max_fay_data = int(max(50, df_ham["fay_mesafesi_km"].max())) + 5
fay_max_km = st.sidebar.slider("📏 Maks. Faya Mesafe (km)", 5, max_fay_data, max_fay_data, 5)

dt_series = pd.to_datetime(df_ham["tarih_tr"], errors="coerce")
min_date = dt_series.min().date() if dt_series.notna().any() else pd.Timestamp.today().date()
max_date = dt_series.max().date() if dt_series.notna().any() else pd.Timestamp.today().date()
tarih_araligi = st.sidebar.date_input("📅 Tarih Aralığı", value=(min_date, max_date), min_value=min_date, max_value=max_date)
t_bas, t_bit = tarih_araligi if (isinstance(tarih_araligi, tuple) and len(tarih_araligi) == 2) else (min_date, max_date)

if "konsensus_kaynaklar" in df_ham.columns and secili_kaynaklar:
    kaynak_mask = df_ham["kaynak"].isin(secili_kaynaklar) | df_ham["konsensus_kaynaklar"].fillna("").apply(
        lambda s: any(k in str(s).split("+") for k in secili_kaynaklar)
    )
else:
    kaynak_mask = df_ham["kaynak"].isin(secili_kaynaklar)

df_filtre = df_ham[
    (df_ham["buyukluk"] >= min_mag)
    & (df_ham["oncelik"].isin(secili_oncelikler))
    & kaynak_mask
    & (df_ham["fay_mesafesi_km"] <= fay_max_km)
    & (dt_series.dt.date >= t_bas)
    & (dt_series.dt.date <= t_bit)
].copy()
if secili_il != "Tümü":
    df_filtre = df_filtre[df_filtre["il"] == secili_il]

# ---------------- ANA BAŞLIK & MOBİL UYUMLU ÜST MENÜ ----------------
st.markdown('<div class="main-header">🌋 Türkiye Çoklu Afet ve Deprem Risk Paneli</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">AFAD + Kandilli + USGS | 983 GEM/MTA Diri Fay | TAMP/MMI, 7G MeteoUYARI & Hava Kalitesi</div>', unsafe_allow_html=True)

SAYFALAR = [
    ("harita", "🗺️ Deprem"),
    ("hava", "🌦️ Hava"),
    ("analiz", "📊 Analiz"),
    ("sismik", "🧮 Modeller"),
    ("konum", "📍 Konum"),
    ("tablo", "📋 Rapor"),
]
if "aktif_sayfa" not in st.session_state or st.session_state["aktif_sayfa"] == "demo":
    st.session_state["aktif_sayfa"] = "harita"

nav_cols = st.columns(len(SAYFALAR))
for col, (key, label) in zip(nav_cols, SAYFALAR):
    btn_type = "primary" if st.session_state["aktif_sayfa"] == key else "secondary"
    if col.button(label, key=f"top_nav_{key}", type=btn_type, use_container_width=True):
        st.session_state["aktif_sayfa"] = key
        st.rerun()

# Üst KPI Şeridi
b_val, b_err, n_b = gutenberg_richter_b_degeri(df_filtre, mc=3.0, pencere_gun=365)
b7_val, b7_err, n_b7 = gutenberg_richter_b_degeri(df_filtre, mc=2.0, pencere_gun=7)

if st.session_state["aktif_sayfa"] != "hava":
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Toplam Deprem", f"{len(df_filtre)}")
    k2.metric("Maks. Büyüklük", f"{df_filtre['buyukluk'].max():.1f} M" if not df_filtre.empty else "-")
    k3.metric("Kritik (S2–S4)", f"{(df_filtre['oncelik'] == 'Kritik').sum()}")
    k4.metric("Faya Yakın (≤10 km)", f"{(df_filtre['fay_mesafesi_km'] <= 10.0).sum()}")
    k5.metric("b-Değeri (7G)", f"{b7_val:.2f} ± {b7_err:.2f}" if b7_val is not None else (f"{b_val:.2f}" if b_val else "-"))

with st.expander("💬 Türkçe Afet Veri Asistanı — Canlı Veriye Soru Sor", expanded=False):
    ornekler = [
        "Son 7 günde en çok deprem olan 3 il?",
        "İstanbul'da bugün hava ve AQI nasıl?",
        "İzmir'e en yakın diri fay kaç km?",
        "En büyük deprem hangisi?",
    ]
    oc = st.columns(len(ornekler))
    for i, orn in enumerate(ornekler):
        if oc[i].button(orn, key=f"asistan_orn_{i}", use_container_width=True):
            st.session_state["asistan_soru"] = orn
    soru_in = st.text_input(
        "Sorunuzu yazın:",
        value=st.session_state.get("asistan_soru", ""),
        placeholder="Örn: Balıkesir'de son deprem ne zaman? / En kirli il hangisi?",
        key="asistan_input",
    )
    if soru_in:
        st.info(soruyu_yanitla(soru_in, df_ham))

aktif = st.session_state["aktif_sayfa"]
if aktif != "hava" and df_filtre.empty:
    st.warning("Seçili filtrelere uyan deprem kaydı bulunamadı.")
    st.stop()

# Sayfa Yönlendirme
if aktif == "harita":
    render_deprem_view(df_filtre)
elif aktif == "hava":
    render_hava_view()
elif aktif == "analiz":
    render_analiz_view(df_filtre)
elif aktif == "sismik":
    render_sismik_view(df_filtre, df_ham, b_val, b_err, n_b, b7_val, b7_err, n_b7)
elif aktif == "konum":
    render_konum_view(df_ham)
elif aktif == "tablo":
    render_rapor_view(df_filtre)
