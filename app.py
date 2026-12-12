"""
Proje 1 - Türkiye Deprem Risk, Diri Fay ve İnsani Maruziyet Canlı Web Paneli (Streamlit)
Çalıştırmak için: .venv/bin/streamlit run app.py
"""
import os
import sys
import math

# Alt klasörden (örn. Streamlit Cloud: Proje1DepremRisk/app.py) çalışırken yol güvenliği
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)
os.chdir(_APP_DIR)
import pandas as pd
import numpy as np
import streamlit as st
import folium
import plotly.express as px
import plotly.graph_objects as go
from streamlit_folium import st_folium

from core.geo import FAULT_DATA
from core.fetcher import (
    fetch_afad_recent,
    fetch_afad_history,
    fetch_kandilli,
    fetch_usgs_history,
    clean_df,
    tekillestir,
)
from core.models import (
    skor_ekle,
    dbscan_kumele,
    gutenberg_richter_b_degeri,
    konum_risk_karnesi,
    deprem_senaryo_simulasyonu,
    sismik_anomali_hesapla,
    omori_artci_analizi,
)
from core.maps import (
    interaktif_harita_olustur,
    renk_getir,
)
from core.weather import (
    fetch_turkiye_hava_durumu,
    fetch_turkiye_hava_ham_7gun,
    parse_hava_gun,
    hava_durumu_haritasi_olustur,
    UYARI_RENK,
)
from core.hazards import (
    fetch_hava_kalitesi_81il,
    sel_heyelan_riski_hesapla,
    yangin_hava_riski_hesapla,
    il_koroplet_haritasi,
    fetch_acil_altyapi_overpass,
)
from db_engine import upsert_depremler, load_arsiv_depremler
from rapor_uret import rapor_olustur

