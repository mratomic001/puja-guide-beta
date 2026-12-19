import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useMemo, useState } from 'react';
import { FlatList, StyleSheet, Text, TextInput, View } from 'react-native';

import { Card, ErrorView, LoadingView, text } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

export default function CollectionScreen() {
  const { work } = useLocalSearchParams<{ work: string }>();
  const name = String(work ?? '');
  const { api } = useSettings();
  const passages = useAsync(() => api.passages(name), [api, name]);
  const [query, setQuery] = useState('');

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const all = passages.data ?? [];
    if (!q) return all;
    return all.filter((p) => p.reference.toLowerCase().includes(q) || p.preview.toLowerCase().includes(q));
  }, [passages.data, query]);

  if (passages.loading && !passages.data) return <LoadingView label="Loading…" />;
  if (passages.error) return <ErrorView message={passages.error} onRetry={passages.reload} />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Stack.Screen options={{ title: name }} />
      <FlatList
        data={shown}
        keyExtractor={(p) => p.id}
        contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
        keyboardShouldPersistTaps="handled"
        initialNumToRender={20}
        ListHeaderComponent={
          <TextInput
            value={query}
            onChangeText={setQuery}
            placeholder={name === 'Bhagavad Gita' ? 'Search, or type a verse like 2.47' : 'Search'}
            placeholderTextColor={colors.muted}
            style={styles.search}
            autoCorrect={false}
            clearButtonMode="while-editing"
          />
        }
        ListEmptyComponent={<Text style={text.muted}>No matches.</Text>}
        renderItem={({ item }) => (
          <Card onPress={() => router.push({ pathname: '/passage/[id]', params: { id: item.id } })}>
            <Text style={text.label}>{item.reference}</Text>
            <Text style={[text.muted, { marginTop: 2 }]} numberOfLines={2}>{item.preview}</Text>
          </Card>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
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
});
