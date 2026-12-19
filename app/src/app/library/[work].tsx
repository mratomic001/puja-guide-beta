import Ionicons from '@expo/vector-icons/Ionicons';
import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useMemo, useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { Button, Card, ErrorView, LoadingView, text } from '@/components/ui';
import { askAbout, openCalendarOn } from '@/lib/ask';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, font, fonts, radius, space } from '@/lib/theme';
import type { CollectionDetail } from '@/lib/types';
import { useAsync } from '@/lib/useAsync';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
function dateText(iso: string) {
  const [y, m, d] = iso.split('-').map(Number);
  return `${DAYS[new Date(y, m - 1, d).getDay()]} ${d} ${MONTHS[m - 1]} ${y}`;
}

const openPassage = (id: string) => router.push({ pathname: '/passage/[id]', params: { id } });

export default function CollectionScreen() {
  const { work } = useLocalSearchParams<{ work: string }>();
  const name = String(work ?? '');
  const { api } = useSettings();
  const profile = useProfile();
  const page = useAsync(() => api.collection(name, profile), [api, name, profile]);
  const [query, setQuery] = useState('');

  const q = query.trim().toLowerCase();
  const passages = useMemo(() => {
    const all = page.data?.passages ?? [];
    return q ? all.filter((p) => p.reference.toLowerCase().includes(q) || p.preview.toLowerCase().includes(q)) : all;
  }, [page.data, q]);
  const related = useMemo(() => {
    const all = page.data?.related ?? [];
    return q ? all.filter((r) => `${r.work} ${r.reference}`.toLowerCase().includes(q)) : all;
  }, [page.data, q]);

  if (page.loading && !page.data) return <LoadingView label="Loading…" />;
  if (page.error || !page.data) return <ErrorView message={page.error ?? 'Not found'} onRetry={page.reload} />;

  const data = page.data;
  const deity = data.group === 'deity';
  const search = (
    <TextInput
      value={query}
      onChangeText={setQuery}
      placeholder={name === 'Bhagavad Gita' ? 'Search, or type a verse like 2.47' : `Search ${deity ? `about ${name}` : name}`}
      placeholderTextColor={colors.muted}
      style={styles.search}
      autoCorrect={false}
      clearButtonMode="while-editing"
      accessibilityLabel="Search this collection"
    />
  );

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Stack.Screen options={{ title: name }} />
      <FlatList
        data={passages}
        keyExtractor={(p) => p.id}
        contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
        keyboardShouldPersistTaps="handled"
        initialNumToRender={20}
        ListHeaderComponent={deity ? <DeityHeader data={data} search={search} /> : search}
        ListEmptyComponent={<Text style={[text.muted, { marginBottom: space.md }]}>No matches.</Text>}
        renderItem={({ item }) => (
          <Card onPress={() => openPassage(item.id)}>
            <Text style={text.label}>{item.reference}</Text>
            <Text style={[text.muted, { marginTop: 2 }]} numberOfLines={2}>{item.preview}</Text>
          </Card>
        )}
        ListFooterComponent={
          related.length ? (
            <View style={{ marginTop: space.lg }}>
              <Text style={styles.section}>Stories from the epics, Puranas and more</Text>
              <View style={styles.list}>
                {related.map((r, i) => (
                  <Pressable
                    key={r.id}
                    onPress={() => openPassage(r.id)}
                    style={({ pressed }) => [styles.row, i > 0 && styles.rowBorder, pressed && { opacity: 0.7 }]}
                    accessibilityRole="link"
                  >
                    <Ionicons name="book-outline" size={18} color={colors.primary} />
                    <View style={{ flex: 1 }}>
                      <Text style={text.muted}>{r.work}</Text>
                      <Text style={text.body}>{r.reference}</Text>
                    </View>
                    <Ionicons name="chevron-forward" size={18} color={colors.muted} />
                  </Pressable>
                ))}
              </View>
            </View>
          ) : undefined
        }
      />
    </View>
  );
}

function DeityHeader({ data, search }: { data: CollectionDetail; search: React.ReactElement }) {
  return (
    <View>
      {data.telugu_name ? <Text style={styles.telugu}>{data.telugu_name}</Text> : null}
      <Text style={styles.title}>{data.work}</Text>
      {data.also_known_as ? <Text style={text.muted}>Also called {data.also_known_as}</Text> : null}
      <Text style={[text.body, { marginTop: space.sm }]}>{data.description}</Text>

      <Button
        title={`Ask about ${data.work}`}
        onPress={() => askAbout(`Tell me about ${data.work}: who they are and their best-known stories.`)}
        style={{ marginTop: space.lg }}
      />

      {data.festivals.length ? (
        <>
          <Text style={styles.section}>Festivals</Text>
          <View style={styles.chips}>
            {data.festivals.map((f) => (
              <Pressable
                key={f.id}
                onPress={() => openCalendarOn(f.next_date)}
                style={({ pressed }) => [styles.chip, pressed && { opacity: 0.7 }]}
                accessibilityRole="button"
                accessibilityHint="Opens the festival calendar"
              >
                <Ionicons name="calendar-outline" size={16} color={colors.primary} />
                <View>
                  <Text style={styles.chipText}>{f.name}</Text>
                  <Text style={styles.chipDate}>{f.next_date ? dateText(f.next_date) : 'Date not in the calendar yet'}</Text>
                </View>
              </Pressable>
            ))}
          </View>
        </>
      ) : null}

      {data.pujas.length ? (
        <>
          <Text style={styles.section}>Pujas</Text>
          <View style={styles.list}>
            {data.pujas.map((p, i) => (
              <Pressable
                key={p.id}
                onPress={() => router.push(`/puja/${p.id}`)}
                style={({ pressed }) => [styles.row, i > 0 && styles.rowBorder, pressed && { opacity: 0.7 }]}
                accessibilityRole="button"
              >
                <Ionicons name="flame-outline" size={18} color={colors.primary} />
                <Text style={[text.body, { flex: 1 }]}>{p.name}</Text>
                <Ionicons name="chevron-forward" size={18} color={colors.muted} />
              </Pressable>
            ))}
          </View>
        </>
      ) : null}

      <Text style={styles.section}>About {data.work}</Text>
      {search}
    </View>
  );
}

const styles = StyleSheet.create({
  telugu: { fontFamily: fonts.display, fontSize: 40, lineHeight: 60, color: colors.primary },
  title: { fontFamily: fonts.display, fontSize: 28, color: colors.text, marginBottom: 2 },
  section: { fontSize: font.large, fontWeight: '700', color: colors.text, marginTop: space.xl, marginBottom: space.sm },
  search: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: radius.md,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    fontSize: font.body,
    color: colors.text,
    marginBottom: space.md,
  },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingVertical: space.sm,
    paddingHorizontal: space.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  chipText: { fontSize: font.small, fontWeight: '700', color: colors.text },
  chipDate: { fontSize: 12, color: colors.muted },
  list: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: space.md,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingVertical: space.md },
  rowBorder: { borderTopWidth: 1, borderTopColor: colors.border },
});
