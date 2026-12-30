import React from "react";
import { Image, StyleSheet, Text, View, TouchableOpacity, useWindowDimensions } from "react-native";
import { colors, visual } from "../theme/tokens";
import { railwayArtwork, sscArtwork, heroArtwork } from "../theme/artwork";
import { welcomeArtwork } from "../features/auth/welcomeArtwork";

// Locally embedded, optimized raster illustration derived from approved Tayar artwork.
// Decorative only; meaningful content remains real accessible text.
const mentorArtwork = "data:image/png;base64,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";

export function GradientFill() {
  return <Image accessible={false} importantForAccessibility="no" source={welcomeArtwork.primaryGradient} resizeMode="stretch" fadeDuration={0} style={[StyleSheet.absoluteFill,{width:"100%",height:"100%"}]}/>;
}
export function CourseArtwork({id}:{id:string}) {
  return <Image accessible={false} importantForAccessibility="no" source={{uri:id.startsWith("rrb")?railwayArtwork:id.startsWith("ssc")?sscArtwork:mentorArtwork}} resizeMode="cover" style={{width:"100%",height:"100%"}}/>;
}
export function FeatureTile({glyph,label,tone=visual.lilac}:{glyph:string;label:string;tone?:string}) {
  return <View style={[s.feature,{backgroundColor:tone}]}><VisualTile glyph={glyph} tone={tone}/><Text style={s.featureLabel}>{label}</Text></View>;
}
export function WelcomeArtwork({compact=false}:{compact?:boolean}) {
  return <View style={[s.welcome,compact&&s.welcomeCompact]}><Image accessible={false} importantForAccessibility="no" source={{uri:mentorArtwork}} style={[s.welcomeArt,compact&&{height:84}]} resizeMode="contain"/><Text accessibilityRole="header" style={[s.welcomeTitle,compact&&s.welcomeTitleCompact]}>Your exam journey starts here</Text><Text style={s.welcomeBody}>Practice, learn and track your progress with verified learning tools.</Text>{!compact&&<View style={s.featureRow}><FeatureTile glyph="✓" label="Verified practice"/><FeatureTile glyph="✦" label="Smart revision" tone={visual.peach}/><FeatureTile glyph="↗" label="Track progress" tone={visual.mint}/></View>}</View>;
}
export function BrandMark() {
  return <View style={s.brandRow}><View accessible={false} style={s.brandIcon}><GradientFill/><Text style={s.brandGlyph}>T</Text></View><Text accessibilityRole="header" style={s.brand}>Tayar<Text style={{color:visual.violet}}>.ai</Text></Text></View>;
}
export function VisualTile({glyph, tone=visual.lilac}: {glyph:string; tone?:string}) {
  return <View accessible={false} accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[s.tile,{backgroundColor:tone}]}><Text style={s.tileGlyph}>{glyph}</Text></View>;
}
export function MentorBanner({title, description, action, onPress}: {title:string; description:string; action?:string; onPress?:()=>void}) {
  const {width,fontScale}=useWindowDimensions();
  const stacked=width<360||fontScale>1.3;
  return <View style={[s.banner,stacked&&{flexDirection:"column"}]}><GradientFill/><View style={s.bannerCopy}><Text style={s.bannerTitle}>{title}</Text><Text style={s.bannerText}>{description}</Text>{action&&onPress&&<TouchableOpacity accessibilityRole="button" onPress={onPress} style={s.cta}><Text style={s.ctaText}>{action}</Text></TouchableOpacity>}</View><Image accessible={false} source={{uri:heroArtwork}} style={[s.art,stacked&&{width:"100%",height:130}]} resizeMode="cover"/></View>;
}
const s=StyleSheet.create({
  welcome:{alignItems:"center",gap:12,marginBottom:16},
  welcomeCompact:{gap:8,marginBottom:12},
  welcomeTitleCompact:{fontSize:25,lineHeight:30},
  welcomeArt:{width:"100%",height:170},
  welcomeTitle:{color:colors.textPrimary,fontWeight:"900",fontSize:29,lineHeight:34,textAlign:"center"},
  welcomeBody:{color:colors.textSecondary,fontSize:15,lineHeight:22,textAlign:"center"},
  featureRow:{flexDirection:"row",flexWrap:"wrap",gap:8,justifyContent:"center",width:"100%"},
  feature:{flexGrow:1,flexBasis:92,minHeight:94,padding:9,borderRadius:18,alignItems:"center",justifyContent:"center",gap:5},
  featureLabel:{color:colors.textPrimary,fontSize:12,fontWeight:"800",textAlign:"center"},
  brandRow:{flexDirection:"row",alignItems:"center",gap:10,marginBottom:6},
  brandIcon:{overflow:"hidden",width:40,height:40,borderRadius:14,backgroundColor:visual.violet,alignItems:"center",justifyContent:"center"},
  brandGlyph:{color:visual.white,fontSize:28,fontWeight:"900"},
  brand:{color:colors.textPrimary,fontSize:25,fontWeight:"900",letterSpacing:-0.7},
  tile:{width:48,height:48,borderRadius:16,alignItems:"center",justifyContent:"center"},
  tileGlyph:{fontSize:25,color:visual.violetDeep,fontWeight:"800"},
  banner:{backgroundColor:visual.violetDeep,borderRadius:24,padding:18,marginBottom:20,flexDirection:"row",alignItems:"center",gap:8,overflow:"hidden"},
  bannerCopy:{flex:1,minWidth:0},bannerTitle:{color:visual.white,fontWeight:"900",fontSize:23,lineHeight:29},
  bannerText:{color:"#F0E9FF",fontSize:14,lineHeight:21,marginTop:8},
  art:{width:"46%",minWidth:106,height:140,borderRadius:16,alignSelf:"center"},
  cta:{minHeight:48,justifyContent:"center",alignSelf:"flex-start",backgroundColor:visual.white,borderRadius:16,paddingHorizontal:14,marginTop:12},
  ctaText:{color:visual.violetDeep,fontWeight:"800",fontSize:13},
});
