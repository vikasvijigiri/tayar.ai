import React, { ReactNode } from "react";
import { StyleSheet, Text, View } from "react-native";
import { colors, typography, visual } from "../theme/tokens";
import { VisualTile } from "./PremiumVisuals";

type PageHeaderProps = {
  eyebrow: string;
  title: string;
  description: string;
  leadingContent?: ReactNode;
  compact?: boolean;
};

/** Shared accessible heading hierarchy for learner-facing screens. */
export function PageHeader({ eyebrow, title, description, leadingContent, compact = false }: PageHeaderProps) {
  return (
    <View style={styles.container} accessible={false}>
      <View style={styles.kickerRow}><VisualTile glyph={eyebrow.includes("GROWTH") ? "↗" : eyebrow.includes("REVISION") ? "↻" : eyebrow.includes("SUPPORT") || eyebrow.includes("SERVICE") ? "⚙" : eyebrow.includes("LIBRARY") ? "▤" : "✦"} tone={visual.lilac}/><Text style={styles.eyebrow}>{eyebrow}</Text></View>
      {leadingContent}
      <Text accessibilityRole="header" style={[styles.title, compact && styles.titleCompact]}>
        {title}
      </Text>
      <Text style={styles.description}>{description}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { marginBottom: 0 },
  kickerRow: { flexDirection: "row", alignItems: "center", gap: 10, marginBottom: 12 },
  eyebrow: {
    color: colors.accentPrimary,
    fontSize: typography.caption - 1,
    fontWeight: "800",
    letterSpacing: 1.7,
    flex: 1,
  },
  title: {
    color: colors.textPrimary,
    fontSize: 35,
    lineHeight: 40,
    fontWeight: "800",
    letterSpacing: -1,
  },
  titleCompact: { fontSize: 30, lineHeight: 36, letterSpacing: -0.6 },
  description: {
    color: colors.textSecondary,
    fontSize: 14,
    lineHeight: 21,
    marginTop: 10,
    marginBottom: 22,
  },
});
