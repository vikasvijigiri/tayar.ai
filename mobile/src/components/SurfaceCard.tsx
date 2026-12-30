import React, { ReactNode } from "react";
import { StyleSheet, View, ViewStyle, StyleProp } from "react-native";
import { colors, radii, spacing, welcomeTheme } from "../theme/tokens";

type SurfaceCardProps = {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
};

/** Shared raised surface used for grouped learner content. */
export function SurfaceCard({ children, style }: SurfaceCardProps) {
  return <View style={[styles.card, style]}>{children}</View>;
}

const styles = StyleSheet.create({
  card: {
    padding: spacing.lg + 2,
    borderRadius: radii.lg + 1,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    marginBottom: spacing.xl,
    shadowColor: welcomeTheme.shadow, shadowOpacity: 0.15, shadowRadius: 7,
    shadowOffset: { width: 0, height: 4 }, elevation: 2,
  },
});
