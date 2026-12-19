import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Image,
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
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { openCalendarOn } from '@/lib/ask';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, font, fonts, radius, space } from '@/lib/theme';
import type { AskStatus, CalendarEntry, Citation } from '@/lib/types';
import {
  canUseCamera,
  chooseFiles,
  choosePhotos,
  MAX_UPLOADS,
  takePhoto,
  UploadProblem,
  type PendingUpload,
} from '@/lib/uploads';
import { useAsync } from '@/lib/useAsync';

interface Message {
  id: number;
  role: 'user' | 'assistant';
  text: string;
  uploads?: PendingUpload[];
  status?: AskStatus;
  citations?: Citation[];
  question?: string;
  reported?: boolean;
}

const SUGGESTIONS = [
  'How do I do a short daily puja?',
  'What do I need for Varalakshmi vratam?',
  'What does Gita 2.47 mean?',
  'Tell me the story of Prahlada',
];
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
  'November', 'December'];
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

/** "[S1]" becomes "[1]" to match the source list, and "[A1]" points at the person's own upload. */
function tidy(answer: string, uploads: PendingUpload[] = []): string {
  return answer
    .replace(/\[S(\d+)\]/g, '[$1]')
    .replace(/\[A(\d+)\]/g, (_, n: string) => {
      const u = uploads[Number(n) - 1];
      if (uploads.length > 1) return `[upload ${n}]`;
      return u?.kind === 'file' ? '[your file]' : '[your photo]';
    });
}

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

function whenText(dateIso: string): string {
  const [y, m, d] = dateIso.split('-').map(Number);
  const day = new Date(y, m - 1, d);
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const days = Math.round((day.getTime() - start.getTime()) / 86_400_000);
  const label = `${DAYS[day.getDay()]}, ${d} ${MONTHS[m - 1]}`;
  if (days === 0) return `Today, ${label}`;
  if (days === 1) return `Tomorrow, ${label}`;
  return `${label}, in ${days} days`;
}

function NextFestival() {
  const { api } = useSettings();
  const profile = useProfile();
  const today = new Date();
  const start = iso(today);
  const end = iso(new Date(today.getFullYear(), today.getMonth(), today.getDate() + 120));
  const days = useAsync(() => api.calendar(profile, start, end), [api, profile, start]);
  const next: CalendarEntry | undefined = (days.data ?? []).find((d) => (d.end_date ?? d.date) >= start);
  if (!next) return null;
  return (
    <Pressable
      onPress={() => openCalendarOn(next.date >= start ? next.date : start)}
      style={({ pressed }) => [styles.festival, pressed && { opacity: 0.85 }]}
      accessibilityRole="button"
      accessibilityHint="Opens the festival calendar"
    >
      <Ionicons name="calendar-outline" size={22} color={colors.primary} />
      <View style={{ flex: 1 }}>
        <Text style={styles.festivalKicker}>Next festival</Text>
        <Text style={styles.festivalName}>{next.label ?? next.name}</Text>
        <Text style={styles.festivalWhen}>{whenText(next.date)}</Text>
      </View>
      <Ionicons name="chevron-forward" size={20} color={colors.muted} />
    </Pressable>
  );
}

