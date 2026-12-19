import { router, Stack, useLocalSearchParams } from 'expo-router';
import { Text, View } from 'react-native';

import { Button, ErrorView, LoadingView, Notice, Screen, SectionTitle, text } from '@/components/ui';
import { askAbout } from '@/lib/ask';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, fonts, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

export default function PassageScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { api } = useSettings();
  const profile = useProfile();
  const passage = useAsync(() => api.passage(String(id)), [api, id]);

  if (passage.loading && !passage.data) return <LoadingView label="Loading…" />;
  if (passage.error || !passage.data) return <ErrorView message={passage.error ?? 'Not found'} onRetry={passage.reload} />;

  const p = passage.data;
  // Show the verse in the script chosen in Profile; fall back to whichever the record has.
  const verse =
    profile.script === 'english'
      ? ''
      : profile.script === 'original'
        ? p.original_text || p.transliteration
        : p.transliteration || p.original_text;
  const go = (next: string | null) => next && router.replace({ pathname: '/passage/[id]', params: { id: next } });
  const question =
    p.work === 'Bhagavad Gita' && /^\d+\.\d+/.test(p.reference)
      ? `Explain Bhagavad Gita ${p.reference} in simple words.`
      : `Tell me more about "${p.reference}" from ${p.work}.`;

  return (
    <Screen>
      <Stack.Screen options={{ title: p.work }} />
      <Text style={text.title}>{p.reference}</Text>
      {p.is_draft ? <Notice tone="warning">Draft: not yet reviewed by a priest.</Notice> : null}

      {verse ? (
        <View style={{ marginTop: space.lg, padding: space.lg, backgroundColor: colors.primarySoft, borderRadius: 12 }}>
          <Text style={{ fontFamily: fonts.display, fontSize: 20, lineHeight: 36, color: colors.text }}>{verse}</Text>
        </View>
      ) : null}

      <SectionTitle>{verse ? 'Meaning' : 'Summary'}</SectionTitle>
      <Text style={text.body}>{p.meaning}</Text>

      {p.source_title ? (
        <Text style={[text.muted, { marginTop: space.lg }]}>
          Source: {p.source_title}{p.translator ? ` · ${p.translator}` : ''}
        </Text>
      ) : null}

      <Button title="Ask about this" variant="secondary" onPress={() => askAbout(question)} style={{ marginTop: space.xl }} />

      <View style={{ flexDirection: 'row', gap: space.md, marginTop: space.md }}>
        <Button title="Previous" variant="secondary" disabled={!p.previous_id} onPress={() => go(p.previous_id)} style={{ flex: 1 }} />
        <Button title="Next" disabled={!p.next_id} onPress={() => go(p.next_id)} style={{ flex: 1 }} />
      </View>
    </Screen>
  );
}
