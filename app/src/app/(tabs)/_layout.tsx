import Ionicons from '@expo/vector-icons/Ionicons';
import { Redirect } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';

import { ErrorView, LoadingView } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors } from '@/lib/theme';

export default function TabLayout() {
  const { ready, profile, configStatus, configError, inviteRequired, inviteCode, reloadConfig, seenWelcome } = useSettings();
  if (!ready) return <LoadingView label="Opening BhaktiAI…" />;
  if (!seenWelcome) return <Redirect href="/welcome" />;
  if (configStatus === 'loading') return <LoadingView label="Connecting… The server can take up to a minute to wake." />;
  if (configStatus === 'error') return <ErrorView message={configError ?? 'Unknown error'} onRetry={reloadConfig} />;
  if (inviteRequired && !inviteCode) return <Redirect href="/invite" />;
  if (!profile) return <Redirect href="/onboarding" />;

  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.muted,
        tabBarStyle: { backgroundColor: colors.surface, borderTopColor: colors.border },
        headerStyle: { backgroundColor: colors.background },
        headerTitleStyle: { color: colors.text },
        headerShadowVisible: false,
        sceneStyle: { backgroundColor: colors.background },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: 'Ask',
          headerShown: false,
          tabBarIcon: ({ color, size }) => <Ionicons name="chatbubble-ellipses-outline" size={size} color={color as string} />,
        }}
      />
      <Tabs.Screen
        name="pujas"
        options={{
          title: 'Pujas',
          tabBarIcon: ({ color, size }) => <Ionicons name="flame-outline" size={size} color={color as string} />,
        }}
      />
      <Tabs.Screen
        name="festivals"
        options={{
          title: 'Festivals',
          tabBarIcon: ({ color, size }) => <Ionicons name="calendar-outline" size={size} color={color as string} />,
        }}
      />
      <Tabs.Screen
        name="learn"
        options={{
          title: 'Learn',
          tabBarIcon: ({ color, size }) => <Ionicons name="book-outline" size={size} color={color as string} />,
        }}
      />
      <Tabs.Screen name="ask" options={{ href: null }} />
      <Tabs.Screen
        name="profile"
        options={{
          title: 'Profile',
          tabBarIcon: ({ color, size }) => <Ionicons name="person-circle-outline" size={size} color={color as string} />,
        }}
      />
    </Tabs>
  );
}
