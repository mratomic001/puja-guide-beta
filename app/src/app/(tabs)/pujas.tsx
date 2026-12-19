import { router } from 'expo-router';
import { RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Card, ErrorView, LoadingView, text } from '@/components/ui';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

export default function PujasScreen() {
  const { api } = useSettings();
  const profile = useProfile();
  const pujas = useAsync(() => api.pujas(profile), [api, profile]);

  if (pujas.loading && !pujas.data) return <LoadingView label="Loading pujas…" />;
  if (pujas.error) return <ErrorView message={pujas.error} onRetry={pujas.reload} />;

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={pujas.loading} onRefresh={pujas.reload} tintColor={colors.primary} />}
    >
      <Text style={text.muted}>Guided step by step, for your tradition.</Text>
      <View style={{ height: space.md }} />
      {pujas.data && pujas.data.length === 0 ? (
        <Text style={text.body}>No pujas for your tradition yet. Check back soon.</Text>
      ) : null}
      {pujas.data?.map((p) => (
        <Card key={p.id} onPress={() => router.push(`/puja/${p.id}`)}>
          <Text style={text.label}>{p.name}</Text>
          {p.occasion ? <Text style={[text.muted, { marginTop: 2 }]}>{p.occasion}</Text> : null}
          <Text style={[text.muted, { marginTop: space.xs }]}>{p.version}</Text>
        </Card>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: space.lg, paddingBottom: space.xxl },
});
