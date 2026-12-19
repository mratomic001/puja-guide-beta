import Ionicons from '@expo/vector-icons/Ionicons';
import { router } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import { Diya } from '@/components/Diya';
import { useSettings } from '@/lib/settings';
import { fonts, night, radius, space } from '@/lib/theme';

// A sprinkling of stars for a moonless Deepavali night (fixed, so they never jump around).
const STARS: [number, number, number, number][] = [
  [8, 6, 2, 0.7], [22, 12, 1.5, 0.5], [37, 4, 2, 0.6], [61, 9, 1.5, 0.45], [78, 5, 2.5, 0.7], [91, 14, 1.5, 0.5],
  [14, 22, 1.5, 0.35], [52, 18, 2, 0.55], [86, 26, 2, 0.4], [5, 38, 1.5, 0.3], [95, 41, 1.5, 0.35], [30, 30, 1, 0.4],
  [70, 33, 1, 0.35], [44, 8, 1, 0.5], [66, 20, 1.5, 0.3],
];

const FEATURES: { icon: keyof typeof Ionicons.glyphMap; text: string }[] = [
  { icon: 'chatbubble-ellipses-outline', text: 'Ask anything, even with a photo of a puja item or a page from a book' },
  { icon: 'flame-outline', text: 'Follow pujas step by step, with each mantra in Telugu' },
  { icon: 'calendar-outline', text: 'See the festivals coming up, and read the Gita and the epics' },
];

export default function WelcomeScreen() {
  const { seenWelcome, markWelcomeSeen } = useSettings();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const diyaWidth = Math.min(260, width * 0.66);

  async function begin() {
    const returning = seenWelcome;
    await markWelcomeSeen();
    if (returning && router.canGoBack()) router.back();
    else router.replace('/');
  }

  return (
    <View style={styles.sky}>
      <StatusBar style="light" />
      <Svg style={StyleSheet.absoluteFill} width="100%" height="100%" pointerEvents="none">
        <Defs>
          <LinearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <Stop offset="0" stopColor={night.sky} />
            <Stop offset="0.55" stopColor={night.sky} />
            <Stop offset="1" stopColor={night.skyLow} />
          </LinearGradient>
        </Defs>
        <Rect x="0" y="0" width="100%" height="100%" fill="url(#sky)" />
      </Svg>
      {STARS.map(([x, y, size, opacity], i) => (
        <View
          key={i}
          pointerEvents="none"
          style={[styles.star, { left: `${x}%`, top: `${y}%`, width: size, height: size, borderRadius: size, opacity }]}
        />
      ))}
      <ScrollView
        contentContainerStyle={[styles.content, { paddingTop: insets.top + space.xl, paddingBottom: insets.bottom + space.xl }]}
      >
        <Diya width={diyaWidth} />
        <Text style={styles.swagatam} accessibilityLanguage="te">స్వాగతం</Text>
        <Text style={styles.title} accessibilityRole="header">Welcome to BhaktiAI</Text>
        <Text style={styles.lede}>
          A gentle guide for pujas at home, festivals and the scriptures, in your family's tradition.
        </Text>

        <View style={styles.features}>
          {FEATURES.map((f) => (
            <View key={f.icon} style={styles.feature}>
              <Ionicons name={f.icon} size={22} color={night.gold} />
              <Text style={styles.featureText}>{f.text}</Text>
            </View>
          ))}
        </View>

        <Pressable
          onPress={begin}
          accessibilityRole="button"
          style={({ pressed }) => [styles.button, pressed && { opacity: 0.85 }]}
        >
          <Text style={styles.buttonText}>{seenWelcome ? 'Back to the app' : 'Begin'}</Text>
        </Pressable>
        <Text style={styles.footnote}>Made for Telugu families. More traditions coming soon.</Text>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  sky: { flex: 1, backgroundColor: night.sky },
  star: { position: 'absolute', backgroundColor: night.ivory },
  content: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: space.xl },
  swagatam: {
    fontFamily: fonts.display,
    fontSize: 48,
    lineHeight: 72,
    color: night.gold,
    marginTop: space.lg,
    textAlign: 'center',
  },
  title: { fontFamily: fonts.display, fontSize: 30, lineHeight: 40, color: night.ivory, textAlign: 'center' },
  lede: {
    fontSize: 17,
    lineHeight: 26,
    color: night.ivory,
    opacity: 0.85,
    textAlign: 'center',
    maxWidth: 330,
    marginTop: space.md,
  },
  features: { marginTop: space.xl, gap: space.md, maxWidth: 340, alignSelf: 'center' },
  feature: { flexDirection: 'row', gap: space.md, alignItems: 'flex-start' },
  featureText: { flex: 1, fontSize: 16, lineHeight: 23, color: night.ivory, opacity: 0.9 },
  button: {
    marginTop: space.xxl,
    backgroundColor: night.gold,
    borderRadius: radius.md,
    minHeight: 54,
    alignSelf: 'stretch',
    maxWidth: 340,
    width: '100%',
    marginHorizontal: 'auto',
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonText: { color: night.ink, fontSize: 18, fontWeight: '700' },
  footnote: { marginTop: space.lg, fontSize: 13, color: night.ivory, opacity: 0.6, textAlign: 'center' },
});
