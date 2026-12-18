import React, { useRef, useState } from "react";
import { Text } from "react-native";
import * as Crypto from "expo-crypto";
import * as SecureStore from "expo-secure-store";
import { lifecycleUser, reauthenticateGoogle, startPhoneReauthentication, finishPhoneReauthentication } from "../auth/firebase";
import { submitLifecycleRequest, type LifecycleAction, type LifecycleReceipt } from "../api/accountLifecycle";
import { colors } from "../theme/tokens";
import { ActionButton } from "./ActionButton";
import { FormField } from "./FormField";
import { SurfaceCard } from "./SurfaceCard";
import { VisualTile } from "./PremiumVisuals";

export function AccountLifecycle({ baseUrl, token, onAccepted }: {
  baseUrl: string; token: string; onAccepted: (receipt: LifecycleReceipt) => Promise<void>;
}) {
  const [action, setAction] = useState<LifecycleAction | null>(null);
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const inFlight = useRef(false);
  const [verificationId, setVerificationId] = useState("");
  const [code, setCode] = useState("");
  const [phoneUid, setPhoneUid] = useState("");
  const [method, setMethod] = useState<"google" | "phone">("google");
  const expected = action === "deletion" ? "DELETE MY ACCOUNT" : "REQUEST ACCOUNT RECOVERY";
  const choose = (next: LifecycleAction) => {
    if (inFlight.current) return;
    setAction(next); setConfirmation(""); setMessage(""); setVerificationId(""); setCode(""); setPhoneUid("");
  };
  const readReceipts = async () => {
    if (inFlight.current) return;
    inFlight.current = true; setBusy(true); setMessage("");
    try {
      const user = await lifecycleUser(token);
      const messages: string[] = [];
      for (const kind of ["deletion", "recovery"] as const) {
        const scope = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, baseUrl + "|" + user.uid + "|" + kind);
        const raw = await SecureStore.getItemAsync("tayar_lifecycle_" + scope + "_receipt");
        if (!raw) continue;
        const receipt = JSON.parse(raw);
        if (typeof receipt.request_id === "string" && /^[0-9a-f-]{36}$/i.test(receipt.request_id) &&
            receipt.status === (kind === "deletion" ? "pending" : "review")) {
          messages.push(kind + ": " + receipt.request_id + " (" + receipt.status + " at submission)");
        }
      }
      setMessage(messages.length ? messages.join("\n") : "No saved receipts for this account.");
    } catch { setMessage("Could not read receipts. Sign in again."); }
    finally {inFlight.current = false; setBusy(false);}
  };
  const submit = async () => {
    if (!action || inFlight.current || confirmation !== expected) return;
    inFlight.current = true; setBusy(true); setMessage("");
    try {
      const user = await lifecycleUser(token);
      let fresh: string;
      if (method === "phone") {
        if (!verificationId) {
          setVerificationId(await startPhoneReauthentication(user));
          setPhoneUid(user.uid);
          setMessage("Enter the SMS verification code.");
          return;
        }
        if (phoneUid !== user.uid) throw new Error("Account changed.");
        fresh = await finishPhoneReauthentication(user, verificationId, code);
        setVerificationId(""); setCode("");
      } else {
        fresh = await reauthenticateGoogle(user);
      }
      const scope = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, baseUrl + "|" + user.uid + "|" + action);
      const storageKey = "tayar_lifecycle_" + scope;
      const key = await SecureStore.getItemAsync(storageKey) ?? Crypto.randomUUID();
      await SecureStore.setItemAsync(storageKey, key);
      const receipt = await submitLifecycleRequest(baseUrl, fresh, action, key, confirmation);
      // Receipt storage failure must not undo a server-confirmed access restriction.
      await SecureStore.setItemAsync(storageKey + "_receipt", JSON.stringify(receipt)).catch(() => {
        // Server acceptance is authoritative; receipt remains available to the sign-out screen.
        setMessage("Request accepted. Local receipt storage is unavailable.");
      });
      await onAccepted(receipt);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Request not confirmed.");
    } finally {
      inFlight.current = false; setBusy(false);
    }
  };
  return <SurfaceCard>
    <VisualTile glyph="⚙"/>
    <Text style={{color: colors.textPrimary, fontWeight:"800"}}>Account recovery and deletion</Text>
    <Text style={{color: colors.textSecondary}}>Confirm your identity with your linked sign-in provider before requesting a change. Recovery requires review; deletion requests suspend access before erasure.</Text>
    <ActionButton label="View saved request receipts" variant="secondary" disabled={busy} onPress={readReceipts} />
    <ActionButton label="Request account recovery" variant="secondary" disabled={busy} onPress={() => choose("recovery")} />
    <ActionButton label="Request account deletion" variant="danger" disabled={busy} onPress={() => choose("deletion")} />
    {action !== null && <>
      <Text style={{color: colors.textPrimary}}>Type {expected} to confirm. This request restricts account access.</Text>
      <FormField value={confirmation} onChangeText={setConfirmation} editable={!busy} accessibilityLabel="Account request confirmation" autoCapitalize="characters" />
      <ActionButton label="Confirm with Google" variant="secondary" disabled={busy} onPress={() => {setMethod("google"); setVerificationId(""); setCode("");}} />
      <ActionButton label="Confirm with phone" variant="secondary" disabled={busy} onPress={() => {setMethod("phone"); setVerificationId(""); setCode("");}} />
      <Text style={{color: colors.textSecondary}}>Selected verification: {method}</Text>
      {method === "phone" && verificationId !== "" && <FormField value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} accessibilityLabel="Account verification SMS code" editable={!busy} />}
      <ActionButton label={method === "phone" && !verificationId ? "Send verification code" : "Submit account request"} variant={action === "deletion" ? "danger" : "primary"} disabled={confirmation !== expected || (method === "phone" && verificationId !== "" && code.length !== 6)} loading={busy} onPress={submit} />
      <ActionButton label="Cancel" variant="secondary" disabled={busy} onPress={() => {setAction(null); setConfirmation("");}} />
    </>}
    {message !== "" && <Text accessibilityRole="alert" style={{color: colors.textPrimary}}>{message}</Text>}
  </SurfaceCard>;
}
