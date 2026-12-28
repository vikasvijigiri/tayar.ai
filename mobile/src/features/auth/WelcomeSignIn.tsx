import React from "react";
import { ActivityIndicator, Image, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { GradientFill } from "../../components/PremiumVisuals";
import { welcomeArtwork as art } from "./welcomeArtwork";

export const welcomeBackground = "#F6F0FC";
const ink = "#080A25";

type Props = {
  phone: string;
  onPhoneChange: (digits: string) => void;
  onContinue: () => void;
  onGoogle: () => void;
  busy: boolean;
  message?: string;
  error?: boolean;
};

export function nationalPhone(value: string): string {
  const digits = value.replace(/\D/g, "");
  return (digits.length > 10 && digits.startsWith("91") ? digits.slice(2) : digits).slice(0, 10);
}

const features = [
  { label: "Verified practice", image: art.verified, color: "#F1E4FB" },
  { label: "Smart revision", image: art.revision, color: "#FFF0DF" },
  { label: "Track progress", image: art.progress, color: "#DDF9EF" },
];

function Artwork({ uri, style }: { uri: string; style: React.ComponentProps<typeof Image>["style"] }) {
  return <Image source={{ uri }} style={style} resizeMode="contain" accessible={false} importantForAccessibility="no"/>;
}

export function WelcomeSignIn({ phone, onPhoneChange, onContinue, onGoogle, busy, message, error }: Props) {
  return (
    <View style={styles.page}>
      <View style={styles.brand}>
        <Artwork uri={art.brand} style={styles.brandIcon}/>
        <Text style={styles.brandName}>Tayar.ai</Text>
      </View>
      <Artwork uri={art.hero} style={styles.hero}/>
      <View style={styles.content}>
        <Text accessibilityRole="header" style={styles.heading}>Your exam journey{"\n"}starts here</Text>
        <Text style={styles.subtitle}>Practice, learn, and track your progress with AI-powered tools to ace your exams.</Text>
        <View style={styles.tiles}>
          {features.map(feature => (
            <View key={feature.label} style={[styles.tile, { backgroundColor: feature.color }]}>
              <Artwork uri={feature.image} style={styles.tileImage}/>
              <Text style={styles.tileText}>{feature.label}</Text>
            </View>
          ))}
        </View>
        <View style={styles.phoneRow}>
          <View style={styles.phoneIcon} accessible={false} importantForAccessibility="no"><View style={styles.phoneDot}/></View>
          <Text style={styles.prefix} nativeID="welcome-phone-label" accessibilityLabel="Indian phone number, country code +91">+91</Text>
          <View style={styles.verticalRule}/>
          <TextInput testID="auth-phone" accessibilityLabel={Platform.OS === "android" ? undefined : "Indian phone number"} accessibilityLabelledBy={Platform.OS === "android" ? "welcome-phone-label" : undefined} value={phone} onChangeText={value => onPhoneChange(nationalPhone(value))} placeholder="Enter your phone number" placeholderTextColor="#555F83" selectionColor="#8D54EE" cursorColor="#6B27E7" keyboardType="phone-pad" textContentType="telephoneNumber" autoComplete="tel-national" editable={!busy} onSubmitEditing={onContinue} returnKeyType="go" style={styles.input}/>
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel="Continue" accessibilityState={{disabled: busy, busy}} disabled={busy} onPress={onContinue} style={({pressed}) => [styles.continue, busy && styles.disabled, pressed && styles.pressed]}>
          <GradientFill/>
          {busy ? <ActivityIndicator color="#FFFFFF"/> : <Text style={styles.continueText}>Continue  →</Text>}
        </Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel="Continue with Google" accessibilityState={{disabled: busy, busy}} disabled={busy} onPress={onGoogle} style={({pressed}) => [styles.google, busy && styles.disabled, pressed && styles.pressed]}>
          <Artwork uri={art.google} style={styles.googleIcon}/>
          <Text style={styles.googleText}>Continue with Google</Text>
        </Pressable>
        {!!message && <Text accessibilityRole="alert" style={[styles.message, { color: error ? "#9C2342" : "#226446" }]}>{message}</Text>}
      </View>
      <Artwork uri={art.wave} style={styles.wave}/>
      <View style={styles.footer}>
        <View style={styles.footerItem}><Artwork uri={art.shield} style={styles.footerIcon}/><Text style={styles.footerText}>Source-verified{"\n"}practice</Text></View>
        <View style={styles.footerItem}><Artwork uri={art.people} style={styles.footerIcon}/><Text style={styles.footerText}>Personal{"\n"}progress</Text></View>
        <View style={[styles.footerItem, styles.lastFooter]}><Artwork uri={art.lock} style={styles.footerIcon}/><Text style={styles.footerText}>Secure{"\n"}sign-in</Text></View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { width: "100%", maxWidth: 500, alignSelf: "center", backgroundColor: welcomeBackground, paddingTop: 14 },
  brand: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, minHeight: 36 },
  brandIcon: { width: 35, height: 35 },
  brandName: { color: ink, fontSize: 28, fontWeight: "900", letterSpacing: -1 },
  hero: { width: "100%", aspectRatio: 941 / 452 },
  content: { paddingHorizontal: 26, alignItems: "stretch" },
  heading: { color: ink, fontSize: 30, lineHeight: 34, fontWeight: "900", textAlign: "center", letterSpacing: -1.1, marginTop: 3 },
  subtitle: { color: "#485777", fontSize: 14, lineHeight: 18, textAlign: "center", marginTop: 6, marginBottom: 16 },
  tiles: { flexDirection: "row", gap: 7, alignItems: "stretch", marginBottom: 18 },
  tile: { flex: 1, minWidth: 0, paddingVertical: 8, paddingHorizontal: 4, borderRadius: 17, borderWidth: 1, borderColor: "#FFFFFF", alignItems: "center", justifyContent: "center", elevation: 2, shadowColor: "#A28CC7", shadowOpacity: 0.17, shadowRadius: 4, shadowOffset: { width: 0, height: 3 } },
  tileImage: { width: "95%", maxWidth: 90, aspectRatio: 1.25 },
  tileText: { color: ink, fontSize: 13, lineHeight: 16, fontWeight: "800", textAlign: "center" },
  phoneRow: { minHeight: 48, borderRadius: 16, borderWidth: 1, borderColor: "#B6A1F3", backgroundColor: "#FAF7FE", flexDirection: "row", alignItems: "center", paddingHorizontal: 14, gap: 10 },
  phoneIcon: { width: 12, height: 18, borderWidth: 1.6, borderColor: ink, borderRadius: 3, justifyContent: "flex-end", alignItems: "center", paddingBottom: 2 },
  phoneDot: { height: 2, width: 2, backgroundColor: ink, borderRadius: 1 },
  prefix: { color: ink, fontSize: 14, fontWeight: "800" },
  verticalRule: { width: 1, height: 22, backgroundColor: "#C9B5F2" },
  input: { flex: 1, minWidth: 0, minHeight: 48, paddingVertical: 8, fontSize: 14, color: ink },
  continue: { minHeight: 49, marginTop: 12, borderRadius: 28, overflow: "hidden", justifyContent: "center", alignItems: "center", backgroundColor: "#6B27E7", borderWidth: 1, borderColor: "#FFFFFF" },
  continueText: { color: "#FFFFFF", fontSize: 17, fontWeight: "800", textAlign: "center", padding: 9 },
  google: { minHeight: 48, flexDirection: "row", borderRadius: 26, marginTop: 8, gap: 9, paddingHorizontal: 10, paddingVertical: 7, backgroundColor: "#FCF9FF", borderWidth: 1, borderColor: "#E6DBF9", justifyContent: "center", alignItems: "center", elevation: 1 },
  googleIcon: { width: 22, height: 22 },
  googleText: { fontSize: 14, fontWeight: "800", color: ink, flexShrink: 1, textAlign: "center" },
  disabled: { opacity: 0.65 },
  pressed: { opacity: 0.85, transform: [{ scale: 0.985 }] },
  message: { fontSize: 13, lineHeight: 18, marginTop: 8, textAlign: "center" },
  wave: { width: "100%", aspectRatio: 941 / 59, marginTop: 8 },
  footer: { flexDirection: "row", alignItems: "center", backgroundColor: "#E9DDF9", paddingHorizontal: 24, paddingTop: 4, paddingBottom: 14, minHeight: 55 },
  footerItem: { flex: 1, flexDirection: "row", gap: 4, alignItems: "center", justifyContent: "center", borderRightWidth: 1, borderRightColor: "#C9B0FA", paddingHorizontal: 3 },
  lastFooter: { borderRightWidth: 0 },
  footerIcon: { width: 22, height: 24 },
  footerText: { fontSize: 10, lineHeight: 13, color: "#273153", flexShrink: 1 },
});
