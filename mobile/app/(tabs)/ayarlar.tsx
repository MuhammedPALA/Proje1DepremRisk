import React, { useEffect, useState } from 'react';
import {
  Alert,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import {
  getApiBaseUrl,
  registerPushToken,
  sendTestPush,
  setApiBaseUrl,
} from '@/api/client';
import { usePushNotifications } from '@/hooks/usePush';

const MAG_OPTIONS = [3.0, 3.5, 4.0, 4.5];

export default function AyarlarScreen() {
  const { expoPushToken, statusMessage, requestPushToken } = usePushNotifications();
  const [apiUrl, setApiUrl] = useState('http://localhost:8000');
  const [minMag, setMinMag] = useState(3.5);
  const [havaUyari, setHavaUyari] = useState(true);
  const [ilMetin, setIlMetin] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    getApiBaseUrl().then(setApiUrl);
  }, []);

  async function handleSaveAll() {
    setSaving(true);
    try {
      await setApiBaseUrl(apiUrl);
      const token = expoPushToken || (await requestPushToken());
      if (token) {
        const iller = ilMetin
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);
        await registerPushToken({
          token,
          iller,
          min_mag: minMag,
          hava_uyari: havaUyari,
          aktif: true,
        });
        Alert.alert('Kaydedildi', 'Sunucu adresi ve anlık Push bildirim tercihleriniz kaydedildi.');
      } else {
        Alert.alert('Sunucu Kaydedildi', 'API adresi güncellendi. Push bildirimi gerçek cihazda aktif olur.');
      }
    } catch (e) {
      Alert.alert('Hata', `Kayıt sırasında hata: ${String(e)}`);
    } finally {
      setSaving(false);
    }
  }

  async function handleTestPush() {
    if (!expoPushToken) {
      Alert.alert('Bilgi', 'Test bildirimi için uygulamayı gerçek telefonda (Expo Go) açmanız gerekir.');
      return;
    }
    try {
      await sendTestPush(expoPushToken);
      Alert.alert('Gönderildi', 'Test bildirimi telefonunuza iletildi!');
    } catch (e) {
      Alert.alert('Hata', `Test bildirimi gönderilemedi: ${String(e)}`);
    }
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ padding: 14, paddingBottom: 40 }}>
      <View style={styles.card}>
        <Text style={styles.cardTitle}>🌐 Backend API Adresi</Text>
        <Text style={styles.help}>
          Yerel ağda bilgisayar IP adresini (örn. http://192.168.1.25:8000) veya canlı Render HTTPS adresini girin.
        </Text>
        <TextInput
          style={styles.input}
          value={apiUrl}
          onChangeText={setApiUrl}
          autoCapitalize="none"
          autoCorrect={false}
          placeholder="https://afetradar-tr-api.onrender.com"
        />
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>🔔 Anlık Push Bildirim Tercihleri</Text>
        <Text style={styles.statusText}>{statusMessage}</Text>
        {expoPushToken ? (
          <Text style={styles.tokenText} numberOfLines={1}>
            Token: {expoPushToken}
          </Text>
        ) : null}

        <Text style={styles.label}>Minimum Deprem Büyüklüğü</Text>
        <View style={styles.chipRow}>
          {MAG_OPTIONS.map((m) => (
            <TouchableOpacity
              key={m}
              style={[styles.chip, minMag === m && styles.chipActive]}
              onPress={() => setMinMag(m)}
            >
              <Text style={[styles.chipText, minMag === m && styles.chipTextActive]}>
                M ≥ {m.toFixed(1)}
              </Text>
            </TouchableOpacity>
          ))}
        </View>

        <View style={styles.switchRow}>
          <Text style={styles.label}>Kırmızı / Turuncu MeteoUYARI Bildirimleri</Text>
          <Switch value={havaUyari} onValueChange={setHavaUyari} />
        </View>

        <Text style={styles.label}>Takip Edilecek İller (boş = Tüm Türkiye)</Text>
        <TextInput
          style={styles.input}
          value={ilMetin}
          onChangeText={setIlMetin}
          placeholder="Örn: İstanbul, Balıkesir, İzmir"
        />
      </View>

      <TouchableOpacity style={styles.primaryBtn} onPress={handleSaveAll} disabled={saving}>
        <Text style={styles.primaryText}>
          {saving ? 'Kaydediliyor...' : '💾 Ayarları ve Bildirimleri Kaydet'}
        </Text>
      </TouchableOpacity>

      <TouchableOpacity style={styles.secondaryBtn} onPress={handleTestPush}>
        <Text style={styles.secondaryText}>📲 Test Bildirimi Gönder</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 12,
    padding: 14,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: '#E2E8F0',
  },
  cardTitle: { fontSize: 16, fontWeight: '700', color: '#0F172A', marginBottom: 6 },
  help: { fontSize: 12, color: '#64748B', marginBottom: 8 },
  statusText: { fontSize: 12, color: '#1E3A8A', marginBottom: 4 },
  tokenText: { fontSize: 11, color: '#64748B', marginBottom: 8 },
  label: { fontSize: 13, fontWeight: '600', color: '#334155', marginTop: 10, marginBottom: 6 },
  input: {
    backgroundColor: '#F1F5F9',
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: '#0F172A',
  },
  chipRow: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  chip: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 16, backgroundColor: '#F1F5F9' },
  chipActive: { backgroundColor: '#B91C1C' },
  chipText: { fontSize: 12, fontWeight: '600', color: '#334155' },
  chipTextActive: { color: '#FFFFFF' },
  switchRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 10,
  },
  primaryBtn: {
    backgroundColor: '#B91C1C',
    paddingVertical: 13,
    borderRadius: 10,
    alignItems: 'center',
    marginBottom: 10,
  },
  primaryText: { color: '#FFFFFF', fontWeight: '700', fontSize: 14 },
  secondaryBtn: {
    backgroundColor: '#0F172A',
    paddingVertical: 13,
    borderRadius: 10,
    alignItems: 'center',
  },
  secondaryText: { color: '#FFFFFF', fontWeight: '700', fontSize: 14 },
});
