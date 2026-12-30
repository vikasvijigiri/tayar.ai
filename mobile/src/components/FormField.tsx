import React, { useId } from "react";
import {
  Platform,
  StyleSheet,
  Text,
  TextInput,
  TextInputProps,
  View,
} from "react-native";
import { colors, radii, spacing, typography } from "../theme/tokens";

type FormFieldProps = Pick<
  TextInputProps,
  | "value"
  | "onChangeText"
  | "placeholder"
  | "keyboardType"
  | "textContentType"
  | "autoCapitalize"
  | "autoCorrect"
  | "editable"
  | "onSubmitEditing"
  | "returnKeyType"
  | "maxLength"
  | "autoComplete"
  | "accessibilityLabel"
  | "accessibilityHint"
  | "testID"
> & { variant?: "standard" | "welcome-phone"; welcomeHeight?: number; welcomeVisualHeight?: number; welcomeScale?: number };

export function FormField({
  value,
  onChangeText,
  placeholder,
  keyboardType = "default",
  textContentType,
  autoCapitalize = "none",
  autoCorrect = false,
  editable = true,
  onSubmitEditing,
  returnKeyType = "done",
  maxLength,
  autoComplete,
  variant = "standard",
  welcomeHeight = 48,
  welcomeVisualHeight,
  welcomeScale = 0.414,
  accessibilityLabel,
  accessibilityHint,
  testID,
}: FormFieldProps) {
  const generatedId = useId();
  const label = accessibilityLabel || placeholder;
  const labelId = `${testID || generatedId}-label`;
  const welcome = variant === "welcome-phone";
  // Android EditText must expose its editable value, not a competing contentDescription.
  return (
    <View style={welcome ? [styles.welcomeRow,{minHeight:Math.max(50,welcomeHeight),paddingHorizontal:43*welcomeScale,gap:24*welcomeScale}] : styles.container}>
      {welcome ? <>
        <View pointerEvents="none" accessible={false} importantForAccessibility="no" style={[styles.welcomeBorder,{height:welcomeVisualHeight??welcomeHeight,borderRadius:38*welcomeScale}]}/>
        <View style={[styles.phoneIcon,{marginRight:13*welcomeScale}]} accessible={false} importantForAccessibility="no"><View style={styles.phoneDot}/></View>
        <Text nativeID={labelId} accessibilityLabel={label} style={[styles.prefix,{fontSize:30*welcomeScale,minWidth:99*welcomeScale}]}>+91</Text>
        <View pointerEvents="none" accessible={false} importantForAccessibility="no" style={[styles.verticalRule,{height:44*welcomeScale,marginRight:-6*welcomeScale}]}/>
      </> : !!label && <Text nativeID={labelId} style={styles.label}>{label}</Text>}
      <TextInput
        value={value}
        onChangeText={onChangeText}
        placeholder={placeholder}
        placeholderTextColor={welcome ? "#555F83" : colors.textSecondary}
        keyboardType={keyboardType}
        textContentType={textContentType}
        autoCapitalize={autoCapitalize}
        autoCorrect={autoCorrect}
        editable={editable}
        onSubmitEditing={onSubmitEditing}
        returnKeyType={returnKeyType}
        maxLength={maxLength}
        autoComplete={autoComplete}
        accessibilityLabel={Platform.OS === "android" ? undefined : label}
        accessibilityLabelledBy={Platform.OS === "android" && label ? labelId : undefined}
        accessibilityHint={Platform.OS === "android" ? undefined : accessibilityHint}
        testID={testID}
        selectionColor={colors.accentPrimary}
        cursorColor={colors.accentPrimary}
        style={welcome ? [styles.welcomeInput,{minHeight:Math.max(48,welcomeHeight-2),fontSize:30*welcomeScale}] : styles.input}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  welcomeRow: { minHeight: 48, flexDirection: "row", alignItems: "center", paddingHorizontal: 14, gap: 10 },
  welcomeBorder:{position:"absolute",left:0,right:0,alignSelf:"center",borderWidth:1,borderColor:"#B6A1F3",backgroundColor:"#FAF7FE"},
  phoneIcon: { width: 12, height: 18, borderWidth: 1.6, borderColor: "#080A25", borderRadius: 3, justifyContent: "flex-end", alignItems: "center", paddingBottom: 2 },
  phoneDot: { height: 2, width: 2, backgroundColor: "#080A25", borderRadius: 1 },
  prefix: { color: "#080A25", fontSize: 14, fontWeight: "800" },
  verticalRule: { width: 1, height: 22, backgroundColor: "#C9B5F2" },
  welcomeInput: { flex: 1, minWidth: 0, minHeight: 48, paddingVertical: 8, fontSize: 14, color: "#080A25" },
  container: {
    minHeight: 56,
    justifyContent: "center",
    marginBottom: spacing.sm,
  },
  label: {
    color: colors.textPrimary,
    fontSize: typography.small,
    fontWeight: "700",
    marginBottom: spacing.xs,
  },
  input: {
    minHeight: 56,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceRaised,
    color: colors.textPrimary,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    fontSize: typography.body,
    fontWeight: "600",
  },
});

