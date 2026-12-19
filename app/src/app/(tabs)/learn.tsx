import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Card, ErrorView, LoadingView, text } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors, font, fonts, radius, space } from '@/lib/theme';
import type { LibraryCollection } from '@/lib/types';
import { useAsync } from '@/lib/useAsync';

const open = (c: LibraryCollection) => router.push({ pathname: '/library/[work]', params: { work: c.work } });

export default function LearnScreen() {
  const { api } = useSettings();
  const library = useAsync(() => api.library(), [api]);
  const [width, setWidth] = useState(0);

  if (library.loading && !library.data) return <LoadingView label="Loading the library…" />;
  if (library.error) return <ErrorView message={library.error} onRetry={library.reload} />;

  const deities = (library.data ?? []).filter((c) => c.group === 'deity');
  const texts = (library.data ?? []).filter((c) => c.group !== 'deity');
  const tile = width ? Math.floor((width - space.md) / 2) : undefined;

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
      refreshControl={<RefreshControl refreshing={library.loading} onRefresh={library.reload} tintColor={colors.primary} />}
    >
      {library.data?.length === 0 ? <Text style={text.body}>Nothing here yet.</Text> : null}

      {deities.length ? (
        <>
          <Text style={styles.heading} accessibilityRole="header">Deities</Text>
          <Text style={[text.muted, { marginBottom: space.md }]}>
            Who they are, their stories in the epics and Puranas, their festivals, temples and prayers.
          </Text>
          <View style={styles.grid} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
            {deities.map((d) => (
              <Pressable
                key={d.work}
                onPress={() => open(d)}
                style={({ pressed }) => [styles.tile, tile ? { width: tile } : styles.tileFallback, pressed && { opacity: 0.75 }]}
                accessibilityRole="button"
                accessibilityLabel={`${d.work}. ${d.description}`}
              >
                {d.telugu_name ? (
                  <Text style={styles.telugu} numberOfLines={2}>
                    {d.telugu_name}
                  </Text>
                ) : null}
                <Text style={styles.name}>{d.work}</Text>
                <Text style={[text.muted, { marginTop: 2 }]} numberOfLines={3}>{d.description}</Text>
              </Pressable>
            ))}
          </View>
        </>
      ) : null}

      {texts.length ? (
        <>
          <Text style={[styles.heading, { marginTop: deities.length ? space.xl : 0 }]} accessibilityRole="header">
            Scriptures and stories
          </Text>
          <Text style={[text.muted, { marginBottom: space.md }]}>
            Read the Gita verse by verse, the epics, the Vedas and the stories behind our traditions.
          </Text>
          {texts.map((c) => (
            <Card key={c.work} onPress={() => open(c)}>
              <Text style={text.label}>{c.work}</Text>
              <Text style={[text.muted, { marginTop: 2 }]}>{c.count} {c.count === 1 ? 'entry' : 'entries'}</Text>
              {c.description ? <Text style={[text.body, { marginTop: space.sm }]}>{c.description}</Text> : null}
            </Card>
          ))}
        </>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  heading: { fontFamily: fonts.display, fontSize: 28, color: colors.text, marginBottom: 2 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.md },
  tile: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.md,
    minHeight: 124,
  },
  tileFallback: { width: '47%' },
  telugu: { fontFamily: fonts.display, fontSize: 21, lineHeight: 32, color: colors.primary },
  name: { fontSize: font.body, fontWeight: '700', color: colors.text },
});
