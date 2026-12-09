"""
Proje 1 - Modüler Sismik Analiz Paketi (core)
"""
from core.geo import (
    ILLER_81, GEO_NAME_MAP, GEO_DATA, FAULT_DATA,
    load_turkey_geojson, load_fault_lines,
    koordinattan_il_bul, en_yakin_fay_bul, dist_point_to_segment,
)
from core.fetcher import (
    fetch_afad_recent, fetch_afad_history, fetch_kandilli, fetch_usgs_history,
    clean_df, tekillestir,
)
from core.models import (
    load_tuik_nufus, skor_ekle, dbscan_kumele,
    gutenberg_richter_b_degeri, konum_risk_karnesi,
    deprem_senaryo_simulasyonu, sismik_anomali_hesapla, omori_artci_analizi,
)
from core.maps import (
    renk_getir, _il_rengi, interaktif_harita_olustur, harita_duzelt,
)
from core.weather import (
    UYARI_RENK, meteo_uyari_hesapla, fetch_turkiye_hava_durumu, hava_durumu_haritasi_olustur,
)
