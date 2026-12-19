import Ionicons from '@expo/vector-icons/Ionicons';
import { router } from 'expo-router';
import { useEffect, useMemo, useRef, useState, type ReactElement } from 'react';
import {
  AccessibilityInfo,
  Animated,
  PanResponder,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  type ScrollViewInstance,
} from 'react-native';

import { ErrorView, LoadingView, text } from '@/components/ui';
import { askAbout } from '@/lib/ask';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, font, fonts, radius, space } from '@/lib/theme';
import type { CalendarEntry } from '@/lib/types';
import { useAsync } from '@/lib/useAsync';

const MONTHS_AHEAD = 13;
const WEEKDAYS = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
  'October', 'November', 'December'];
const DAY_NAMES = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

// Dates arrive as YYYY-MM-DD and are handled as plain calendar days, never as UTC times,
// so a festival never shifts by a day in the US.
const pad = (n: number) => String(n).padStart(2, '0');
const key = (y: number, m: number, d: number) => `${y}-${pad(m + 1)}-${pad(d)}`;
function parts(iso: string) {
  const [y, m, d] = iso.split('-').map(Number);
  return { y, m: m - 1, d };
}
function addDays(iso: string, n: number) {
  const { y, m, d } = parts(iso);
  const t = new Date(y, m, d + n);
  return key(t.getFullYear(), t.getMonth(), t.getDate());
}
function daysBetween(a: string, b: string) {
  const pa = parts(a);
  const pb = parts(b);
  return Math.round((Date.UTC(pb.y, pb.m, pb.d) - Date.UTC(pa.y, pa.m, pa.d)) / 86400000);
}
function longDate(iso: string, thisYear: number) {
  const { y, m, d } = parts(iso);
  const day = DAY_NAMES[new Date(y, m, d).getDay()];
  return `${day}, ${d} ${MONTH_NAMES[m]}${y !== thisYear ? ` ${y}` : ''}`;
}
function shortDate(iso: string) {
  const { y, m, d } = parts(iso);
  return `${DAY_NAMES[new Date(y, m, d).getDay()].slice(0, 3)} ${d} ${MONTH_NAMES[m].slice(0, 3)}`;
}
function relative(n: number) {
  if (n === 0) return 'Today';
  if (n === 1) return 'Tomorrow';
  if (n === -1) return 'Yesterday';
  return n > 0 ? `In ${n} days` : `${-n} days ago`;
}
const title = (e: CalendarEntry) => e.label ?? e.name;

interface Props {
  header?: ReactElement;
  /** Open on this day (YYYY-MM-DD), for links from elsewhere in the app. */
  initialDate?: string;
}