st.set_page_config(
    page_title="Türkiye Deprem Risk ve Müdahale Öncelik Paneli",
    page_icon="🌋",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main-header {
        font-size: 1.9rem;
        font-weight: 700;
        color: #0F172A;
        margin-bottom: 0.1rem;
    }
    .sub-header {
        font-size: 0.9rem;
        color: #475569;
        margin-bottom: 0.9rem;
    }
    div[data-testid="metric-container"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        padding: 12px 16px;
        border-radius: 10px;
    }
    .top-nav-wrap {
        background: #F1F5F9;
        padding: 8px 10px;
        border-radius: 12px;
        border: 1px solid #E2E8F0;
        margin-bottom: 1rem;
    }
    .info-card {
        background: #F8FAFC;
        border-left: 4px solid #1E3A8A;
        padding: 12px 16px;
        border-radius: 8px;
        font-size: 0.92rem;
        color: #1E293B;
        margin-top: 8px;
    }
    .warn-card {
        background: #FEF2F2;
        border-left: 4px solid #DC2626;
        padding: 12px 16px;
        border-radius: 8px;
        font-size: 0.92rem;
        color: #7F1D1D;
        margin-top: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def derinlik_olcekle_kademeli(d_series: pd.Series) -> np.ndarray:
    """
    Derinlik eksenini sığ bölgedeki yoğunluğu rahat seçebilmek için 3 kademede ölçekler:
      - 0 - 30 km  -> 4x genişletme (x = 4 * d         -> 0..120 birim)
      - 30 - 50 km -> 2x genişletme (x = 120 + 2*(d-30) -> 120..160 birim)
      - 50+ km     -> 1x standart   (x = 160 + (d-50))
    Negatif değerleri 0'a sabitler.
    """
    d = np.maximum(0.0, pd.to_numeric(d_series, errors="coerce").fillna(0.0).values)
    return np.where(
        d <= 30.0,
        d * 4.0,
        np.where(d <= 50.0, 120.0 + (d - 30.0) * 2.0, 160.0 + (d - 50.0)),
    )


@st.cache_data(ttl=300, show_spinner="AFAD, Kandilli ve USGS canlı verileri kontrol ediliyor...")
def canli_deprem_verisi_cek():
    """Sayfa açıldığında ve her 5 dakikada bir AFAD+Kandilli+USGS'ten otomatik canlı veri çeker."""
    csv_path = "data/temiz_deprem_verisi.csv"
    guncelleme_zamani = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y %H:%M TSİ")
    dfs = []
    uyarilar = []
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
        if os.path.exists(csv_path):
            return pd.read_csv(csv_path), f"Önbellek CSV ({guncelleme_zamani})", uyarilar
        return pd.DataFrame(), guncelleme_zamani, uyarilar

    birlesik = pd.concat(dfs, ignore_index=True)
    tekil = tekillestir(birlesik)
    skorlu = skor_ekle(tekil)
    df_tr = skorlu[skorlu["il"] != "Bilinmiyor / Yurt Dışı"].copy()
    df_tr = dbscan_kumele(df_tr, eps_km=30.0, min_samples=5)

    os.makedirs("data", exist_ok=True)
    try:
        df_tr.to_csv(csv_path, index=False)
        upsert_depremler(df_tr)
    except Exception:
        pass
    return df_tr, guncelleme_zamani, uyarilar


# ---------------- SOL PANEL: SADECE VERİ & FİLTRELER ----------------
st.sidebar.markdown("### ⚙️ Veri & Filtreler")

arsiv_kullan = st.sidebar.toggle(
    "🗄️ SQLite Tarihsel Arşivi Dahil Et",
    value=True,
    help="Canlı çekilen verileri kalıcı data/depremler.db geçmişiyle birleştirir.",
)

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

st.sidebar.caption(f"🟢 Otomatik Canlı Senkron (5 dk) · Son: **{son_guncelleme}**")

if df_ham.empty:
    st.error("Gösterilecek deprem verisi bulunamadı. Lütfen 'Canlı Verileri Çek' butonuna basın.")
    st.stop()

iller_liste = ["Tümü"] + sorted(df_ham["il"].dropna().unique().tolist())
secili_il = st.sidebar.selectbox("📍 İl Seçimi", iller_liste, index=0)

min_m_val = float(df_ham["buyukluk"].min())
max_m_val = float(df_ham["buyukluk"].max())
min_mag = st.sidebar.slider(
    "🌋 Minimum Büyüklük (M)",
    min_value=round(min_m_val, 1),
    max_value=round(max_m_val, 1),
    value=round(min_m_val, 1),
    step=0.1,
)

oncelik_secenekleri = ["Kritik", "Yüksek", "Orta", "Düşük"]
secili_oncelikler = st.sidebar.multiselect(
    "🚨 Öncelik Seviyesi (TAMP / PAGER)",
    options=oncelik_secenekleri,
    default=oncelik_secenekleri,
)

kaynak_secenekleri = sorted(df_ham["kaynak"].dropna().unique().tolist())
secili_kaynaklar = st.sidebar.multiselect(
    "📡 Veri Kaynağı",
    options=kaynak_secenekleri,
    default=kaynak_secenekleri,
)

max_fay_data = int(max(50, df_ham["fay_mesafesi_km"].max())) + 5
fay_max_km = st.sidebar.slider(
    "📏 Maksimum Faya Mesafe (km)",
    min_value=5,
    max_value=max_fay_data,
    value=max_fay_data,
    step=5,
)

# Tarih Aralığı Filtresi
dt_series = pd.to_datetime(df_ham["tarih_tr"], errors="coerce")
min_date = dt_series.min().date() if dt_series.notna().any() else pd.Timestamp.today().date()
max_date = dt_series.max().date() if dt_series.notna().any() else pd.Timestamp.today().date()
tarih_araligi = st.sidebar.date_input(
    "📅 Tarih Aralığı",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)
if isinstance(tarih_araligi, tuple) and len(tarih_araligi) == 2:
    t_bas, t_bit = tarih_araligi
else:
    t_bas, t_bit = min_date, max_date

# Konsensüs farkındalıklı veri kaynağı filtresi (USGS/Kandilli seçildiğinde ortak teyitli kayıtları da getirir)
if "konsensus_kaynaklar" in df_ham.columns and secili_kaynaklar:
    kaynak_mask = df_ham["kaynak"].isin(secili_kaynaklar) | df_ham["konsensus_kaynaklar"].fillna("").apply(
        lambda s: any(k in str(s).split("+") for k in secili_kaynaklar)
    )
else:
    kaynak_mask = df_ham["kaynak"].isin(secili_kaynaklar)

# Filtreleme uygula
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

# ---------------- ANA BAŞLIK ----------------
st.markdown('<div class="main-header">🌋 Türkiye Deprem Risk, Diri Fay ve Maruziyet Paneli</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-header">AFAD + Kandilli Rasathanesi + USGS Konsensüs | MTA Diri Faylar | TAMP/MMI, TÜİK HEI & DBSCAN</div>',
    unsafe_allow_html=True,
)

# ---------------- ÜST NAVİGASYON BARI ----------------
SAYFALAR = [
    ("harita", "🗺️ Deprem"),
    ("hava", "🌦️ Hava"),
    ("analiz", "📊 Analiz"),
    ("sismik", "🧮 Modeller"),
    ("konum", "📍 Konum"),
    ("demo", "🧪 Afet Demo"),
    ("tablo", "📋 Rapor"),
]

if "aktif_sayfa" not in st.session_state:
    st.session_state["aktif_sayfa"] = "harita"

nav_cols = st.columns(len(SAYFALAR))
for col, (key, label) in zip(nav_cols, SAYFALAR):
    btn_type = "primary" if st.session_state["aktif_sayfa"] == key else "secondary"
    if col.button(label, key=f"top_nav_{key}", type=btn_type, use_container_width=True):
        st.session_state["aktif_sayfa"] = key
        st.rerun()

# ---------------- KPI KARTLARI ----------------
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Toplam Deprem", f"{len(df_filtre)}")
k2.metric("Maks. Büyüklük", f"{df_filtre['buyukluk'].max():.1f} M" if not df_filtre.empty else "-")
k3.metric("Kritik Öncelikli (S2-S4)", f"{(df_filtre['oncelik'] == 'Kritik').sum()}")
k4.metric("Faya Yakın (≤10 km)", f"{(df_filtre['fay_mesafesi_km'] <= 10.0).sum()}")

b_val, b_err, n_b = gutenberg_richter_b_degeri(df_filtre, mc=3.0, pencere_gun=365)
b7_val, b7_err, n_b7 = gutenberg_richter_b_degeri(df_filtre, mc=2.0, pencere_gun=7)
k5.metric("Gutenberg-Richter b (12Ay)", f"{b_val:.2f} ± {b_err:.2f}" if b_val is not None else "Veri Az (<10)")

if df_filtre.empty:
    st.warning("Seçili filtrelere uyan deprem kaydı bulunamadı.")
    st.stop()

aktif = st.session_state["aktif_sayfa"]

# ==============================================================================
# SAYFA 1: 🗺️ İNTERAKTİF HARİTA + İLK 15 İL ÖZETİ VE VERİ LİSTESİ
# ==============================================================================
if aktif == "harita":
    st.subheader("🗺️ İnteraktif Deprem Risk ve Diri Fay Haritası")
    st.caption("Sağ üstteki katman simgesinden MTA Diri Fay Hatlarını, DBSCAN Kümelerini ve Isı Haritasını açıp kapatabilirsiniz.")

    harita = interaktif_harita_olustur(df_filtre, dosya_adi=None, sessiz=True)
    if harita is not None:
        st_folium(harita, use_container_width=True, height=560, returned_objects=[])

    st.divider()
    st.subheader("📍 İlk 15 İl — Özet Değerler ve Sismik Risk Tablosu")

    agg_dict = {
        "Deprem_Sayisi": ("buyukluk", "count"),
        "Ort_Buyukluk": ("buyukluk", "mean"),
        "Maks_Buyukluk": ("buyukluk", "max"),
        "Ort_Derinlik_km": ("derinlik", "mean"),
        "Ort_Risk_Skoru": ("oncelik_skoru", "mean"),
        "Ort_HEI": ("maruziyet_skoru", "mean"),
        "Ort_Fay_km": ("fay_mesafesi_km", "mean"),
        "Kritik_Sayisi": ("oncelik", lambda s: int((s == "Kritik").sum())),
    }
    if "tahmini_mmi" in df_filtre.columns:
        agg_dict["Maks_MMI"] = ("tahmini_mmi", "max")

    ilk15_ozet = (
        df_filtre.groupby("il")
        .agg(**agg_dict)
        .sort_values(["Deprem_Sayisi", "Maks_Buyukluk"], ascending=False)
        .head(15)
        .reset_index()
    )
    ilk15_ozet.rename(columns={
        "il": "İl",
        "Deprem_Sayisi": "Deprem Sayısı",
        "Ort_Buyukluk": "Ort. Büyüklük (M)",
        "Maks_Buyukluk": "Maks. Büyüklük (M)",
        "Ort_Derinlik_km": "Ort. Derinlik (km)",
        "Maks_MMI": "Maks. MMI",
        "Ort_Risk_Skoru": "Ort. Risk Skoru",
        "Ort_HEI": "Ort. Maruziyet (HEI)",
        "Ort_Fay_km": "Ort. Faya Mesafe (km)",
        "Kritik_Sayisi": "Kritik Sayısı",
    }, inplace=True)

    risk_kolonlari = [c for c in ["Deprem Sayısı", "Maks. Büyüklük (M)", "Maks. MMI", "Ort. Risk Skoru", "Ort. Maruziyet (HEI)", "Kritik Sayısı"] if c in ilk15_ozet.columns]
    styled_ilk15 = (
        ilk15_ozet.style
        .format({
            "Ort. Büyüklük (M)": "{:.2f}",
            "Maks. Büyüklük (M)": "{:.1f}",
            "Ort. Derinlik (km)": "{:.1f}",
            "Maks. MMI": "{:.1f}",
            "Ort. Risk Skoru": "{:.1f}",
            "Ort. Maruziyet (HEI)": "{:.1f}",
            "Ort. Faya Mesafe (km)": "{:.1f}",
        })
        .background_gradient(subset=risk_kolonlari, cmap="YlOrRd")
        .background_gradient(subset=["Ort. Faya Mesafe (km)"], cmap="YlOrRd_r")
    )
    st.dataframe(
        styled_ilk15,
        use_container_width=True,
        hide_index=True,
    )

    # İnteraktif Plotly Isı Haritası (İlk 15 İl x Risk Metrikleri)
    st.markdown("#### 🔥 İlk 15 İl — Çok Boyutlu Sismik Risk Isı Haritası")
    heat_cols = [c for c in ["Deprem Sayısı", "Ort. Büyüklük (M)", "Maks. Büyüklük (M)", "Maks. MMI", "Ort. Risk Skoru", "Ort. Maruziyet (HEI)", "Kritik Sayısı", "Ort. Faya Mesafe (km)"] if c in ilk15_ozet.columns]
    heat_raw = ilk15_ozet.set_index("İl")[heat_cols].copy()
    heat_norm = pd.DataFrame(index=heat_raw.index, columns=heat_raw.columns, dtype=float)
    for col_name in heat_cols:
        vals = heat_raw[col_name].astype(float)
        vmin, vmax = vals.min(), vals.max()
        if vmax == vmin:
            norm_v = pd.Series(50.0, index=vals.index)
        else:
            norm_v = (vals - vmin) / (vmax - vmin) * 100.0
        # Faya mesafe azaldıkça risk artar -> ters çevir
        if col_name == "Ort. Faya Mesafe (km)":
            norm_v = 100.0 - norm_v
        heat_norm[col_name] = norm_v

    text_matrix = [
        [f"{heat_raw.iloc[r, c]:.0f}" if heat_cols[c] in ("Deprem Sayısı", "Kritik Sayısı") else f"{heat_raw.iloc[r, c]:.1f}"
         for c in range(len(heat_cols))]
        for r in range(len(heat_raw))
    ]
    fig_heat = go.Figure(data=go.Heatmap(
        z=heat_norm.values,
        x=heat_cols,
        y=heat_raw.index.tolist(),
        text=text_matrix,
        texttemplate="%{text}",
        textfont={"size": 11},
        colorscale="YlOrRd",
        colorbar=dict(title="Risk Yoğunluğu<br>(0-100)"),
        hovertemplate="<b>%{y}</b><br>%{x}: <b>%{text}</b><br>Göreceli Risk Yoğunluğu: %{z:.0f}/100<extra></extra>",
    ))
    fig_heat.update_layout(
        yaxis=dict(autorange="reversed"),
        xaxis=dict(side="top"),
        height=470,
        margin=dict(l=10, r=10, t=50, b=10),
    )
    st.plotly_chart(fig_heat, use_container_width=True)

    st.subheader("📑 İlk 15 İle Ait Deprem Kayıtları Listesi")
    ilk15_iller = ilk15_ozet["İl"].tolist()
    df_ilk15_veriler = df_filtre[df_filtre["il"].isin(ilk15_iller)].copy()

    # Güncellik + Öncelik Bileşik Skoru: En son depremler üstte, aynı günlerde yüksek öncelikliler öne çıkar
    dt_ilk15 = pd.to_datetime(df_ilk15_veriler["tarih_tr"], errors="coerce")
    ref_dt = dt_ilk15.max() if dt_ilk15.notna().any() else pd.Timestamp.now()
    gecen_gun = np.maximum(0.0, (ref_dt - dt_ilk15).dt.total_seconds().fillna(999999.0) / 86400.0)
    guncellik_katsayi = 1.0 / (1.0 + gecen_gun / 3.0)
    df_ilk15_veriler["guncel_oncelik"] = (guncellik_katsayi * (40.0 + df_ilk15_veriler["oncelik_skoru"].fillna(0.0))).round(2)

    sira_secenekleri = {
        "Güncel + Öncelik Dengeli (En Son & Kritik Üstte — Varsayılan)": (["guncel_oncelik", "tarih_tr"], [False, False]),
        "Tarih (Saf En Yeniden Eskiye)": (["tarih_tr"], [False]),
        "Öncelik Skoru (Yüksekten Düşüğe)": (["oncelik_skoru", "buyukluk"], [False, False]),
        "Büyüklük (M — En Büyükten Küçüğe)": (["buyukluk", "oncelik_skoru"], [False, False]),
        "İnsani Maruziyet (HEI — En Yüksekten Düşüğe)": (["maruziyet_skoru", "buyukluk"], [False, False]),
        "Faya Mesafe (En Yakından Uzağa)": (["fay_mesafesi_km", "buyukluk"], [True, False]),
    }
    secili_sira = st.selectbox("🔽 Liste Sıralama Kriteri", list(sira_secenekleri.keys()), index=0)
    sira_kol, sira_asc = sira_secenekleri[secili_sira]

    liste_kolonlar = [
        c for c in [
            "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi",
            "oncelik", "tamp_seviye", "oncelik_skoru", "guncel_oncelik", "maruziyet_skoru",
            "en_yakin_fay", "fay_mesafesi_km", "kaynak"
        ] if c in df_ilk15_veriler.columns
    ]
    st.dataframe(
        df_ilk15_veriler[liste_kolonlar].sort_values(sira_kol, ascending=sira_asc),
        use_container_width=True,
        height=380,
        hide_index=True,
    )

# ==============================================================================
# SAYFA 1B: 🌦️ TÜRKİYE HAVA DURUMU & AFAD / MGM METEOUYARI HARİTASI (7 GÜNLÜK)
# ==============================================================================
elif aktif == "hava":
    st.subheader("🌦️ Türkiye 81 İl Canlı Hava Durumu & AFAD / MGM MeteoUYARI Haritası")
    st.caption(
        "AFAD ve Meteoroloji Genel Müdürlüğü (MGM) tarafından kullanılan 4 kademeli MeteoAlarm/MeteoUYARI "
        "renk standartlarına (Yeşil · Sarı · Turuncu · Kırmızı) göre 81 ilin 7 günlük meteorolojik risk haritası."
    )

    @st.cache_data(ttl=300, show_spinner=False)
    def _hava_yukle_7gun():
        return fetch_turkiye_hava_ham_7gun()

    h_day_col, h_btn_col, _ = st.columns([2, 1.2, 1.5])
    if h_btn_col.button("🔄 81 İl Hava Verisini Yenile", use_container_width=True):
        _hava_yukle_7gun.clear()

    with st.spinner("81 ilin 7 günlük canlı meteoroloji verileri çekiliyor (Open-Meteo)..."):
        try:
            hava_payload, hava_tarihler = _hava_yukle_7gun()
        except Exception as exc:
            st.error(f"Hava durumu verisi alınamadı: {exc}")
            hava_payload, hava_tarihler = [], []

    gun_etiketleri = []
    for i, t_str in enumerate(hava_tarihler[:7]):
        ek = "Bugün" if i == 0 else ("Yarın" if i == 1 else f"+{i} Gün")
        gun_etiketleri.append(f"{ek} ({t_str})")

    if gun_etiketleri:
        secili_gun_idx = h_day_col.selectbox(
            "📅 Tahmin Günü Seçimi (Varsayılan: Bugün)",
            options=list(range(len(gun_etiketleri))),
            index=0,
            format_func=lambda idx: gun_etiketleri[idx],
        )
        df_hava = parse_hava_gun(hava_payload, gun_index=secili_gun_idx)
    else:
        df_hava = pd.DataFrame()

    if not df_hava.empty:
        kirmizi_n = int((df_hava["uyari_kodu"] == "Kırmızı").sum())
        turuncu_n = int((df_hava["uyari_kodu"] == "Turuncu").sum())
        sari_n = int((df_hava["uyari_kodu"] == "Sarı").sum())
        maks_hamle = float(df_hava["hamle_kmh"].max())
        maks_yagis = float(df_hava["yagis_24s_mm"].max())

        hk1, hk2, hk3, hk4, hk5 = st.columns(5)
        hk1.metric("🔴 Kırmızı Alarm", f"{kirmizi_n} İl")
        hk2.metric("🟠 Turuncu Alarm", f"{turuncu_n} İl")
        hk3.metric("🟡 Sarı Uyarı", f"{sari_n} İl")
        hk4.metric("💨 Maks. Rüzgar Hamlesi", f"{maks_hamle:.0f} km/sa")
        hk5.metric("🌧️ Maks. 24s Yağış", f"{maks_yagis:.1f} mm")

        h_harita = hava_durumu_haritasi_olustur(df_hava)
        if h_harita is not None:
            st_folium(h_harita, use_container_width=True, height=540, returned_objects=[])

        st.divider()
        hc1, hc2 = st.columns(2)
        with hc1:
            top_ruzgar = df_hava.sort_values("hamle_kmh", ascending=False).head(12)
            fig_w = px.bar(
                top_ruzgar,
                x="hamle_kmh",
                y="il",
                orientation="h",
                color="uyari_kodu",
                color_discrete_map=UYARI_RENK,
                title="💨 En Kuvvetli Rüzgar Hamlesi Beklenen 12 İl (km/sa)",
                labels={"hamle_kmh": "Maks. Hamle (km/sa)", "il": "İl", "uyari_kodu": "Uyarı"},
            )
            fig_w.update_layout(yaxis={"categoryorder": "total ascending"}, height=390)
            st.plotly_chart(fig_w, use_container_width=True)

        with hc2:
            top_yagis = df_hava.sort_values("yagis_24s_mm", ascending=False).head(12)
            fig_r = px.bar(
                top_yagis,
                x="yagis_24s_mm",
                y="il",
                orientation="h",
                color="uyari_kodu",
                color_discrete_map=UYARI_RENK,
                title="🌧️ 24 Saatlik En Yüksek Yağış Beklenen 12 İl (mm)",
                labels={"yagis_24s_mm": "24s Toplam Yağış (mm)", "il": "İl", "uyari_kodu": "Uyarı"},
            )
            fig_r.update_layout(yaxis={"categoryorder": "total ascending"}, height=390)
            st.plotly_chart(fig_r, use_container_width=True)

        st.markdown("#### 📋 81 İl Canlı Meteoroloji & MeteoUYARI Tablosu")
        uyari_filtre = st.multiselect(
            "Uyarı Koduna Göre Filtrele",
            options=["Kırmızı", "Turuncu", "Sarı", "Yeşil"],
            default=["Kırmızı", "Turuncu", "Sarı", "Yeşil"],
        )
        goster_hava = df_hava[df_hava["uyari_kodu"].isin(uyari_filtre)][[
            "il", "uyari_kodu", "uyari_sebebi", "durum", "sicaklik_c", "min_c", "max_c",
            "nem_pct", "ruzgar_kmh", "hamle_kmh", "yagis_24s_mm", "kar_24s_cm"
        ]].rename(columns={
            "il": "İl",
            "uyari_kodu": "Uyarı Kodu",
            "uyari_sebebi": "Uyarı Sebebi",
            "durum": "Hava Durumu",
            "sicaklik_c": "Anlık (°C)",
            "min_c": "Min (°C)",
            "max_c": "Maks (°C)",
            "nem_pct": "Nem (%)",
            "ruzgar_kmh": "Rüzgar (km/sa)",
            "hamle_kmh": "Hamle (km/sa)",
            "yagis_24s_mm": "24s Yağış (mm)",
            "kar_24s_cm": "24s Kar (cm)",
        })
        st.dataframe(goster_hava, use_container_width=True, height=420, hide_index=True)

        st.markdown(
            '<div class="info-card"><b>ℹ️ AFAD / MGM MeteoUYARI Eşik Standardı:</b> '
            '<b>Yağış (24s):</b> Sarı 21–50 mm · Turuncu 51–100 mm · Kırmızı &gt;100 mm &nbsp;|&nbsp; '
            '<b>Rüzgar Hamlesi:</b> Sarı 50–74 · Turuncu 75–99 · Kırmızı ≥100 km/sa &nbsp;|&nbsp; '
            '<b>Kar (24s):</b> Sarı 5–19 · Turuncu 20–49 · Kırmızı ≥50 cm &nbsp;|&nbsp; '
            '<b>Don/Sıcak:</b> Sarı ≤-5°C / ≥38°C · Turuncu ≤-12°C / ≥42°C.</div>',
            unsafe_allow_html=True,
        )

# ==============================================================================
# SAYFA 2: 📊 İL & MARUZİYET ANALİZİ (0-30 KM 4X, 30-50 KM 2X DERİNLİK GRAFİĞİ)
# ==============================================================================
elif aktif == "analiz":
    st.subheader("📊 İl Bazlı Risk, Maruziyet ve Derinlik-Büyüklük Analizi")
    col1, col2 = st.columns(2)

    with col1:
        il_grp = (
            df_filtre.groupby("il")
            .agg(
                deprem_sayisi=("buyukluk", "count"),
                ort_skor=("oncelik_skoru", "mean"),
                ort_hei=("maruziyet_skoru", "mean"),
            )
            .sort_values("deprem_sayisi", ascending=False)
            .head(15)
            .reset_index()
        )
        fig_il = px.bar(
            il_grp,
            x="deprem_sayisi",
            y="il",
            orientation="h",
            color="ort_hei",
            color_continuous_scale="Reds",
            title="En Çok Deprem Olan İlk 15 İl (Renk = İnsani Maruziyet HEI)",
            labels={"deprem_sayisi": "Deprem Sayısı", "il": "İl", "ort_hei": "Ort. HEI"},
        )
        fig_il.update_layout(yaxis={"categoryorder": "total ascending"}, height=480)
        st.plotly_chart(fig_il, use_container_width=True)

    with col2:
        df_plot = df_filtre.copy()
        df_plot["derinlik_temiz"] = df_plot["derinlik"].clip(lower=0.0)
        df_plot["derinlik_x"] = derinlik_olcekle_kademeli(df_plot["derinlik_temiz"])
        df_plot["boyut"] = df_plot["maruziyet_skoru"].fillna(10.0).clip(lower=6.0)

        max_d = max(50.0, float(df_plot["derinlik_temiz"].max()))
        real_ticks = [0, 5, 10, 15, 20, 25, 30, 40, 50]
        next_t = 100
        while next_t <= max_d + 50:
            real_ticks.append(next_t)
            next_t += 50
        tick_vals = [float(derinlik_olcekle_kademeli(pd.Series([t]))[0]) for t in real_ticks]
        tick_text = [str(t) for t in real_ticks]
        x_max_axis = float(derinlik_olcekle_kademeli(pd.Series([max_d]))[0]) + 12.0

        renk_paleti = {
            "Kritik": "#D32F2F",
            "Yüksek": "#FF8F00",
            "Orta": "#F4D03F",
            "Düşük": "#78909C",
        }

        fig_scat = go.Figure()
        for seviye in ["Kritik", "Yüksek", "Orta", "Düşük"]:
            sub = df_plot[df_plot["oncelik"] == seviye]
            if sub.empty:
                continue
            mmi_col = sub["tahmini_mmi"] if "tahmini_mmi" in sub.columns else pd.Series([0.0] * len(sub), index=sub.index)
            tamp_col = sub["tamp_seviye"] if "tamp_seviye" in sub.columns else pd.Series(["-"] * len(sub), index=sub.index)
            custom_data = np.stack([
                sub["il"].astype(str),
                sub["yer"].astype(str),
                sub["derinlik_temiz"].round(1),
                mmi_col.round(1),
                tamp_col.astype(str),
                sub["maruziyet_skoru"].round(1),
                sub["en_yakin_fay"].astype(str),
                sub["fay_mesafesi_km"].round(1),
                sub["kaynak"].astype(str),
            ], axis=-1)

            fig_scat.add_trace(go.Scatter(
                x=sub["derinlik_x"],
                y=sub["buyukluk"],
                mode="markers",
                name=seviye,
                customdata=custom_data,
                marker=dict(
                    size=np.clip(sub["boyut"] / 4.2, 7, 21),
                    color=renk_paleti[seviye],
                    opacity=0.88,
                    line=dict(color="#1E293B", width=0.8),
                ),
                hovertemplate=(
                    "<b>%{customdata[0]}</b> — %{customdata[1]}<br>"
                    "Büyüklük: <b>%{y:.1f} M</b> | Derinlik: <b>%{customdata[2]} km</b><br>"
                    "MMI: %{customdata[3]} | %{customdata[4]}<br>"
                    "HEI: %{customdata[5]} | Fay: %{customdata[6]} (%{customdata[7]} km)<br>"
                    "Kaynak: %{customdata[8]}<extra></extra>"
                ),
            ))

        # 0-10 km Sığ Koridor (x: 0..40), 30 km sınırı (x: 120), 50 km sınırı (x: 160)
        fig_scat.add_vrect(
            x0=0, x1=40, fillcolor="red", opacity=0.08, line_width=0,
            annotation_text="Kritik Sığ (0-10 km)", annotation_position="top left",
        )
        fig_scat.add_vline(
            x=120, line_dash="dot", line_color="#1D4ED8", line_width=1.4,
            annotation_text="30 km (0-30: 4x)", annotation_position="top right",
        )
        fig_scat.add_vline(
            x=160, line_dash="dot", line_color="#64748B", line_width=1.2,
            annotation_text="50 km", annotation_position="bottom right",
        )
        fig_scat.update_layout(
            title="Derinlik vs Büyüklük (0–30 km Ekstra 2x Genişletilmiş)",
            xaxis=dict(
                title="Odak Derinliği (km) — [0–30 km: 4x | 30–50 km: 2x | 50+ km: 1x]",
                tickmode="array",
                tickvals=tick_vals,
                ticktext=tick_text,
                range=[0, x_max_axis],
                zeroline=True,
            ),
            yaxis=dict(title="Büyüklük (M)"),
            legend_title="Öncelik Seviyesi",
            height=480,
            hovermode="closest",
        )
        st.plotly_chart(fig_scat, use_container_width=True)

    col3, col4 = st.columns(2)
    with col3:
        fay_df = (
            df_filtre["en_yakin_fay"]
            .value_counts()
            .head(10)
            .rename_axis("Fay Zonu")
            .reset_index(name="Deprem Sayısı")
        )
        fig_fay = px.bar(
            fay_df,
            x="Deprem Sayısı",
            y="Fay Zonu",
            orientation="h",
            title="En Aktif Diri Fay Zonları",
            color_discrete_sequence=["#8E44AD"],
        )
        fig_fay.update_layout(yaxis={"categoryorder": "total ascending"}, height=400)
        st.plotly_chart(fig_fay, use_container_width=True)

    with col4:
        fig_kaynak = px.pie(
            df_filtre,
            names="kaynak",
            hole=0.45,
            title="Veri Kaynağı Dağılımı (AFAD / Kandilli / USGS)",
            color_discrete_map={"AFAD": "#3498DB", "Kandilli": "#E67E22", "USGS": "#9B59B6"},
        )
        fig_kaynak.update_layout(height=400)
        st.plotly_chart(fig_kaynak, use_container_width=True)

    # ⚖️ İKİ İLİ YAN YANA KARŞILAŞTIRMA
    st.divider()
    st.subheader("⚖️ İki İli Yan Yana Karşılaştır")
    aktif_iller = df_filtre["il"].value_counts().index.tolist()
    if len(aktif_iller) >= 2:
        ic1, ic2 = st.columns(2)
        il_a = ic1.selectbox("1. İl", aktif_iller, index=0, key="karsilastir_il_a")
        il_b = ic2.selectbox("2. İl", aktif_iller, index=1, key="karsilastir_il_b")
        df_a = df_filtre[df_filtre["il"] == il_a]
        df_b = df_filtre[df_filtre["il"] == il_b]

        def _il_metrikleri(sub_df):
            return {
                "Deprem Sayısı": len(sub_df),
                "Ort. Büyüklük (M)": round(float(sub_df["buyukluk"].mean()), 2),
                "Maks. Büyüklük (M)": round(float(sub_df["buyukluk"].max()), 1),
                "Ort. Derinlik (km)": round(float(sub_df["derinlik"].mean()), 1),
                "Ort. Fay Mesafesi (km)": round(float(sub_df["fay_mesafesi_km"].mean()), 1),
                "Ort. Risk Skoru": round(float(sub_df["oncelik_skoru"].mean()), 1),
                "Ort. Maruziyet (HEI)": round(float(sub_df["maruziyet_skoru"].mean()), 1),
                "Kritik Sayısı": int((sub_df["oncelik"] == "Kritik").sum()),
            }

        m_a, m_b = _il_metrikleri(df_a), _il_metrikleri(df_b)
        k_df = pd.DataFrame({"Metrik": list(m_a.keys()), il_a: list(m_a.values()), il_b: list(m_b.values())})

        kc_left, kc_right = st.columns([1, 1.3])
        with kc_left:
            st.dataframe(k_df, use_container_width=True, hide_index=True, height=325)
        with kc_right:
            saat_a = df_a["saat"].value_counts().reindex(range(24), fill_value=0)
            saat_b = df_b["saat"].value_counts().reindex(range(24), fill_value=0)
            fig_cmp = go.Figure()
            fig_cmp.add_trace(go.Bar(x=list(range(24)), y=saat_a.values, name=il_a, marker_color="#DC2626", opacity=0.8))
            fig_cmp.add_trace(go.Bar(x=list(range(24)), y=saat_b.values, name=il_b, marker_color="#2563EB", opacity=0.8))
            fig_cmp.update_layout(
                title=f"24 Saatlik Aktivite Karşılaştırması: {il_a} vs {il_b}",
                xaxis_title="Saat (TSİ)",
                yaxis_title="Deprem Sayısı",
                barmode="group",
                height=325,
                margin=dict(t=40, b=25),
            )
            st.plotly_chart(fig_cmp, use_container_width=True)
    else:
        st.info("İl karşılaştırması için filtrelerde en az 2 farklı il bulunmalıdır.")

# ==============================================================================
# SAYFA 3: 🧮 SİSMOLOJİK MODELLER (ANLAŞILIR ÖZET, B-DEĞERİ & DBSCAN)
# ==============================================================================
elif aktif == "sismik":
    st.subheader("🧮 İleri Düzey Sismolojik Modeller ve Tektonik Yorum")

    # Anlaşılır Üst Özet Metrikleri
    sig_orani = (df_filtre["derinlik"] <= 15.0).mean() * 100.0
    max_m = float(df_filtre["buyukluk"].max())
    # Gutenberg-Richter sismik enerji: log10(E_joule) = 4.8 + 1.5*M -> 1 ton TNT = 4.184e9 Joule
    enerji_tnt = (10 ** (4.8 + 1.5 * max_m)) / 4.184e9

    kumeli_all = df_filtre[df_filtre["kume_id"] >= 0] if "kume_id" in df_filtre.columns else pd.DataFrame()
    kume_sayisi = int(kumeli_all["kume_id"].nunique()) if not kumeli_all.empty else 0
    kume_orani = (len(kumeli_all) / len(df_filtre) * 100.0) if len(df_filtre) > 0 else 0.0

    if b_val is None:
        gerilim_etiket = "Yetersiz Veri"
        gerilim_aciklama = "b-değeri hesabı için M ≥ 3.0 büyüklüğünde en az 10 deprem gereklidir."
    elif b_val < 0.8:
        gerilim_etiket = "🔴 Yüksek Tektonik Gerilim"
        gerilim_aciklama = (
            f"Hesaplanan <b>b = {b_val:.2f} ± {b_err:.2f}</b> (N={n_b}) değeri 1.0 eşiğinin belirgin biçimde altındadır. "
            "Sismolojide düşük b-değeri, incelenen dönemde büyük büyüklüklü depremlerin küçük depremlere oranla görece fazla olduğunu "
            "ve bölgede <b>yüksek tektonik stres birikimi</b> bulunduğunu gösterir."
        )
    elif b_val <= 1.2:
        gerilim_etiket = "🟡 Normal Sismik Denge"
        gerilim_aciklama = (
            f"Hesaplanan <b>b = {b_val:.2f} ± {b_err:.2f}</b> (N={n_b}) değeri küresel ortalama (~1.0) civarındadır. "
            "Küçük ve orta ölçekli depremler doğal sismik denge içinde dağılmaktadır."
        )
    else:
        gerilim_etiket = "🟢 Küçük Deprem Ağırlıklı / Rahatlama"
        gerilim_aciklama = (
            f"Hesaplanan <b>b = {b_val:.2f} ± {b_err:.2f}</b> (N={n_b}) değeri 1.2'nin üzerindedir. "
            "Bölgedeki hareketlilik ağırlıklı olarak küçük çaplı mikro sarsıntılar ve stres boşalması şeklindedir."
        )

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Tektonik Gerilim (12Ay, Mc=3.0)", gerilim_etiket, f"b = {b_val:.2f} ± {b_err:.2f} (N={n_b})" if b_val else "-")
    s2.metric("Kısa Vadeli b-Değeri (7G, Mc=2.0)", f"{b7_val:.2f} ± {b7_err:.2f}" if b7_val else "Veri Az", f"N={n_b7} (Homojen 7 Gün)")
    s3.metric("Aktif Deprem Fırtınası (DBSCAN)", f"{kume_sayisi} Küme", f"Depremlerin %{kume_orani:.0f}'i küme içinde")
    s4.metric(f"En Büyük ({max_m:.1f} M) Enerjisi", f"~{enerji_tnt:,.0f} ton TNT", f"Sığ (≤15 km) oranı: %{sig_orani:.0f}")

    st.divider()
    c_gr, c_db = st.columns(2)

    with c_gr:
        st.markdown("#### 📈 Gutenberg-Richter Frekans–Büyüklük Analizi")
        mags_all = df_filtre["buyukluk"].values
        mag_bins = np.arange(2.0, np.ceil(mags_all.max() * 10) / 10 + 0.1, 0.2)
        cum_counts = [np.sum(mags_all >= m) for m in mag_bins]
        valid = [i for i, c in enumerate(cum_counts) if c > 0]

        fig_gr = go.Figure()
        fig_gr.add_trace(go.Scatter(
            x=mag_bins[valid],
            y=np.log10(np.array(cum_counts)[valid]),
            mode="markers",
            name="Gözlemlenen Deprem Sayısı (log10 N)",
            marker=dict(color="#C0392B", size=9, line=dict(color="black", width=0.6)),
            hovertemplate="Büyüklük ≥ <b>%{x:.1f} M</b><br>log10(N): %{y:.2f}<extra></extra>",
        ))
        if b_val is not None:
            mc = 3.0
            mags_mc = mags_all[mags_all >= mc]
            a_val = np.log10(len(mags_mc)) + b_val * mc
            x_line = np.linspace(mc, mag_bins[valid].max(), 40)
            fig_gr.add_trace(go.Scatter(
                x=x_line,
                y=a_val - b_val * x_line,
                mode="lines",
                name=f"Model Eğimi: b = {b_val:.2f} ± {b_err:.2f}",
                line=dict(color="#1B4F72", dash="dash", width=2.5),
            ))
            fig_gr.add_vline(x=mc, line_dash="dot", line_color="#64748B", annotation_text="Tamlık Eşiği (Mc=3.0)")

        fig_gr.update_layout(
            xaxis_title="Deprem Büyüklüğü (M)",
            yaxis_title="log10(N ≥ M) — Kümülatif Sayı",
            height=410,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_gr, use_container_width=True)

        card_cls = "warn-card" if (b_val is not None and b_val < 0.8) else "info-card"
        st.markdown(
            f'<div class="{card_cls}"><b>💡 Bu Grafik Ne Anlatıyor?</b><br>{gerilim_aciklama}</div>',
            unsafe_allow_html=True,
        )

    with c_db:
        st.markdown("#### ⚡ DBSCAN Deprem Fırtınası Kümeleri (30 km Yarıçap)")
        if not kumeli_all.empty:
            kume_ozet = (
                kumeli_all.groupby("kume_id")
                .agg(
                    Odak_Il=("il", lambda x: x.mode()[0]),
                    Deprem_Sayisi=("buyukluk", "count"),
                    Max_Buyukluk=("buyukluk", "max"),
                    Ort_Derinlik=("derinlik", "mean"),
                    Ort_HEI=("maruziyet_skoru", "mean"),
                    Ort_Fay_km=("fay_mesafesi_km", "mean"),
                )
                .sort_values("Deprem_Sayisi", ascending=False)
                .reset_index()
            )
            kume_ozet["Durum"] = kume_ozet.apply(
                lambda r: "🔴 Yoğun Fırtına" if r["Deprem_Sayisi"] >= 20 else ("🟠 Aktif Küme" if r["Max_Buyukluk"] >= 4.5 else "🟡 Lokal Küme"),
                axis=1,
            )
            kume_ozet["Etiket"] = kume_ozet.apply(lambda r: f"#{r['kume_id']} {r['Odak_Il']}", axis=1)

            fig_db = px.bar(
                kume_ozet.head(10),
                x="Deprem_Sayisi",
                y="Etiket",
                orientation="h",
                color="Max_Buyukluk",
                color_continuous_scale="YlOrRd",
                text="Deprem_Sayisi",
                title="En Yoğun Deprem Kümeleri (Renk = Maks. Büyüklük)",
                labels={"Deprem_Sayisi": "Kümedeki Deprem Sayısı", "Etiket": "Küme & Odak İli", "Max_Buyukluk": "Maks. M"},
            )
            fig_db.update_layout(yaxis={"categoryorder": "total ascending"}, height=280, margin=dict(t=40, b=20))
            st.plotly_chart(fig_db, use_container_width=True)

            goster_kume = kume_ozet[[
                "kume_id", "Odak_Il", "Durum", "Deprem_Sayisi", "Max_Buyukluk", "Ort_Fay_km", "Ort_HEI"
            ]].rename(columns={
                "kume_id": "Küme",
                "Odak_Il": "Odak İli",
                "Deprem_Sayisi": "Sayı",
                "Max_Buyukluk": "Maks. M",
                "Ort_Fay_km": "Fay (km)",
                "Ort_HEI": "Ort. HEI",
            })
            st.dataframe(
                goster_kume.style.format({"Maks. M": "{:.1f}", "Fay (km)": "{:.1f}", "Ort. HEI": "{:.1f}"}),
                use_container_width=True,
                height=220,
                hide_index=True,
            )
            st.markdown(
                '<div class="info-card"><b>💡 DBSCAN Kümeleme Nedir?</b><br>'
                '30 km yarıçap içinde en az 5 depremin yoğunlaştığı bölgeleri otomatik yakalar. '
                'Bağımsız tekil depremler elenir; böylece <b>artçı dizileri</b> ve <b>aktif fay kilitlenmeleri (deprem fırtınaları)</b> anında ayrıştırılır.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("Seçili filtrelerde DBSCAN kümesi (30 km içinde ≥ 5 deprem) bulunmuyor.")

    st.divider()
    c_anom, c_kons = st.columns(2)
    with c_anom:
        st.markdown("#### 🚨 Sismik Anomali Skoru (Son 7 Gün vs Haftalık Ortalama)")
        anom_df = sismik_anomali_hesapla(df_filtre)
        if not anom_df.empty:
            st.dataframe(
                anom_df.head(12).style.format({"Haftalik_Ort": "{:.2f}", "Anomali_Kati": "{:.1f}x", "Son7_Max_M": "{:.1f}"}),
                use_container_width=True,
                height=310,
                hide_index=True,
            )
        else:
            st.info("Anomali hesabı için yeterli tarih verisi yok.")

    with c_kons:
        st.markdown("#### 📡 Kurumlar Arası Çapraz Doğrulama (AFAD / Kandilli / USGS)")
        if "konsensus_kurum_sayisi" in df_filtre.columns:
            coklu = df_filtre[df_filtre["konsensus_kurum_sayisi"] >= 2]
            m1, m2 = st.columns(2)
            m1.metric("Çoklu Kurum Teyitli Deprem", f"{len(coklu)}")
            ort_fark = float(coklu["mag_farki_max"].mean()) if not coklu.empty else 0.0
            m2.metric("Ort. Büyüklük Farkı (ΔM)", f"{ort_fark:.2f} M")
            if not coklu.empty:
                st.dataframe(
                    coklu[["tarih_tr", "il", "buyukluk", "konsensus_kaynaklar", "mag_farki_max"]]
                    .sort_values("mag_farki_max", ascending=False)
                    .head(10),
                    use_container_width=True,
                    height=225,
                    hide_index=True,
                )
            else:
                st.info("Seçili filtrelerde 2+ kurumun ortak yakaladığı kayıt bulunmuyor.")
        else:
            st.info("Çapraz doğrulama sütunları için sol panelden 'Canlı Verileri Çek' butonunu çalıştırın.")

    st.divider()
    st.markdown("#### ⏱️ Zaman Çizelgesi Animasyonu (Depremlerin Günlük Yayılımı)")
    df_anim = df_filtre.copy()
    df_anim["gun_str"] = pd.to_datetime(df_anim["tarih_tr"], errors="coerce").dt.strftime("%Y-%m-%d")
    df_anim = df_anim.dropna(subset=["gun_str"]).sort_values("gun_str")
    if not df_anim.empty:
        fig_anim = px.scatter_geo(
            df_anim,
            lat="enlem",
            lon="boylam",
            color="oncelik",
            size="buyukluk",
            animation_frame="gun_str",
            hover_name="il",
            hover_data=["yer", "buyukluk", "derinlik", "en_yakin_fay"],
            color_discrete_map={"Kritik": "#D32F2F", "Yüksek": "#FF8F00", "Orta": "#F4D03F", "Düşük": "#78909C"},
            projection="mercator",
        )
        fig_anim.update_geos(
            lataxis_range=[35.5, 42.5],
            lonaxis_range=[25.5, 45.0],
            showcountries=True,
            showland=True,
            landcolor="#F1F5F9",
            countrycolor="#64748B",
        )
        fig_anim.update_layout(height=480, margin=dict(l=0, r=0, t=20, b=0))
        st.plotly_chart(fig_anim, use_container_width=True)

    st.divider()
    st.markdown("#### 📉 Omori-Utsu Artçı Sönümlenme Modeli (Veriye Uyumlu — M ≥ 4.2 Ana Şoklar)")
    ana_soklar = df_filtre[df_filtre["buyukluk"] >= 4.2].sort_values(["buyukluk", "tarih_tr"], ascending=False)
    if not ana_soklar.empty:
        om1, om2, om3 = st.columns([2, 1, 1])
        sok_etiketleri = [
            f"{r['il']} — {r['buyukluk']:.1f} M ({str(r['tarih_tr'])[:16]})"
            for _, r in ana_soklar.head(12).iterrows()
        ]
        secili_idx = om1.selectbox("Ana Şok Seçimi", range(len(sok_etiketleri)), format_func=lambda i: sok_etiketleri[i])
        om_yaricap = om2.slider("Artçı Yarıçapı (km)", min_value=30, max_value=100, value=60, step=10)
        om_gun = om3.slider("Pencere (Gün)", min_value=7, max_value=60, value=30, step=7)

        secili_sok = ana_soklar.iloc[secili_idx]
        om_res = omori_artci_analizi(df_ham, secili_sok, yaricap_km=float(om_yaricap), pencere_gun=int(om_gun))
        gunluk_df = om_res["gunluk_df"]

        fig_omori = go.Figure()
        fig_omori.add_trace(go.Bar(
            x=gunluk_df["Gun"], y=gunluk_df["Gozlenen"],
            name=f"Gözlemlenen Artçı ({om_yaricap} km)",
            marker_color="#EF4444", opacity=0.78,
        ))
        fig_omori.add_trace(go.Scatter(
            x=gunluk_df["Gun"], y=gunluk_df["Omori_Tahmin"],
            mode="lines+markers",
            name=f"Omori-Utsu Uyumu (K={om_res['K']}, p={om_res['p']})",
            line=dict(color="#1E3A8A", width=2.5, dash="dash"),
            marker=dict(size=5),
        ))
        fig_omori.update_layout(
            xaxis_title="Ana Şoktan Sonraki Gün (t)",
            yaxis_title="Günlük Artçı Sayısı n(t)",
            height=350,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_omori, use_container_width=True)

        p_yorum = (
            "Hızlı sönümlenme (stres hızla boşalıyor)" if om_res["p"] >= 1.1
            else ("Standart Omori sönümlenmesi" if om_res["p"] >= 0.85 else "Yavaş sönümlenme (artçılar uzun sürebilir)")
        )
        st.markdown(
            f'<div class="info-card"><b>💡 Omori-Utsu Analizi:</b> <b>{secili_sok["il"]} ({secili_sok["buyukluk"]:.1f} M)</b> sonrası '
            f'{om_yaricap} km içinde ve {om_gun} günde <b>{om_res["artci_sayisi"]}</b> artçı tespit edildi. '
            f'Uydurulan parametreler: <b>K = {om_res["K"]}</b>, <b>p = {om_res["p"]}</b> → <i>{p_yorum}</i>.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.info("Omori-Utsu artçı azalım modeli için filtrelerde M ≥ 4.2 büyüklüğünde en az bir ana şok bulunmalıdır.")

# ==============================================================================
# SAYFA 4: 📍 KONUM RİSK KARNESİ (SEÇİLİ NOKTA ANALİZİ)
# ==============================================================================
elif aktif == "konum":
    st.subheader("📍 Konum Bazlı Deprem Risk Karnesi (GEM/MTA HD Fay Analizi)")
    st.caption("Bir şehir seçin veya özel Enlem/Boylam girerek o noktanın en yakın diri faya uzaklığını ve çevresindeki sismik aktiviteyi anında ölçün.")

    SEHIR_KOORD = {
        "Haritada Tıklanan Nokta": None,
        "İstanbul (Merkez)": (41.0082, 28.9784),
        "İzmir (Konak)": (38.4192, 27.1287),
        "Ankara (Çankaya)": (39.9208, 32.8541),
        "Balıkesir (Sındırgı)": (39.2400, 28.1800),
        "Adana (Kozan)": (37.4550, 35.8150),
        "Kahramanmaraş": (37.5858, 36.9371),
        "Hatay (Antakya)": (36.2023, 36.1613),
        "Malatya": (38.3552, 38.3095),
        "Van": (38.4891, 43.4089),
        "Bursa": (40.1885, 29.0610),
        "Muğla": (37.2153, 28.3636),
        "Erzincan": (39.7500, 39.5000),
    }

    if "konum_tik_lat" not in st.session_state:
        st.session_state["konum_tik_lat"] = 41.0082
        st.session_state["konum_tik_lon"] = 28.9784
    if "konum_mod" not in st.session_state:
        st.session_state["konum_mod"] = "İstanbul (Merkez)"

    kc1, kc2, kc3, kc4 = st.columns([1.4, 1, 1, 1.2])
    sehir_listesi = list(SEHIR_KOORD.keys())
    secili_nokta = kc1.selectbox(
        "🏙️ Hazır Konum / Harita Tıklaması",
        sehir_listesi,
        index=sehir_listesi.index(st.session_state["konum_mod"]) if st.session_state["konum_mod"] in sehir_listesi else 1,
    )
    if secili_nokta != st.session_state["konum_mod"]:
        st.session_state["konum_mod"] = secili_nokta
        if SEHIR_KOORD[secili_nokta] is not None:
            st.session_state["konum_tik_lat"], st.session_state["konum_tik_lon"] = SEHIR_KOORD[secili_nokta]

    def_lat = float(np.clip(st.session_state["konum_tik_lat"], 35.0, 42.5))
    def_lon = float(np.clip(st.session_state["konum_tik_lon"], 25.5, 45.5))

    k_lat = kc2.number_input("Enlem (°N)", min_value=35.0, max_value=42.5, value=def_lat, step=0.05, format="%.4f")
    k_lon = kc3.number_input("Boylam (°E)", min_value=25.5, max_value=45.5, value=def_lon, step=0.05, format="%.4f")
    k_yaricap = kc4.slider("Tarama Yarıçapı (km)", min_value=20, max_value=150, value=50, step=10)

    karne = konum_risk_karnesi(k_lat, k_lon, df_ham, yaricap_km=float(k_yaricap))

    r1, r2, r3, r4, r5 = st.columns(5)
    r1.metric("Risk Derecesi", karne["risk_derecesi"], f"Skor: {karne['risk_skoru']}/100")
    r2.metric("En Yakın Diri Fay", f"{karne['fay_mesafesi_km']} km", karne["en_yakin_fay"][:26])
    r3.metric(f"{k_yaricap} km Çevrede Deprem", f"{karne['yakin_deprem_sayisi']}")
    r4.metric("Çevrede Maks. Büyüklük", f"{karne['maks_buyukluk']:.1f} M" if karne["yakin_deprem_sayisi"] > 0 else "-")
    r5.metric("Tahmini Maks. Şiddet", f"MMI {karne['maks_mmi']:.1f}" if karne["yakin_deprem_sayisi"] > 0 else "-")

    # 🎯 Deprem Senaryo Simülatörü (Seçili noktanın en yakın diri fayı kırılırsa)
    with st.expander("🎯 Deprem Senaryo Simülatörü — En Yakın Diri Fay Kırılırsa Ne Olur?", expanded=True):
        sc1, sc2 = st.columns([1, 1])
        sen_derinlik = sc1.slider("Senaryo Odak Derinliği (km)", min_value=5, max_value=25, value=10, step=1)
        sen_ozel_m = sc2.slider("Özel Senaryo Büyüklüğü (M)", min_value=5.0, max_value=7.8, value=6.5, step=0.1)
        sen_m_list = tuple(sorted(set([5.5, 6.0, 6.5, 7.0, round(float(sen_ozel_m), 1)])))
        sen_df = deprem_senaryo_simulasyonu(karne["fay_mesafesi_km"], derinlik_km=float(sen_derinlik), buyuklukler=sen_m_list)
        st.caption(f"Simülasyon Referansı: **{karne['en_yakin_fay']}** ({karne['fay_mesafesi_km']} km uzaklık, h = {sen_derinlik} km)")
        st.dataframe(sen_df, use_container_width=True, hide_index=True)

    # Odaklı Mini Harita (Tek Tıkla Anlık Analiz)
    ESRI_STREET = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
    m_konum = folium.Map(location=[k_lat, k_lon], zoom_start=8, tiles=None)
    folium.TileLayer(tiles=ESRI_STREET, attr="Esri", name="Esri Sokak").add_to(m_konum)
    if FAULT_DATA:
        folium.GeoJson(
            FAULT_DATA,
            name="GEM/MTA Diri Faylar",
            style_function=lambda _: {"color": "#B71C1C", "weight": 2.4, "opacity": 0.8},
        ).add_to(m_konum)
    folium.Circle(
        location=[k_lat, k_lon],
        radius=k_yaricap * 1000,
        color="#1D4ED8",
        fill=True,
        fill_color="#3B82F6",
        fill_opacity=0.10,
        tooltip=f"{k_yaricap} km tarama alanı",
    ).add_to(m_konum)
    folium.Marker(
        location=[k_lat, k_lon],
        popup=f"<b>Seçili Konum ({karne['il']})</b><br>Risk: {karne['risk_derecesi']}<br>En Yakın Fay: {karne['en_yakin_fay']} ({karne['fay_mesafesi_km']} km)",
        icon=folium.Icon(color="blue", icon="crosshairs", prefix="fa"),
    ).add_to(m_konum)

    for _, r in karne["yakin_df"].iterrows():
        folium.CircleMarker(
            location=[float(r["enlem"]), float(r["boylam"])],
            radius=4 + max(0, float(r["buyukluk"]) - 2.0) * 3.0,
            color="black",
            weight=1,
            fill=True,
            fill_color=renk_getir(r.get("oncelik", "Düşük")),
            fill_opacity=0.88,
            tooltip=f"{r['yer']} — {r['buyukluk']:.1f} M ({r['uzaklik_km']} km)",
        ).add_to(m_konum)
    st.caption("🎯 Harita üzerinde herhangi bir noktaya **tek tıkla** basarak o noktanın diri fay uzaklığını ve risk karnesini anında hesaplayın.")
    map_out = st_folium(m_konum, use_container_width=True, height=440, returned_objects=["last_clicked"])
    if map_out and map_out.get("last_clicked"):
        clk = map_out["last_clicked"]
        new_lat = round(float(np.clip(clk["lat"], 35.0, 42.5)), 4)
        new_lon = round(float(np.clip(clk["lng"], 25.5, 45.5)), 4)
        if (abs(st.session_state["konum_tik_lat"] - new_lat) > 1e-4) or (abs(st.session_state["konum_tik_lon"] - new_lon) > 1e-4):
            st.session_state["konum_tik_lat"] = new_lat
            st.session_state["konum_tik_lon"] = new_lon
            st.session_state["konum_mod"] = "Haritada Tıklanan Nokta"
            st.rerun()

    if not karne["yakin_df"].empty:
        st.markdown(f"#### 📋 {k_yaricap} km Yarıçapındaki Deprem Kayıtları (En Yakından Uzağa)")
        k_cols = [c for c in ["uzaklik_km", "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi", "oncelik", "kaynak"] if c in karne["yakin_df"].columns]
        st.dataframe(karne["yakin_df"][k_cols], use_container_width=True, height=300, hide_index=True)

# ==============================================================================
# SAYFA 5B: 🧪 AFAD GENEL KONTROL PLANI — ÇOKLU AFET DEMO LABORATUVARI
# ==============================================================================
elif aktif == "demo":
    st.subheader("🧪 AFAD Genel Kontrol Planı — Çoklu Afet Demo Laboratuvarı")
    st.info(
        "Bu ekran yeni afet modüllerini canlı test etmen için hazırlanmış bir **Demo alanıdır**. "
        "Beğendiğin modülleri tek tıkla ana menüye kalıcı sayfa olarak taşıyabiliriz."
    )

    @st.cache_data(ttl=300, show_spinner=False)
    def _demo_hava_yukle():
        p, _ = fetch_turkiye_hava_ham_7gun()
        return parse_hava_gun(p, gun_index=0)

    @st.cache_data(ttl=300, show_spinner=False)
    def _demo_aqi_yukle():
        return fetch_hava_kalitesi_81il()

    t_aqi, t_heyelan, t_yangin, t_altyapi = st.tabs([
        "💨 Hava Kalitesi & Çöl Tozu",
        "⛰️ Sel & Heyelan Riski",
        "🔥 Yangın Hava Riski",
        "🏕️ Acil Toplanma & Altyapı",
    ])

    with t_aqi:
        st.markdown("#### 💨 81 İl Canlı Hava Kalitesi (Avrupa AQI) ve Çöl Tozu Taşınımı")
        with st.spinner("81 il hava kalitesi ve toz verisi çekiliyor..."):
            try:
                df_aqi = _demo_aqi_yukle()
            except Exception as exc:
                st.error(f"Hava kalitesi verisi alınamadı: {exc}")
                df_aqi = pd.DataFrame()
        if not df_aqi.empty:
            a1, a2, a3 = st.columns(3)
            a1.metric("En Yüksek AQI", f"{df_aqi['aqi'].max():.0f}", df_aqi.iloc[0]["il"])
            a2.metric("Maks. Çöl Tozu", f"{df_aqi['toz_ug_m3'].max():.1f} µg/m³")
            a3.metric("Hassas / Kötü İl Sayısı", f"{int((df_aqi['aqi'] >= 60).sum())} İl")
            m_aqi = il_koroplet_haritasi(
                df_aqi, "aqi", "seviye", "Hava Kalitesi & Toz",
                lambda r: f"AQI: {r['aqi']:.0f} | PM10: {r['pm10']} | PM2.5: {r['pm25']} | Toz: {r['toz_ug_m3']} µg/m³",
            )
            if m_aqi:
                st_folium(m_aqi, use_container_width=True, height=450, returned_objects=[])
            st.dataframe(df_aqi.head(20), use_container_width=True, height=300, hide_index=True)

    with t_heyelan:
        st.markdown("#### ⛰️ 3 Günlük Yağış × AFAD Heyelan Duyarlılık Risk Haritası")
        with st.spinner("Sel & heyelan tetiklenme riski hesaplanıyor..."):
            try:
                df_h0 = _demo_hava_yukle()
                df_hey = sel_heyelan_riski_hesapla(df_h0)
            except Exception as exc:
                st.error(f"Heyelan riski hesaplanamadı: {exc}")
                df_hey = pd.DataFrame()
        if not df_hey.empty:
            hy1, hy2, hy3 = st.columns(3)
            hy1.metric("En Yüksek Heyelan Riski", f"{df_hey['risk_skoru'].max():.1f}/100", df_hey.iloc[0]["il"])
            hy2.metric("Yüksek/Çok Yüksek İl", f"{int((df_hey['risk_skoru'] >= 45).sum())} İl")
            hy3.metric("Maks. 3 Günlük Yağış", f"{df_hey['yagis_3gun_mm'].max():.1f} mm")
            m_hey = il_koroplet_haritasi(
                df_hey, "risk_skoru", "risk_sinifi", "Sel & Heyelan Riski",
                lambda r: f"Skor: {r['risk_skoru']}/100 | 3G Yağış: {r['yagis_3gun_mm']} mm | Katsayı: {r['heyelan_katsayi']}x",
            )
            if m_hey:
                st_folium(m_hey, use_container_width=True, height=450, returned_objects=[])
            st.dataframe(df_hey.head(20), use_container_width=True, height=300, hide_index=True)

    with t_yangin:
        st.markdown("#### 🔥 81 İl Orman Yangını Hava Risk İndeksi (Sıcaklık · Nem · Rüzgar)")
        with st.spinner("Yangın hava riski hesaplanıyor..."):
            try:
                df_h0 = _demo_hava_yukle()
                df_yan = yangin_hava_riski_hesapla(df_h0)
            except Exception as exc:
                st.error(f"Yangın riski hesaplanamadı: {exc}")
                df_yan = pd.DataFrame()
        if not df_yan.empty:
            y1, y2, y3 = st.columns(3)
            y1.metric("Maks. Yangın Riski", f"{df_yan['yangin_skoru'].max():.1f}/100", df_yan.iloc[0]["il"])
            y2.metric("Yüksek/Ekstrem İl", f"{int((df_yan['yangin_skoru'] >= 45).sum())} İl")
            y3.metric("En Düşük Nem", f"%{int(df_yan['nem_pct'].min())}")
            m_yan = il_koroplet_haritasi(
                df_yan, "yangin_skoru", "yangin_sinifi", "Yangın Hava Riski",
                lambda r: f"Skor: {r['yangin_skoru']}/100 | Maks: {r['max_c']}°C | Nem: %{r['nem_pct']} | Hamle: {r['hamle_kmh']} km/sa",
            )
            if m_yan:
                st_folium(m_yan, use_container_width=True, height=450, returned_objects=[])
            st.dataframe(df_yan.head(20), use_container_width=True, height=300, hide_index=True)

    with t_altyapi:
        st.markdown("#### 🏕️ Acil Toplanma Alanları, Hastaneler ve İtfaiye (OpenStreetMap Canlı Sorgu)")
        ac1, ac2, ac3 = st.columns([1, 1, 1])
        a_lat = ac1.number_input("Enlem (°N)", min_value=35.0, max_value=42.5, value=float(st.session_state.get("konum_tik_lat", 41.0082)), step=0.02, format="%.4f", key="demo_alt_lat")
        a_lon = ac2.number_input("Boylam (°E)", min_value=25.5, max_value=45.5, value=float(st.session_state.get("konum_tik_lon", 28.9784)), step=0.02, format="%.4f", key="demo_alt_lon")
        a_rad = ac3.slider("Tarama Yarıçapı (metre)", min_value=1000, max_value=5000, value=2500, step=500, key="demo_alt_rad")

        if st.button("🔎 Çevredeki Acil Altyapıyı Canlı Sorgula", type="primary"):
            with st.spinner("OpenStreetMap Overpass API sorgulanıyor..."):
                try:
                    df_alt = fetch_acil_altyapi_overpass(a_lat, a_lon, yaricap_m=int(a_rad))
                    st.session_state["demo_alt_df"] = df_alt
                except Exception as exc:
                    st.error(f"Overpass sorgu hatası (yoğunluk olabilir, tekrar deneyin): {exc}")

        df_alt_res = st.session_state.get("demo_alt_df")
        if df_alt_res is not None:
            if not df_alt_res.empty:
                m_alt = folium.Map(location=[a_lat, a_lon], zoom_start=14, tiles="OpenStreetMap")
                folium.Marker([a_lat, a_lon], tooltip="Seçili Konum", icon=folium.Icon(color="blue", icon="user", prefix="fa")).add_to(m_alt)
                for _, rr in df_alt_res.iterrows():
                    col_i = "red" if "Hastane" in rr["Tür"] else ("orange" if "İtfaiye" in rr["Tür"] else "green")
                    folium.Marker(
                        [rr["enlem"], rr["boylam"]],
                        tooltip=f"{rr['Tür']}: {rr['Ad']} ({rr['Mesafe (km)']} km)",
                        icon=folium.Icon(color=col_i),
                    ).add_to(m_alt)
                st_folium(m_alt, use_container_width=True, height=400, returned_objects=[])
                st.dataframe(df_alt_res[["Tür", "Ad", "Mesafe (km)"]], use_container_width=True, height=280, hide_index=True)
            else:
                st.warning("Bu yarıçapta kayıtlı tesis bulunamadı; yarıçapı artırmayı deneyin.")

# ==============================================================================
# SAYFA 6: 📋 VERİ TABLOSU & İNDİRME
# ==============================================================================
elif aktif == "tablo":
    st.subheader("📋 Filtrelenmiş Deprem Veri Tablosu ve Bülten Dışa Aktarım")
    gosterilecek_kolonlar = [
        c for c in [
            "tarih_tr", "il", "yer", "buyukluk", "derinlik", "tahmini_mmi",
            "oncelik", "tamp_seviye", "oncelik_skoru", "maruziyet_skoru",
            "en_yakin_fay", "fay_mesafesi_km", "konsensus_kaynaklar", "mag_farki_max", "kume_id", "kaynak"
        ] if c in df_filtre.columns
    ]
    st.dataframe(
        df_filtre[gosterilecek_kolonlar].sort_values("oncelik_skoru", ascending=False),
        use_container_width=True,
        height=460,
        hide_index=True,
    )
    dl1, dl2, dl3 = st.columns(3)
    with dl1:
        csv_bytes = df_filtre[gosterilecek_kolonlar].to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Filtrelenmiş Veriyi CSV Olarak İndir",
            data=csv_bytes,
            file_name="deprem_risk_filtrelenmis.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with dl2:
        if st.button("📄 Haftalık PDF/HTML Bülten Üret", use_container_width=True):
            with st.spinner("Kurumsal PDF ve HTML bülten hazırlanıyor..."):
                rapor_olustur()
            st.success("Bültenler `outputs/` klasöründe üretildi!")
    with dl3:
        pdf_file = "outputs/Haftalik_Deprem_Bulteni.pdf"
        if os.path.exists(pdf_file):
            with open(pdf_file, "rb") as f_pdf:
                st.download_button(
                    label="📕 PDF Bülteni İndir",
                    data=f_pdf.read(),
                    file_name="Haftalik_Deprem_Bulteni.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
