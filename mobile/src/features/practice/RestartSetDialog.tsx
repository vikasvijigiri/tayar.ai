import React from "react";
import { Modal, ScrollView, StyleSheet, Text, View } from "react-native";
import { ActionButton } from "../../components/ActionButton";
import { s } from "../../theme/appStyles";
import { colors, radii, spacing } from "../../theme/tokens";

/** Modal-local scrolling keeps the confirmation usable at large font sizes. */
export function RestartSetDialog({disabled, onConfirm, onDismiss}: {
  disabled: boolean; onConfirm: () => void; onDismiss: () => void;
}) {
  return (
    <Modal transparent animationType="none" visible onRequestClose={onDismiss}>
      <View style={styles.backdrop}>
        <ScrollView contentContainerStyle={styles.dialogContainer} keyboardShouldPersistTaps="handled">
          <View accessibilityViewIsModal style={styles.dialog}>
            <Text testID="practice-restart-title" accessibilityRole="header" style={s.cardTitle}>Start a new set?</Text>
            <Text style={s.body}>Your saved answers will remain in your history. The current set will be replaced.</Text>
            <ActionButton testID="practice-restart-confirm" label="Start new set" disabled={disabled} onPress={onConfirm}/>
            <ActionButton testID="practice-restart-cancel" label="Cancel" variant="secondary" onPress={onDismiss}/>
          </View>
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: colors.overlay },
  dialogContainer: { flexGrow: 1, justifyContent: "center", alignItems: "center", padding: spacing.lg },
  dialog: { width: "100%", maxWidth: 440, padding: spacing.xl, borderRadius: radii.lg, backgroundColor: colors.surface },
});
