import { Link, router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { Button, Notice, Screen, text } from '@/components/ui';
import { useSettings } from '@/lib/settings';
import { colors, font, fonts, radius, space } from '@/lib/theme';

export default function InviteScreen() {
  const { api, saveInviteCode } = useSettings();
  const [code, setCode] = useState('');
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    const cleaned = code.trim().toUpperCase();
    if (!cleaned) return;
    setChecking(true);
    setError(null);
    try {
      await api.checkInvite(cleaned);
      await saveInviteCode(cleaned);
      router.replace('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setChecking(false);
    }
  }

  return (
    <Screen contentStyle={{ paddingTop: space.xxl }}>
      <Text style={styles.hero}>BhaktiAI</Text>
      <Text style={[text.body, { marginTop: space.sm }]}>
        A gentle guide for pujas at home, festivals and the scriptures, with answers drawn from reviewed sources.
      </Text>

      <View style={styles.card}>
        <Text style={text.label}>You're invited to the beta</Text>
        <Text style={[text.muted, { marginBottom: space.md }]}>Enter the invite code you were given.</Text>
        <TextInput
          value={code}
          onChangeText={setCode}
          placeholder="e.g. RAO-FAMILY"
          placeholderTextColor={colors.muted}
          autoCapitalize="characters"
          autoCorrect={false}
          onSubmitEditing={submit}
          returnKeyType="go"
          style={styles.input}
          accessibilityLabel="Invite code"
        />
        {error ? <Notice tone="warning">{error}</Notice> : null}
        <Button title="Continue" onPress={submit} loading={checking} disabled={!code.trim()} style={{ marginTop: space.md }} />
      </View>

      <Link href="/privacy" style={styles.link}>
        How we handle your information
      </Link>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { fontFamily: fonts.display, fontSize: 36, lineHeight: 46, color: colors.primary },
  card: {
    marginTop: space.xl,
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
    fontSize: font.large,
    letterSpacing: 1,
    color: colors.text,
    backgroundColor: colors.background,
  },
  link: { marginTop: space.xl, color: colors.primary, fontSize: font.body, fontWeight: '600', textAlign: 'center' },
});
