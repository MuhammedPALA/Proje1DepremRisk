"""
Proje 1 - Temel Sismolojik Motor, Çapraz Doğrulama, Fay Mesafesi ve SQLite Birim Testleri
Çalıştırmak için: .venv/bin/python tests/test_core.py
"""
import asyncio
import json
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proje1_deprem_risk import (
    tekillestir,
    skor_ekle,
    en_yakin_fay_bul,
    konum_risk_karnesi,
    deprem_senaryo_simulasyonu,
    sismik_anomali_hesapla,
    omori_artci_analizi,
)
from backtest_dogrulama import backtest_calistir, backtest_pdf_uret
from core.assistant import soruyu_yanitla
from core.gmpe import akkar_kale_pga_pgv, tbdy_zemin_kiyaslama_tablosu
from core.models import reasenberg_jones_artci_olasiligi
from core.security import audit_log_yaz, audit_zincir_dogrula, rbac_yetkili_mi
from core.tamp import TAMP_23_GRUPLAR, senaryodan_tamp_seviyesi, tamp_aktivasyon_tablosu
from core.weather import meteo_uyari_hesapla
from rapor_uret import il_ozel_pdf_uret
from db_engine import upsert_depremler, load_arsiv_depremler


class TestDepremRiskMotoru(unittest.TestCase):
    def test_tekillestir_ve_capraz_dogrulama(self):
        df = pd.DataFrame([
            {"tarih": pd.Timestamp("2026-12-01 10:00:00", tz="UTC"), "enlem": 39.24, "boylam": 28.18, "buyukluk": 4.5, "kaynak": "Kandilli"},
            {"tarih": pd.Timestamp("2026-12-01 10:00:15", tz="UTC"), "enlem": 39.25, "boylam": 28.19, "buyukluk": 4.3, "kaynak": "AFAD"},
            {"tarih": pd.Timestamp("2026-12-01 10:00:30", tz="UTC"), "enlem": 39.26, "boylam": 28.20, "buyukluk": 4.6, "kaynak": "USGS"},
            {"tarih": pd.Timestamp("2026-12-01 12:00:00", tz="UTC"), "enlem": 37.50, "boylam": 35.80, "buyukluk": 3.1, "kaynak": "AFAD"},
        ])
        out = tekillestir(df)
        self.assertEqual(len(out), 2)
        first = out.iloc[0]
        self.assertEqual(first["kaynak"], "AFAD")
        self.assertEqual(first["konsensus_kurum_sayisi"], 3)
        self.assertAlmostEqual(first["mag_farki_max"], 0.3, places=2)

    def test_mutlak_tamp_skorlama(self):
        df = pd.DataFrame([
            {"tarih": pd.Timestamp("2026-12-01 10:00:00", tz="UTC"), "tarih_tr": "2026-12-01 13:00:00", "enlem": 39.75, "boylam": 39.50, "buyukluk": 3.2, "derinlik": 12.0, "il": "Erzincan", "yer": "Erzincan", "kaynak": "AFAD"},
            {"tarih": pd.Timestamp("2026-12-01 11:00:00", tz="UTC"), "tarih_tr": "2026-12-01 14:00:00", "enlem": 39.75, "boylam": 39.50, "buyukluk": 5.3, "derinlik": 8.0, "il": "Erzincan", "yer": "Erzincan", "kaynak": "AFAD"},
            {"tarih": pd.Timestamp("2026-12-01 12:00:00", tz="UTC"), "tarih_tr": "2026-12-01 15:00:00", "enlem": 39.92, "boylam": 32.85, "buyukluk": 2.3, "derinlik": 15.0, "il": "Ankara", "yer": "Ankara", "kaynak": "AFAD"},
        ])
        skorlu = skor_ekle(df)
        self.assertEqual(skorlu.iloc[0]["oncelik"], "Orta")
        self.assertEqual(skorlu.iloc[1]["oncelik"], "Kritik")
        self.assertIn("S2", skorlu.iloc[1]["tamp_seviye"])
        self.assertEqual(skorlu.iloc[2]["oncelik"], "Düşük")

    def test_hd_fay_mesafesi_ve_konum_karnesi(self):
        dist_km, fay_ad = en_yakin_fay_bul(39.75, 39.50)  # Erzincan (KAF üzeri)
        self.assertLess(dist_km, 25.0)
        self.assertNotEqual(fay_ad, "Bilinmiyor")

        karne = konum_risk_karnesi(39.75, 39.50, pd.DataFrame(), yaricap_km=50.0)
        self.assertEqual(karne["il"], "Erzincan")
        self.assertGreater(karne["risk_skoru"], 0.0)

    def test_sqlite_arsiv_upsert(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = os.path.join(tmpdir, "test.db")
            df = pd.DataFrame([{
                "tarih": "2026-12-01 10:00:00+00:00", "tarih_tr": "2026-12-01 13:00:00",
                "buyukluk": 4.2, "derinlik": 10.0, "enlem": 39.24, "boylam": 28.18,
                "yer": "Sındırgı", "il": "Balıkesir", "saat": 13, "ay": "2026-12",
                "kaynak": "AFAD", "fay_mesafesi_km": 3.5, "en_yakin_fay": "Sındırgı",
                "tahmini_mmi": 5.8, "oncelik_skoru": 59.5, "oncelik": "Yüksek",
                "tamp_seviye": "TAMP S1 (Yerel Müdahale)", "nufus": 1273519,
                "yogunluk": 87.3, "maruziyet_skoru": 94.1, "kume_id": 0,
                "konsensus_kurum_sayisi": 2, "konsensus_kaynaklar": "AFAD+Kandilli",
                "mag_farki_max": 0.1,
            }])
            upsert_depremler(df, db_path=db_file)
            upsert_depremler(df, db_path=db_file)  # İkinci kez yazınca mükerrer olmamalı
            loaded = load_arsiv_depremler(db_path=db_file)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded.iloc[0]["konsensus_kaynaklar"], "AFAD+Kandilli")

    def test_omori_artci_analizi(self):
        ana_sok = pd.Series({"tarih_tr": "2026-11-01 10:00:00", "enlem": 37.50, "boylam": 35.80, "buyukluk": 5.1})
        df = pd.DataFrame([
            {"tarih_tr": "2026-11-01 10:00:00", "enlem": 37.50, "boylam": 35.80, "buyukluk": 5.1},
            {"tarih_tr": "2026-11-01 14:00:00", "enlem": 37.52, "boylam": 35.82, "buyukluk": 3.4},
            {"tarih_tr": "2026-11-01 18:00:00", "enlem": 37.51, "boylam": 35.81, "buyukluk": 3.1},
            {"tarih_tr": "2026-11-02 12:00:00", "enlem": 37.53, "boylam": 35.79, "buyukluk": 2.9},
            {"tarih_tr": "2026-11-05 12:00:00", "enlem": 37.50, "boylam": 35.81, "buyukluk": 2.5},
        ])
        res = omori_artci_analizi(df, ana_sok, yaricap_km=50.0, pencere_gun=10)
        self.assertEqual(res["artci_sayisi"], 4)
        self.assertGreater(res["K"], 0.0)
        self.assertGreaterEqual(res["p"], 0.5)

    def test_deprem_senaryo_simulasyonu(self):
        sen = deprem_senaryo_simulasyonu(fay_mesafesi_km=5.0, derinlik_km=10.0, buyuklukler=(5.5, 6.5, 7.0))
        self.assertEqual(len(sen), 3)
        # Büyüklük arttıkça tahmini yerel MMI kesinlikle artmalı
        self.assertLess(sen.iloc[0]["Tahmini Yerel MMI"], sen.iloc[2]["Tahmini Yerel MMI"])

    def test_meteo_uyari_renk_kodlari(self):
        self.assertEqual(meteo_uyari_hesapla(0, 20, 0, 10, 20)[0], "Yeşil")
        self.assertEqual(meteo_uyari_hesapla(30, 20, 0, 10, 20)[0], "Sarı")
        self.assertEqual(meteo_uyari_hesapla(10, 82, 0, 5, 12)[0], "Turuncu")
        self.assertEqual(meteo_uyari_hesapla(120, 40, 0, 8, 15)[0], "Kırmızı")

    def test_reasenberg_jones_artci_olasiligi(self):
        df = reasenberg_jones_artci_olasiligi(m_ana=6.5, b_degeri=1.0)
        self.assertEqual(len(df), 4)
        p_m4 = float(df[df["m_val"] == 4.0]["7 Gün Olasılık (%)"].iloc[0])
        p_m6 = float(df[df["m_val"] == 6.0]["7 Gün Olasılık (%)"].iloc[0])
        self.assertGreater(p_m4, p_m6)
        self.assertGreater(p_m4, 90.0)

    def test_turkce_veri_asistani(self):
        df = pd.DataFrame([
            {"il": "Balıkesir", "yer": "Sındırgı", "buyukluk": 4.4, "derinlik": 8.0, "tarih_tr": "2026-12-19 10:00:00", "fay_mesafesi_km": 4.2, "oncelik": "Yüksek", "kaynak": "AFAD"},
            {"il": "İzmir", "yer": "Urla", "buyukluk": 3.2, "derinlik": 11.0, "tarih_tr": "2026-12-18 09:00:00", "fay_mesafesi_km": 7.5, "oncelik": "Orta", "kaynak": "AFAD"},
        ])
        ans_max = soruyu_yanitla("En büyük deprem hangisi?", df)
        self.assertIn("Balıkesir", ans_max)
        self.assertIn("4.4", ans_max)
        ans_fay = soruyu_yanitla("İzmir'e en yakın diri fay kaç km?", df)
        self.assertIn("İzmir", ans_fay)
        self.assertIn("km", ans_fay)
        ans_35g = soruyu_yanitla("son 35 günde en çok deprem olan 15 ili listele", df)
        self.assertIn("Son 35 günde", ans_35g)
        self.assertIn("Balıkesir", ans_35g)
        ans_cnt = soruyu_yanitla("son 30 günde 4.0 üstü kaç deprem oldu?", df)
        self.assertIn("1", ans_cnt)

    def test_il_ozel_pdf_uret(self):
        df = pd.DataFrame([
            {"il": "İstanbul", "yer": "Silivri", "buyukluk": 3.8, "derinlik": 10.0, "tarih_tr": "2026-12-19 11:00:00", "fay_mesafesi_km": 12.0, "oncelik": "Orta", "kaynak": "AFAD"},
        ])
        pdf_bytes = il_ozel_pdf_uret("İstanbul", df, fay_km=12.0, fay_ad="KAF Marmara Segmenti")
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        self.assertGreater(len(pdf_bytes), 2000)

    def test_akkar_kale_gmpe_ve_tbdy_zemin(self):
        za = akkar_kale_pga_pgv(mw=6.8, r_epi_km=12.0, derinlik_km=10.0, zemin_sinifi="ZA")
        ze = akkar_kale_pga_pgv(mw=6.8, r_epi_km=12.0, derinlik_km=10.0, zemin_sinifi="ZE")
        self.assertGreater(ze["pga_g"], za["pga_g"])
        self.assertGreater(ze["mmi"], za["mmi"])
        df_z = tbdy_zemin_kiyaslama_tablosu(mw=6.5, r_epi_km=15.0)
        self.assertEqual(len(df_z), 5)

    def test_tamp_23_calisma_grubu(self):
        self.assertEqual(len(TAMP_23_GRUPLAR), 23)
        self.assertEqual(senaryodan_tamp_seviyesi(7.2, 8.5), "S4")
        t_s1 = tamp_aktivasyon_tablosu("S1")
        t_s4 = tamp_aktivasyon_tablosu("S4")
        self.assertEqual(len(t_s4), 23)
        self.assertEqual(int((t_s4["Durum"] == "🟢 AKTİF / SEVK").sum()), 23)
        self.assertLess(int((t_s1["Durum"] == "🟢 AKTİF / SEVK").sum()), 23)

    def test_cap_v12_xml_ve_ogc_features(self):
        from starlette.requests import Request
        import api

        def _req(path, qs=""):
            return Request({"type": "http", "method": "GET", "path": path, "query_string": qs.encode(), "headers": []})

        cap_resp = asyncio.run(api.uyarilar_cap_xml(_req("/api/uyarilar.cap.xml")))
        root = ET.fromstring(cap_resp.body)
        self.assertIn("urn:oasis:names:tc:emergency:cap:1.2", root.tag)

        ogc_resp = asyncio.run(api.ogc_depremler_items(_req("/api/ogc/collections/depremler/items", "limit=5")))
        fc = json.loads(ogc_resp.body)
        self.assertEqual(fc["type"], "FeatureCollection")
        self.assertIsInstance(fc["features"], list)

    def test_siem_audit_log_zincir_ve_rbac(self):
        with tempfile.TemporaryDirectory() as tmpd:
            log_p = os.path.join(tmpd, "siem.jsonl")
            audit_log_yaz("login", actor="op1", role="operator", log_path=log_p)
            audit_log_yaz("cap_export", actor="op1", role="operator", detail={"n": 5}, log_path=log_p)
            ok, n = audit_zincir_dogrula(log_p)
            self.assertTrue(ok)
            self.assertEqual(n, 2)
        self.assertTrue(rbac_yetkili_mi("yonetici", "push"))
        self.assertFalse(rbac_yetkili_mi("izleyici", "push"))

    def test_backtest_2020_2023_ve_pdf(self):
        bt = backtest_calistir()
        self.assertLess(bt["log10_pga_rmse"], 0.25)
        self.assertLess(bt["mmi_mae"], 1.0)
        self.assertIn("3/3", bt["tamp_isabet_str"])
        pdf_b = backtest_pdf_uret(pdf_path=None)
        self.assertTrue(pdf_b.startswith(b"%PDF"))

    def test_4_kurum_emsc_konsensus(self):
        t0 = pd.Timestamp("2026-12-20 12:00:00", tz="UTC")
        df = pd.DataFrame([
            {"tarih": t0, "buyukluk": 4.2, "enlem": 39.20, "boylam": 28.18, "kaynak": "AFAD"},
            {"tarih": t0 + pd.Timedelta(seconds=10), "buyukluk": 4.3, "enlem": 39.21, "boylam": 28.19, "kaynak": "Kandilli"},
            {"tarih": t0 + pd.Timedelta(seconds=15), "buyukluk": 4.1, "enlem": 39.20, "boylam": 28.17, "kaynak": "EMSC"},
            {"tarih": t0 + pd.Timedelta(seconds=22), "buyukluk": 4.2, "enlem": 39.22, "boylam": 28.18, "kaynak": "USGS"},
        ])
        res = tekillestir(df)
        self.assertEqual(len(res), 1)
        self.assertEqual(res.iloc[0]["kaynak"], "AFAD")
        self.assertEqual(int(res.iloc[0]["konsensus_kurum_sayisi"]), 4)
        self.assertIn("EMSC", res.iloc[0]["konsensus_kaynaklar"])

    def test_tekillestir_eski_konsensus_koruma(self):
        t0 = pd.Timestamp("2026-11-10 08:00:00", tz="UTC")
        eski_arsiv = pd.DataFrame([{
            "tarih": t0, "buyukluk": 4.5, "enlem": 38.40, "boylam": 27.15,
            "kaynak": "AFAD", "konsensus_kurum_sayisi": 3,
            "konsensus_kaynaklar": "AFAD+EMSC+Kandilli", "mag_farki_max": 0.25,
        }])
        res = tekillestir(eski_arsiv)
        self.assertEqual(int(res.iloc[0]["konsensus_kurum_sayisi"]), 3)
        self.assertEqual(res.iloc[0]["konsensus_kaynaklar"], "AFAD+EMSC+Kandilli")
        self.assertAlmostEqual(float(res.iloc[0]["mag_farki_max"]), 0.25)

    def test_api_turkce_il_norm(self):
        import api
        self.assertEqual(api._tr_norm("İstanbul"), api._tr_norm("istanbul"))
        self.assertEqual(api._tr_norm("İzmir"), api._tr_norm("IZMIR"))
        self.assertEqual(api._tr_norm("Iğdır"), api._tr_norm("igdir"))
        self.assertEqual(api._tr_norm("Kahramanmaraş"), api._tr_norm("kahramanmaras"))

    def test_paylasim_karti_png_ve_embed_widget(self):
        import asyncio
        from core.embed import embed_widget_html_uret
        from core.share_card import paylasim_karti_png_uret
        from api import embed_turkiye

        karne = {
            "il": "İstanbul",
            "risk_derecesi": "Yüksek",
            "risk_skoru": 78,
            "fay_mesafesi_km": 12.4,
            "en_yakin_fay": "Kuzey Anadolu Fayı (KAF)",
            "yakin_deprem_sayisi": 14,
            "maks_buyukluk": 4.4,
            "maks_mmi": 4.8,
        }
        png_bytes = paylasim_karti_png_uret("Kadıköy, İstanbul", karne)
        self.assertTrue(png_bytes.startswith(b"\x89PNG"))
        self.assertGreater(len(png_bytes), 10000)

        df_ornek = pd.DataFrame([{
            "tarih_tr": "2026-12-27 08:00:00", "il": "İzmir", "yer": "Seferihisar",
            "buyukluk": 4.1, "derinlik": 8.2, "kaynak": "AFAD",
        }])
        html_w = embed_widget_html_uret(df_ornek, il_adi="İzmir", tema="dark", limit=5)
        self.assertIn("İzmir Canlı Deprem", html_w)
        self.assertIn("4.1 M", html_w)

        class _DummyReq:
            query_params = {"tema": "light", "limit": "3"}
            path_params = {}

        resp = asyncio.run(embed_turkiye(_DummyReq()))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("AfetRadar", resp.body.decode("utf-8"))

    def test_seo_81_il_hub_uret(self):
        import tempfile
        from seo_sayfa_uret import seo_sayfalari_uret

        with tempfile.TemporaryDirectory() as tmpdir:
            res = seo_sayfalari_uret(csv_path="data/temiz_deprem_verisi.csv", site_dir=tmpdir, base_url="https://afetradar.org")
            self.assertEqual(res["il_sayisi"], 81)
            self.assertEqual(res["toplam_url"], 82)
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "index.html")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "sitemap.xml")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "robots.txt")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "il", "istanbul.html")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "il", "izmir.html")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
