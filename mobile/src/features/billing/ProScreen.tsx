import React, { useState } from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { ActionButton } from "../../components/ActionButton";
import { MentorBanner, FeatureTile, VisualTile, GradientFill } from "../../components/PremiumVisuals";
import { SurfaceCard } from "../../components/SurfaceCard";
import { colors, visual } from "../../theme/tokens";

const plans=["Monthly","Annual"] as const;
const plannedPrice = {Monthly: "₹99/month", Annual: "₹799/year"} as const;
/** Non-transactional membership preview. No live prices, order creation, or paid access without server/store configuration. */
export function ProScreen({onBack}:{onBack:()=>void}) {
  const [selected,setSelected]=useState<(typeof plans)[number]>("Annual");
  return <>
    <ActionButton label="← Back to profile" onPress={onBack} variant="secondary"/>
    <MentorBanner title="Upgrade to Tayar Pro" description="Explore the planned monthly and annual memberships. Checkout is not live yet."/>
    <Text accessibilityRole="header" style={s.title}>Choose a plan</Text>
    <View style={s.row}>{plans.map((plan,i)=><TouchableOpacity accessibilityRole="button" accessibilityState={{selected:selected===plan}} accessibilityLabel={plan+" plan preview"} key={plan} onPress={()=>setSelected(plan)} style={[s.plan,{backgroundColor:i===1?visual.peach:visual.lilac},selected===plan&&s.selected]}>{selected===plan&&<GradientFill/>}<VisualTile glyph="▦"/><Text style={[s.planTitle,selected===plan&&s.white]}>{plan}</Text><Text style={[s.body,selected===plan&&s.white]}>Planned {plannedPrice[plan]}</Text><Text style={[s.body,selected===plan&&s.white]}>{selected===plan?"✓ Selected":"Preview"}</Text></TouchableOpacity>)}</View>
    <SurfaceCard><Text accessibilityRole="header" style={s.title}>Planned membership features</Text><View style={s.row}><FeatureTile glyph="▤" label="Course access"/><FeatureTile glyph="✦" tone={visual.sky} label="Learning tools"/><FeatureTile glyph="↗" tone={visual.mint} label="Revision insights"/><FeatureTile glyph="★" tone={visual.peach} label="Learning milestones"/></View><Text style={s.body}>Benefits and availability will be confirmed before launch.</Text></SurfaceCard>
    <SurfaceCard><VisualTile glyph="▣" tone={visual.mint}/><Text accessibilityRole="header" style={s.title}>Payment availability</Text><Text style={s.body}>Secure checkout is not enabled. No payment details are collected on this screen.</Text><View style={s.row}><FeatureTile glyph="▣" label="UPI · unavailable"/><FeatureTile glyph="▤" tone={visual.sky} label="Card · unavailable"/><FeatureTile glyph="▦" tone={visual.mint} label="Banking · unavailable"/></View><Text style={s.body}>Payment methods depend on the configured store or eligible checkout provider.</Text></SurfaceCard>
    <SurfaceCard><VisualTile glyph="%" tone={visual.rose}/><Text accessibilityRole="header" style={s.title}>Promo code</Text><Text style={s.body}>Available once checkout is enabled.</Text></SurfaceCard><SurfaceCard><Text accessibilityRole="header" style={s.title}>Order summary</Text><Text style={s.body}>Selected plan: {selected}</Text><Text style={s.body}>Subtotal: —</Text><Text style={s.body}>Discount: —</Text><Text style={s.body}>Tax: —</Text><Text style={s.body}>Total: unavailable until the store returns a verified price.</Text><ActionButton label="Purchases unavailable" disabled onPress={()=>{}}/></SurfaceCard>
  </>;
}
const s=StyleSheet.create({title:{fontSize:19,fontWeight:"900",color:colors.textPrimary,marginBottom:12},row:{flexDirection:"row",flexWrap:"wrap",gap:8,marginBottom:12},plan:{overflow:"hidden",flexBasis:96,flexGrow:1,borderRadius:20,padding:12,borderWidth:2,borderColor:colors.border,gap:5,minHeight:112},selected:{borderColor:colors.accentPrimary},white:{color:visual.white},planTitle:{fontSize:16,fontWeight:"900",color:colors.textPrimary},body:{fontSize:14,lineHeight:21,color:colors.textSecondary}});
