import React, { useEffect, useRef, useState } from "react";
import { AccessibilityInfo, Animated, Easing, StyleSheet, useWindowDimensions, View } from "react-native";

const palette = ["#7C3AED", "#F59E0B", "#EC4899", "#22C7A9", "#38BDF8", "#C084FC", "#F97373"];
// A fixed, balanced arrangement avoids generating random positions on every render.
// One native progress value drives all transforms and opacity without a JS frame loop.
export const CONFETTI_PIECES = 32;
export const CONFETTI_DURATION_MS = 1250;
const trajectory = Array.from({ length: 13 }, (_, i) => i / 12);
const pieces = Array.from({ length: CONFETTI_PIECES }, (_, i) => {
  const lane = i % 16;
  const side = i < 16 ? 1 : -1;
  return {
    side,
    dx: side * (0.18 + (lane % 8) * 0.038),
    rise: 0.12 + ((lane * 5) % 11) * 0.013,
    fall: 0.22 + ((lane * 7) % 9) * 0.035,
    spin: side * (180 + lane * 36),
    width: 4 + (lane % 4),
    height: 6 + ((lane * 3) % 7),
    color: palette[(i * 3 + Math.floor(i / 16)) % palette.length],
    tilt: lane % 3 === 0 ? 2 : 0,
  };
});

type Props = { onComplete: () => void };

/** Decorative one-shot celebration; never blocks navigation or screen readers. */
export function SignInCelebration({ onComplete }: Props) {
  const { width, height } = useWindowDimensions();
  const progress = useRef(new Animated.Value(0)).current;
  const [visible, setVisible] = useState(false);
  const completeRef = useRef(onComplete);
  completeRef.current = onComplete;

  useEffect(() => {
    let active = true;
    let finished = false;
    let animation: Animated.CompositeAnimation | undefined;
    let motionChanged = false;
    const finish = () => {
      if (!active || finished) return;
      finished = true;
      setVisible(false);
      completeRef.current();
    };
    const start = () => {
      if (!active || finished || animation) return;
      progress.setValue(0);
      setVisible(true);
      animation = Animated.timing(progress, {
        toValue: 1,
        duration: CONFETTI_DURATION_MS,
        easing: Easing.linear,
        useNativeDriver: true,
        isInteraction: false,
      });
      animation.start(({ finished: completed }) => { if (completed) finish(); });
    };
    // Fail closed if the preference cannot be read. A reduced-motion change
    // while the effect is running also dismisses it immediately.
    const subscription = AccessibilityInfo.addEventListener("reduceMotionChanged", enabled => {
      motionChanged = true;
      if (enabled) { animation?.stop(); finish(); }
      else start();
    });
    void AccessibilityInfo.isReduceMotionEnabled().then(enabled => {
      if (!active || motionChanged) return;
      if (enabled) finish();
      else start();
    }).catch(finish);
    return () => {
      active = false;
      subscription.remove();
      animation?.stop();
    };
  }, [progress]);

  if (!visible) return null;
  // The viewport-relative trajectories remain readable on small and large phones.
  const travel = Math.min(height, 780);
  return (
    <View testID="sign-in-confetti" pointerEvents="none" accessible={false} accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={styles.overlay}>
      {pieces.map((piece, index) => (
        <Animated.View
          key={index}
          style={[
            styles.paper,
            {
              left: width * (piece.side === 1 ? 0.10 : 0.90),
              top: height * 0.36,
              width: piece.width,
              height: piece.height,
              backgroundColor: piece.color,
              borderTopRightRadius: piece.tilt,
              borderBottomLeftRadius: piece.tilt,
              opacity: progress.interpolate({ inputRange: [0, 0.06, 0.68, 1], outputRange: [0, 1, 1, 0] }),
              transform: [
                { translateX: progress.interpolate({ inputRange: trajectory, outputRange: trajectory.map(t => width * piece.dx * (1 - (1 - t) ** 3)) }) },
                { translateY: progress.interpolate({ inputRange: trajectory, outputRange: trajectory.map(t => travel * (-4 * piece.rise * t * (1 - t) + piece.fall * t * t)) }) },
                { rotate: progress.interpolate({ inputRange: [0, 1], outputRange: ["0deg", `${piece.spin}deg`] }) },
                { scaleX: progress.interpolate({ inputRange: trajectory, outputRange: trajectory.map(t => 0.45 + 0.55 * Math.abs(Math.cos((t * 3 + index / 32) * Math.PI))) }) },
              ],
            },
          ]}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  overlay: { position: "absolute", top: 0, right: 0, bottom: 0, left: 0, overflow: "hidden", zIndex: 100 },
  paper: { position: "absolute", borderRadius: 1 },
});
