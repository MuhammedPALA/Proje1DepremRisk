import { Tabs } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

export default function TabLayout() {
  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: '#B91C1C',
        tabBarInactiveTintColor: '#64748B',
        tabBarStyle: {
          backgroundColor: '#FFFFFF',
          borderTopColor: '#E2E8F0',
          height: 62,
          paddingBottom: 6,
          paddingTop: 6,
        },
        headerStyle: { backgroundColor: '#0F172A' },
        headerTintColor: '#FFFFFF',
        headerTitleStyle: { fontWeight: '700' },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: 'Depremler',
          headerTitle: '🌋 AfetRadar TR — Depremler',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="pulse" size={size} color={typeof color === 'string' ? color : '#64748B'} />
          ),
        }}
      />
      <Tabs.Screen
        name="hava"
        options={{
          title: 'Hava',
          headerTitle: '🌦️ 81 İl MeteoUYARI',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="cloudy" size={size} color={typeof color === 'string' ? color : '#64748B'} />
          ),
        }}
      />
      <Tabs.Screen
        name="konum"
        options={{
          title: 'Konumum',
          headerTitle: '📍 GPS Risk Karnesi',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="locate" size={size} color={typeof color === 'string' ? color : '#64748B'} />
          ),
        }}
      />
      <Tabs.Screen
        name="uyari"
        options={{
          title: 'Uyarılar',
          headerTitle: '🚨 Acil Uyarı Akışı',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="warning" size={size} color={typeof color === 'string' ? color : '#64748B'} />
          ),
        }}
      />
      <Tabs.Screen
        name="ayarlar"
        options={{
          title: 'Ayarlar',
          headerTitle: '⚙️ Bildirim & Sunucu',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="settings" size={size} color={typeof color === 'string' ? color : '#64748B'} />
          ),
        }}
      />
    </Tabs>
  );
}