export function FestivalCalendar({ header, initialDate }: Props) {
  const { api } = useSettings();
  const profile = useProfile();
  const now = new Date();
  const todayKey = key(now.getFullYear(), now.getMonth(), now.getDate());
  const start = { y: now.getFullYear(), m: now.getMonth() };
  const startIso = key(start.y, start.m, 1);
  const last = new Date(start.y, start.m + MONTHS_AHEAD, 0);
  const endIso = key(last.getFullYear(), last.getMonth(), last.getDate());

  const days = useAsync(() => api.calendar(profile, startIso, endIso), [api, profile, startIso, endIso]);
  const pujas = useAsync(() => api.pujas(profile), [api, profile]);
  const pujaName = useMemo(() => new Map((pujas.data ?? []).map((p) => [p.id, p.name])), [pujas.data]);

  const months = useMemo(
    () =>
      Array.from({ length: MONTHS_AHEAD }, (_, i) => {
        const t = new Date(start.y, start.m + i, 1);
        return { year: t.getFullYear(), month: t.getMonth() };
      }),
    [startIso],
  );
  const indexOf = (iso: string) => {
    const { y, m } = parts(iso);
    return (y - start.y) * 12 + (m - start.m);
  };

  // Every day a festival covers (multi-day ones included), and the entries on it.
  const byDay = useMemo(() => {
    const map = new Map<string, CalendarEntry[]>();
    for (const e of days.data ?? []) {
      const end = e.end_date ?? e.date;
      for (let d = e.date, guard = 0; d <= end && guard < 40; d = addDays(d, 1), guard++) {
        map.set(d, [...(map.get(d) ?? []), e]);
      }
    }
    return map;
  }, [days.data]);

  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState(todayKey);

  useEffect(() => {
    if (!initialDate) return;
    const i = indexOf(initialDate);
    if (i >= 0 && i < MONTHS_AHEAD) {
      setIndex(i);
      setSelected(initialDate);
    }
  }, [initialDate]);

  // A short slide when the month changes, in the direction of travel.
  const slide = useRef(new Animated.Value(0)).current;
  const fade = useRef(new Animated.Value(1)).current;
  const reduceMotion = useRef(false);
  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then((on) => (reduceMotion.current = on)).catch(() => {});
  }, []);

  const indexRef = useRef(index);
  indexRef.current = index;
  function goTo(next: number, select?: string) {
    if (next < 0 || next >= MONTHS_AHEAD) return;
    const dir = Math.sign(next - indexRef.current);
    setIndex(next);
    if (select) setSelected(select);
    if (dir && !reduceMotion.current) {
      const native = Platform.OS !== 'web';
      slide.setValue(dir * 36);
      fade.setValue(0.3);
      Animated.parallel([
        Animated.spring(slide, { toValue: 0, useNativeDriver: native, speed: 22, bounciness: 4 }),
        Animated.timing(fade, { toValue: 1, duration: 180, useNativeDriver: native }),
      ]).start();
    }
  }
  const goRef = useRef(goTo);
  goRef.current = goTo;

  const swipe = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 14 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5,
        onPanResponderRelease: (_, g) => {
          if (g.dx < -40) goRef.current(indexRef.current + 1);
          else if (g.dx > 40) goRef.current(indexRef.current - 1);
        },
      }),
    [],
  );

  // Keep the selected month's chip in view.
  const strip = useRef<ScrollViewInstance>(null);
  const chipX = useRef<number[]>([]);
  useEffect(() => {
    const x = chipX.current[index];
    if (x !== undefined) strip.current?.scrollTo({ x: Math.max(0, x - 24), animated: true });
  }, [index]);

  if (days.loading && !days.data) return <LoadingView label="Loading the calendar…" />;
  if (days.error) return <ErrorView message={days.error} onRetry={days.reload} />;

  const { year, month } = months[index];
  const monthKey = `${year}-${pad(month + 1)}`;
  const firstDay = new Date(year, month, 1).getDay();
  const count = new Date(year, month + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(firstDay).fill(null), ...Array.from({ length: count }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);

  const monthEntries = (days.data ?? []).filter((e) => e.date.slice(0, 7) <= monthKey && (e.end_date ?? e.date).slice(0, 7) >= monthKey);
  const onDay = byDay.get(selected) ?? [];
  const next = (days.data ?? []).find((e) => e.date > selected);
  const hasMonthFestivals = (i: number) => {
    const mk = `${months[i].year}-${pad(months[i].month + 1)}`;
    return (days.data ?? []).some((e) => e.date.slice(0, 7) <= mk && (e.end_date ?? e.date).slice(0, 7) >= mk);
  };

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
    >
      {header}

      <View style={styles.navRow}>
        <Pressable
          onPress={() => goTo(index - 1)}
          disabled={index === 0}
          style={({ pressed }) => [styles.navButton, index === 0 && { opacity: 0.3 }, pressed && styles.pressed]}
          accessibilityRole="button"
          accessibilityLabel="Previous month"
          hitSlop={8}
        >
          <Ionicons name="chevron-back" size={22} color={colors.text} />
        </Pressable>
        <Text style={styles.monthTitle} accessibilityRole="header">
          {MONTH_NAMES[month]} {year}
        </Text>
        <Pressable
          onPress={() => goTo(index + 1)}
          disabled={index === MONTHS_AHEAD - 1}
          style={({ pressed }) => [styles.navButton, index === MONTHS_AHEAD - 1 && { opacity: 0.3 }, pressed && styles.pressed]}
          accessibilityRole="button"
          accessibilityLabel="Next month"
          hitSlop={8}
        >
          <Ionicons name="chevron-forward" size={22} color={colors.text} />
        </Pressable>
        <View style={{ flex: 1 }} />
        {selected !== todayKey ? (
          <Pressable onPress={() => goTo(0, todayKey)} style={({ pressed }) => [styles.todayButton, pressed && styles.pressed]}>
            <Text style={styles.todayButtonText}>Today</Text>
          </Pressable>
        ) : null}
      </View>

      <ScrollView ref={strip} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.strip}>
        {months.map((mo, i) => {
          const active = i === index;
          const label = mo.month === 0 || i === 0 ? `${MONTH_NAMES[mo.month].slice(0, 3)} ${mo.year}` : MONTH_NAMES[mo.month].slice(0, 3);
          return (
            <Pressable
              key={i}
              onLayout={(ev) => (chipX.current[i] = ev.nativeEvent.layout.x)}
              onPress={() => goTo(i)}
              style={({ pressed }) => [styles.monthChip, active && styles.monthChipActive, pressed && styles.pressed]}
              accessibilityRole="button"
              accessibilityState={{ selected: active }}
              accessibilityLabel={`${MONTH_NAMES[mo.month]} ${mo.year}`}
            >
              <Text style={[styles.monthChipText, active && styles.monthChipTextActive]}>{label}</Text>
              {hasMonthFestivals(i) ? <View style={[styles.chipDot, active && { backgroundColor: '#fff' }]} /> : null}
            </Pressable>
          );
        })}
      </ScrollView>

      <Animated.View style={[styles.card, { opacity: fade, transform: [{ translateX: slide }] }]} {...swipe.panHandlers}>
        <View style={styles.row}>
          {WEEKDAYS.map((w, i) => (
            <Text key={i} style={styles.weekday}>{w}</Text>
          ))}
        </View>
        {Array.from({ length: cells.length / 7 }, (_, r) => (
          <View key={r} style={styles.row}>
            {cells.slice(r * 7, r * 7 + 7).map((d, i) => {
              if (!d) return <View key={i} style={styles.cell} />;
              const k = key(year, month, d);
              const here = byDay.get(k) ?? [];
              const isFestival = here.some((e) => e.date === k || !e.end_date);
              const isRange = !isFestival && here.length > 0;
              const isSelected = selected === k;
              const isToday = k === todayKey;
              return (
                <Pressable
                  key={i}
                  style={styles.cell}
                  onPress={() => setSelected(k)}
                  accessibilityRole="button"
                  accessibilityState={{ selected: isSelected }}
                  accessibilityLabel={`${d} ${MONTH_NAMES[month]}${isToday ? ', today' : ''}${here.length ? `, ${here.map(title).join(', ')}` : ''}`}
                >
                  <View
                    style={[
                      styles.day,
                      isRange && styles.dayRange,
                      isFestival && styles.dayFestival,
                      isSelected && styles.daySelected,
                    ]}
                  >
                    <Text style={[styles.dayText, isFestival && styles.dayTextFestival, isToday && { fontWeight: '800' }]}>{d}</Text>
                    {isToday ? <View style={[styles.todayDot, isFestival && { backgroundColor: '#fff' }]} /> : null}
                  </View>
                </Pressable>
              );
            })}
          </View>
        ))}
        <View style={styles.legend}>
          <Legend swatch={styles.dayFestival} label="Festival" />
          <Legend swatch={styles.dayRange} label="Festival period" />
          <Legend dot label="Today" />
        </View>
      </Animated.View>

      <View style={styles.card}>
        <Text style={styles.dayTitle}>{longDate(selected, now.getFullYear())}</Text>
        <Text style={text.muted}>{relative(daysBetween(todayKey, selected))}</Text>

        {onDay.length === 0 ? (
          <View style={{ marginTop: space.md }}>
            <Text style={text.body}>No festival on this day.</Text>
            {next ? (
              <Pressable
                onPress={() => goTo(indexOf(next.date), next.date)}
                style={({ pressed }) => [styles.nextRow, pressed && styles.pressed]}
                accessibilityRole="button"
              >
                <View style={{ flex: 1 }}>
                  <Text style={text.muted}>Next festival</Text>
                  <Text style={text.label}>{title(next)}</Text>
                  <Text style={text.muted}>
                    {shortDate(next.date)}, {relative(daysBetween(todayKey, next.date)).toLowerCase()}
                  </Text>
                </View>
                <Ionicons name="chevron-forward" size={20} color={colors.muted} />
              </Pressable>
            ) : (
              <Text style={[text.muted, { marginTop: space.sm }]}>No more festivals in the calendar yet.</Text>
            )}
          </View>
        ) : (
          onDay.map((e) => <FestivalDay key={`${e.festival_id}-${e.date}-${e.label ?? ''}`} entry={e} pujaName={pujaName} />)
        )}
      </View>

      <Text style={styles.sectionTitle}>This month</Text>
      {monthEntries.length === 0 ? (
        <Text style={[text.muted, { marginBottom: space.md }]}>No major festivals in {MONTH_NAMES[month]}.</Text>
      ) : (
        <View style={[styles.card, { paddingVertical: space.xs }]}>
          {monthEntries.map((e, i) => {
            const target = e.date.slice(0, 7) === monthKey ? e.date : key(year, month, 1);
            const active = selected >= e.date && selected <= (e.end_date ?? e.date);
            return (
              <Pressable
                key={`${e.festival_id}-${e.date}-${e.label ?? ''}`}
                onPress={() => setSelected(target)}
                style={({ pressed }) => [styles.listRow, i > 0 && styles.listRowBorder, pressed && styles.pressed]}
                accessibilityRole="button"
              >
                <View style={[styles.dateBadge, active && styles.dateBadgeActive]}>
                  <Text style={[styles.dateBadgeDay, active && { color: '#fff' }]}>{parts(e.date).d}</Text>
                  <Text style={[styles.dateBadgeMonth, active && { color: '#fff' }]}>{MONTH_NAMES[parts(e.date).m].slice(0, 3)}</Text>
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={text.label}>{title(e)}</Text>
                  <Text style={text.muted}>
                    {e.end_date ? `${shortDate(e.date)} to ${shortDate(e.end_date)}` : shortDate(e.date)}
                  </Text>
                </View>
              </Pressable>
            );
          })}
        </View>
      )}

      <Text style={[text.muted, { marginTop: space.md }]}>
        Swipe the calendar or use the arrows to change month. Dates follow the Telugu panchangam as observed in India;
        outside India a festival can fall a day earlier, so check your local temple's calendar.
      </Text>
    </ScrollView>
  );
}

