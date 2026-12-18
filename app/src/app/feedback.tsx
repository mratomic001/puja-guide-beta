import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, TextInput } from 'react-native';

import { Button, Chip, ChipRow, Notice, Screen, SectionTitle, text } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';

const RATINGS = [
  { value: 1, label: '1 · Not useful' },
  { value: 2, label: '2' },
  { value: 3, label: '3' },
  { value: 4, label: '4' },
  { value: 5, label: '5 · Very useful' },
];

export default function FeedbackScreen() {
  const { api } = useSettings();
  const [rating, setRating] = useState<number | null>(null);
  const [message, setMessage] = useState('');
  const [state, setState] = useState<'idle' | 'sending' | 'done' | 'error'>('idle');

  async function send() {
    setState('sending');
    try {
      await api.feedback(rating, message.trim());
      setState('done');
    } catch {
      setState('error');
    }
  }

  if (state === 'done') {
    return (
      <Screen>
        <Notice tone="success">Thank you! Your feedback helps shape the app.</Notice>
        <Button title="Done" onPress={() => router.back()} style={{ marginTop: space.lg }} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Text style={text.title}>How is Puja Guide working for you?</Text>

      <SectionTitle>How useful has it been?</SectionTitle>
      <ChipRow>
        {RATINGS.map((r) => (
          <Chip key={r.value} label={r.label} selected={rating === r.value} onPress={() => setRating(r.value)} />
        ))}
      </ChipRow>

      <SectionTitle hint="What helped, what confused you, what's missing for your family.">Tell us more</SectionTitle>
      <TextInput
        value={message}
        onChangeText={setMessage}
        placeholder="Your thoughts"
        placeholderTextColor={colors.muted}
        multiline
        maxLength={2000}
        style={styles.input}
      />

      {state === 'error' ? <Notice tone="warning">That didn't send. Please try again.</Notice> : null}
      <Button
        title="Send feedback"
        onPress={send}
        loading={state === 'sending'}
        disabled={rating === null && !message.trim()}
        style={{ marginTop: space.lg }}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  input: {
    minHeight: 120,
    textAlignVertical: 'top',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    padding: space.md,
    fontSize: font.body,
    color: colors.text,
    backgroundColor: colors.surface,
  },
});
