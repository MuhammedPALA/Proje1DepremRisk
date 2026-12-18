import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';

const API_URL_STORAGE_KEY = 'afetradar_api_url';

function detectDefaultApiUrl(): string {
  const hostUri = Constants.expoConfig?.hostUri;
  if (hostUri) {
    const host = hostUri.split(':')[0];
    if (host && host !== 'localhost' && host !== '127.0.0.1') {
      return `http://${host}:8000`;
    }
  }
  return (Constants.expoConfig?.extra?.apiUrl as string) || 'http://localhost:8000';
}

const DEFAULT_API_URL: string = detectDefaultApiUrl();

export interface DepremKayit {
  tarih_tr: string;
  il: string;
  yer: string;
  buyukluk: number;
  derinlik: number;
  enlem: number;
  boylam: number;
  tahmini_mmi?: number | null;
  tamp_seviye?: string | null;
  oncelik?: string | null;
  oncelik_skoru?: number | null;
  maruziyet_skoru?: number | null;
  en_yakin_fay?: string | null;
  fay_mesafesi_km?: number | null;
  kaynak?: string | null;
  kurum_sayisi?: number | null;
}

export interface HavaKayit {
  il: string;
  enlem: number;
  boylam: number;
  uyari_kodu: 'Yeşil' | 'Sarı' | 'Turuncu' | 'Kırmızı';
  uyari_oncelik: number;
  uyari_sebebi: string;
  durum: string;
  sicaklik_c: number;
  min_c: number;
  max_c: number;
  nem_pct: number;
  ruzgar_kmh: number;
  hamle_kmh: number;
  yagis_24s_mm: number;
  kar_24s_cm: number;
}

export interface HavaResponse {
  gun: number;
  ozet: { kirmizi: number; turuncu: number; sari: number; yesil: number };
  count: number;
  items: HavaKayit[];
}

export interface KonumRiskResponse {
  koordinat: { lat: number; lon: number };
  karne: {
    il: string;
    en_yakin_fay: string;
    fay_mesafesi_km: number;
    yaricap_km: number;
    yakin_deprem_sayisi: number;
    maks_buyukluk: number;
    maks_mmi: number;
    risk_skoru: number;
    risk_derecesi: string;
  };
  senaryo: Array<{
    'Senaryo Büyüklüğü (M)': number;
    'Hiposantr Mesafesi (km)': number;
    'Tahmini Yerel MMI': number;
    'Şiddet Sınıfı': string;
    'Beklenen Etki': string;
  }>;
  yakin_depremler: DepremKayit[];
}

export interface UyariKayit {
  id?: string;
  tip: 'DEPREM' | 'METEO_UYARI';
  seviye: string;
  il?: string;
  baslik: string;
  mesaj: string;
  tarih: string;
  lat: number;
  lon: number;
  kaynak: string;
}

export async function getApiBaseUrl(): Promise<string> {
  const saved = await AsyncStorage.getItem(API_URL_STORAGE_KEY);
  return (saved || DEFAULT_API_URL).replace(/\/+$/, '');
}

export async function setApiBaseUrl(url: string): Promise<void> {
  await AsyncStorage.setItem(API_URL_STORAGE_KEY, url.trim().replace(/\/+$/, ''));
}

async function fetchWithCache<T>(
  path: string,
  cacheKey: string
): Promise<{ data: T; fromCache: boolean }> {
  const baseUrl = await getApiBaseUrl();
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 12000);
    const res = await fetch(`${baseUrl}${path}`, { signal: controller.signal });
    clearTimeout(timer);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const data = (await res.json()) as T;
    await AsyncStorage.setItem(cacheKey, JSON.stringify(data));
    return { data, fromCache: false };
  } catch (err) {
    const cached = await AsyncStorage.getItem(cacheKey);
    if (cached) {
      return { data: JSON.parse(cached) as T, fromCache: true };
    }
    throw err;
  }
}

export async function fetchDepremler(params?: {
  il?: string;
  min_mag?: number;
  limit?: number;
}) {
  const qs = new URLSearchParams();
  if (params?.il) qs.set('il', params.il);
  if (params?.min_mag) qs.set('min_mag', String(params.min_mag));
  qs.set('limit', String(params?.limit ?? 80));
  return fetchWithCache<{ count: number; items: DepremKayit[] }>(
    `/api/depremler?${qs.toString()}`,
    `cache_depremler_${qs.toString()}`
  );
}

export async function fetchHava(gun: number = 0) {
  return fetchWithCache<HavaResponse>(
    `/api/hava?gun=${gun}`,
    `cache_hava_${gun}`
  );
}

export async function fetchKonumRisk(lat: number, lon: number, yaricapKm: number = 50) {
  const qs = `lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}&yaricap_km=${yaricapKm}`;
  return fetchWithCache<KonumRiskResponse>(
    `/api/konum-risk?${qs}`,
    `cache_konum_${lat.toFixed(2)}_${lon.toFixed(2)}`
  );
}

export async function fetchUyarilar(minMag: number = 3.5) {
  return fetchWithCache<{ total_alerts: number; alerts: UyariKayit[] }>(
    `/api/uyarilar?min_mag=${minMag}`,
    `cache_uyarilar_${minMag}`
  );
}

export async function registerPushToken(payload: {
  token: string;
  iller: string[];
  min_mag: number;
  hava_uyari: boolean;
  aktif: boolean;
}) {
  const baseUrl = await getApiBaseUrl();
  const res = await fetch(`${baseUrl}/api/push/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Kayıt hatası: HTTP ${res.status}`);
  return res.json();
}

export async function sendTestPush(token: string) {
  const baseUrl = await getApiBaseUrl();
  const res = await fetch(`${baseUrl}/api/push/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
  });
  return res.json();
}
