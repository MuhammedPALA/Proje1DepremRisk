import React, { useEffect, useState } from 'react';
import {
  Alert,
  Linking,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  getApiBaseUrl,
  registerPushToken,
  sendTestPush,
  setApiBaseUrl,
} from '@/api/client';
import { usePushNotifications } from '@/hooks/usePush';

const WEB_SITE_URL = 'https://proje1depremrisk-fusxdazpm9ype3dcr23yvv.streamlit.app';
const PREFS_STORAGE_KEY = 'afetradar_push_prefs';
const MAG_OPTIONS = [3.0, 3.5, 4.0, 4.5];

const ILLER_81 = [
  'Adana', 'Adıyaman', 'Afyonkarahisar', 'Ağrı', 'Aksaray', 'Amasya', 'Ankara', 'Antalya', 'Ardahan',
  'Artvin', 'Aydın', 'Balıkesir', 'Bartın', 'Batman', 'Bayburt', 'Bilecik', 'Bingöl', 'Bitlis',
  'Bolu', 'Burdur', 'Bursa', 'Çanakkale', 'Çankırı', 'Çorum', 'Denizli', 'Diyarbakır', 'Düzce',
  'Edirne', 'Elazığ', 'Erzincan', 'Erzurum', 'Eskişehir', 'Gaziantep', 'Giresun', 'Gümüşhane', 'Hakkari',
  'Hatay', 'Iğdır', 'Isparta', 'İstanbul', 'İzmir', 'Kahramanmaraş', 'Karabük', 'Karaman', 'Kars',
  'Kastamonu', 'Kayseri', 'Kırıkkale', 'Kırklareli', 'Kırşehir', 'Kilis', 'Kocaeli', 'Konya', 'Kütahya',
  'Malatya', 'Manisa', 'Mardin', 'Mersin', 'Muğla', 'Muş', 'Nevşehir', 'Niğde', 'Ordu',
  'Osmaniye', 'Rize', 'Sakarya', 'Samsun', 'Siirt', 'Sinop', 'Sivas', 'Şanlıurfa', 'Şırnak',
  'Tekirdağ', 'Tokat', 'Trabzon', 'Tunceli', 'Uşak', 'Van', 'Yalova', 'Yozgat', 'Zonguldak',
];

