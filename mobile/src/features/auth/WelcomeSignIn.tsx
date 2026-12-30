import React from "react";
import { ActivityIndicator, Image, Platform, StyleSheet, Text, View, useWindowDimensions, type ImageSourcePropType } from "react-native";
import { MotionPressable } from "../../components/PremiumMotion";
import { FormField } from "../../components/FormField";
import { welcomeArtwork as art } from "./welcomeArtwork";

export const welcomeBackground = "#F6F0FC";
const ink = "#080A25";
const nativeWelcomeFont = {fontFamily:"TayarWelcomeBold",fontWeight:"normal" as const,letterSpacing:0};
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
  { label: "Verified practice", image: art.verified, color: "#F2E3FC", width:265 },
  { label: "Smart revision", image: art.revision, color: "#FEEFE5", width:256 },
  { label: "Track progress", image: art.progress, color: "#DCFBEF", width:251 },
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
    hero: 561 * y, tileHeight: 257 * y, tileArtHeight:170*y,
    phone, primary, google, phoneVisual, primaryVisual, googleVisual,
    tilesGap:Math.max(0,48*y-(phone-phoneVisual)/2),
    primaryGap:Math.max(0,34*y-(phone-phoneVisual)/2-(primary-primaryVisual)/2),
    googleGap:Math.max(0,22*y-(primary-primaryVisual)/2-(google-googleVisual)/2),
    waveGap:Math.max(0,6*y-(google-googleVisual)/2),
    roomy: fontScale <= 1.15,
  };
}

function Art({ source, style, resizeMode = "contain" }: { source: ImageSourcePropType; style: React.ComponentProps<typeof Image>["style"]; resizeMode?: "contain" | "stretch" | "cover" }) {
  return <Image source={source} style={style} resizeMode={resizeMode} fadeDuration={0} accessible={false} importantForAccessibility="no"/>;
}

// Static decoration does not need to reconcile on every phone keystroke or validation result.
const WelcomeIntro=React.memo(function WelcomeIntro({m,showSparks}:{m:ReturnType<typeof welcomeMetrics>;showSparks:boolean}) {
  const {x,y,type:t}=m;
  const customFont=Platform.OS==="android"&&m.roomy;
  return <>
        <View style={styles.headingWrap}>
          <Text accessibilityRole="header" accessibilityLabel="Your exam journey starts here" testID="welcome-heading" style={[styles.heading, customFont&&nativeWelcomeFont, {fontSize:(customFont?68:74)*t,lineHeight:m.roomy?Math.max(75*y,70*t):82*t,transform:m.roomy?(customFont?[{scaleX:0.97},{scaleY:0.99}]:[{scaleX:1.066},{scaleY:0.94}]):undefined}]}>Your exam journey{"\n"}starts here</Text>
          {showSparks && <Art source={art.titleSpark} style={{position:"absolute",width:56*x,height:65*x,right:140*x,bottom:4*y}}/>}
        </View>
        <Text style={[styles.subtitle, {fontSize:29.5*t,lineHeight:m.roomy?Math.max(38*y,33*t):38*t,marginTop:4*y,marginBottom:37*y,transform:m.roomy?[{scaleX:1.085},{scaleY:0.92}]:undefined}]}>Practice, learn, and track your progress with{"\n"}AI-powered tools to ace your exams.</Text>
        <View style={[styles.tiles, {gap:11*x,marginHorizontal:9*x,marginBottom:m.tilesGap}]}>
          {features.map(feature => (
            <View key={feature.label} style={[styles.tile,{backgroundColor:feature.color,flex:feature.width,minHeight:m.tileHeight,borderRadius:38*x,paddingBottom:7*y}]}>
              <Art source={feature.image} resizeMode="stretch" style={{width:"100%",height:m.tileArtHeight,borderTopLeftRadius:38*x,borderTopRightRadius:38*x}}/>
              <Text accessibilityLabel={feature.label} style={[styles.tileText,{fontSize:27.5*t,lineHeight:m.roomy?Math.max(30*y,28*t):34*t,marginTop:4*y,transform:m.roomy?[{scaleX:1.03}]:undefined}]}>{feature.label.replace(" ", "\n")}</Text>
              <View pointerEvents="none" accessible={false} importantForAccessibility="no" style={[StyleSheet.absoluteFill,{borderWidth:Math.max(0.7,1.6*x),borderColor:"#FFFFFFD9",borderRadius:38*x}]}/>
            </View>
          ))}
        </View>
  </>;
});

