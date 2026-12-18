import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type ScrollViewInstance,
} from 'react-native';

import { useProfile, useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';
import type { AskStatus, Citation } from '@/lib/types';

interface Message {
  id: number;
  role: 'user' | 'assistant';
  text: string;
  status?: AskStatus;
  citations?: Citation[];
  question?: string;
  reported?: boolean;
}

const SUGGESTIONS = [
  'What do I need for the daily puja?',
  'Where can I buy camphor?',
  'What does Gita 2.47 mean?',
];

/** "[S1]" markers from the backend become "[1]" to match the source list. */
function tidy(answer: string): string {
  return answer.replace(/\[S(\d+)\]/g, '[$1]');
}

export function AskChat({
  pujaId,
  stepOrder,
  intro,
}: {
  pujaId?: string;
  stepOrder?: number;
  intro?: string;
}) {
  const { api } = useSettings();
  const profile = useProfile();
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const nextId = useRef(1);
  const scroll = useRef<ScrollViewInstance>(null);

  const add = (message: Omit<Message, 'id'>) =>
    setMessages((current) => [...current, { ...message, id: nextId.current++ }]);

  async function send(question: string) {
    const q = question.trim();
    if (!q || sending) return;
    setDraft('');
    add({ role: 'user', text: q });
    setSending(true);
    try {
      const result = await api.ask({ question: q, profile, puja_id: pujaId, step_order: stepOrder });
      add({ role: 'assistant', text: tidy(result.answer), status: result.status, citations: result.citations, question: q });
    } catch (err) {
      add({ role: 'assistant', text: err instanceof Error ? err.message : String(err), status: 'declined' });
    } finally {
      setSending(false);
    }
  }

  async function report(message: Message) {
    try {
      await api.report({
        question: message.question ?? '',
        answer_text: message.text,
        citations: (message.citations ?? []).map((c) => `${c.record_kind}:${c.record_id}`),
        note: 'Reported from the app',
        profile,
      });
      setMessages((current) => current.map((m) => (m.id === message.id ? { ...m, reported: true } : m)));
    } catch {
      // keep the button so they can try again
    }
  }

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: colors.background }}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
    >
      <ScrollView
        ref={scroll}
        contentContainerStyle={styles.list}
        onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: true })}
        keyboardShouldPersistTaps="handled"
      >
        {messages.length === 0 ? (
          <View>
            <Text style={styles.introTitle}>Ask about pujas, festivals or scripture</Text>
            <Text style={styles.introText}>
              {intro ?? 'Answers come only from reviewed sources, and each one shows where it came from.'}
            </Text>
            {!pujaId &&
              SUGGESTIONS.map((s) => (
                <Pressable key={s} onPress={() => send(s)} style={styles.suggestion}>
                  <Text style={styles.suggestionText}>{s}</Text>
                </Pressable>
              ))}
          </View>
        ) : null}

        {messages.map((m) =>
          m.role === 'user' ? (
            <View key={m.id} style={[styles.bubble, styles.userBubble]}>
              <Text style={styles.userText}>{m.text}</Text>
            </View>
          ) : (
            <View
              key={m.id}
              style={[styles.bubble, styles.botBubble, m.status !== 'answered' && styles.botBubbleMuted]}
            >
              <Text style={styles.botText}>{m.text}</Text>
              {m.citations && m.citations.length > 0 ? (
                <View style={styles.sources}>
                  <Text style={styles.sourcesLabel}>Sources</Text>
                  {m.citations.map((c) => (
                    <Text key={c.number} style={styles.sourceText}>
                      [{c.number}] {c.title} · {c.source_title}
                    </Text>
                  ))}
                </View>
              ) : null}
              {m.status === 'answered' ? (
                m.reported ? (
                  <Text style={styles.reported}>Thanks, sent to our priests for review.</Text>
                ) : (
                  <Pressable onPress={() => report(m)} accessibilityRole="button">
                    <Text style={styles.reportLink}>Report a problem</Text>
                  </Pressable>
                )
              ) : null}
            </View>
          ),
        )}
        {sending ? <ActivityIndicator color={colors.primary} style={{ marginTop: space.md }} /> : null}
      </ScrollView>

      <View style={styles.inputRow}>
        <TextInput
          value={draft}
          onChangeText={setDraft}
          placeholder="Type your question"
          placeholderTextColor={colors.muted}
          style={styles.input}
          maxLength={1000}
          onSubmitEditing={() => send(draft)}
          returnKeyType="send"
        />
        <Pressable
          onPress={() => send(draft)}
          disabled={!draft.trim() || sending}
          style={[styles.send, (!draft.trim() || sending) && { opacity: 0.4 }]}
          accessibilityRole="button"
          accessibilityLabel="Send"
        >
          <Text style={styles.sendText}>Send</Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  list: { padding: space.lg, paddingBottom: space.xl },
  introTitle: { fontSize: font.large, fontWeight: '700', color: colors.text, marginBottom: space.xs },
  introText: { fontSize: font.small, color: colors.muted, lineHeight: 19, marginBottom: space.lg },
  suggestion: {
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: space.md,
    marginBottom: space.sm,
  },
  suggestionText: { color: colors.primary, fontSize: font.body },
  bubble: { borderRadius: radius.lg, padding: space.md, marginBottom: space.md, maxWidth: '88%' },
  userBubble: { backgroundColor: colors.primary, alignSelf: 'flex-end' },
  userText: { color: '#fff', fontSize: font.body, lineHeight: 22 },
  botBubble: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, alignSelf: 'flex-start' },
  botBubbleMuted: { backgroundColor: colors.warningSoft, borderColor: colors.warningSoft },
  botText: { color: colors.text, fontSize: font.body, lineHeight: 22 },
  sources: { marginTop: space.sm, paddingTop: space.sm, borderTopWidth: 1, borderTopColor: colors.border },
  sourcesLabel: { fontSize: 12, fontWeight: '700', color: colors.muted, marginBottom: 2 },
  sourceText: { fontSize: 12, color: colors.muted, lineHeight: 17 },
  reportLink: { marginTop: space.sm, fontSize: 13, color: colors.primary, fontWeight: '600' },
  reported: { marginTop: space.sm, fontSize: 13, color: colors.success },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: space.sm,
    padding: space.md,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: colors.surface,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 120,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    fontSize: font.body,
    color: colors.text,
    backgroundColor: colors.background,
  },
  send: {
    height: 44,
    paddingHorizontal: space.lg,
    borderRadius: radius.md,
    backgroundColor: colors.primary,
    justifyContent: 'center',
  },
  sendText: { color: '#fff', fontWeight: '600', fontSize: font.body },
});
