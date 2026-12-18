import React from 'react';
import { StyleSheet, View } from 'react-native';

interface Props {
  uri: string;
  height?: number;
  title?: string;
}

export function MapViewBox({ uri, height = 340, title = 'İnteraktif Harita' }: Props) {
  return (
    <View style={[styles.wrap, { height }]}>
      <iframe
        src={uri}
        title={title}
        style={{
          width: '100%',
          height: '100%',
          border: 'none',
          borderRadius: 12,
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    width: '100%',
    borderRadius: 12,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#CBD5E1',
    backgroundColor: '#E2E8F0',
    marginBottom: 10,
  },
});
