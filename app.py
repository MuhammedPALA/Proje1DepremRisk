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
    fetch_emsc_recent,
    fetch_usgs_history,
    clean_df,
    tekillestir,
)
from core.models import skor_ekle, dbscan_kumele, gutenberg_richter_b_degeri
from core.security import ROLLER, audit_log_yaz, rbac_yetkili_mi
from core.ui import inject_modern_css, render_hero_banner, render_kpi_cards
from db_engine import aktif_motor_bilgisi, upsert_depremler, load_arsiv_depremler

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

# Kurum İçi Opsiyonel RBAC Giriş Kapısı (Varsayılan: AFETRADAR_RBAC_ENABLED=false -> halka açık)
_RBAC_AKTIF = os.environ.get("AFETRADAR_RBAC_ENABLED", "false").strip().lower() in ("1", "true", "yes")
if _RBAC_AKTIF:
    if "rbac_rol" not in st.session_state:
        st.markdown("### 🔐 Kurumsal AFAD / AKOM Rol Tabanlı Giriş (RBAC)")
        with st.form("rbac_login_form"):
            kullanici = st.text_input("Kullanıcı Adı", value="operator1")
            rol_sec = st.selectbox("Rol", list(ROLLER.keys()), index=2, format_func=lambda r: ROLLER[r]["ad"])
            parola = st.text_input("Kurumsal erişim parolası", type="password")
            if st.form_submit_button("Giriş Yap", type="primary"):
                beklenen_parola = os.environ.get("AFETRADAR_RBAC_PASS", "afad2026")
                if parola == beklenen_parola:
                    st.session_state["rbac_kullanici"] = kullanici or "operator"
                    st.session_state["rbac_rol"] = rol_sec
                    audit_log_yaz("rbac_login_success", actor=st.session_state["rbac_kullanici"], role=rol_sec)
                    st.rerun()
                else:
                    audit_log_yaz("rbac_login_failed", actor=kullanici or "unknown", role=rol_sec, severity="WARN")
                    st.error("Hatalı parola.")
        st.stop()
    st.sidebar.success(f"🔐 {st.session_state.get('rbac_kullanici')} ({ROLLER[st.session_state['rbac_rol']]['ad']})")
    if st.sidebar.button("🚪 Oturumu Kapat"):
        audit_log_yaz("rbac_logout", actor=st.session_state.get("rbac_kullanici", ""), role=st.session_state.get("rbac_rol", ""))
        st.session_state.pop("rbac_rol", None)
        st.rerun()

# Modern 2026 Komuta Merkezi Tasarım Sistemi & Global Plotly Teması
inject_modern_css()


