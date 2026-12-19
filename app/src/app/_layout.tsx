import { TiroTelugu_400Regular, useFonts } from '@expo-google-fonts/tiro-telugu';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';

import { SettingsProvider } from '@/lib/settings';
import { colors } from '@/lib/theme';

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({ TiroTelugu_400Regular });
  if (!fontsLoaded && !fontError) return null; // keep the splash screen up for a moment

  return (
    <SettingsProvider>
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: colors.background },
          headerTintColor: colors.primary,
          headerTitleStyle: { color: colors.text },
          headerShadowVisible: false,
          contentStyle: { backgroundColor: colors.background },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="welcome" options={{ headerShown: false, animation: 'fade' }} />
        <Stack.Screen name="invite" options={{ headerShown: false }} />
        <Stack.Screen name="onboarding" options={{ title: 'Your tradition' }} />
        <Stack.Screen name="puja/[id]" options={{ title: '' }} />
        <Stack.Screen name="steps/[id]" options={{ title: 'Step by step' }} />
        <Stack.Screen name="stuck" options={{ presentation: 'modal', title: 'Help with this step' }} />
        <Stack.Screen name="feedback" options={{ presentation: 'modal', title: 'Feedback' }} />
        <Stack.Screen name="privacy" options={{ title: 'Privacy' }} />
        <Stack.Screen name="library/[work]" options={{ title: '' }} />
        <Stack.Screen name="passage/[id]" options={{ title: '' }} />
      </Stack>
    </SettingsProvider>
  );
}
