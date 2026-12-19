import { router } from 'expo-router';
import { RefreshControl, ScrollView, Text } from 'react-native';

import { Card, ErrorView, LoadingView, text } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

export default function LearnScreen() {
  const { api } = useSettings();
  const library = useAsync(() => api.library(), [api]);

  if (library.loading && !library.data) return <LoadingView label="Loading the library…" />;
  if (library.error) return <ErrorView message={library.error} onRetry={library.reload} />;

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
      refreshControl={<RefreshControl refreshing={library.loading} onRefresh={library.reload} tintColor={colors.primary} />}
    >
      <Text style={[text.muted, { marginBottom: space.md }]}>
        Read the Gita verse by verse, the epics, the Vedas and the stories behind our traditions.
      </Text>
      {library.data?.length === 0 ? <Text style={text.body}>Nothing here yet.</Text> : null}
      {library.data?.map((c) => (
        <Card key={c.work} onPress={() => router.push({ pathname: '/library/[work]', params: { work: c.work } })}>
          <Text style={text.label}>{c.work}</Text>
          <Text style={[text.muted, { marginTop: 2 }]}>{c.count} {c.count === 1 ? 'entry' : 'entries'}</Text>
          {c.description ? <Text style={[text.body, { marginTop: space.sm }]}>{c.description}</Text> : null}
        </Card>
      ))}
    </ScrollView>
  );
}
