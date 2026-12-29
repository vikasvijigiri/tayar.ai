import React from "react";
import { ActivityIndicator, Image, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { MotionPressable } from "../../components/PremiumMotion";
import { FormField } from "../../components/FormField";
import { welcomeArtwork as art } from "./welcomeArtwork";

export const welcomeBackground = "#F6F0FC";
const ink = "#080A25";
type Props = {
  phone: string; onPhoneChange: (digits: string) => void; onContinue: () => void;
  onGoogle: () => void; busy: boolean; message?: string; error?: boolean;
  availableHeight?: number;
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

/** Reference art is 941 × 1672. Compress vertical decoration—not touch targets—on short displays. */
export function welcomeMetrics(width: number, availableHeight: number, fontScale: number) {
  const w = Math.min(Math.max(width, 1), 500);
  const x = w / 941;
  const y = Math.min(x, Math.max(0.30, availableHeight / 1672));
  const type = x;
  const largeText=fontScale>1.15;
  const phoneVisual=Math.max(95*y,largeText?50*fontScale:0), primaryVisual=Math.max(102*y,largeText?48*fontScale:0), googleVisual=Math.max(93*y,largeText?48*fontScale:0);
  const phone=Math.max(50,phoneVisual), primary=Math.max(48,primaryVisual), google=Math.max(48,googleVisual);
  return {
    w, x, y, type, gutter: 65 * x,
    hero: 561 * y, tileHeight: 257 * y,
    phone, primary, google, phoneVisual, primaryVisual, googleVisual,
    tilesGap:Math.max(0,45*y-(phone-phoneVisual)/2),
    primaryGap:Math.max(0,34*y-(phone-phoneVisual)/2-(primary-primaryVisual)/2),
    googleGap:Math.max(0,22*y-(primary-primaryVisual)/2-(google-googleVisual)/2),
    waveGap:Math.max(0,24*y-(google-googleVisual)/2),
    roomy: fontScale <= 1.15,
  };
}

function Art({ uri, style, resizeMode = "contain" }: { uri: string; style: React.ComponentProps<typeof Image>["style"]; resizeMode?: "contain" | "stretch" | "cover" }) {
  return <Image source={{ uri }} style={style} resizeMode={resizeMode} accessible={false} importantForAccessibility="no"/>;
}

export function WelcomeSignIn({ phone, onPhoneChange, onContinue, onGoogle, busy, message, error, availableHeight }: Props) {
  const { width, height, fontScale } = useWindowDimensions();
  const m = welcomeMetrics(width, availableHeight ?? height, fontScale);
  const { x, y, type: t } = m;
  const showSparks = width >= 350 && m.roomy;
  return (
    <View style={[styles.page, { width: m.w }]}>
      {/* One continuous original illustration eliminates the previous crop seam and blank right edge. */}
      <Image source={{uri: art.brandHero}} resizeMode="stretch" style={{width:"100%",height:m.hero}} accessibilityRole="image" accessibilityLabel="Tayar.ai — student learning with an AI companion"/>
      <View style={[styles.content, { paddingHorizontal: m.gutter }]}>
        <View style={styles.headingWrap}>
          <Text accessibilityRole="header" accessibilityLabel="Your exam journey starts here" testID="welcome-heading" style={[styles.heading, {fontSize:75*t,lineHeight:79*Math.max(y,t*0.91)}]}>Your exam journey{"\n"}starts here</Text>
          {showSparks && <Art uri={art.titleSpark} style={{position:"absolute",width:56*x,height:65*x,right:135*x,bottom:0}}/>}
        </View>
        <Text style={[styles.subtitle, {fontSize:30*t,lineHeight:37*Math.max(y,t*0.91),marginTop:19*y,marginBottom:37*y}]}>Practice, learn, and track your progress with{"\n"}AI-powered tools to ace your exams.</Text>
        <View style={[styles.tiles, {gap:14*x,marginBottom:m.tilesGap}]}>
          {features.map(feature => (
            <View key={feature.label} style={[styles.tile,{backgroundColor:feature.color,minHeight:m.tileHeight,borderRadius:40*x,paddingVertical:10*y}]}>
              <Art uri={feature.image} style={{width:"81%",height:155*y}}/>
              <Text accessibilityLabel={feature.label} style={[styles.tileText,{fontSize:30*t,lineHeight:32*t,marginTop:5*y}]}>{feature.label.replace(" ", "\n")}</Text>
            </View>
          ))}
        </View>
        <FormField variant="welcome-phone" welcomeHeight={m.phone} welcomeVisualHeight={m.phoneVisual} welcomeScale={x} testID="auth-phone" accessibilityLabel="Indian phone number" value={phone} onChangeText={value => onPhoneChange(nationalPhone(value))} placeholder="Enter your phone number" keyboardType="phone-pad" textContentType="telephoneNumber" autoComplete="tel-national" editable={!busy} onSubmitEditing={onContinue} returnKeyType="go"/>
        <View style={{marginTop:m.primaryGap}}>
          <MotionPressable accessibilityRole="button" accessibilityLabel="Continue" accessibilityState={{disabled: busy, busy}} disabled={busy} onPress={onContinue} android_ripple={{color:"#FFFFFF33",foreground:true}} style={[styles.buttonHit,{minHeight:m.primary,borderRadius:m.primary/2},busy&&styles.disabled]}>
            <View pointerEvents="none" style={[styles.continue,{position:"absolute",left:0,right:0,height:m.primaryVisual,borderRadius:m.primaryVisual/2}]}><Art uri={art.primaryGradient} style={StyleSheet.absoluteFill} resizeMode="stretch"/></View>
            {busy ? <ActivityIndicator color="#FFFFFF"/> : <View style={styles.primaryLabel}><Text style={[styles.continueText,{fontSize:39*t}]}>Continue</Text><Text style={[styles.arrow,{fontSize:42*t,marginLeft:26*x}]} accessible={false}>→</Text></View>}
          </MotionPressable>
          {showSparks&&<View pointerEvents="none" style={{position:"absolute",top:-27*y,right:-10*x}}><Art uri={art.buttonSpark} style={{width:63*x,height:48*y}}/></View>}
        </View>
        <MotionPressable accessibilityRole="button" accessibilityLabel="Continue with Google" accessibilityState={{disabled:busy,busy}} disabled={busy} onPress={onGoogle} android_ripple={{color:"#6B27E71A",foreground:true}} style={[styles.buttonHit,{minHeight:m.google,borderRadius:m.google/2,marginTop:m.googleGap},busy&&styles.disabled]}>
          <View pointerEvents="none" style={[styles.google,{position:"absolute",left:0,right:0,height:m.googleVisual,borderRadius:m.googleVisual/2}]}/><View style={[styles.primaryLabel,{gap:26*x}]}><Art uri={art.google} style={{width:45*x,height:45*x}}/>
          <Text style={[styles.googleText,{fontSize:32*t}]}>Continue with Google</Text></View>
        </MotionPressable>
        {!!message&&<Text accessibilityRole="alert" style={[styles.message,{color:error?"#9C2342":"#226446"}]}>{message}</Text>}
      </View>
      <Art uri={art.wave} resizeMode="stretch" style={{width:"100%",height:59*y,marginTop:m.waveGap}}/>
      <View style={[styles.footer,{paddingHorizontal:67*x,paddingTop:4*y,paddingBottom:43*y}]}>
        {[{icon:art.shield,label:"Source-verified\npractice"},{icon:art.people,label:"Personal\nprogress"},{icon:art.lock,label:"Secure &\nprivate"}].map((item,i)=>(
          <View key={item.label} style={[styles.footerItem,i===2&&styles.lastFooter,{gap:12*x}]}>
            <Art uri={item.icon} style={{width:47*x,height:51*x}}/><Text style={[styles.footerText,{fontSize:22*t,lineHeight:28*t}]}>{item.label}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}
const styles = StyleSheet.create({
  page:{maxWidth:500,alignSelf:"center",backgroundColor:welcomeBackground},
  content:{alignItems:"stretch"},
  headingWrap:{position:"relative"},
  heading:{color:ink,fontWeight:"900",textAlign:"center",letterSpacing:-0.7,includeFontPadding:false},
  subtitle:{color:"#485777",textAlign:"center",includeFontPadding:false},
  tiles:{flexDirection:"row",alignItems:"stretch"},
  tile:{flex:1,minWidth:0,paddingHorizontal:3,borderWidth:1,borderColor:"#FFFFFF",alignItems:"center",justifyContent:"center",elevation:2,shadowColor:"#A28CC7",shadowOpacity:0.17,shadowRadius:5,shadowOffset:{width:0,height:4}},
  tileText:{color:ink,fontWeight:"800",textAlign:"center",includeFontPadding:false},
  buttonHit:{justifyContent:"center",alignItems:"center"},
  continue:{overflow:"hidden",justifyContent:"center",alignItems:"center",backgroundColor:"#6B27E7",borderWidth:1,borderColor:"#FFFFFF",elevation:2,shadowColor:"#884AF3"},
  primaryLabel:{flexDirection:"row",alignItems:"center",justifyContent:"center",paddingHorizontal:8,paddingVertical:5},
  continueText:{color:"#FFFFFF",fontWeight:"800",textAlign:"center",includeFontPadding:false},
  arrow:{color:"#FFFFFF",fontWeight:"700",includeFontPadding:false},
  google:{overflow:"hidden",flexDirection:"row",paddingHorizontal:10,paddingVertical:7,backgroundColor:"#FCF9FF",borderWidth:1,borderColor:"#E6DBF9",justifyContent:"center",alignItems:"center",elevation:2,shadowColor:"#AE91E9"},
  googleText:{fontWeight:"800",color:ink,flexShrink:1,textAlign:"center",includeFontPadding:false},
  disabled:{opacity:.65},
  message:{fontSize:13,lineHeight:18,marginTop:8,textAlign:"center"},
  footer:{flexDirection:"row",alignItems:"center",backgroundColor:"#E9DDF9"},
  footerItem:{flex:1,flexDirection:"row",alignItems:"center",justifyContent:"center",borderRightWidth:1,borderRightColor:"#C9B0FA",paddingHorizontal:3},
  lastFooter:{borderRightWidth:0},
  footerText:{color:"#273153",flexShrink:1,includeFontPadding:false},
});
