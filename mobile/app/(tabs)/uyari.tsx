import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { fetchUyarilar, UyariKayit } from '@/api/client';

export default function UyariScreen() {
  const [alerts, setAlerts] = useState<UyariKayit[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadData = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const res = await fetchUyarilar(3.2);
      setAlerts(res.data.alerts);
    } catch (e) {
      setError(`Uyarı akışı alınamadı: ${String(e)}`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#B91C1C" />
        <Text style={styles.muted}>Kritik deprem ve MeteoUYARI akışı taranıyor...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      {error ? <Text style={styles.errorText}>{error}</Text> : null}
      <FlatList
        data={alerts}
        keyExtractor={(item, idx) => item.id || `${item.tip}_${idx}`}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={() => loadData(true)} />
        }
        contentContainerStyle={{ padding: 12, paddingBottom: 30 }}
        renderItem={({ item }) => {
          const isRed = item.seviye === 'KRITIK' || item.seviye === 'KIRMIZI';
          return (
            <View style={[styles.card, { borderLeftColor: isRed ? '#DC2626' : '#EA580C' }]}>
              <View style={styles.rowBetween}>
                <Text style={[styles.tag, { color: isRed ? '#DC2626' : '#EA580C' }]}>
                  {item.tip === 'DEPREM' ? '🌋 DEPREM' : '🌦️ METEOUYARI'} · {item.seviye}
                </Text>
                <Text style={styles.dateText}>{item.tarih}</Text>
              </View>
              <Text style={styles.title}>{item.baslik}</Text>
              <Text style={styles.msg}>{item.mesaj}</Text>
              <Text style={styles.src}>Kaynak: {item.kaynak}</Text>
            </View>
          );
        }}
        ListEmptyComponent={
          <Text style={[styles.muted, { textAlign: 'center', marginTop: 40 }]}>
            Şu anda aktif kritik deprem veya Kırmızı/Turuncu MeteoUYARI yok.
          </Text>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24 },
  muted: { color: '#64748B', marginTop: 10, fontSize: 13 },
  errorText: { color: '#B91C1C', padding: 12, textAlign: 'center' },
  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 12,
    padding: 13,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    borderLeftWidth: 5,
  },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  tag: { fontSize: 11, fontWeight: '800' },
  dateText: { fontSize: 11, color: '#64748B' },
  title: { fontSize: 15, fontWeight: '700', color: '#0F172A', marginTop: 4 },
  msg: { fontSize: 13, color: '#334155', marginTop: 4 },
  src: { fontSize: 11, color: '#64748B', marginTop: 6 },
});