function Legend({ swatch, dot, label }: { swatch?: object; dot?: boolean; label: string }) {
  return (
    <View style={styles.legendItem}>
      {dot ? <View style={[styles.todayDot, { position: 'relative', bottom: 0 }]} /> : <View style={[styles.legendSwatch, swatch]} />}
      <Text style={styles.legendText}>{label}</Text>
    </View>
  );
}

function FestivalDay({ entry: e, pujaName }: { entry: CalendarEntry; pujaName: Map<string, string> }) {
  const [more, setMore] = useState(false);
  const pujas = e.linked_puja_ids.filter((p) => pujaName.has(p));
  const meta = [e.lunar_month, e.when].filter(Boolean).join(', ');
  return (
    <View style={styles.festival}>
      <Text style={styles.festivalName}>{title(e)}</Text>
      {e.label && e.label !== e.name ? <Text style={text.muted}>{e.name}</Text> : null}
      {e.note ? <Text style={[text.muted, styles.note]}>{e.note}</Text> : null}
      {meta ? <Text style={[text.muted, { marginTop: space.xs }]}>{meta}</Text> : null}
      <Text style={[text.body, { marginTop: space.sm }]} numberOfLines={more ? undefined : 4}>
        {e.description}
      </Text>
      {e.description.length > 220 ? (
        <Pressable onPress={() => setMore(!more)} hitSlop={6}>
          <Text style={styles.link}>{more ? 'Show less' : 'Read more'}</Text>
        </Pressable>
      ) : null}

      <View style={styles.actions}>
        {pujas.map((p) => (
          <Action key={p} icon="flame-outline" label={`Open the puja: ${pujaName.get(p)}`} onPress={() => router.push(`/puja/${p}`)} primary />
        ))}
        {e.deities.map((d) => (
          <Action key={d} icon="sparkles-outline" label={`About ${d}`} onPress={() => router.push({ pathname: '/library/[work]', params: { work: d } })} />
        ))}
        <Action icon="chatbubble-ellipses-outline" label="Ask about it" onPress={() => askAbout(`Tell me about ${e.name}: its story and how Telugu families celebrate it.`)} />
      </View>

      {e.stories.length ? (
        <View style={{ marginTop: space.md }}>
          <Text style={text.muted}>The stories behind it</Text>
          {e.stories.map((s) => (
            <Pressable
              key={s.id}
              onPress={() => router.push({ pathname: '/passage/[id]', params: { id: s.id } })}
              style={({ pressed }) => [styles.storyRow, pressed && styles.pressed]}
              accessibilityRole="link"
            >
              <Ionicons name="book-outline" size={18} color={colors.primary} />
              <Text style={[text.body, { flex: 1 }]}>{s.reference}</Text>
              <Ionicons name="chevron-forward" size={18} color={colors.muted} />
            </Pressable>
          ))}
        </View>
      ) : null}
    </View>
  );
}

