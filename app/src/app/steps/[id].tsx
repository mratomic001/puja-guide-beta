import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useKeepAwake } from 'expo-keep-awake';
import { useEffect, useRef, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { Button, ErrorView, LoadingView, text } from '@/components/ui';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

export default function StepMode() {
  useKeepAwake(); // keep the screen on while the phone sits by the altar
  const { id } = useLocalSearchParams<{ id: string }>();
  const { api } = useSettings();
  const profile = useProfile();
  const session = useAsync(() => api.session(String(id), profile), [api, id, profile]);
  const [index, setIndex] = useState(0);
  const [finished, setFinished] = useState(false);
  const startLogged = useRef(false);

  // Beta metrics: count a puja as started once its steps load. Failures are ignored.
  useEffect(() => {
    if (session.data && !startLogged.current) {
      startLogged.current = true;
      api.event('puja_started', session.data.puja_id).catch(() => {});
    }
  }, [api, session.data]);

  function finish() {
    setFinished(true);
    if (session.data) api.event('puja_completed', session.data.puja_id).catch(() => {});
  }

  if (session.loading && !session.data) return <LoadingView label="Loading steps…" />;
  if (session.error || !session.data) return <ErrorView message={session.error ?? 'Not found'} onRetry={session.reload} />;

  const { steps, name, puja_id } = session.data;

  if (finished || steps.length === 0) {
    return (
      <View style={styles.done}>
        <Stack.Screen options={{ title: name }} />
        <Text style={styles.doneTitle}>Puja complete</Text>
        <Text style={[text.body, { textAlign: 'center', marginBottom: space.xl }]}>
          Share the prasadam with your family.
        </Text>
        <Button title="Back to pujas" onPress={() => router.dismissTo('/')} />
        <Button title="Go through it again" variant="ghost" onPress={() => { setIndex(0); setFinished(false); }} />
      </View>
    );
  }

  const step = steps[index];
  const isLast = index === steps.length - 1;
  const progress = (index + 1) / steps.length;

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Stack.Screen options={{ title: name }} />
      <View style={styles.progressTrack}>
        <View style={[styles.progressFill, { width: `${progress * 100}%` }]} />
      </View>

      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.counter}>
          Step {index + 1} of {steps.length}
          {step.duration_minutes ? `  ·  about ${step.duration_minutes} min` : ''}
        </Text>
        <Text style={styles.title}>{step.title}</Text>
        <Text style={styles.instruction}>{step.instruction}</Text>

        {step.mantra ? (
          <View style={styles.mantra}>
            <Text style={styles.mantraName}>{step.mantra.name}</Text>
            {step.mantra.verse ? <Text style={styles.verse}>{step.mantra.verse}</Text> : null}
            {step.mantra.meaning ? <Text style={styles.meaning}>{step.mantra.meaning}</Text> : null}
          </View>
        ) : null}

        {step.tips ? (
          <View style={styles.tip}>
            <Text style={styles.tipText}>Tip: {step.tips}</Text>
          </View>
        ) : null}

        <Button
          title="Stuck? Ask about this step"
          variant="ghost"
          onPress={() =>
            router.push({
              pathname: '/stuck',
              params: { pujaId: puja_id, stepOrder: String(step.order), stepTitle: step.title },
            })
          }
          style={{ marginTop: space.lg }}
        />
      </ScrollView>

      <View style={styles.nav}>
        <Button
          title="Back"
          variant="secondary"
          onPress={() => setIndex((i) => i - 1)}
          disabled={index === 0}
          style={{ flex: 1 }}
        />
        <Button
          title={isLast ? 'Finish' : 'Next'}
          onPress={() => (isLast ? finish() : setIndex((i) => i + 1))}
          style={{ flex: 2 }}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  progressTrack: { height: 4, backgroundColor: colors.border },
  progressFill: { height: 4, backgroundColor: colors.primary },
  content: { padding: space.xl, paddingBottom: space.xxl },
  counter: { fontSize: font.small, color: colors.muted, fontWeight: '600', marginBottom: space.sm },
  title: { fontSize: font.hero, fontWeight: '700', color: colors.text, marginBottom: space.md },
  instruction: { fontSize: 20, lineHeight: 30, color: colors.text },
  mantra: {
    marginTop: space.xl,
    padding: space.lg,
    borderRadius: radius.lg,
    backgroundColor: colors.primarySoft,
  },
  mantraName: { fontSize: font.small, fontWeight: '700', color: colors.primary, marginBottom: space.sm },
  verse: { fontSize: font.large, lineHeight: 28, color: colors.text, fontStyle: 'italic', marginBottom: space.sm },
  meaning: { fontSize: font.body, lineHeight: 23, color: colors.muted },
  tip: { marginTop: space.lg, padding: space.md, borderRadius: radius.md, backgroundColor: colors.warningSoft },
  tipText: { color: colors.warning, fontSize: font.body, lineHeight: 22 },
  nav: {
    flexDirection: 'row',
    gap: space.md,
    padding: space.lg,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: colors.surface,
  },
  done: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: space.xl, backgroundColor: colors.background },
  doneTitle: { fontSize: font.hero, fontWeight: '700', color: colors.text, marginBottom: space.sm },
});
