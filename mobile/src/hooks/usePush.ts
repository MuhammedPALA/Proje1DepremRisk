import { useEffect, useState } from 'react';
import { Platform } from 'react-native';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import Constants from 'expo-constants';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

export function usePushNotifications() {
  const [expoPushToken, setExpoPushToken] = useState<string>('');
  const [statusMessage, setStatusMessage] = useState<string>('Bildirim durumu kontrol ediliyor...');

  async function requestPushToken(): Promise<string> {
    if (!Device.isDevice) {
      setStatusMessage('Push bildirimleri gerçek telefonda (Expo Go / iOS / Android) çalışır.');
      return '';
    }

    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('afet-uyarilari', {
        name: 'AfetRadar TR Acil Uyarılar',
        importance: Notifications.AndroidImportance.MAX,
        vibrationPattern: [0, 250, 250, 250],
        lightColor: '#B91C1C',
      });
    }

    const { status: existingStatus } = await Notifications.getPermissionsAsync();
    let finalStatus = existingStatus;
    if (existingStatus !== 'granted') {
      const { status } = await Notifications.requestPermissionsAsync();
      finalStatus = status;
    }
    if (finalStatus !== 'granted') {
      setStatusMessage('Bildirim izni verilmedi. Cihaz ayarlarından açabilirsiniz.');
      return '';
    }

    try {
      const projectId = Constants.expoConfig?.extra?.eas?.projectId;
      const tokenResp = await Notifications.getExpoPushTokenAsync(
        projectId ? { projectId } : undefined
      );
      setExpoPushToken(tokenResp.data);
      setStatusMessage('Anlık bildirim tokenı hazır.');
      return tokenResp.data;
    } catch (e) {
      setStatusMessage(`Token alınamadı: ${String(e)}`);
      return '';
    }
  }

  useEffect(() => {
    requestPushToken();
  }, []);

  return { expoPushToken, statusMessage, requestPushToken };
}
