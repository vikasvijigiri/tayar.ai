import React from "react";
import { Text, View } from "react-native";
import { ActionButton } from "../../components/ActionButton";
import { s } from "../../theme/appStyles";

/** Confirm in the same scrolling surface, so the result and history stay visible. */
export function RestartSetConfirmation({disabled, onConfirm, onDismiss}: {
  disabled: boolean; onConfirm: () => void; onDismiss: () => void;
}) {
  return (
    <View style={s.hintPanel}>
      <Text testID="practice-restart-title" accessibilityRole="header" style={s.cardTitle}>Start a new set?</Text>
      <Text style={s.body}>Your saved answers will remain in your history. The current set will be replaced.</Text>
      <ActionButton testID="practice-restart-confirm" label="Start new set" disabled={disabled} onPress={onConfirm}/>
      <ActionButton testID="practice-restart-cancel" label="Cancel" variant="secondary" onPress={onDismiss}/>
    </View>
  );
}
