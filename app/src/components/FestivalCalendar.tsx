import { router } from 'expo-router';
import { memo, useMemo, useState, type ReactElement } from 'react';
import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';

import { Button, ErrorView, LoadingView, text } from '@/components/ui';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';
import type { CalendarEntry } from '@/lib/types';
import { useAsync } from '@/lib/useAsync';

const MONTHS_AHEAD = 13;
const WEEKDAYS = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
  'October', 'November', 'December'];
const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

// Dates arrive as YYYY-MM-DD and are handled as plain calendar days, never as UTC times,
// so a festival never shifts by a day in the US.
const pad = (n: number) => String(n).padStart(2, '0');
const key = (y: number, m: number, d: number) => `${y}-${pad(m + 1)}-${pad(d)}`;
function parts(iso: string) {
  const [y, m, d] = iso.split('-').map(Number);
  return { y, m: m - 1, d };
}
function shortDate(iso: string) {
  const { y, m, d } = parts(iso);
  return `${d} ${MONTH_NAMES[m].slice(0, 3)}, ${SHORT_DAYS[new Date(y, m, d).getDay()]}`;
}
function addDays(iso: string, n: number) {
  const { y, m, d } = parts(iso);
  const t = new Date(y, m, d + n);
  return key(t.getFullYear(), t.getMonth(), t.getDate());
}

interface Month {
  year: number;
  month: number; // 0-11
  entries: CalendarEntry[];
  marks: Record<string, 'festival' | 'range'>;
}

function buildMonths(start: { y: number; m: number }, entries: CalendarEntry[]): Month[] {
  const months: Month[] = [];
  for (let i = 0; i < MONTHS_AHEAD; i++) {
    const t = new Date(start.y, start.m + i, 1);
    months.push({ year: t.getFullYear(), month: t.getMonth(), entries: [], marks: {} });
  }
  const byKey = new Map(months.map((mo) => [`${mo.year}-${pad(mo.month + 1)}`, mo]));
  for (const e of entries) {
    const last = e.end_date ?? e.date;
    for (let day = e.date, guard = 0; day <= last && guard < 40; day = addDays(day, 1), guard++) {
      const mo = byKey.get(day.slice(0, 7));
      if (!mo) continue;
      if (!mo.entries.includes(e)) mo.entries.push(e);
      if (day === e.date && !e.end_date) mo.marks[day] = 'festival';
      else if (mo.marks[day] !== 'festival') mo.marks[day] = e.end_date ? 'range' : 'festival';
    }
  }
  return months;
}

export function FestivalCalendar({ header }: { header?: ReactElement }) {
  const { api } = useSettings();
  const profile = useProfile();
  const today = new Date();
  const todayKey = key(today.getFullYear(), today.getMonth(), today.getDate());
  const start = { y: today.getFullYear(), m: today.getMonth() };
  const startIso = key(start.y, start.m, 1);
  const endDate = new Date(start.y, start.m + MONTHS_AHEAD, 0);
  const endIso = key(endDate.getFullYear(), endDate.getMonth(), endDate.getDate());

  const days = useAsync(() => api.calendar(profile, startIso, endIso), [api, profile, startIso, endIso]);
  const pujas = useAsync(() => api.pujas(profile), [api, profile]);
  const pujaName = useMemo(() => new Map((pujas.data ?? []).map((p) => [p.id, p.name])), [pujas.data]);
  const months = useMemo(() => buildMonths(start, days.data ?? []), [days.data, startIso]);

  if (days.loading && !days.data) return <LoadingView label="Loading the calendar…" />;
  if (days.error) return <ErrorView message={days.error} onRetry={days.reload} />;

  return (
    <FlatList
      data={months}
      keyExtractor={(m) => `${m.year}-${m.month}`}
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
      initialNumToRender={2}
      windowSize={5}
      ListHeaderComponent={
        <View>
          {header}
          <Text style={[text.muted, { marginBottom: space.md }]}>
            Dates follow the Telugu panchangam as observed in India. Outside India a festival can fall a day
            earlier; check your local temple's calendar.
          </Text>
        </View>
      }
      renderItem={({ item }) => <MonthCard month={item} todayKey={todayKey} pujaName={pujaName} />}
    />
  );
}

