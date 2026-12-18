import { Redirect, router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { Button, Chip, ChipRow, ErrorView, LoadingView, Notice, Screen, SectionTitle, text } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';
import type { Region, Script, TraditionProfile } from '@/lib/types';
import { useAsync } from '@/lib/useAsync';

const SAMPRADAYAS: { id: string | null; label: string }[] = [
  { id: 'smarta', label: 'Smarta' },
  { id: 'vaishnava', label: 'Vaishnava' },
  { id: 'shaiva', label: 'Shaiva' },
  { id: null, label: 'Not sure' },
];

const SCRIPTS: { id: Script; label: string; note: string }[] = [
  { id: 'transliteration', label: 'English + transliteration', note: 'Mantras in English letters' },
  { id: 'english', label: 'English only', note: 'Meanings, no verses' },
  { id: 'original', label: 'Original script', note: 'Telugu / Sanskrit' },
];

const titleCase = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export default function Onboarding() {
  const { api, profile, saveProfile, inviteRequired, inviteCode } = useSettings();
  const regions = useAsync(() => api.regions(), [api]);

  const [region, setRegion] = useState<Region | null>(null);
  const [regionId, setRegionId] = useState(profile?.region ?? 'telugu');
  const [subRegion, setSubRegion] = useState<string | null>(profile?.sub_region ?? null);
  const [sampradaya, setSampradaya] = useState<string | null>(profile?.sampradaya ?? null);
  const [script, setScript] = useState<Script>(profile?.script ?? 'transliteration');
  const [customs, setCustoms] = useState(profile?.family_customs ?? '');
  const [email, setEmail] = useState('');
  const [waitlistState, setWaitlistState] = useState<'idle' | 'sending' | 'done' | 'error'>('idle');

  if (inviteRequired && !inviteCode) return <Redirect href="/invite" />;
  if (regions.loading && !regions.data) return <LoadingView label="Loading traditions…" />;
  if (regions.error || !regions.data) return <ErrorView message={regions.error ?? 'No data'} onRetry={regions.reload} />;

  const selected = region ?? regions.data.find((r) => r.id === regionId) ?? null;
  const live = regions.data.filter((r) => r.is_live);
  const soon = regions.data.filter((r) => !r.is_live);

  function pick(r: Region) {
    setRegion(r);
    setRegionId(r.id);
    setWaitlistState('idle');
    if (!r.sub_regions.includes(subRegion ?? '')) setSubRegion(null);
  }

  async function joinWaitlist() {
    if (!selected) return;
    setWaitlistState('sending');
    try {
      await api.joinWaitlist(email.trim(), selected.id);
      setWaitlistState('done');
    } catch {
      setWaitlistState('error');
    }
  }

  async function finish() {
    if (!selected?.is_live) return;
    const next: TraditionProfile = {
      region: selected.id,
      sub_region: subRegion,
      sampradaya,
      family_customs: customs.trim(),
      script,
    };
    await saveProfile(next);
    if (router.canGoBack()) router.back();
    else router.replace('/');
  }

  return (
    <Screen>
      <Text style={text.title}>Set up your tradition</Text>
      <Text style={[text.muted, { marginTop: space.xs }]}>
        Pujas, festivals and answers will follow your family's tradition. You can change this later.
      </Text>

      <SectionTitle>Region</SectionTitle>
      <ChipRow>
        {live.map((r) => (
          <Chip key={r.id} label={r.name} selected={selected?.id === r.id} onPress={() => pick(r)} />
        ))}
      </ChipRow>
      <Text style={[text.muted, { marginTop: space.md, marginBottom: space.sm }]}>Coming soon</Text>
      <ChipRow>
        {soon.map((r) => (
          <Chip key={r.id} label={r.name} selected={selected?.id === r.id} onPress={() => pick(r)} />
        ))}
      </ChipRow>

      {selected && !selected.is_live ? (
        <View style={styles.waitlist}>
          <Text style={text.label}>{selected.name} guidance is coming soon</Text>
          <Text style={[text.muted, { marginBottom: space.md }]}>
            Leave your email and we'll tell you when it's ready. Signups help us decide what to build next.
          </Text>
          {waitlistState === 'done' ? (
            <Notice tone="success">You're on the list. Thank you!</Notice>
          ) : (
            <>
              <TextInput
                value={email}
                onChangeText={setEmail}
                placeholder="you@example.com"
                placeholderTextColor={colors.muted}
                autoCapitalize="none"
                keyboardType="email-address"
                style={styles.input}
              />
              {waitlistState === 'error' ? <Notice tone="warning">That didn't work. Check the email and try again.</Notice> : null}
              <Button
                title="Join the waitlist"
                onPress={joinWaitlist}
                loading={waitlistState === 'sending'}
                disabled={!email.includes('@')}
                variant="secondary"
                style={{ marginTop: space.sm }}
              />
            </>
          )}
        </View>
      ) : null}

      {selected?.is_live ? (
        <>
          {selected.sub_regions.length > 0 ? (
            <>
              <SectionTitle hint="Some festivals and puja versions differ by region.">Where is your family from?</SectionTitle>
              <ChipRow>
                {selected.sub_regions.map((s) => (
                  <Chip key={s} label={titleCase(s)} selected={subRegion === s} onPress={() => setSubRegion(s)} />
                ))}
                <Chip label="Both / not sure" selected={subRegion === null} onPress={() => setSubRegion(null)} />
              </ChipRow>
            </>
          ) : null}

          <SectionTitle hint="This can change which mantras and steps you see.">Sampradaya</SectionTitle>
          <ChipRow>
            {SAMPRADAYAS.map((s) => (
              <Chip key={s.label} label={s.label} selected={sampradaya === s.id} onPress={() => setSampradaya(s.id)} />
            ))}
          </ChipRow>

          <SectionTitle>How should mantras appear?</SectionTitle>
          <ChipRow>
            {SCRIPTS.map((s) => (
              <Chip key={s.id} label={s.label} note={s.note} selected={script === s.id} onPress={() => setScript(s.id)} />
            ))}
          </ChipRow>

          <SectionTitle hint="Optional. For example: we offer pulihora, not pongali.">Family customs</SectionTitle>
          <TextInput
            value={customs}
            onChangeText={setCustoms}
            placeholder="Anything your family does differently"
            placeholderTextColor={colors.muted}
            multiline
            maxLength={1000}
            style={[styles.input, { minHeight: 80, textAlignVertical: 'top' }]}
          />

          <Button title="Continue" onPress={finish} style={{ marginTop: space.xl }} />
        </>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  waitlist: {
    marginTop: space.lg,
    padding: space.lg,
    borderRadius: radius.lg,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    padding: space.md,
    fontSize: font.body,
    color: colors.text,
    backgroundColor: colors.surface,
  },
});
