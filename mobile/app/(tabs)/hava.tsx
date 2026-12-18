import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { fetchHava, getApiBaseUrl, HavaResponse } from '@/api/client';
import { MapViewBox } from '@/components/MapViewBox';

const GUNLER = ['Bugün', 'Yarın', '+2 Gün', '+3 Gün', '+4 Gün', '+5 Gün', '+6 Gün'];

const RENK_MAP: Record<string, { bg: string; fg: string }> = {
  Kırmızı: { bg: '#FEE2E2', fg: '#B91C1C' },
  Turuncu: { bg: '#FFEDD5', fg: '#C2410C' },
  Sarı: { bg: '#FEF9C3', fg: '#A16207' },
  Yeşil: { bg: '#DCFCE7', fg: '#15803D' },
};

export default function HavaScreen() {
  const [gun, setGun] = useState(0);
  const [data, setData] = useState<HavaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [search, setSearch] = useState('');
  const [error, setError] = useState('');
  const [showMap, setShowMap] = useState(true);
  const [apiBaseUrl, setApiBaseUrlState] = useState('http://localhost:8000');

  useEffect(() => {
    getApiBaseUrl().then(setApiBaseUrlState);
  }, []);

  const loadData = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const res = await fetchHava(gun);
      setData(res.data);
    } catch (e) {
      setError(`Hava verisi alınamadı: ${String(e)}`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [gun]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const items = (data?.items ?? []).filter((x) =>
    search.trim() ? x.il.toLowerCase().includes(search.trim().toLowerCase()) : true
  );

  return (
    <View style={styles.container}>
      <View style={styles.topPanel}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.dayRow}>
          {GUNLER.map((label, idx) => (
            <TouchableOpacity
              key={label}
              style={[styles.dayBtn, gun === idx && styles.dayBtnActive]}
              onPress={() => setGun(idx)}
            >
              <Text style={[styles.dayText, gun === idx && styles.dayTextActive]}>{label}</Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

        {data?.ozet && (
          <View style={styles.kpiRow}>
            <View style={[styles.kpiBox, { borderColor: '#DC2626' }]}>
              <Text style={[styles.kpiVal, { color: '#DC2626' }]}>{data.ozet.kirmizi}</Text>
              <Text style={styles.kpiLbl}>Kırmızı</Text>
            </View>
            <View style={[styles.kpiBox, { borderColor: '#EA580C' }]}>
              <Text style={[styles.kpiVal, { color: '#EA580C' }]}>{data.ozet.turuncu}</Text>
              <Text style={styles.kpiLbl}>Turuncu</Text>
            </View>
            <View style={[styles.kpiBox, { borderColor: '#CA8A04' }]}>
              <Text style={[styles.kpiVal, { color: '#CA8A04' }]}>{data.ozet.sari}</Text>
              <Text style={styles.kpiLbl}>Sarı</Text>
            </View>
            <View style={[styles.kpiBox, { borderColor: '#16A34A' }]}>
              <Text style={[styles.kpiVal, { color: '#16A34A' }]}>{data.ozet.yesil}</Text>
              <Text style={styles.kpiLbl}>Yeşil</Text>
            </View>
          </View>
        )}

        <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
          <TextInput
            style={[styles.search, { flex: 1 }]}
            placeholder="81 il içinde ara..."
            placeholderTextColor="#94A3B8"
            value={search}
            onChangeText={setSearch}
          />
          <TouchableOpacity
            style={[styles.dayBtn, showMap && { backgroundColor: '#0F172A' }]}
            onPress={() => setShowMap((v) => !v)}
          >
            <Text style={[styles.dayText, showMap && { color: '#FFFFFF' }]}>
              {showMap ? '🗺️ Gizle' : '🗺️ Harita'}
            </Text>
          </TouchableOpacity>
        </View>
      </View>

      {error ? (
        <View style={styles.center}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      ) : loading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color="#1D4ED8" />
          <Text style={styles.muted}>81 il MeteoUYARI verileri yükleniyor...</Text>
        </View>
      ) : (
        <FlatList
          data={items}
          keyExtractor={(item) => item.il}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={() => loadData(true)} />
          }
          ListHeaderComponent={
            showMap ? (
              <MapViewBox
                uri={`${apiBaseUrl}/api/harita/hava?gun=${gun}`}
                height={340}
                title="81 İl AFAD / MGM MeteoUYARI Haritası"
              />
            ) : undefined
          }
          contentContainerStyle={{ padding: 12, paddingBottom: 30 }}
          renderItem={({ item }) => {
            const palette = RENK_MAP[item.uyari_kodu] || RENK_MAP.Yeşil;
            return (
              <View style={styles.card}>
                <View style={styles.rowBetween}>
                  <Text style={styles.ilTitle}>{item.il}</Text>
                  <View style={[styles.badge, { backgroundColor: palette.bg }]}>
                    <Text style={[styles.badgeText, { color: palette.fg }]}>{item.uyari_kodu}</Text>
                  </View>
                </View>
                <Text style={styles.durumText}>
                  {item.durum} · {item.sicaklik_c}°C (Min {item.min_c}° / Max {item.max_c}°)
                </Text>
                <Text style={styles.metaText}>
                  💨 Hamle: {item.hamle_kmh} km/s · 🌧️ 24s Yağış: {item.yagis_24s_mm} mm
                </Text>
                <Text style={[styles.sebepText, { color: palette.fg }]}>{item.uyari_sebebi}</Text>
              </View>
            );
          }}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  topPanel: { backgroundColor: '#FFFFFF', padding: 12, borderBottomWidth: 1, borderBottomColor: '#E2E8F0' },
  dayRow: { gap: 6, marginBottom: 10 },
  dayBtn: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 16, backgroundColor: '#F1F5F9' },
  dayBtnActive: { backgroundColor: '#1E3A8A' },
  dayText: { fontSize: 12, fontWeight: '600', color: '#334155' },
  dayTextActive: { color: '#FFFFFF' },
  kpiRow: { flexDirection: 'row', gap: 8, marginBottom: 10 },
  kpiBox: {
    flex: 1,
    backgroundColor: '#F8FAFC',
    borderRadius: 10,
    borderWidth: 1.5,
    paddingVertical: 8,
    alignItems: 'center',
  },
  kpiVal: { fontSize: 18, fontWeight: '800' },
  kpiLbl: { fontSize: 11, color: '#475569', fontWeight: '600' },
  search: {
    backgroundColor: '#F1F5F9',
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 8,
    fontSize: 14,
    color: '#0F172A',
  },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24 },
  muted: { color: '#64748B', marginTop: 10, fontSize: 13 },
  errorText: { color: '#B91C1C', textAlign: 'center', fontSize: 14 },
  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 12,
    padding: 12,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  ilTitle: { fontSize: 16, fontWeight: '700', color: '#0F172A' },
  badge: { paddingHorizontal: 10, paddingVertical: 3, borderRadius: 12 },
  badgeText: { fontSize: 12, fontWeight: '700' },
  durumText: { fontSize: 13, color: '#1E293B', marginTop: 4 },
  metaText: { fontSize: 12, color: '#64748B', marginTop: 3 },
  sebepText: { fontSize: 12, fontWeight: '600', marginTop: 4 },
});
