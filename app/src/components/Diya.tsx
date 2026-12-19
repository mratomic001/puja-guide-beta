import { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Platform, View } from 'react-native';
import Svg, { Circle, Defs, Ellipse, LinearGradient, Path, RadialGradient, Stop } from 'react-native-svg';

// Drawing coordinates (viewBox 240 x 200). The wick sits at the diya's lip.
const VB_W = 240;
const VB_H = 200;
const WICK = { x: 206, y: 118 };
const FLAME = { w: 40, h: 74 };

const useNative = Platform.OS !== 'web';

/** A clay diya with a gently flickering flame. The flame holds still when Reduce Motion is on. */
export function Diya({ width = 240 }: { width?: number }) {
  const height = (width * VB_H) / VB_W;
  const scale = width / VB_W;
  const flicker = useRef(new Animated.Value(0)).current;
  const [still, setStill] = useState(false);

  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setStill).catch(() => {});
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setStill);
    return () => sub.remove();
  }, []);

  useEffect(() => {
    if (still) {
      flicker.setValue(0.5);
      return;
    }
    // Uneven steps so the flame never looks like a metronome.
    const steps = [0.9, 0.3, 0.7, 0.1, 1, 0.45, 0.8, 0.2];
    const durations = [180, 240, 150, 300, 200, 260, 170, 220];
    const loop = Animated.loop(
      Animated.sequence(
        steps.map((toValue, i) =>
          Animated.timing(flicker, { toValue, duration: durations[i], easing: Easing.inOut(Easing.sin), useNativeDriver: useNative }),
        ),
      ),
    );
    loop.start();
    return () => loop.stop();
  }, [still, flicker]);

  const flameStyle = {
    position: 'absolute' as const,
    left: (WICK.x - FLAME.w / 2) * scale,
    top: (WICK.y - FLAME.h + 6) * scale,
    width: FLAME.w * scale,
    height: FLAME.h * scale,
    transformOrigin: 'bottom',
    transform: [
      { scaleY: flicker.interpolate({ inputRange: [0, 1], outputRange: [0.9, 1.08] }) },
      { scaleX: flicker.interpolate({ inputRange: [0, 1], outputRange: [1.05, 0.94] }) },
      { rotate: flicker.interpolate({ inputRange: [0, 1], outputRange: ['-2.5deg', '2deg'] }) },
    ],
  };
  const glowSize = 210 * scale;
  const glowStyle = {
    position: 'absolute' as const,
    left: WICK.x * scale - glowSize / 2,
    top: (WICK.y - 34) * scale - glowSize / 2,
    width: glowSize,
    height: glowSize,
    opacity: flicker.interpolate({ inputRange: [0, 1], outputRange: [0.75, 1] }),
  };

  return (
    <View style={{ width, height }} accessible accessibilityLabel="A lit clay diya">
      <Animated.View style={glowStyle} pointerEvents="none">
        <Svg width="100%" height="100%" viewBox="0 0 100 100">
          <Defs>
            <RadialGradient id="glow" cx="50" cy="50" r="50" gradientUnits="userSpaceOnUse">
              <Stop offset="0" stopColor="#FFC65C" stopOpacity="0.55" />
              <Stop offset="0.35" stopColor="#FF9F1C" stopOpacity="0.22" />
              <Stop offset="1" stopColor="#FF9F1C" stopOpacity="0" />
            </RadialGradient>
          </Defs>
          <Circle cx="50" cy="50" r="50" fill="url(#glow)" />
        </Svg>
      </Animated.View>

      <Svg width={width} height={height} viewBox={`0 0 ${VB_W} ${VB_H}`}>
        <Defs>
          <LinearGradient id="clay" x1="0" y1="0" x2="0" y2="1">
            <Stop offset="0" stopColor="#C2683A" />
            <Stop offset="1" stopColor="#7A3418" />
          </LinearGradient>
          <LinearGradient id="oil" x1="0" y1="0" x2="1" y2="0">
            <Stop offset="0" stopColor="#3A1A0B" />
            <Stop offset="0.85" stopColor="#6B3A12" />
            <Stop offset="1" stopColor="#E0A040" />
          </LinearGradient>
        </Defs>
        {/* soft shadow on the ground */}
        <Ellipse cx="116" cy="186" rx="92" ry="9" fill="#000" opacity="0.35" />
        {/* bowl with its pointed lip, lit from the flame side */}
        <Path
          d="M22 124 C26 168 70 184 118 182 C164 180 196 160 214 126 C190 120 160 116 118 116 C74 116 40 118 22 124 Z"
          fill="url(#clay)"
        />
        {/* rim and oil */}
        <Path
          d="M22 124 C40 112 76 108 118 108 C160 108 196 112 222 116 L214 126 C190 120 160 116 118 116 C74 116 40 118 22 124 Z"
          fill="#D9844E"
        />
        <Path d="M38 120 C60 113 90 112 118 112 C150 112 182 114 204 119 C180 121 150 122 118 122 C86 122 58 122 38 120 Z" fill="url(#oil)" />
        {/* the band of pressed dots potters add by hand */}
        {[52, 70, 88, 106, 124, 142, 160, 178].map((x, i) => (
          <Circle key={x} cx={x} cy={146 + Math.sin(i / 2.2) * 2} r="2.6" fill="#F6D7A8" opacity="0.85" />
        ))}
        <Path d="M40 158 C80 172 150 172 190 152" stroke="#F6D7A8" strokeOpacity="0.5" strokeWidth="1.5" fill="none" />
        {/* wick */}
        <Path d="M203 120 C205 116 206 113 207 110" stroke="#2B1306" strokeWidth="3" strokeLinecap="round" fill="none" />
      </Svg>

      <Animated.View style={flameStyle} pointerEvents="none">
        <Svg width="100%" height="100%" viewBox={`0 0 ${FLAME.w} ${FLAME.h}`}>
          <Defs>
            <LinearGradient id="flame" x1="0" y1="0" x2="0" y2="1">
              <Stop offset="0" stopColor="#FFE7A3" />
              <Stop offset="0.45" stopColor="#FFB13B" />
              <Stop offset="1" stopColor="#FF6A00" />
            </LinearGradient>
          </Defs>
          <Path d="M20 2 C28 22 38 36 34 52 C31 64 26 70 20 70 C14 70 9 64 6 52 C2 36 12 22 20 2 Z" fill="url(#flame)" />
          <Path d="M20 26 C24 38 28 46 26 56 C25 62 23 65 20 65 C17 65 15 62 14 56 C12 46 16 38 20 26 Z" fill="#FFF8DD" />
          <Ellipse cx="20" cy="66" rx="5" ry="3" fill="#6E8CFF" opacity="0.55" />
        </Svg>
      </Animated.View>
    </View>
  );
}
