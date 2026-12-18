import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { DepremKayit, fetchDepremler, getApiBaseUrl } from '@/api/client';
import { MapViewBox } from '@/components/MapViewBox';

const MAG_FILTERS = [0, 2.5, 3.0, 3.5, 4.0];

function magColor(mag: number, oncelik?: string | null): string {
  if (oncelik === 'Kritik' || mag >= 4.5) return '#B91C1C';
  if (oncelik === 'Yüksek' || mag >= 3.5) return '#EA580C';
  if (mag >= 3.0) return '#D97706';
  return '#2563EB';
}

export default function DepremlerScreen() {
  const [items, setItems] = useState<DepremKayit[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [fromCache, setFromCache] = useState(false);
  const [error, setError] = useState('');
  const [ilQuery, setIlQuery] = useState('');
  const [minMag, setMinMag] = useState(0);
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
      const res = await fetchDepremler({ min_mag: minMag, limit: 120 });
      setItems(res.data.items);
      setFromCache(res.fromCache);
    } catch (e) {
      setError(`Sunucuya ulaşılamadı (${String(e)}). Ayarlar sekmesinden API adresini kontrol edin.`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [minMag]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filtered = ilQuery.trim()
    ? items.filter(
        (x) =>
          x.il.toLowerCase().includes(ilQuery.trim().toLowerCase()) ||
          x.yer.toLowerCase().includes(ilQuery.trim().toLowerCase())
      )
    : items;

  return (
    <View style={styles.container}>
      <View style={styles.filterBox}>
        <TextInput
          style={styles.searchInput}
          placeholder="İl veya ilçe ara (ör. Balıkesir, Malatya)..."
          placeholderTextColor="#94A3B8"
          value={ilQuery}
          onChangeText={setIlQuery}
        />
        <View style={styles.chipRow}>
          {MAG_FILTERS.map((m) => (
            <TouchableOpacity
              key={m}
              style={[styles.chip, minMag === m && styles.chipActive]}
              onPress={() => setMinMag(m)}
            >
              <Text style={[styles.chipText, minMag === m && styles.chipTextActive]}>
                {m === 0 ? 'Tümü' : `M ≥ ${m.toFixed(1)}`}
              </Text>
            </TouchableOpacity>
          ))}
          <TouchableOpacity
            style={[styles.chip, showMap && { backgroundColor: '#0F172A' }]}
            onPress={() => setShowMap((v) => !v)}
          >
            <Text style={[styles.chipText, showMap && { color: '#FFFFFF' }]}>
              {showMap ? '🗺️ Haritayı Gizle' : '🗺️ Haritayı Göster'}
            </Text>
          </TouchableOpacity>
        </View>
      </View>

      {fromCache && (
        <View style={styles.cacheBanner}>
          <Text style={styles.cacheText}>📡 Çevrimdışı önbellek gösteriliyor (son kayıtlar)</Text>
        </View>
      )}

      {error ? (
        <View style={styles.center}>
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity style={styles.retryBtn} onPress={() => loadData()}>
            <Text style={styles.retryText}>Tekrar Dene</Text>
          </TouchableOpacity>
        </View>
      ) : loading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color="#B91C1C" />
          <Text style={styles.muted}>AFAD + Kandilli + USGS verileri yükleniyor...</Text>
        </View>
      ) : (
        <FlatList
          data={filtered}
          keyExtractor={(item, idx) => `${item.tarih_tr}_${item.il}_${idx}`}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={() => loadData(true)} />
          }
          ListHeaderComponent={
            showMap ? (
              <MapViewBox
                uri={`${apiBaseUrl}/api/harita/deprem?min_mag=${minMag}`}
                height={340}
                title="Türkiye Deprem & 983 GEM/MTA Diri Fay Haritası"
              />
            ) : undefined
          }
          contentContainerStyle={{ padding: 12, paddingBottom: 30 }}
          renderItem={({ item }) => (
            <View style={styles.card}>
              <View style={[styles.magBadge, { backgroundColor: magColor(item.buyukluk, item.oncelik) }]}>
                <Text style={styles.magVal}>{item.buyukluk.toFixed(1)}</Text>
                <Text style={styles.magUnit}>M</Text>
              </View>
              <View style={styles.cardBody}>
                <View style={styles.rowBetween}>
                  <Text style={styles.ilTitle}>{item.il}</Text>
                  <Text style={styles.dateText}>{item.tarih_tr.slice(0, 16)}</Text>
                </View>
                <Text style={styles.yerText} numberOfLines={1}>
                  {item.yer}
                </Text>
                <Text style={styles.metaText}>
                  Derinlik: {item.derinlik.toFixed(1)} km · Fay: {item.fay_mesafesi_km?.toFixed(1) ?? '-'} km · {item.kaynak}
                </Text>
                {item.tamp_seviye ? (
                  <Text style={styles.tampText}>{item.tamp_seviye}</Text>
                ) : null}
              </View>
            </View>
          )}
          ListEmptyComponent={
            <Text style={[styles.muted, { textAlign: 'center', marginTop: 40 }]}>
              Seçili filtreye uygun deprem bulunamadı.
            </Text>
          }
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  filterBox: { backgroundColor: '#FFFFFF', padding: 12, borderBottomWidth: 1, borderBottomColor: '#E2E8F0' },
  searchInput: {
    backgroundColor: '#F1F5F9',
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
    fontSize: 14,
    color: '#0F172A',
    marginBottom: 8,
  },
  chipRow: { flexDirection: 'row', gap: 6, flexWrap: 'wrap' },
  chip: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 16, backgroundColor: '#F1F5F9' },
  chipActive: { backgroundColor: '#B91C1C' },
  chipText: { fontSize: 12, fontWeight: '600', color: '#334155' },
  chipTextActive: { color: '#FFFFFF' },
  cacheBanner: { backgroundColor: '#FEF3C7', paddingVertical: 6, paddingHorizontal: 12 },
  cacheText: { fontSize: 12, color: '#92400E', fontWeight: '600' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24 },
  muted: { color: '#64748B', marginTop: 10, fontSize: 13 },
  errorText: { color: '#B91C1C', textAlign: 'center', marginBottom: 12, fontSize: 14 },
  retryBtn: { backgroundColor: '#0F172A', paddingHorizontal: 18, paddingVertical: 10, borderRadius: 8 },
  retryText: { color: '#FFFFFF', fontWeight: '600' },
  card: {
    flexDirection: 'row',
    backgroundColor: '#FFFFFF',
    borderRadius: 12,
    padding: 12,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    alignItems: 'center',
  },
  magBadge: {
    width: 54,
    height: 54,
    borderRadius: 12,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  magVal: { color: '#FFFFFF', fontSize: 18, fontWeight: '800' },
  magUnit: { color: '#FFFFFF', fontSize: 10, fontWeight: '600', opacity: 0.9 },
  cardBody: { flex: 1 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  ilTitle: { fontSize: 16, fontWeight: '700', color: '#0F172A' },
  dateText: { fontSize: 11, color: '#64748B' },
  yerText: { fontSize: 13, color: '#334155', marginTop: 2 },
  metaText: { fontSize: 11, color: '#64748B', marginTop: 4 },
  tampText: { fontSize: 11, color: '#B91C1C', fontWeight: '600', marginTop: 3 },
});