export function AskChat({
  pujaId,
  stepOrder,
  intro,
  home,
}: {
  pujaId?: string;
  stepOrder?: number;
  intro?: string;
  home?: boolean;
}) {
  const { api } = useSettings();
  const profile = useProfile();
  const insets = useSafeAreaInsets();
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [uploads, setUploads] = useState<PendingUpload[]>([]);
  const [menuOpen, setMenuOpen] = useState(false);
  const [busyPicking, setBusyPicking] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const nextId = useRef(1);
  const scroll = useRef<ScrollViewInstance>(null);
  const room = MAX_UPLOADS - uploads.length;
  const canSend = (draft.trim().length > 0 || uploads.length > 0) && !sending && !busyPicking;

  const add = (message: Omit<Message, 'id'>) =>
    setMessages((current) => [...current, { ...message, id: nextId.current++ }]);

  async function pick(source: 'camera' | 'photos' | 'files') {
    setMenuOpen(false);
    setNotice(null);
    if (room <= 0) {
      setNotice(`You can attach up to ${MAX_UPLOADS} photos or files at a time.`);
      return;
    }
    setBusyPicking(true);
    try {
      const picked =
        source === 'camera' ? await takePhoto() : source === 'photos' ? await choosePhotos(room) : await chooseFiles(room);
      setUploads((current) => [...current, ...picked].slice(0, MAX_UPLOADS));
    } catch (err) {
      setNotice(err instanceof UploadProblem ? err.message : "That didn't work. Please try again.");
    } finally {
      setBusyPicking(false);
    }
  }

  async function send(question: string) {
    const typed = question.trim();
    if ((!typed && uploads.length === 0) || sending) return;
    const q = typed || (uploads.length > 1 ? 'What can you tell me about these?' : 'What can you tell me about this?');
    const sent = uploads;
    setDraft('');
    setUploads([]);
    setMenuOpen(false);
    setNotice(null);
    add({ role: 'user', text: typed, uploads: sent });
    setSending(true);
    try {
      const result = await api.ask({
        question: q,
        profile,
        puja_id: pujaId,
        step_order: stepOrder,
        attachments: sent.length ? sent.map(({ name, media_type, data }) => ({ name, media_type, data })) : undefined,
      });
      add({
        role: 'assistant',
        text: tidy(result.answer, sent),
        status: result.status,
        citations: result.citations,
        question: q,
        uploads: sent,
      });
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

  // Other screens open Ask with ?q=...&t=... to ask a question straight away (see lib/ask.ts).
  const params = useLocalSearchParams<{ q?: string; t?: string }>();
  const handled = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (!home || !params.q || !params.t || handled.current === params.t || sending) return;
    handled.current = params.t;
    send(params.q);
    router.setParams({ q: undefined, t: undefined });
  }, [home, params.q, params.t]);

  const placeholder = useMemo(
    () => (uploads.length ? 'Ask about it, or just send' : 'Ask a question'),
    [uploads.length],
  );

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: colors.background }}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={Platform.OS === 'ios' && !home ? 90 : 0}
    >
      <ScrollView
        ref={scroll}
        contentContainerStyle={[styles.list, home && { paddingTop: insets.top + space.lg }]}
        onContentSizeChange={() => messages.length && scroll.current?.scrollToEnd({ animated: true })}
        keyboardShouldPersistTaps="handled"
      >
        {messages.length === 0 ? (
          home ? (
            <View>
              <Text style={styles.namaskaram} accessibilityLanguage="te">నమస్కారం</Text>
              <Text style={styles.headline} accessibilityRole="header">What would you like to know?</Text>
              <Text style={styles.lede}>
                Ask about a puja, a festival, a verse or a story. You can attach a photo or a file too.
              </Text>
              <NextFestival />
              <Text style={styles.tryLabel}>Try asking</Text>
              {SUGGESTIONS.map((s) => (
                <Pressable key={s} onPress={() => send(s)} style={({ pressed }) => [styles.suggestion, pressed && styles.pressed]}>
                  <Text style={styles.suggestionText}>{s}</Text>
                </Pressable>
              ))}
              <Pressable
                onPress={() => setMenuOpen(true)}
                style={({ pressed }) => [styles.suggestion, styles.photoSuggestion, pressed && styles.pressed]}
              >
                <Ionicons name="camera-outline" size={20} color={colors.primary} />
                <Text style={styles.suggestionText}>Show me a photo of a puja item or a page, and I'll explain it</Text>
              </Pressable>
            </View>
          ) : (
            <View>
              <Text style={styles.introTitle}>Ask about this step</Text>
              <Text style={styles.introText}>{intro ?? 'Answers come from reviewed sources, and each one shows where it came from.'}</Text>
            </View>
          )
        ) : (
          <Pressable
            onPress={() => setMessages([])}
            style={styles.newChat}
            accessibilityRole="button"
            accessibilityLabel="Start a new chat"
          >
            <Ionicons name="add-circle-outline" size={18} color={colors.primary} />
            <Text style={styles.newChatText}>New chat</Text>
          </Pressable>
        )}

        {messages.map((m) =>
          m.role === 'user' ? (
            <View key={m.id} style={[styles.bubble, styles.userBubble]}>
              {m.uploads?.length ? <UploadStrip uploads={m.uploads} light /> : null}
              {m.text ? <Text style={styles.userText}>{m.text}</Text> : null}
            </View>
          ) : (
            <View key={m.id} style={[styles.bubble, styles.botBubble, m.status !== 'answered' && styles.botBubbleMuted]}>
              <Text style={styles.botText}>{m.text}</Text>
              {m.citations && m.citations.length > 0 ? (
                <View style={styles.sources}>
                  <Text style={styles.sourcesLabel}>Where this comes from</Text>
                  {m.citations.map((c) =>
                    c.record_kind === 'attachment' ? (
                      <Text key={`a${c.number}`} style={styles.sourceText}>
                        {c.source_title}: {c.title}
                      </Text>
                    ) : (
                      <Text key={`s${c.number}`} style={styles.sourceText}>
                        [{c.number}] {c.title}, from {c.source_title}
                      </Text>
                    ),
                  )}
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
        {sending ? (
          <View style={styles.thinking}>
            <ActivityIndicator color={colors.primary} />
            <Text style={styles.thinkingText}>Looking through the scriptures…</Text>
          </View>
        ) : null}
      </ScrollView>

      <View style={styles.composer}>
        {uploads.length ? (
          <UploadStrip uploads={uploads} onRemove={(id) => setUploads((u) => u.filter((x) => x.id !== id))} />
        ) : null}
        {menuOpen ? (
          <View style={styles.menu}>
            {canUseCamera ? <MenuButton icon="camera-outline" label="Camera" onPress={() => pick('camera')} /> : null}
            <MenuButton icon="images-outline" label="Photos" onPress={() => pick('photos')} />
            <MenuButton icon="document-text-outline" label="PDF or text file" onPress={() => pick('files')} />
          </View>
        ) : null}
        {notice ? <Text style={styles.notice}>{notice}</Text> : null}
        <View style={styles.inputRow}>
          <Pressable
            onPress={() => setMenuOpen((o) => !o)}
            style={({ pressed }) => [styles.roundButton, styles.attachButton, pressed && styles.pressed]}
            accessibilityRole="button"
            accessibilityLabel={menuOpen ? 'Close attach options' : 'Attach a photo or file'}
          >
            {busyPicking ? (
              <ActivityIndicator color={colors.primary} />
            ) : (
              <Ionicons name={menuOpen ? 'close' : 'add'} size={24} color={colors.primary} />
            )}
          </Pressable>
          <TextInput
            value={draft}
            onChangeText={setDraft}
            placeholder={placeholder}
            placeholderTextColor={colors.muted}
            style={styles.input}
            maxLength={1000}
            multiline
            accessibilityLabel="Your question"
            onKeyPress={(e) => {
              const ev = e.nativeEvent as { key: string; shiftKey?: boolean };
              if (Platform.OS === 'web' && ev.key === 'Enter' && !ev.shiftKey) {
                (e as unknown as { preventDefault?: () => void }).preventDefault?.();
                send(draft);
              }
            }}
          />
          <Pressable
            onPress={() => send(draft)}
            disabled={!canSend}
            style={[styles.roundButton, styles.sendButton, !canSend && { opacity: 0.35 }]}
            accessibilityRole="button"
            accessibilityLabel="Send"
          >
            <Ionicons name="arrow-up" size={22} color="#fff" />
          </Pressable>
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}

function MenuButton({ icon, label, onPress }: { icon: keyof typeof Ionicons.glyphMap; label: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [styles.menuButton, pressed && styles.pressed]} accessibilityRole="button">
      <Ionicons name={icon} size={20} color={colors.primary} />
      <Text style={styles.menuText}>{label}</Text>
    </Pressable>
  );
}

function UploadStrip({ uploads, onRemove, light }: { uploads: PendingUpload[]; onRemove?: (id: string) => void; light?: boolean }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.strip}>
      {uploads.map((u) => (
        <View key={u.id} style={styles.thumbWrap}>
          {u.kind === 'photo' ? (
            <Image
              source={{ uri: u.previewUri ?? `data:${u.media_type};base64,${u.data}` }}
              style={styles.thumb}
              accessibilityLabel={u.name}
            />
          ) : (
            <View style={[styles.thumb, styles.fileThumb, light && { backgroundColor: 'rgba(255,255,255,0.18)' }]}>
              <Ionicons name="document-text-outline" size={22} color={light ? '#fff' : colors.primary} />
              <Text numberOfLines={2} style={[styles.fileName, light && { color: '#fff' }]}>{u.name}</Text>
            </View>
          )}
          {onRemove ? (
            <Pressable
              onPress={() => onRemove(u.id)}
              style={styles.remove}
              accessibilityRole="button"
              accessibilityLabel={`Remove ${u.name}`}
              hitSlop={8}
            >
              <Ionicons name="close" size={14} color="#fff" />
            </Pressable>
          ) : null}
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  list: { padding: space.lg, paddingBottom: space.xl },
  pressed: { backgroundColor: colors.primarySoft },
  namaskaram: { fontFamily: fonts.display, fontSize: 34, lineHeight: 52, color: colors.primary },
  headline: { fontFamily: fonts.display, fontSize: 26, lineHeight: 34, color: colors.text },
  lede: { fontSize: font.body, lineHeight: 23, color: colors.muted, marginTop: space.xs, marginBottom: space.lg },
  festival: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderLeftWidth: 4,
    borderLeftColor: colors.primary,
    paddingVertical: space.md,
    paddingHorizontal: space.lg,
    marginBottom: space.xl,
  },
  festivalKicker: { fontSize: font.small, color: colors.muted },
  festivalName: { fontSize: font.large, fontWeight: '700', color: colors.text, marginTop: 1 },
  festivalWhen: { fontSize: font.small, color: colors.primary, marginTop: 2, fontWeight: '600' },
  tryLabel: { fontSize: font.small, fontWeight: '600', color: colors.muted, marginBottom: space.sm },
  suggestion: {
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    paddingVertical: space.md,
    paddingHorizontal: space.lg,
    marginBottom: space.sm,
  },
  photoSuggestion: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderStyle: 'dashed' },
  suggestionText: { color: colors.primary, fontSize: font.body, lineHeight: 22, flexShrink: 1 },
  introTitle: { fontSize: font.large, fontWeight: '700', color: colors.text, marginBottom: space.xs },
  introText: { fontSize: font.small, color: colors.muted, lineHeight: 19, marginBottom: space.lg },
  newChat: { flexDirection: 'row', alignItems: 'center', gap: 4, alignSelf: 'flex-end', marginBottom: space.md, padding: space.xs },
  newChatText: { color: colors.primary, fontWeight: '600', fontSize: font.small },
  bubble: { borderRadius: radius.lg, padding: space.md, marginBottom: space.md, maxWidth: '88%' },
  userBubble: { backgroundColor: colors.primary, alignSelf: 'flex-end', gap: space.sm },
  userText: { color: '#fff', fontSize: font.body, lineHeight: 22 },
  botBubble: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, alignSelf: 'flex-start' },
  botBubbleMuted: { backgroundColor: colors.warningSoft, borderColor: colors.warningSoft },
  botText: { color: colors.text, fontSize: font.body, lineHeight: 24 },
  sources: { marginTop: space.sm, paddingTop: space.sm, borderTopWidth: 1, borderTopColor: colors.border },
  sourcesLabel: { fontSize: 12, fontWeight: '700', color: colors.muted, marginBottom: 2 },
  sourceText: { fontSize: 12, color: colors.muted, lineHeight: 17 },
  reportLink: { marginTop: space.sm, fontSize: 13, color: colors.primary, fontWeight: '600' },
  reported: { marginTop: space.sm, fontSize: 13, color: colors.success },
  thinking: { flexDirection: 'row', alignItems: 'center', gap: space.sm, marginTop: space.xs },
  thinkingText: { color: colors.muted, fontSize: font.small },
  composer: { borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface, paddingTop: space.sm },
  menu: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, paddingHorizontal: space.md, paddingBottom: space.sm },
  menuButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.pill,
    paddingVertical: space.sm,
    paddingHorizontal: space.md,
    backgroundColor: colors.background,
  },
  menuText: { color: colors.text, fontSize: font.small, fontWeight: '600' },
  notice: { color: colors.warning, fontSize: font.small, paddingHorizontal: space.md, paddingBottom: space.sm },
  inputRow: { flexDirection: 'row', alignItems: 'flex-end', gap: space.sm, paddingHorizontal: space.md, paddingBottom: space.md },
  roundButton: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  attachButton: { borderWidth: 1, borderColor: colors.border, backgroundColor: colors.background },
  sendButton: { backgroundColor: colors.primary },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 120,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 22,
    paddingHorizontal: space.lg,
    paddingTop: 11,
    paddingBottom: 11,
    fontSize: font.body,
    color: colors.text,
    backgroundColor: colors.background,
  },
  strip: { gap: space.sm, paddingHorizontal: space.md, paddingBottom: space.sm },
  thumbWrap: { position: 'relative' },
  thumb: { width: 64, height: 64, borderRadius: radius.sm, backgroundColor: colors.border },
  fileThumb: { alignItems: 'center', justifyContent: 'center', padding: 4, backgroundColor: colors.primarySoft },
  fileName: { fontSize: 9, color: colors.text, textAlign: 'center', marginTop: 2 },
  remove: {
    position: 'absolute',
    top: -6,
    right: -6,
    width: 22,
    height: 22,
    borderRadius: 11,
    backgroundColor: colors.text,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
