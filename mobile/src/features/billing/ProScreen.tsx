import React, { useState } from "react";
import { Text, TouchableOpacity, View, useWindowDimensions } from "react-native";
import {ActionButton} from "../../components/ActionButton";
import {GradientFill} from "../../components/PremiumVisuals";
import {ReferenceHeader, ReferenceBanner, reference as s} from "../../components/ReferenceScreen";
import {welcomeTheme} from "../../theme/tokens";
const plans=["Monthly","Annual"] as const;
const plannedPrice={Monthly:"₹99/month",Annual:"₹799/year"} as const;
/** Non-transactional membership preview. No live prices, order creation, or paid access without server/store configuration. */
export function ProScreen({onBack}:{onBack:()=>void}) {
 const [selected,setSelected]=useState<(typeof plans)[number]>("Annual");
 const {fontScale,width}=useWindowDimensions(), stacked=fontScale>1.2||width<340;
 const row=stacked?{gap:6}:{flexDirection:"row" as const,gap:6};
 return <View testID="pro-checkout-design-09">
  <ReferenceHeader onBack={onBack}/><ReferenceBanner title="Upgrade to Tayar Pro" description="Preview planned membership. Checkout is not live yet."/>
  <Text accessibilityRole="header" style={[s.heading,{marginBottom:6}]}>Choose a plan</Text>
  <View style={[row,{marginBottom:8}]}>{plans.map((plan,i)=><TouchableOpacity key={plan} accessibilityRole="button" accessibilityState={{selected:selected===plan}} accessibilityLabel={plan+" plan preview"} onPress={()=>setSelected(plan)} style={[s.card,{flex:1,minHeight:100,overflow:"hidden",backgroundColor:i===1?"#FFF1E2":"#F1E8FC",borderColor:selected===plan?welcomeTheme.accent:"#E7E1F1",marginBottom:0}]}>
   {selected===plan&&<GradientFill/>}<Text style={[s.heading,selected===plan&&{color:"#FFFFFF"}]}>{selected===plan?"✓ ":"○ "}{plan}</Text><Text style={[s.small,selected===plan&&{color:"#F4EBFF"}]}>Membership preview</Text><Text style={{fontSize:20,fontWeight:"900",color:selected===plan?"#FFFFFF":welcomeTheme.ink,marginTop:6}}>{`Planned ${plannedPrice[plan]}`}</Text><Text style={[s.small,selected===plan&&{color:"#FFFFFF"}]}>{selected===plan?"Selected":"Preview"}</Text>
  </TouchableOpacity>)}</View>
  <Text accessibilityRole="header" style={[s.heading,{marginBottom:6}]}>Planned membership features</Text>
  <View style={s.card}>{[["▤","Course access","✦","Learning tools"],["↗","Revision insights","★","Learning milestones"]].map(([a,b,c,d])=><View key={b} style={[row,{marginBottom:4}]}>{[[a,b],[c,d]].map(([glyph,label])=><View key={label} style={{flex:1,flexDirection:"row",alignItems:"center",gap:6,minHeight:37}}><Text style={{fontSize:20,color:welcomeTheme.accent}}>{glyph}</Text><Text style={[s.heading,{fontSize:12,flex:1}]}>{label}</Text></View>)}</View>)}<Text style={s.small}>Benefits and availability will be confirmed before launch.</Text></View>
  <Text accessibilityRole="header" style={[s.heading,{marginBottom:6}]}>Payment availability</Text>
  <View style={[row,{marginBottom:8}]}>{["UPI","Card","Banking"].map((name,i)=><View key={name} style={[s.card,{flex:1,alignItems:"center",backgroundColor:["#F1E8FC","#EAF2FF","#E8F8F0"][i],marginBottom:0}]}><Text style={{fontSize:19,color:welcomeTheme.accent}}>{["▰","▤","▦"][i]}</Text><Text style={s.heading}>{name}</Text><Text style={s.small}>Unavailable</Text></View>)}</View>
  <View style={[s.card,s.row]}><Text style={{fontSize:22,color:welcomeTheme.accent}}>%</Text><View style={{flex:1}}><Text accessibilityRole="header" style={s.heading}>Promo code</Text><Text style={s.small}>Available once checkout is enabled.</Text></View></View>
  <View style={s.card}><Text accessibilityRole="header" style={s.heading}>Order summary</Text><Text style={s.small}>Selected plan: {selected}</Text><Text style={s.small}>Subtotal: —   Discount: —   Tax: —</Text><Text style={s.heading}>Total: unavailable</Text><Text style={s.small}>No payment details are collected. Verified store pricing is required.</Text></View><ActionButton label="Purchases unavailable" disabled onPress={()=>{}}/>
 </View>;
}
