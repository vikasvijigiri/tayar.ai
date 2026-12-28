import React from "react";
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { FormField } from "../../components/FormField";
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
  const { width, fontScale } = useWindowDimensions();
  const showSparks = width >= 350 && fontScale <= 1.1;
  return (
    <View style={styles.page}>
      <View style={styles.brand}>
        <Image source={{uri:art.header}} resizeMode="stretch" style={StyleSheet.absoluteFill} accessible={false} importantForAccessibility="no"/>
        <Artwork uri={art.brand} style={styles.brandIcon}/>
        <Text style={styles.brandName}>Tayar.ai</Text>
      </View>
      <Artwork uri={art.hero} style={styles.hero}/>
      <View style={styles.content}>
        <View style={styles.headingWrap}>
          <Text accessibilityRole="header" style={styles.heading}>Your exam journey{"\n"}starts here</Text>
          {showSparks && <Artwork uri={art.titleSpark} style={styles.titleSpark}/>}
        </View>
        <Text style={styles.subtitle}>Practice, learn, and track your progress with AI-powered tools to ace your exams.</Text>
        <View style={styles.tiles}>
          {features.map(feature => (
            <View key={feature.label} style={[styles.tile, { backgroundColor: feature.color }]}>
              <Artwork uri={feature.image} style={styles.tileImage}/>
              <Text accessibilityLabel={feature.label} style={styles.tileText}>{feature.label.replace(" ", "\n")}</Text>
            </View>
          ))}
        </View>
        <FormField variant="welcome-phone" testID="auth-phone" accessibilityLabel="Indian phone number" value={phone} onChangeText={value => onPhoneChange(nationalPhone(value))} placeholder="Enter your phone number" keyboardType="phone-pad" textContentType="telephoneNumber" autoComplete="tel-national" editable={!busy} onSubmitEditing={onContinue} returnKeyType="go"/>
        <View style={styles.continueWrap}>
        <Pressable accessibilityRole="button" accessibilityLabel="Continue" accessibilityState={{disabled: busy, busy}} disabled={busy} onPress={onContinue} android_ripple={{color:"#FFFFFF33", foreground:true}} style={({pressed}) => [styles.continue, busy && styles.disabled, pressed && styles.pressed]}>
          <GradientFill/>
          {busy ? <ActivityIndicator color="#FFFFFF"/> : <Text style={styles.continueText}>Continue  →</Text>}
        </Pressable>
        {showSparks && <View pointerEvents="none" style={styles.buttonSparkWrap}><Artwork uri={art.buttonSpark} style={styles.buttonSpark}/></View>}
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel="Continue with Google" accessibilityState={{disabled: busy, busy}} disabled={busy} onPress={onGoogle} android_ripple={{color:"#6B27E71A", foreground:true}} style={({pressed}) => [styles.google, busy && styles.disabled, pressed && styles.pressed]}>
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
  page: { width: "100%", maxWidth: 500, alignSelf: "center", backgroundColor: welcomeBackground },
  brand: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, minHeight: 46, paddingTop: 7, overflow: "hidden" },
  brandIcon: { width: 35, height: 35 },
  brandName: { color: ink, fontSize: 28, fontWeight: "900", letterSpacing: -1 },
  hero: { width: "100%", aspectRatio: 941 / 452, maxHeight: 190 },
  content: { paddingHorizontal: 26, alignItems: "stretch" },
  headingWrap: { position: "relative" },
  titleSpark: { position: "absolute", width: 23, height: 25, right: "13%", bottom: 0 },
  heading: { color: ink, fontSize: 30, lineHeight: 32, fontWeight: "900", textAlign: "center", letterSpacing: -1.1, marginTop: 2 },
  subtitle: { color: "#485777", fontSize: 13, lineHeight: 16, textAlign: "center", marginTop: 5, marginBottom: 12 },
  tiles: { flexDirection: "row", gap: 7, alignItems: "stretch", marginBottom: 15 },
  tile: { flex: 1, minWidth: 0, paddingVertical: 6, paddingHorizontal: 4, borderRadius: 17, borderWidth: 1, borderColor: "#FFFFFF", alignItems: "center", justifyContent: "center", elevation: 2, shadowColor: "#A28CC7", shadowOpacity: 0.17, shadowRadius: 4, shadowOffset: { width: 0, height: 3 } },
  tileImage: { width: "95%", maxWidth: 84, aspectRatio: 1.35 },
  tileText: { color: ink, fontSize: 13, lineHeight: 14, fontWeight: "800", textAlign: "center" },
  continueWrap: { marginTop: 12 },
  buttonSparkWrap: { position: "absolute", top: -12, right: -4 },
  buttonSpark: { width: 27, height: 21 },
  continue: { minHeight: 49, borderRadius: 28, overflow: "hidden", justifyContent: "center", alignItems: "center", backgroundColor: "#6B27E7", borderWidth: 1, borderColor: "#FFFFFF" },
  continueText: { color: "#FFFFFF", fontSize: 17, fontWeight: "800", textAlign: "center", padding: 9 },
  google: { overflow: "hidden", minHeight: 48, flexDirection: "row", borderRadius: 26, marginTop: 8, gap: 9, paddingHorizontal: 10, paddingVertical: 7, backgroundColor: "#FCF9FF", borderWidth: 1, borderColor: "#E6DBF9", justifyContent: "center", alignItems: "center", elevation: 1 },
  googleIcon: { width: 22, height: 22 },
  googleText: { fontSize: 14, fontWeight: "800", color: ink, flexShrink: 1, textAlign: "center" },
  disabled: { opacity: 0.65 },
  pressed: { opacity: 0.86 },
  message: { fontSize: 13, lineHeight: 18, marginTop: 8, textAlign: "center" },
  wave: { width: "100%", aspectRatio: 941 / 59, marginTop: 8 },
  footer: { flexDirection: "row", alignItems: "center", backgroundColor: "#E9DDF9", paddingHorizontal: 24, paddingTop: 4, paddingBottom: 14, minHeight: 55 },
  footerItem: { flex: 1, flexDirection: "row", gap: 4, alignItems: "center", justifyContent: "center", borderRightWidth: 1, borderRightColor: "#C9B0FA", paddingHorizontal: 3 },
  lastFooter: { borderRightWidth: 0 },
  footerIcon: { width: 22, height: 24 },
  footerText: { fontSize: 10, lineHeight: 13, color: "#273153", flexShrink: 1 },
});
