import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, TextInput } from 'react-native';

import { Button, Card, Notice, Screen, SectionTitle, text } from '@/components/ui';
import { createApi } from '@/lib/api';
import { HOSTED_API_URL } from '@/lib/appConfig';
import { defaultApiUrl, useProfile, useSettings } from '@/lib/settings';
import { colors, font, radius, space } from '@/lib/theme';

const SCRIPT_LABEL = {
  transliteration: 'English + transliteration',
  english: 'English only',
  original: 'Original script',
} as const;

const titleCase = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export default function ProfileScreen() {
  const profile = useProfile();
  const { apiUrl, saveApiUrl, inviteCode, inviteRequired, saveInviteCode } = useSettings();
  const [url, setUrl] = useState(apiUrl);
  const [check, setCheck] = useState<{ tone: 'success' | 'warning'; message: string } | null>(null);
  const [checking, setChecking] = useState(false);

  async function testAndSave() {
    setChecking(true);
    setCheck(null);
    try {
      await createApi(url.trim()).health();
      await saveApiUrl(url);
      setCheck({ tone: 'success', message: 'Connected. Server address saved.' });
    } catch (err) {
      setCheck({ tone: 'warning', message: err instanceof Error ? err.message : String(err) });
    } finally {
      setChecking(false);
    }
  }

  async function changeInviteCode() {
    await saveInviteCode(null);
    router.replace('/invite');
  }

  return (
    <Screen>
      <SectionTitle>Your tradition</SectionTitle>
      <Card>
        <Row label="Region" value={titleCase(profile.region)} />
        <Row label="From" value={profile.sub_region ? titleCase(profile.sub_region) : 'Both / not sure'} />
        <Row label="Sampradaya" value={profile.sampradaya ? titleCase(profile.sampradaya) : 'Not sure'} />
        <Row label="Mantras" value={SCRIPT_LABEL[profile.script]} />
        <Row label="Family customs" value={profile.family_customs || 'None added'} />
        <Button title="Change" variant="secondary" onPress={() => router.push('/onboarding')} style={{ marginTop: space.md }} />
      </Card>

      <SectionTitle>Help us improve</SectionTitle>
      <Button title="Send feedback" onPress={() => router.push('/feedback')} />
      <Button title="Privacy" variant="ghost" onPress={() => router.push('/privacy')} style={{ marginTop: space.xs }} />
      <Button title="See the welcome screen again" variant="ghost" onPress={() => router.push('/welcome')} />

      {inviteRequired ? (
        <>
          <SectionTitle>Beta access</SectionTitle>
          <Card>
            <Row label="Invite code" value={inviteCode ?? 'None'} />
            <Button title="Use a different code" variant="ghost" onPress={changeInviteCode} style={{ marginTop: space.sm }} />
          </Card>
        </>
      ) : null}

      {!HOSTED_API_URL ? (
        <>
          <SectionTitle hint="For development. On a phone, use your computer's Wi-Fi address, e.g. http://192.168.1.20:8000">
            Server address
          </SectionTitle>
          <TextInput
            value={url}
            onChangeText={setUrl}
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="url"
            style={styles.input}
          />
          {check ? <Notice tone={check.tone}>{check.message}</Notice> : null}
          <Button title="Test and save" onPress={testAndSave} loading={checking} style={{ marginTop: space.sm }} />
          <Button title={`Reset to ${defaultApiUrl()}`} variant="ghost" onPress={() => setUrl(defaultApiUrl())} />
        </>
      ) : null}
    </Screen>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <>
      <Text style={[text.muted, { marginTop: space.sm }]}>{label}</Text>
      <Text style={text.body}>{value}</Text>
    </>
  );
}

const styles = StyleSheet.create({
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
