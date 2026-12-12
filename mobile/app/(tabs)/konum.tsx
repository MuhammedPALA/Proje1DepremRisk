import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import * as Location from 'expo-location';
import { fetchKonumRisk, KonumRiskResponse } from '@/api/client';

export default function KonumScreen() {
  const [data, setData] = useState<KonumRiskResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [statusNote, setStatusNote] = useState('GPS konumu alınıyor...');

  async function analyzeMyLocation() {
    setLoading(true);
    let lat = 41.0082;
    let lon = 28.9784;
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status === 'granted') {
        const pos = await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.Balanced,
        });
        lat = pos.coords.latitude;
        lon = pos.coords.longitude;
        setStatusNote(`Gerçek GPS: ${lat.toFixed(4)}, ${lon.toFixed(4)}`);
      } else {
        setStatusNote('Konum izni verilmedi — örnek olarak İstanbul (41.01, 28.98) gösteriliyor.');
      }
    } catch {
      setStatusNote('GPS alınamadı — varsayılan İstanbul koordinatı kullanılıyor.');
    }

    try {
      const res = await fetchKonumRisk(lat, lon, 50);
      setData(res.data);
    } catch (e) {
      setStatusNote(`Risk karnesi alınamadı: ${String(e)}`);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    analyzeMyLocation();
  }, []);

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 14, paddingBottom: 34 }}>
      <View style={styles.banner}>
        <Text style={styles.bannerText}>{statusNote}</Text>
        <TouchableOpacity style={styles.gpsBtn} onPress={analyzeMyLocation}>
          <Text style={styles.gpsBtnText}>📍 Konumumu Yeniden Tara</Text>
        </TouchableOpacity>
      </View>

      {loading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color="#B91C1C" />
          <Text style={styles.muted}>983 GEM/MTA diri fay segmenti taranıyor...</Text>
        </View>
      ) : data ? (
        <>
          <View style={styles.heroCard}>
            <Text style={styles.heroIl}>{data.karne.il}</Text>
            <Text style={styles.heroDerece}>{data.karne.risk_derecesi}</Text>
            <Text style={styles.heroSkor}>Risk Skoru: {data.karne.risk_skoru} / 100</Text>
            <View style={styles.statGrid}>
              <View style={styles.statItem}>
                <Text style={styles.statVal}>{data.karne.fay_mesafesi_km} km</Text>
                <Text style={styles.statLbl}>En Yakın Diri Fay</Text>
              </View>
              <View style={styles.statItem}>
                <Text style={styles.statVal}>{data.karne.yakin_deprem_sayisi}</Text>
                <Text style={styles.statLbl}>50 km Çevre Depremi</Text>
              </View>
              <View style={styles.statItem}>
                <Text style={styles.statVal}>{data.karne.maks_buyukluk.toFixed(1)} M</Text>
                <Text style={styles.statLbl}>Çevre Maks. M</Text>
              </View>
            </View>
            <Text style={styles.fayAdi}>Fay Hattı: {data.karne.en_yakin_fay}</Text>
          </View>

          <Text style={styles.sectionTitle}>⚡ En Yakın Fay Kırılma Senaryosu (MMI)</Text>
          {data.senaryo.map((s) => (
            <View key={String(s['Senaryo Büyüklüğü (M)'])} style={styles.scenCard}>
              <View style={styles.rowBetween}>
                <Text style={styles.scenMag}>Senaryo {s['Senaryo Büyüklüğü (M)']} M</Text>
                <Text style={styles.scenMmi}>MMI {s['Tahmini Yerel MMI']} ({s['Şiddet Sınıfı']})</Text>
              </View>
              <Text style={styles.scenEtki}>{s['Beklenen Etki']}</Text>
            </View>
          ))}
        </>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  banner: {
    backgroundColor: '#EFF6FF',
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: '#BFDBFE',
    marginBottom: 14,
  },
  bannerText: { fontSize: 12, color: '#1E3A8A', marginBottom: 8 },
  gpsBtn: { backgroundColor: '#0F172A', paddingVertical: 10, borderRadius: 8, alignItems: 'center' },
  gpsBtnText: { color: '#FFFFFF', fontWeight: '700', fontSize: 13 },
  center: { padding: 40, alignItems: 'center' },
  muted: { color: '#64748B', marginTop: 10, fontSize: 13 },
  heroCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    marginBottom: 16,
  },
  heroIl: { fontSize: 22, fontWeight: '800', color: '#0F172A' },
  heroDerece: { fontSize: 16, fontWeight: '700', marginTop: 4, color: '#B91C1C' },
  heroSkor: { fontSize: 13, color: '#475569', marginTop: 2 },
  statGrid: { flexDirection: 'row', gap: 8, marginTop: 14 },
  statItem: {
    flex: 1,
    backgroundColor: '#F8FAFC',
    padding: 10,
    borderRadius: 10,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  statVal: { fontSize: 16, fontWeight: '800', color: '#0F172A' },
  statLbl: { fontSize: 10, color: '#64748B', textAlign: 'center', marginTop: 2 },
  fayAdi: { fontSize: 12, color: '#334155', marginTop: 12, fontWeight: '600' },
  sectionTitle: { fontSize: 15, fontWeight: '700', color: '#0F172A', marginBottom: 8 },
  scenCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 10,
    padding: 12,
    marginBottom: 8,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  scenMag: { fontSize: 14, fontWeight: '700', color: '#0F172A' },
  scenMmi: { fontSize: 13, fontWeight: '700', color: '#B91C1C' },
  scenEtki: { fontSize: 12, color: '#475569', marginTop: 4 },
});