function Action({
  icon,
  label,
  onPress,
  primary,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  onPress: () => void;
  primary?: boolean;
}) {
  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [styles.action, primary && styles.actionPrimary, pressed && styles.pressed]}
      accessibilityRole="button"
    >
      <Ionicons name={icon} size={16} color={primary ? '#fff' : colors.primary} />
      <Text style={[styles.actionText, primary && { color: '#fff' }]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.7 },
  navRow: { flexDirection: 'row', alignItems: 'center', gap: space.xs, marginBottom: space.sm },
  navButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  monthTitle: { fontFamily: fonts.display, fontSize: 24, color: colors.text, marginHorizontal: space.sm, minWidth: 150, textAlign: 'center' },
  todayButton: { paddingHorizontal: space.md, paddingVertical: space.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.primary },
  todayButtonText: { color: colors.primary, fontWeight: '600', fontSize: font.small },
  strip: { gap: space.sm, paddingBottom: space.md },
  monthChip: {
    paddingVertical: 6,
    paddingHorizontal: space.md,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: 'center',
  },
  monthChipActive: { backgroundColor: colors.text, borderColor: colors.text },
  monthChipText: { color: colors.text, fontSize: font.small, fontWeight: '600' },
  monthChipTextActive: { color: '#fff' },
  chipDot: { width: 4, height: 4, borderRadius: 2, backgroundColor: colors.primary, marginTop: 2 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.lg,
    marginBottom: space.lg,
  },
  row: { flexDirection: 'row' },
  weekday: { flex: 1, textAlign: 'center', color: colors.muted, fontSize: font.small, paddingVertical: space.xs },
  cell: { flex: 1, alignItems: 'center', paddingVertical: 3 },
  day: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: 'transparent' },
  dayRange: { backgroundColor: colors.primarySoft },
  dayFestival: { backgroundColor: colors.primary },
  daySelected: { borderColor: colors.text },
  dayText: { fontSize: font.body, color: colors.text },
  dayTextFestival: { color: '#fff', fontWeight: '700' },
  todayDot: { position: 'absolute', bottom: 4, width: 5, height: 5, borderRadius: 3, backgroundColor: colors.primary },
  legend: { flexDirection: 'row', flexWrap: 'wrap', gap: space.lg, marginTop: space.md, justifyContent: 'center' },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  legendSwatch: { width: 12, height: 12, borderRadius: 6 },
  legendText: { fontSize: 12, color: colors.muted },
  dayTitle: { fontFamily: fonts.display, fontSize: 22, color: colors.text },
  nextRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: space.md,
    padding: space.md,
    borderRadius: radius.md,
    backgroundColor: colors.primarySoft,
  },
  festival: { marginTop: space.lg, paddingTop: space.md, borderTopWidth: 1, borderTopColor: colors.border },
  festivalName: { fontFamily: fonts.display, fontSize: 24, color: colors.primary, lineHeight: 34 },
  note: { fontStyle: 'italic', marginTop: 2 },
  link: { color: colors.primary, fontWeight: '600', marginTop: space.xs },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, marginTop: space.md },
  action: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: space.sm,
    paddingHorizontal: space.md,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.primary,
    backgroundColor: colors.surface,
    maxWidth: '100%',
  },
  actionPrimary: { backgroundColor: colors.primary },
  actionText: { color: colors.primary, fontWeight: '600', fontSize: font.small, flexShrink: 1 },
  storyRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingVertical: space.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  sectionTitle: { fontSize: font.large, fontWeight: '700', color: colors.text, marginBottom: space.sm },
  listRow: { flexDirection: 'row', alignItems: 'center', gap: space.md, paddingVertical: space.md },
  listRowBorder: { borderTopWidth: 1, borderTopColor: colors.border },
  dateBadge: {
    width: 46,
    paddingVertical: 4,
    borderRadius: radius.sm,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
  },
  dateBadgeActive: { backgroundColor: colors.primary },
  dateBadgeDay: { fontSize: font.large, fontWeight: '700', color: colors.primary },
  dateBadgeMonth: { fontSize: 11, color: colors.primary },
});