export function WelcomeSignIn({ phone, onPhoneChange, onContinue, onGoogle, busy, message, error, availableHeight }: Props) {
  const { width, height, fontScale } = useWindowDimensions();
  const m = React.useMemo(()=>welcomeMetrics(width, availableHeight ?? height, fontScale),[width,availableHeight,height,fontScale]);
  const { x, y, type: t } = m;
  const showSparks = width >= 350 && m.roomy;
  const customFont=Platform.OS==="android"&&m.roomy;
  return (
    <View style={[styles.page, { width: m.w }]}>
      {/* One continuous original illustration eliminates the previous crop seam and blank right edge. */}
      <Image source={art.brandHero} resizeMode="stretch" fadeDuration={0} style={{width:"100%",height:m.hero,transform:[{translateY:y}]}} accessible={true} accessibilityRole="image" accessibilityLabel="Tayar.ai — student learning with an AI companion"/>
      <View style={[styles.content, { paddingHorizontal: m.gutter }]}>
        <WelcomeIntro m={m} showSparks={showSparks}/>
        <FormField variant="welcome-phone" welcomeHeight={m.phone} welcomeVisualHeight={m.phoneVisual} welcomeScale={x} testID="auth-phone" accessibilityLabel="Indian phone number" value={phone} onChangeText={value => onPhoneChange(nationalPhone(value))} placeholder="Enter your phone number" keyboardType="phone-pad" textContentType="telephoneNumber" autoComplete="tel-national" editable={!busy} onSubmitEditing={onContinue} returnKeyType="go"/>
        <View style={{marginTop:m.primaryGap,marginRight:m.roomy?15*x:0}}>
          <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Continue" accessibilityState={{disabled: busy, busy}} disabled={busy} onPress={onContinue} android_ripple={{color:"#FFFFFF33",foreground:true}} style={[styles.buttonHit,{minHeight:m.primary,borderRadius:m.primary/2},busy&&styles.disabled]}>
            <View pointerEvents="none" style={[styles.continue,{position:"absolute",left:0,right:0,height:m.primaryVisual,borderRadius:m.primaryVisual/2}]}><Art source={art.primaryGradient} style={[StyleSheet.absoluteFill,{width:"100%",height:"100%"}]} resizeMode="stretch"/></View>
            {busy ? <ActivityIndicator color="#FFFFFF"/> : <View style={[styles.primaryLabel,m.roomy&&{transform:[{translateX:8*x}]}]}><Text style={[styles.continueText,customFont&&nativeWelcomeFont,{fontSize:(customFont?37:38)*t,lineHeight:customFont?48*t:undefined,transform:m.roomy?(customFont?[{scaleX:0.99},{scaleY:0.94},{translateY:-2*y}]:[{scaleX:1.04},{scaleY:0.94}]):undefined}]}>Continue</Text><View accessible={false} importantForAccessibility="no" style={{width:44*x,height:32*y,marginLeft:28*x,justifyContent:"center"}}><View style={{width:37*x,height:4*x,borderRadius:2*x,backgroundColor:"#FFFFFF"}}/><View style={{position:"absolute",right:5*x,width:17*x,height:17*x,borderTopWidth:4*x,borderRightWidth:4*x,borderColor:"#FFFFFF",transform:[{rotate:"45deg"}]}}/></View></View>}
          </MotionPressable>
          {showSparks&&<View pointerEvents="none" style={{position:"absolute",top:-27*y,right:-10*x}}><Art source={art.buttonSpark} style={{width:63*x,height:48*y}}/></View>}
        </View>
        <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Continue with Google" accessibilityState={{disabled:busy,busy}} disabled={busy} onPress={onGoogle} android_ripple={{color:"#6B27E71A",foreground:true}} style={[styles.buttonHit,{minHeight:m.google,borderRadius:m.google/2,marginTop:m.googleGap},busy&&styles.disabled]}>
          <View pointerEvents="none" style={[styles.google,{position:"absolute",left:0,right:0,height:m.googleVisual,borderRadius:m.googleVisual/2}]}/><View style={[styles.primaryLabel,{gap:26*x}]}><Art source={art.google} style={{width:52*x,height:52*x}}/>
          <Text style={[styles.googleText,customFont&&nativeWelcomeFont,{fontSize:(customFont?30:31.5)*t,lineHeight:customFont?40*t:undefined,transform:m.roomy?(customFont?[{scaleY:0.94},{translateY:-2*y}]:[{scaleX:1.06},{scaleY:0.96}]):undefined}]}>Continue with Google</Text></View>
        </MotionPressable>
        {!!message&&<Text accessibilityRole="alert" style={[styles.message,{color:error?"#9C2342":"#226446"}]}>{message}</Text>}
      </View>
      <View testID="welcome-footer-surface" style={[styles.footerSurface,{marginTop:m.waveGap}]}>
        <Art source={art.footerBackground} resizeMode="stretch" style={[StyleSheet.absoluteFill,{width:"100%",height:"100%"}]}/>
        <View style={[styles.footer,{paddingHorizontal:67*x,paddingTop:63*y,paddingBottom:57*y}]}>
        {[{icon:art.shield,label:"Source-verified\npractice"},{icon:art.people,label:"Personal\nprogress"},{icon:art.lock,label:"Secure &\nprivate"}].map((item,i)=>(
          <View key={item.label} style={[styles.footerItem,i===2&&styles.lastFooter,{flex:[282,306,219][i],gap:12*x}]}>
            <Art source={item.icon} style={{width:51*x,height:55*x}}/><Text style={[styles.footerText,{fontSize:22*t,lineHeight:28*t}]}>{item.label}</Text>
          </View>
        ))}
        </View>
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
  tile:{minWidth:0,alignItems:"center",justifyContent:"flex-start",elevation:2,shadowColor:"#A28CC7",shadowOpacity:0.17,shadowRadius:5,shadowOffset:{width:0,height:4}},
  tileText:{color:ink,fontWeight:"800",textAlign:"center",includeFontPadding:false},
  buttonHit:{justifyContent:"center",alignItems:"center"},
  continue:{overflow:"hidden",justifyContent:"center",alignItems:"center",backgroundColor:"#6B27E7",borderWidth:1,borderColor:"#FFFFFF",elevation:2,shadowColor:"#884AF3"},
  primaryLabel:{flexDirection:"row",alignItems:"center",justifyContent:"center",paddingHorizontal:8,paddingVertical:5},
  continueText:{color:"#FFFFFF",fontWeight:"800",textAlign:"center",includeFontPadding:false},
  google:{overflow:"hidden",flexDirection:"row",paddingHorizontal:10,paddingVertical:7,backgroundColor:"#FCF9FF",borderWidth:1,borderColor:"#E6DBF9",justifyContent:"center",alignItems:"center",elevation:2,shadowColor:"#AE91E9"},
  googleText:{fontWeight:"800",color:ink,flexShrink:1,textAlign:"center",includeFontPadding:false},
  disabled:{opacity:.65},
  message:{fontSize:13,lineHeight:18,marginTop:8,textAlign:"center"},
  footerSurface:{backgroundColor:"#E9DDF9"},
  footer:{flexDirection:"row",alignItems:"center"},
  footerItem:{flex:1,flexDirection:"row",alignItems:"center",justifyContent:"center",borderRightWidth:1,borderRightColor:"#C9B0FA",paddingHorizontal:3},
  lastFooter:{borderRightWidth:0},
  footerText:{color:"#273153",flexShrink:1,includeFontPadding:false},
});
