"""
Proje 1 - İnteraktif Folium Harita Motoru (Esri + İl Poligonları + GEM/MTA Faylar + DBSCAN)
"""
import os
import pandas as pd

try:
    import folium
    from folium.plugins import MarkerCluster, HeatMap, Fullscreen, MiniMap
    FOLIUM_VAR = True
except ImportError:
    FOLIUM_VAR = False

from core.geo import GEO_DATA, FAULT_DATA, GEO_NAME_MAP


def renk_getir(oncelik):
    if oncelik == "Kritik": return "#D32F2F"
    if oncelik == "Yüksek": return "#FF8F00"
    if oncelik == "Orta": return "#F4D03F"
    return "#78909C"


def _il_rengi(sayi):
    if sayi >= 15: return "#7A0000"
    if sayi >= 10: return "#C62828"
    if sayi >= 5: return "#EF6C00"
    if sayi >= 3: return "#FFB300"
    if sayi >= 1: return "#FFF176"
    return "#E8F5E9"


def interaktif_harita_olustur(df, dosya_adi="outputs/deprem_risk_haritasi.html", sessiz=False):
    if not FOLIUM_VAR:
        if not sessiz:
            try: print("Folium yok, harita atlandı.")
            except OSError: pass
        return None
    if df is None or df.empty:
        return None
    if dosya_adi:
        os.makedirs(os.path.dirname(dosya_adi) if os.path.dirname(dosya_adi) else ".", exist_ok=True)
    df = df.dropna(subset=["enlem", "boylam"]).copy()
    df = df[(df["enlem"] >= 35.0) & (df["enlem"] <= 42.5) & (df["boylam"] >= 26.0) & (df["boylam"] <= 45.0)]
    df = df[df["il"] != "Bilinmiyor / Yurt Dışı"]

    il_ozet = df.groupby("il").agg(deprem_sayisi=("buyukluk", "count")).reset_index()
    sayi_dict = dict(zip(il_ozet["il"], il_ozet["deprem_sayisi"]))

    ESRI_STREET = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
    ESRI_ATTR = "Esri, HERE, Garmin, OpenStreetMap contributors"
    ESRI_LIGHT = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"

    harita = folium.Map(location=[39.0, 35.0], zoom_start=6, tiles=None, control_scale=True)
    folium.TileLayer(tiles=ESRI_STREET, attr=ESRI_ATTR, name="Esri Sokak Haritası (Renkli Türkiye)", show=True).add_to(harita)
    folium.TileLayer(tiles=ESRI_LIGHT, attr=ESRI_ATTR, name="Esri Açık Gri", show=False).add_to(harita)
    Fullscreen().add_to(harita)
    MiniMap(toggle_display=True).add_to(harita)

    if GEO_DATA:
        def style_fn(feature):
            raw = feature.get("properties", {}).get("name", "")
            il_name = GEO_NAME_MAP.get(raw, raw)
            sayi = sayi_dict.get(il_name, 0)
            return {"fillColor": _il_rengi(sayi), "color": "black", "weight": 0.8, "fillOpacity": 0.45}
        folium.GeoJson(GEO_DATA, name="İl Renklendirme (Deprem Sayısı)", style_function=style_fn).add_to(harita)

    if FAULT_DATA:
        def fault_style(_):
            return {"color": "#B71C1C", "weight": 2.4, "opacity": 0.82}
        folium.GeoJson(
            FAULT_DATA,
            name="GEM/MTA Diri Fay Hatları",
            style_function=fault_style,
            tooltip=folium.GeoJsonTooltip(fields=["name", "tip", "risk"], aliases=["Fay Adı:", "Fay Tipi:", "Risk Düzeyi:"]),
        ).add_to(harita)

    if "kume_id" in df.columns:
        fg_kume = folium.FeatureGroup(name="DBSCAN Deprem Fırtınası Kümeleri", show=True)
        for kid, grp in df[df["kume_id"] >= 0].groupby("kume_id"):
            c_lat = grp["enlem"].mean(); c_lon = grp["boylam"].mean()
            il_ad = grp["il"].mode()[0]; sayi = len(grp); max_m = grp["buyukluk"].max()
            ort_hei = grp["maruziyet_skoru"].mean() if "maruziyet_skoru" in grp.columns else 0
            popup_k = f"""
            <div style='font-family: Arial; width: 220px;'>
                <h4 style='margin:0; color:#6A1B9A;'>⚡ Sismik Küme #{kid}</h4>
                <hr style='margin:5px 0;'>
                <b>Odak İli:</b> {il_ad}<br>
                <b>Küme Deprem Sayısı:</b> {sayi}<br>
                <b>Max Büyüklük:</b> {max_m:.1f} M<br>
                <b>Ort. Maruziyet (HEI):</b> {ort_hei:.1f}
            </div>
            """
            folium.Circle(
                location=[c_lat, c_lon], radius=28000, color="#8E24AA", weight=2,
                fill=True, fill_color="#AB47BC", fill_opacity=0.18,
                popup=folium.Popup(popup_k, max_width=240),
                tooltip=f"Küme #{kid}: {il_ad} ({sayi} deprem, Max {max_m:.1f} M)",
            ).add_to(fg_kume)
        fg_kume.add_to(harita)

    try:
        heat_data = [[r["enlem"], r["boylam"], float(r["buyukluk"])] for _, r in df.iterrows() if pd.notna(r["buyukluk"])]
        if heat_data:
            HeatMap(heat_data, name="Isı Haritası (Yoğunluk)", radius=18, blur=15, max_zoom=10, show=False).add_to(harita)
    except Exception:
        pass

    fg_kumeli = folium.FeatureGroup(name="Kümeli Görünüm", show=False)
    cluster = MarkerCluster().add_to(fg_kumeli)
    fg_kumeli.add_to(harita)

    fg_tek = folium.FeatureGroup(name="Tek Tek Depremler (Gerçek Renkler)", show=True).add_to(harita)

    for _, row in df.iterrows():
        try:
            enlem, boylam = float(row["enlem"]), float(row["boylam"])
            buyukluk = float(row["buyukluk"]) if pd.notna(row.get("buyukluk")) else 0.0
            derinlik = float(row["derinlik"]) if pd.notna(row.get("derinlik")) else 0.0
            skor = float(row.get("oncelik_skoru", 0.0))
            hei = float(row.get("maruziyet_skoru", 0.0))
            fay_mes = float(row.get("fay_mesafesi_km", 0.0))
            en_fay = str(row.get("en_yakin_fay", "Bilinmiyor"))
            yog = float(row.get("yogunluk", 0.0))
            kid = int(row.get("kume_id", -1))
        except Exception:
            continue
        oncelik = row.get("oncelik", "Düşük")
        yer = row.get("yer", "Bilinmiyor")
        il = row.get("il", "Bilinmiyor")
        kaynak = row.get("kaynak", "Bilinmiyor")
        kons = str(row.get("konsensus_kaynaklar", kaynak))
        tarih_str = str(row.get("tarih_tr", row.get("tarih", "")))[:19]
        kume_str = f"Küme #{kid}" if kid >= 0 else "Bağımsız"
        mmi_val = float(row.get("tahmini_mmi", 0.0))
        tamp_val = str(row.get("tamp_seviye", "İzleme (S0)"))

        popup_icerik = f"""
        <div style='font-family: Arial, sans-serif; width: 270px;'>
            <h4 style='margin:0; color:{renk_getir(oncelik)};'>● {oncelik} ({skor:.1f}/100)</h4>
            <div style='font-size:11px; color:#334155; margin-top:2px;'><b>{tamp_val}</b></div>
            <hr style='margin:6px 0;'>
            <b>İl:</b> {il} (Yoğ: {yog:.0f} kişi/km²)<br>
            <b>Yer:</b> {yer}<br>
            <b>Büyüklük:</b> {buyukluk:.1f} M | <b>Derinlik:</b> {derinlik:.1f} km<br>
            <b>Tahmini Şiddet:</b> MMI {mmi_val:.1f}<br>
            <span style='color:#B71C1C;'><b>En Yakın Fay:</b> {en_fay} ({fay_mes:.1f} km)</span><br>
            <span style='color:#1565C0;'><b>İnsani Maruziyet (HEI):</b> {hei:.1f}</span><br>
            <span style='color:#6A1B9A;'><b>DBSCAN:</b> {kume_str}</span><br>
            <b>Kaynaklar:</b> {kons} | <b>Tarih:</b> {tarih_str}
        </div>
        """
        radius = 4 + max(0, buyukluk - 2.0) * 3.5
        folium.CircleMarker(location=[enlem, boylam], radius=radius, popup=folium.Popup(popup_icerik, max_width=290), tooltip=f"{il} - {buyukluk:.1f} M - {oncelik} (MMI {mmi_val:.1f})", color="black", weight=1, fill=True, fill_color=renk_getir(oncelik), fill_opacity=0.9).add_to(fg_tek)
        folium.CircleMarker(location=[enlem, boylam], radius=radius, popup=folium.Popup(popup_icerik, max_width=290), tooltip=f"{il} - {buyukluk:.1f} M", color="black", weight=1, fill=True, fill_color=renk_getir(oncelik), fill_opacity=0.9).add_to(cluster)

    legend_html = """
    <div style="position: fixed; bottom: 50px; left: 50px; width: 265px; background-color: white; border:2px solid grey; z-index:9999; font-size:12px; padding: 10px; border-radius: 8px; font-family: Arial;">
    <b>Kırmızı Çizgi = GEM/MTA Diri Faylar</b><br>
    <span style="color:#8E24AA;">◯</span> <b>Mor Çember = DBSCAN Kümesi</b><br>
    <hr style="margin:4px 0;">
    <b>İl Rengi = Deprem Sayısı</b><br>
    <span style="color:#7A0000">■</span> 15+ &nbsp; <span style="color:#C62828">■</span> 10-14 &nbsp; <span style="color:#EF6C00">■</span> 5-9<br>
    <span style="color:#FFB300">■</span> 3-4 &nbsp; <span style="color:#FFF176">■</span> 1-2 &nbsp; <span style="color:#E8F5E9">■</span> 0<br>
    <hr style="margin:4px 0;">
    <b>Nokta Rengi = TAMP / PAGER Kademesi</b><br>
    <i style="background:#D32F2F; width:11px; height:11px; display:inline-block; border-radius:50%; border:1px solid black;"></i> Kritik (M≥5.0 / S2-S4)<br>
    <i style="background:#FF8F00; width:11px; height:11px; display:inline-block; border-radius:50%; border:1px solid black;"></i> Yüksek (M 4.0-4.9 / S1)<br>
    <i style="background:#F4D03F; width:11px; height:11px; display:inline-block; border-radius:50%; border:1px solid black;"></i> Orta (M 3.0-3.9 / İzleme)<br>
    <i style="background:#78909C; width:11px; height:11px; display:inline-block; border-radius:50%; border:1px solid black;"></i> Düşük (M&lt;3.0 / Mikro)<br>
    </div>
    """
    harita.get_root().html.add_child(folium.Element(legend_html))
    title_html = """
    <div style="position: fixed; top: 10px; left: 50px; z-index:9999; background:white; padding:8px 12px; border-radius:8px; border:1px solid grey; font-family: Arial;">
    <b>Türkiye Deprem Risk, Fay ve Maruziyet Haritası</b> <span style="color:#666; font-size:12px;">AFAD + Kandilli + USGS | GEM/MTA HD</span>
    </div>
    """
    harita.get_root().html.add_child(folium.Element(title_html))
    folium.LayerControl(collapsed=False).add_to(harita)
    if dosya_adi:
        harita.save(dosya_adi)
        if not sessiz:
            try:
                print(f"İnteraktif harita '{dosya_adi}' olarak kaydedildi!")
            except OSError:
                pass
    return harita


def harita_duzelt(df, dosya_adi="outputs/deprem_risk_haritasi_duzeltildi.html"):
    return interaktif_harita_olustur(df, dosya_adi=dosya_adi)
