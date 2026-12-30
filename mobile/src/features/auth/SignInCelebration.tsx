import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AccessibilityInfo, Animated, Easing, StyleSheet, useWindowDimensions, View, type ViewStyle } from "react-native";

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
  const [progress] = useState(() => new Animated.Value(0));
  const [visible, setVisible] = useState(false);
  const completeRef = useRef(onComplete);
  completeRef.current = onComplete;

  const finished = useRef(false);
  const finish = useCallback(() => {
    if (finished.current) return;
    finished.current = true;
    setVisible(false);
    completeRef.current();
  }, []);

  useEffect(() => {
    let active = true;
    let motionChanged = false;
    const applyPreference = (reduced: boolean) => {
      if (!active || finished.current) return;
      if (reduced) finish();
      else setVisible(true);
    };
    // Fail closed on preference errors and stop immediately on reduced motion.
    const subscription = AccessibilityInfo.addEventListener("reduceMotionChanged", enabled => {
      motionChanged = true;
      applyPreference(enabled);
    });
    void AccessibilityInfo.isReduceMotionEnabled().then(enabled => {
      if (!motionChanged) applyPreference(enabled);
    }).catch(() => { if (!motionChanged) applyPreference(true); });
    return () => {
      active = false;
      subscription.remove();
    };
  }, [finish]);

  // Mount the Animated.View graph before starting the native clock. Cleanup
  // also handles reduced-motion changes, sign-out and screen unmount.
  useEffect(() => {
    if (!visible || finished.current) return;
    let active = true;
    progress.setValue(0);
    const animation = Animated.timing(progress, {
      toValue: 1,
      duration: CONFETTI_DURATION_MS,
      easing: Easing.linear,
      useNativeDriver: true,
      isInteraction: false,
    });
    animation.start(({ finished: completed }) => {
      if (active && completed) finish();
    });
    return () => {
      active = false;
      animation.stop();
    };
  }, [visible, progress, finish]);

  // All pieces share one fade node. Reuse their native interpolation graph
  // if the parent re-renders; only viewport dimensions alter the trajectories.
  const particleStyles = useMemo(() => {
    if (!visible) return [];
    const travel = Math.min(height, 780);
    const opacity = progress.interpolate({ inputRange: [0, 0.06, 0.68, 1], outputRange: [0, 1, 1, 0] });
    return pieces.map<Animated.WithAnimatedValue<ViewStyle>>((piece, index) => ({
      left: width * (piece.side === 1 ? 0.10 : 0.90),
      top: height * 0.36,
      width: piece.width,
      height: piece.height,
      backgroundColor: piece.color,
      borderTopRightRadius: piece.tilt,
      borderBottomLeftRadius: piece.tilt,
      opacity,
      transform: [
        { translateX: progress.interpolate({ inputRange: trajectory, outputRange: trajectory.map(t => width * piece.dx * (1 - (1 - t) ** 3)) }) },
        { translateY: progress.interpolate({ inputRange: trajectory, outputRange: trajectory.map(t => travel * (-4 * piece.rise * t * (1 - t) + piece.fall * t * t)) }) },
        { rotate: progress.interpolate({ inputRange: [0, 1], outputRange: ["0deg", `${piece.spin}deg`] }) },
        { scaleX: progress.interpolate({ inputRange: trajectory, outputRange: trajectory.map(t => 0.45 + 0.55 * Math.abs(Math.cos((t * 3 + index / 32) * Math.PI))) }) },
      ],
    }));
  }, [visible, width, height, progress]);

  if (!visible) return null;
  return (
    <View testID="sign-in-confetti" pointerEvents="none" accessible={false} accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={styles.overlay}>
      {particleStyles.map((style, index) => (
        <Animated.View key={index} style={[styles.paper, style]}/>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  overlay: { position: "absolute", top: 0, right: 0, bottom: 0, left: 0, overflow: "hidden", zIndex: 100 },
  paper: { position: "absolute", borderRadius: 1 },
});