const MonthCard = memo(function MonthCard({
  month,
  todayKey,
  pujaName,
}: {
  month: Month;
  todayKey: string;
  pujaName: Map<string, string>;
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const firstDay = new Date(month.year, month.month, 1).getDay();
  const count = new Date(month.year, month.month + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(firstDay).fill(null), ...Array.from({ length: count }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);

  const covers = (e: CalendarEntry, day: string) => e.date <= day && day <= (e.end_date ?? e.date);
  const shown = selected ? month.entries.filter((e) => covers(e, selected)) : month.entries;

  return (
    <View style={styles.month}>
      <Text style={styles.monthTitle}>{MONTH_NAMES[month.month]} {month.year}</Text>
      <View style={styles.row}>
        {WEEKDAYS.map((w, i) => (
          <Text key={i} style={styles.weekday}>{w}</Text>
        ))}
      </View>
      {Array.from({ length: cells.length / 7 }, (_, r) => (
        <View key={r} style={styles.row}>
          {cells.slice(r * 7, r * 7 + 7).map((d, i) => {
            if (!d) return <View key={i} style={styles.cell} />;
            const k = key(month.year, month.month, d);
            const mark = month.marks[k];
            const isSelected = selected === k;
            return (
              <Pressable
                key={i}
                style={styles.cell}
                disabled={!mark}
                onPress={() => setSelected(isSelected ? null : k)}
                accessibilityRole={mark ? 'button' : undefined}
                accessibilityLabel={mark ? `${d} ${MONTH_NAMES[month.month]}, festival day` : undefined}
              >
                <View
                  style={[
                    styles.day,
                    mark === 'range' && styles.dayRange,
                    mark === 'festival' && styles.dayFestival,
                    k === todayKey && styles.dayToday,
                    isSelected && styles.daySelected,
                  ]}
                >
                  <Text style={[styles.dayText, mark === 'festival' && styles.dayTextFestival]}>{d}</Text>
                </View>
              </Pressable>
            );
          })}
        </View>
      ))}

      <View style={{ marginTop: space.md }}>
        {month.entries.length === 0 ? (
          <Text style={text.muted}>No major festivals this month.</Text>
        ) : null}
        {selected ? (
          <Pressable onPress={() => setSelected(null)}>
            <Text style={styles.showAll}>Showing {shortDate(selected)} · show the whole month</Text>
          </Pressable>
        ) : null}
        {shown.map((e) => {
          const id = `${e.festival_id}-${e.date}-${e.label ?? ''}`;
          const expanded = open === id;
          const links = e.linked_puja_ids.filter((p) => pujaName.has(p));
          return (
            <Pressable key={id} onPress={() => setOpen(expanded ? null : id)} style={styles.entry}>
              <Text style={styles.entryDate}>
                {e.end_date ? `${shortDate(e.date)} – ${shortDate(e.end_date)}` : shortDate(e.date)}
              </Text>
              <Text style={text.label}>{e.label ?? e.name}</Text>
              {e.label && !e.label.toLowerCase().includes(e.name.split(' ')[0].toLowerCase()) ? (
                <Text style={text.muted}>{e.name}</Text>
              ) : null}
              {e.note ? <Text style={[text.muted, styles.note]}>{e.note}</Text> : null}
              {expanded ? (
                <View style={{ marginTop: space.sm, gap: space.sm }}>
                  {e.when ? <Text style={text.muted}>{[e.lunar_month, e.when].filter(Boolean).join(' · ')}</Text> : null}
                  <Text style={text.body}>{e.description}</Text>
                  {links.map((p) => (
                    <Button key={p} title={`Open: ${pujaName.get(p)}`} variant="secondary" onPress={() => router.push(`/puja/${p}`)} />
                  ))}
                </View>
              ) : null}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
});

const styles = StyleSheet.create({
  month: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.lg,
    marginBottom: space.lg,
  },
  monthTitle: { fontSize: font.large, fontWeight: '700', color: colors.text, marginBottom: space.sm },
  row: { flexDirection: 'row' },
  weekday: { flex: 1, textAlign: 'center', color: colors.muted, fontSize: font.small, paddingVertical: space.xs },
  cell: { flex: 1, alignItems: 'center', paddingVertical: 2 },
  day: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  dayRange: { backgroundColor: colors.primarySoft },
  dayFestival: { backgroundColor: colors.primary },
  dayToday: { borderWidth: 2, borderColor: colors.text },
  daySelected: { borderWidth: 2, borderColor: colors.success },
  dayText: { fontSize: font.body, color: colors.text },
  dayTextFestival: { color: '#fff', fontWeight: '700' },
  showAll: { color: colors.primary, fontSize: font.small, marginBottom: space.sm },
  entry: { paddingVertical: space.md, borderTopWidth: 1, borderTopColor: colors.border },
  entryDate: { color: colors.primary, fontSize: font.small, fontWeight: '600', marginBottom: 2 },
  note: { fontStyle: 'italic', marginTop: 2 },
});
