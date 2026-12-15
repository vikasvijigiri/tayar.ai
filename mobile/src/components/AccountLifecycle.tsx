import React, { useRef, useState } from "react";
import { Text } from "react-native";
import * as Crypto from "expo-crypto";
import { submitLifecycleRequest, type LifecycleAction, type LifecycleReceipt } from "../api/accountLifecycle";
import { colors } from "../theme/tokens";
import { ActionButton } from "./ActionButton";
import { FormField } from "./FormField";
import { SurfaceCard } from "./SurfaceCard";

export function AccountLifecycle({ baseUrl, token, onAccepted }: {
  baseUrl: string; token: string; onAccepted: (receipt: LifecycleReceipt) => Promise<void>;
}) {
  const [action, setAction] = useState<LifecycleAction | null>(null);
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const inFlight = useRef(false);
  const keys = useRef<Partial<Record<LifecycleAction, string>>>({});
  const expected = action === "deletion" ? "DELETE MY ACCOUNT" : "REQUEST ACCOUNT RECOVERY";
  const choose = (next: LifecycleAction) => {
    if (inFlight.current) return;
    setAction(next); setConfirmation(""); setMessage("");
  };
  const submit = async () => {
    if (!action || inFlight.current || confirmation !== expected) return;
    inFlight.current = true; setBusy(true); setMessage("");
    const key = keys.current[action] ?? Crypto.randomUUID();
    keys.current[action] = key;
    try {
      const receipt = await submitLifecycleRequest(baseUrl, token, action, key, confirmation);
      await onAccepted(receipt);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Request not confirmed.");
    } finally {
      inFlight.current = false; setBusy(false);
    }
  };
  return <SurfaceCard>
    <Text style={{color: colors.textPrimary, fontWeight:"800"}}>Account recovery and deletion</Text>
    <Text style={{color: colors.textSecondary}}>Sign out and sign in again immediately before requesting a change. Recovery requires review; deletion requests suspend access before erasure.</Text>
    <ActionButton label="Request account recovery" variant="secondary" disabled={busy} onPress={() => choose("recovery")} />
    <ActionButton label="Request account deletion" variant="danger" disabled={busy} onPress={() => choose("deletion")} />
    {action !== null && <>
      <Text style={{color: colors.textPrimary}}>Type {expected} to confirm. This request restricts account access.</Text>
      <FormField value={confirmation} onChangeText={setConfirmation} editable={!busy} accessibilityLabel="Account request confirmation" autoCapitalize="characters" />
      <ActionButton label="Submit account request" variant={action === "deletion" ? "danger" : "primary"} disabled={confirmation !== expected} loading={busy} onPress={submit} />
      <ActionButton label="Cancel" variant="secondary" disabled={busy} onPress={() => {setAction(null); setConfirmation("");}} />
    </>}
    {message !== "" && <Text accessibilityRole="alert" style={{color: colors.textPrimary}}>{message}</Text>}
  </SurfaceCard>;
}
