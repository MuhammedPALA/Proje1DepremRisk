import React from 'react';
import { Linking, StyleSheet, Text, TouchableOpacity, View } from 'react-native';

interface Props {
  uri: string;
  height?: number;
  title?: string;
}

export function MapViewBox({ uri, title = 'İnteraktif Harita' }: Props) {
  return (
    <View style={styles.box}>
      <Text style={styles.title}>🗺️ {title}</Text>
      <TouchableOpacity style={styles.btn} onPress={() => Linking.openURL(uri)}>
        <Text style={styles.btnText}>Tam Ekran Haritayı Aç</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    backgroundColor: '#EFF6FF',
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: '#BFDBFE',
    marginBottom: 10,
    alignItems: 'center',
  },
  title: { fontSize: 14, fontWeight: '700', color: '#1E3A8A', marginBottom: 8 },
  btn: { backgroundColor: '#1E3A8A', paddingHorizontal: 16, paddingVertical: 8, borderRadius: 8 },
  btnText: { color: '#FFFFFF', fontWeight: '700', fontSize: 13 },
});