export default function AyarlarScreen() {
  const { expoPushToken, statusMessage, requestPushToken } = usePushNotifications();
  const [apiUrl, setApiUrl] = useState('http://localhost:8000');
  const [minMag, setMinMag] = useState(3.5);
  const [havaUyari, setHavaUyari] = useState(true);
  const [seciliIller, setSeciliIller] = useState<string[]>([]);
  const [ilAra, setIlAra] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    getApiBaseUrl().then(setApiUrl);
    AsyncStorage.getItem(PREFS_STORAGE_KEY).then((raw) => {
      if (!raw) return;
      try {
        const parsed = JSON.parse(raw);
        if (typeof parsed.minMag === 'number') setMinMag(parsed.minMag);
        if (typeof parsed.havaUyari === 'boolean') setHavaUyari(parsed.havaUyari);
        if (Array.isArray(parsed.seciliIller)) setSeciliIller(parsed.seciliIller);
      } catch {
        // yoksay
      }
    });
  }, []);

  function toggleIl(il: string) {
    setSeciliIller((prev) =>
      prev.includes(il) ? prev.filter((x) => x !== il) : [...prev, il]
    );
  }

  const filtrelenenIller = ilAra.trim()
    ? ILLER_81.filter((il) =>
        il.toLocaleLowerCase('tr-TR').includes(ilAra.trim().toLocaleLowerCase('tr-TR'))
      )
    : ILLER_81;

  async function handleSaveAll() {
    setSaving(true);
    try {
      await setApiBaseUrl(apiUrl);
      await AsyncStorage.setItem(
        PREFS_STORAGE_KEY,
        JSON.stringify({ minMag, havaUyari, seciliIller })
      );
      const token = expoPushToken || (await requestPushToken());
      if (token) {
        await registerPushToken({
          token,
          iller: seciliIller,
          min_mag: minMag,
          hava_uyari: havaUyari,
          aktif: true,
        });
        Alert.alert(
          'Kaydedildi',
          `Tercihleriniz (${seciliIller.length === 0 ? 'Tüm Türkiye' : `${seciliIller.length} il`}) kaydedildi.`
        );
      } else {
        Alert.alert(
          'Tercihler Kaydedildi',
          `Sunucu adresi ve ${seciliIller.length === 0 ? 'Tüm Türkiye' : `${seciliIller.length} il`} seçiminiz cihaza kaydedildi. Anlık push bildirimi gerçek telefonda aktif olur.`
        );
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
          Yerelde http://localhost:8000 (veya telefon için Mac IP adresi), canlıda Render HTTPS adresini kullanın.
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

        <View style={styles.ilHeaderRow}>
          <Text style={styles.label}>
            Takip Edilecek İller ({seciliIller.length === 0 ? 'Tüm Türkiye' : `${seciliIller.length} İl Seçili`})
          </Text>
          {seciliIller.length > 0 ? (
            <TouchableOpacity onPress={() => setSeciliIller([])}>
              <Text style={styles.clearLink}>Tüm Türkiye Yap</Text>
            </TouchableOpacity>
          ) : null}
        </View>

        {seciliIller.length > 0 ? (
          <View style={styles.selectedWrap}>
            {seciliIller.map((il) => (
              <TouchableOpacity
                key={`sel_${il}`}
                style={styles.selectedChip}
                onPress={() => toggleIl(il)}
              >
                <Text style={styles.selectedChipText}>{il} ✕</Text>
              </TouchableOpacity>
            ))}
          </View>
        ) : null}

        <TextInput
          style={[styles.input, { marginBottom: 8 }]}
          value={ilAra}
          onChangeText={setIlAra}
          placeholder="81 il içinde ara (ör. İstanbul, Balıkesir, İzmir)..."
          placeholderTextColor="#94A3B8"
        />

        <View style={styles.ilListBox}>
          <ScrollView nestedScrollEnabled style={{ maxHeight: 200 }}>
            <View style={styles.ilGrid}>
              <TouchableOpacity
                style={[styles.ilChip, seciliIller.length === 0 && styles.ilChipActive]}
                onPress={() => setSeciliIller([])}
              >
                <Text style={[styles.ilChipText, seciliIller.length === 0 && styles.ilChipTextActive]}>
                  🇹🇷 Tüm Türkiye
                </Text>
              </TouchableOpacity>
              {filtrelenenIller.map((il) => {
                const secili = seciliIller.includes(il);
                return (
                  <TouchableOpacity
                    key={il}
                    style={[styles.ilChip, secili && styles.ilChipActive]}
                    onPress={() => toggleIl(il)}
                  >
                    <Text style={[styles.ilChipText, secili && styles.ilChipTextActive]}>
                      {secili ? `✓ ${il}` : il}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </View>
          </ScrollView>
        </View>
      </View>

      <TouchableOpacity style={styles.primaryBtn} onPress={handleSaveAll} disabled={saving}>
        <Text style={styles.primaryText}>
          {saving ? 'Kaydediliyor...' : '💾 Ayarları ve Bildirimleri Kaydet'}
        </Text>
      </TouchableOpacity>

      <TouchableOpacity style={styles.secondaryBtn} onPress={handleTestPush}>
        <Text style={styles.secondaryText}>📲 Test Bildirimi Gönder</Text>
      </TouchableOpacity>

      <TouchableOpacity style={styles.webBtn} onPress={() => Linking.openURL(WEB_SITE_URL)}>
        <Text style={styles.webBtnText}>🌐 Canlı Web Platformunu Aç (Streamlit)</Text>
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
  ilHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 6,
  },
  clearLink: { fontSize: 12, fontWeight: '700', color: '#B91C1C' },
  selectedWrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 },
  selectedChip: {
    backgroundColor: '#FEE2E2',
    borderColor: '#FCA5A5',
    borderWidth: 1,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 14,
  },
  selectedChipText: { fontSize: 12, fontWeight: '700', color: '#991B1B' },
  ilListBox: {
    borderWidth: 1,
    borderColor: '#E2E8F0',
    borderRadius: 10,
    padding: 8,
    backgroundColor: '#F8FAFC',
  },
  ilGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  ilChip: {
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 14,
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#CBD5E1',
  },
  ilChipActive: { backgroundColor: '#1E3A8A', borderColor: '#1E3A8A' },
  ilChipText: { fontSize: 12, fontWeight: '600', color: '#334155' },
  ilChipTextActive: { color: '#FFFFFF' },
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
    marginBottom: 10,
  },
  secondaryText: { color: '#FFFFFF', fontWeight: '700', fontSize: 14 },
  webBtn: {
    backgroundColor: '#EFF6FF',
    borderWidth: 1,
    borderColor: '#93C5FD',
    paddingVertical: 12,
    borderRadius: 10,
    alignItems: 'center',
  },
  webBtnText: { color: '#1E3A8A', fontWeight: '700', fontSize: 13 },
});