@st.cache_data(ttl=300, show_spinner="AFAD, Kandilli, EMSC ve USGS canlı verileri kontrol ediliyor...")
def canli_deprem_verisi_cek():
    """Sayfa açıldığında ve her 5 dakikada bir AFAD+Kandilli+EMSC+USGS'ten canlı veri çeker ve kalıcı CSV arşiviyle birleştirir."""
    csv_path = "data/temiz_deprem_verisi.csv"
    guncelleme_zamani = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y %H:%M TSİ")
    dfs = []
    uyarilar = []

    # Kalıcı GitHub/yerel CSV arşivini dahil et (geçmiş kayıtların kaybolmaması için)
    if os.path.exists(csv_path):
        try:
            eski = pd.read_csv(csv_path)
            if not eski.empty:
                eski["tarih"] = pd.to_datetime(eski["tarih"], format="mixed", utc=True, errors="coerce")
                eski = eski.dropna(subset=["tarih", "buyukluk", "enlem", "boylam"])
                dfs.append(eski)
        except Exception:
            pass

    for fn, args in [
        (fetch_afad_recent, {"days": 7, "minmag": 2.0}),
        (fetch_afad_history, {"months": 12, "minmag": 3.0}),
        (fetch_kandilli, {"minmag": 2.0}),
        (fetch_emsc_recent, {"days": 14, "minmag": 2.0}),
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


# ---------------- URL DEEP-LINK PARAMETRELERİ (?sayfa=konum&lat=...&lon=...&il=...) ----------------
_qp = st.query_params
_qp_sig = tuple(sorted((k, str(v)) for k, v in _qp.items()))
if _qp_sig and st.session_state.get("_applied_qp_sig") != _qp_sig:
    st.session_state["_applied_qp_sig"] = _qp_sig
    _qp_sayfa = str(_qp.get("sayfa", "")).strip().lower()
    if _qp_sayfa in ("harita", "hava", "analiz", "sismik", "konum", "tablo"):
        st.session_state["aktif_sayfa"] = _qp_sayfa
    if "lat" in _qp and "lon" in _qp:
        try:
            _qlat = float(_qp.get("lat"))
            _qlon = float(_qp.get("lon"))
            if 35.0 <= _qlat <= 42.5 and 25.5 <= _qlon <= 45.5:
                st.session_state["konum_tik_lat"] = round(_qlat, 4)
                st.session_state["konum_tik_lon"] = round(_qlon, 4)
                st.session_state["konum_mod"] = "Haritada Tıklanan Nokta"
                st.session_state["konum_etiket"] = str(_qp.get("ad", "")).strip()
                if not _qp_sayfa:
                    st.session_state["aktif_sayfa"] = "konum"
        except (TypeError, ValueError):
            pass
    if "il" in _qp:
        _qil = str(_qp.get("il", "")).strip()
        if _qil:
            st.session_state["deep_link_il"] = _qil
            if _qp_sayfa == "konum" and "lat" not in _qp:
                st.session_state["konum_alt_mod"] = "🏙️ 81 İl Tek Ekran Afet Karnesi + İl Özel PDF"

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

if arsiv_kullan and (aktif_motor_bilgisi()["kurumsal"] or os.path.exists("data/depremler.db")):
    df_arsiv = load_arsiv_depremler()
    df_ham = df_arsiv if not df_arsiv.empty else df_canli
else:
    df_ham = df_canli

_db_info = aktif_motor_bilgisi()
st.sidebar.caption(f"🟢 Canlı Senkron (5 dk) · Son: **{son_guncelleme}** · DB: `{_db_info['motor']}`")

if df_ham.empty:
    st.error("Gösterilecek deprem verisi bulunamadı.")
    st.stop()

iller_liste = ["Tümü"] + sorted(df_ham["il"].dropna().unique().tolist())
_dl_il = st.session_state.get("deep_link_il", "")
_il_idx = iller_liste.index(_dl_il) if (_dl_il in iller_liste and st.session_state.get("aktif_sayfa") != "konum") else 0
secili_il = st.sidebar.selectbox("📍 İl Seçimi", iller_liste, index=_il_idx)

min_m_val, max_m_val = float(df_ham["buyukluk"].min()), float(df_ham["buyukluk"].max())
min_mag = st.sidebar.slider("🌋 Minimum Büyüklük (M)", round(min_m_val, 1), round(max_m_val, 1), round(min_m_val, 1), 0.1)

oncelik_secenekleri = ["Kritik", "Yüksek", "Orta", "Düşük"]
secili_oncelikler = st.sidebar.multiselect("🚨 Öncelik Seviyesi (TAMP)", oncelik_secenekleri, default=oncelik_secenekleri)

kaynak_secenekleri = sorted(df_ham["kaynak"].dropna().unique().tolist())
secili_kaynaklar = st.sidebar.multiselect("📡 Veri Kaynağı", kaynak_secenekleri, default=kaynak_secenekleri)

max_fay_data = int(max(50, df_ham["fay_mesafesi_km"].max())) + 5
fay_max_km = st.sidebar.slider("📏 Maks. Faya Mesafe (km)", 5, max_fay_data, max_fay_data, 5)

dt_series = pd.to_datetime(df_ham["tarih_tr"], format="mixed", errors="coerce")
min_date = dt_series.min().date() if dt_series.notna().any() else pd.Timestamp.today().date()
max_date = dt_series.max().date() if dt_series.notna().any() else pd.Timestamp.today().date()
takvim_max = max(max_date, pd.Timestamp.today().date())

_DONEM_GUN = {
    "Tüm Arşiv": None,
    "Son 24 Saat": 1,
    "Son 7 Gün": 7,
    "Son 30 Gün": 30,
    "Son 90 Gün": 90,
    "Özel Aralık": "custom",
}

if "flt_t_bas" not in st.session_state:
    st.session_state["flt_t_bas"] = min_date
if "flt_t_bit" not in st.session_state:
    st.session_state["flt_t_bit"] = max_date
if "flt_tarih_mod" not in st.session_state:
    st.session_state["flt_tarih_mod"] = "Tüm Arşiv"

def _donem_degisti():
    mod = st.session_state.get("flt_tarih_mod", "Tüm Arşiv")
    gun = _DONEM_GUN.get(mod)
    if gun is None:
        st.session_state["flt_t_bas"] = min_date
        st.session_state["flt_t_bit"] = max_date
    elif isinstance(gun, int):
        hedef_bas = (pd.Timestamp(max_date) - pd.Timedelta(days=gun)).date()
        st.session_state["flt_t_bas"] = max(min_date, hedef_bas)
        st.session_state["flt_t_bit"] = max_date

def _manuel_tarih_degisti():
    st.session_state["flt_tarih_mod"] = "Özel Aralık"

# Güvenli sınır sıkıştırma (yeni veri geldiğinde widget hata vermesin)
st.session_state["flt_t_bas"] = min(max(st.session_state["flt_t_bas"], min_date), takvim_max)
st.session_state["flt_t_bit"] = min(max(st.session_state["flt_t_bit"], min_date), takvim_max)

st.sidebar.selectbox(
    "📅 Tarih Dönemi",
    list(_DONEM_GUN.keys()),
    key="flt_tarih_mod",
    on_change=_donem_degisti,
)
t_bas = st.sidebar.date_input(
    "📆 Başlangıç Tarihi",
    min_value=min_date,
    max_value=takvim_max,
    format="DD.MM.YYYY",
    key="flt_t_bas",
    on_change=_manuel_tarih_degisti,
)
t_bit = st.sidebar.date_input(
    "📆 Bitiş Tarihi",
    min_value=min_date,
    max_value=takvim_max,
    format="DD.MM.YYYY",
    key="flt_t_bit",
    on_change=_manuel_tarih_degisti,
)
if t_bas > t_bit:
    t_bas, t_bit = t_bit, t_bas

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

# ---------------- KOMUTA MERKEZİ HERO BANNER & HAP (PILL) ÜST MENÜ ----------------
_konsensus_n = (
    int((df_ham["konsensus_kurum_sayisi"] >= 2).sum())
    if "konsensus_kurum_sayisi" in df_ham.columns
    else 0
)
render_hero_banner(son_guncelleme, len(df_ham), _konsensus_n)

SAYFALAR = [
    ("harita", "🗺️ Deprem"),
    ("hava", "🌦️ Hava & AQI"),
    ("analiz", "📊 Analiz"),
    ("sismik", "🧮 Modeller"),
    ("konum", "📍 Konum"),
    ("tablo", "📋 Rapor"),
]
if "aktif_sayfa" not in st.session_state or st.session_state["aktif_sayfa"] == "demo":
    st.session_state["aktif_sayfa"] = "harita"

with st.container(key="top_nav_bar"):
    nav_cols = st.columns(len(SAYFALAR))
    for col, (key, label) in zip(nav_cols, SAYFALAR):
        btn_type = "primary" if st.session_state["aktif_sayfa"] == key else "secondary"
        if col.button(label, key=f"top_nav_{key}", type=btn_type, use_container_width=True):
            st.session_state["aktif_sayfa"] = key
            st.rerun()

# Üst KPI Şeridi (Modern Renk Vurgulu Kartlar)
b_val, b_err, n_b = gutenberg_richter_b_degeri(df_filtre, mc=3.0, pencere_gun=365)
b7_val, b7_err, n_b7 = gutenberg_richter_b_degeri(df_filtre, mc=2.0, pencere_gun=7)

if st.session_state["aktif_sayfa"] != "hava":
    _pik_il = (
        str(df_filtre.sort_values("buyukluk", ascending=False).iloc[0]["il"])
        if not df_filtre.empty
        else "-"
    )
    _kritik_n = int((df_filtre["oncelik"] == "Kritik").sum())
    _fay_yakin_n = int((df_filtre["fay_mesafesi_km"] <= 10.0).sum())
    _b_goster = (
        f"{b7_val:.2f} ± {b7_err:.2f}"
        if b7_val is not None
        else (f"{b_val:.2f}" if b_val else "-")
    )
    render_kpi_cards([
        {
            "label": "Filtrelenen Deprem",
            "value": f"{len(df_filtre):,}",
            "sub": f"Toplam arşiv: {len(df_ham):,} kayıt",
            "icon": "📡",
            "color": "#2563EB",
            "bg": "#EFF6FF",
        },
        {
            "label": "Maks. Büyüklük",
            "value": f"{df_filtre['buyukluk'].max():.1f} M" if not df_filtre.empty else "-",
            "sub": f"Odak ili: {_pik_il}",
            "icon": "🌋",
            "color": "#DC2626",
            "bg": "#FEF2F2",
        },
        {
            "label": "Kritik (TAMP S2–S4)",
            "value": f"{_kritik_n}",
            "sub": "Yüksek öncelikli sarsıntı",
            "icon": "🚨",
            "color": "#991B1B",
            "bg": "#FEF2F2",
        },
        {
            "label": "Diri Faya ≤ 10 km",
            "value": f"{_fay_yakin_n}",
            "sub": "983 GEM/MTA segment taraması",
            "icon": "🧭",
            "color": "#EA580C",
            "bg": "#FFF7ED",
        },
        {
            "label": "b-Değeri (7G Akış)",
            "value": _b_goster,
            "sub": f"12 Ay Mc=3.0: {f'{b_val:.2f}' if b_val else 'Veri az'}",
            "icon": "🧮",
            "color": "#7C3AED",
            "bg": "#F5F3FF",
        },
    ])

aktif = st.session_state["aktif_sayfa"]
if _RBAC_AKTIF and not rbac_yetkili_mi(st.session_state.get("rbac_rol", "izleyici"), aktif):
    st.error("Bu ekrana erişim için rol yetkiniz bulunmuyor (CBDDO RBAC).")
    st.stop()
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

# ---------------- SAĞ ALT SABİT CHATBOT BALONU (SAYFAYA ÖZEL) ----------------
SAYFA_ASISTAN_ONERI = {
    "harita": (
        "🗺️ Deprem Asistanı",
        [
            "Son 7 günde en çok deprem olan 3 il?",
            "En büyük deprem hangisi?",
            "Son deprem nerede oldu?",
        ],
    ),
    "hava": (
        "🌦️ Hava & Kirlilik Asistanı",
        [
            "Bugün hava uyarıları nasıl?",
            "En kirli il (AQI) hangisi?",
            "İstanbul'da bugün hava ve AQI nasıl?",
        ],
    ),
    "analiz": (
        "📊 Analiz & Fay Asistanı",
        [
            "En aktif 3 diri fay hangisi?",
            "Kritik deprem sayısı kaç?",
            "Balıkesir özeti?",
        ],
    ),
    "sismik": (
        "🧮 Sismoloji Asistanı",
        [
            "En büyük deprem hangisi?",
            "Kritik deprem sayısı kaç?",
            "Son 7 günde en çok deprem olan 3 il?",
        ],
    ),
    "konum": (
        "📍 Konum & Fay Asistanı",
        [
            "İzmir'e en yakın diri fay kaç km?",
            "İstanbul'a en yakın diri fay kaç km?",
            "Ankara'da bugün hava ve AQI nasıl?",
        ],
    ),
    "tablo": (
        "📋 Rapor & Bülten Asistanı",
        [
            "Kritik deprem sayısı kaç?",
            "En büyük deprem hangisi?",
            "Bugün hava uyarıları nasıl?",
        ],
    ),
}

if "asistan_gecmis" not in st.session_state:
    st.session_state["asistan_gecmis"] = []

asistan_baslik, sayfa_ornekleri = SAYFA_ASISTAN_ONERI.get(
    aktif, SAYFA_ASISTAN_ONERI["harita"]
)

with st.container(key="floating_chat_wrap"):
    with st.popover("💬 Afet Asistanı"):
        st.markdown(f"#### {asistan_baslik}")
        st.caption("Bu sayfaya özel hızlı soruları seçebilir veya serbest Türkçe soru sorabilirsiniz.")

        for i, orn in enumerate(sayfa_ornekleri):
            if st.button(f"✨ {orn}", key=f"flt_orn_{aktif}_{i}", use_container_width=True):
                yanit = soruyu_yanitla(orn, df_ham)
                st.session_state["asistan_gecmis"].append(("user", orn))
                st.session_state["asistan_gecmis"].append(("assistant", yanit))

        if st.session_state["asistan_gecmis"]:
            with st.container(height=240, border=True):
                for rol, mesaj in st.session_state["asistan_gecmis"][-12:]:
                    with st.chat_message(rol):
                        st.markdown(mesaj)

        with st.form("floating_chat_form", clear_on_submit=True):
            fc1, fc2 = st.columns([3.2, 1])
            yeni_soru = fc1.text_input(
                "Soru",
                placeholder="Sorunuzu yazın...",
                label_visibility="collapsed",
            )
            gonder = fc2.form_submit_button("Sor", use_container_width=True, type="primary")
            if gonder and yeni_soru.strip():
                yanit = soruyu_yanitla(yeni_soru.strip(), df_ham)
                st.session_state["asistan_gecmis"].append(("user", yeni_soru.strip()))
                st.session_state["asistan_gecmis"].append(("assistant", yanit))
                st.rerun()

        if st.session_state["asistan_gecmis"]:
            if st.button("🗑️ Sohbeti Temizle", key="flt_clear_btn", use_container_width=True):
                st.session_state["asistan_gecmis"] = []
                st.rerun()
