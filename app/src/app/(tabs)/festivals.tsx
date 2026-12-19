import { router } from 'expo-router';
import { useState } from 'react';
import { RefreshControl, ScrollView, Text, View } from 'react-native';

import { FestivalCalendar } from '@/components/FestivalCalendar';
import { Button, Card, Chip, ChipRow, ErrorView, LoadingView, text } from '@/components/ui';
import { useProfile, useSettings } from '@/lib/settings';
import { colors, space } from '@/lib/theme';
import { useAsync } from '@/lib/useAsync';

type View_ = 'calendar' | 'list';

function Toggle({ view, onChange }: { view: View_; onChange: (v: View_) => void }) {
  return (
    <View style={{ marginBottom: space.md }}>
      <ChipRow>
        <Chip label="Calendar" selected={view === 'calendar'} onPress={() => onChange('calendar')} />
        <Chip label="All festivals" selected={view === 'list'} onPress={() => onChange('list')} />
      </ChipRow>
    </View>
  );
}

export default function FestivalsScreen() {
  const [view, setView] = useState<View_>('calendar');
  if (view === 'calendar') return <FestivalCalendar header={<Toggle view={view} onChange={setView} />} />;
  return <FestivalList header={<Toggle view={view} onChange={setView} />} />;
}

function FestivalList({ header }: { header: React.ReactElement }) {
  const { api } = useSettings();
  const profile = useProfile();
  const festivals = useAsync(() => api.festivals(profile), [api, profile]);
  const pujas = useAsync(() => api.pujas(profile), [api, profile]);
  const pujaName = new Map((pujas.data ?? []).map((p) => [p.id, p.name]));

  if (festivals.loading && !festivals.data) return <LoadingView label="Loading festivals…" />;
  if (festivals.error) return <ErrorView message={festivals.error} onRetry={festivals.reload} />;

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{ padding: space.lg, paddingBottom: space.xxl }}
      refreshControl={
        <RefreshControl refreshing={festivals.loading} onRefresh={festivals.reload} tintColor={colors.primary} />
      }
    >
      {header}
      <Text style={[text.muted, { marginBottom: space.md }]}>Every festival for your tradition, with how its date is set.</Text>
      {festivals.data?.map((f) => (
        <Card key={f.id}>
          <Text style={text.label}>{f.name}</Text>
          <Text style={[text.muted, { marginTop: 2 }]}>
            {[f.lunar_month, f.when].filter(Boolean).join(' · ')}
          </Text>
          <Text style={[text.body, { marginTop: space.sm }]}>{f.description}</Text>
          {f.linked_puja_ids.some((id) => pujaName.has(id)) ? (
            <View style={{ marginTop: space.md, alignItems: 'flex-start', gap: space.sm }}>
              {f.linked_puja_ids
                .filter((id) => pujaName.has(id))
                .map((id) => (
                  <Button
                    key={id}
                    title={`Open: ${pujaName.get(id)}`}
                    variant="secondary"
                    onPress={() => router.push(`/puja/${id}`)}
                  />
                ))}
            </View>
          ) : null}
        </Card>
      ))}
    </ScrollView>
  );
}
