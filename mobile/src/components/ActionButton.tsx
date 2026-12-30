import React from "react";
import { ActivityIndicator, StyleSheet, Text } from "react-native";
import { colors, radii, spacing, welcomeTheme } from "../theme/tokens";
import { MotionPressable } from "./PremiumMotion";
import { GradientFill } from "./PremiumVisuals";

type ActionButtonProps = {
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "danger";
  disabled?: boolean;
  loading?: boolean;
  accessibilityLabel?: string;
  testID?: string;
};

/** Consistent, screen-reader-labelled action control for learner workflows. */
export function ActionButton({
  label,
  onPress,
  variant = "primary",
  disabled = false,
  loading = false,
  accessibilityLabel,
  testID,
}: ActionButtonProps) {
  const primary = variant === "primary";
  const danger = variant === "danger";
  const spinnerColor = primary ? colors.background : danger ? colors.danger : colors.accentPrimary;
  return (
    <MotionPressable
      nativeAndroidFeedback
      accessibilityRole="button"
      testID={testID}
      accessibilityLabel={accessibilityLabel || label}
      accessibilityState={{ disabled: disabled || loading, busy: loading }}
      disabled={disabled || loading}
      onPress={onPress}
      style={[
        styles.base,
        primary ? styles.primary : danger ? styles.danger : styles.secondary,
        (disabled || loading) && styles.disabled,
      ]}
    >
      {primary && <GradientFill/>}
      <Text style={[styles.label, primary ? styles.primaryLabel : danger ? styles.dangerLabel : styles.secondaryLabel, loading && { opacity: 0 }]}>{label}</Text>
      {loading && <ActivityIndicator color={spinnerColor} style={StyleSheet.absoluteFill} />}
    </MotionPressable>
  );
}

const styles = StyleSheet.create({
  base: { alignItems: "center", justifyContent: "center", borderRadius: radii.pill, minHeight: 52, overflow: "hidden" },
  primary: { backgroundColor: colors.accentPrimary, borderWidth:1, borderColor:welcomeTheme.white, paddingVertical: 14, marginTop: 18 },
  secondary: { borderWidth: 1, borderColor: colors.border, backgroundColor:welcomeTheme.surface, paddingVertical: 12, paddingHorizontal: 14, marginTop: 12 },
  danger: { borderWidth: 1, borderColor: colors.danger, paddingVertical: 13, marginTop: spacing.lg },
  label: { fontSize: 15, fontWeight: "700" },
  primaryLabel: { color: "#FFFFFF", fontSize: 16, fontWeight: "800" },
  secondaryLabel: { color: colors.accentPrimary },
  dangerLabel: { color: colors.danger, fontWeight: "900" },
  disabled: { opacity: 0.65 },
});
