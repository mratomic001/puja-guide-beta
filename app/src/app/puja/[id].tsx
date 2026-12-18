import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { Button, Card, ErrorView, LoadingView, Notice, Screen, SectionTitle, text } from '@/components/ui';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

export default function PujaOverview() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { api } = useSettings();
  const profile = useProfile();
  const session = useAsync(() => api.session(String(id), profile), [api, id, profile]);
  const [have, setHave] = useState<Record<string, boolean>>({});

  if (session.loading && !session.data) return <LoadingView label="Loading puja…" />;
  if (session.error || !session.data) return <ErrorView message={session.error ?? 'Not found'} onRetry={session.reload} />;

  const s = session.data;
  const ready = s.samagri.filter((i) => have[i.id]).length;
  const minutes = s.steps.reduce((sum, step) => sum + (step.duration_minutes ?? 0), 0);

  return (
    <Screen>
      <Text style={text.title}>{s.name}</Text>
      <Text style={[text.muted, { marginTop: 2 }]}>
        {s.version} · {s.steps.length} steps{minutes ? ` · about ${minutes} min` : ''}
      </Text>

      {s.review_status !== 'live' ? (
        <Notice tone="warning">Sample content: not yet reviewed by a priest.</Notice>
      ) : null}

      <SectionTitle>Why we do this</SectionTitle>
      <Text style={text.body}>{s.meaning}</Text>

      <SectionTitle hint={`${ready} of ${s.samagri.length} ready. Tap an item when you have it.`}>
        What you'll need
      </SectionTitle>
      {s.samagri.map((item) => {
        const checked = !!have[item.id];
        return (
          <Pressable
            key={item.id}
            onPress={() => setHave((h) => ({ ...h, [item.id]: !h[item.id] }))}
            accessibilityRole="checkbox"
            accessibilityState={{ checked }}
          >
            <Card style={[styles.item, checked && styles.itemDone]}>
              <Ionicons
                name={checked ? 'checkbox' : 'square-outline'}
                size={24}
                color={checked ? colors.success : colors.muted}
                style={{ marginRight: space.md, marginTop: 1 }}
              />
              <View style={{ flex: 1 }}>
                <Text style={text.label}>
                  {item.name}
                  {item.telugu_name ? <Text style={text.muted}>  {item.telugu_name}</Text> : null}
                </Text>
                {item.quantity ? <Text style={text.muted}>Amount: {item.quantity}</Text> : null}
                {item.substitutes ? <Text style={text.muted}>Substitute: {item.substitutes}</Text> : null}
                {item.where_to_buy ? <Text style={text.muted}>Where to buy: {item.where_to_buy}</Text> : null}
                {item.safety_note ? (
                  <Text style={[text.muted, { color: colors.danger }]}>Safety: {item.safety_note}</Text>
                ) : null}
              </View>
            </Card>
          </Pressable>
        );
      })}

      <Button title="Start the puja" onPress={() => router.push(`/steps/${s.puja_id}`)} style={{ marginTop: space.lg }} />
      <Text style={[text.muted, { marginTop: space.md }]}>Source: {s.source}</Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  item: { flexDirection: 'row', alignItems: 'flex-start', marginBottom: space.sm },
  itemDone: { borderColor: colors.success, backgroundColor: colors.successSoft },
});
