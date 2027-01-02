import React from "react";
import {Image, StyleSheet, Text, TouchableOpacity, View, useWindowDimensions} from "react-native";
import {GradientFill} from "./PremiumVisuals";
import {welcomeTheme, layout} from "../theme/tokens";
const brand=require("../features/home/assets/brand.jpg");
const mentor=require("../features/home/assets/mentor-wide-clean.jpg");
export const reference = StyleSheet.create({
  header:{flexDirection:"row",alignItems:"center",gap:7,minHeight:34,marginBottom:5},
  brand:{width:22,height:22,borderRadius:4},
  brandName:{fontSize:18,fontWeight:"900",color:welcomeTheme.ink,flex:1},
  title:{fontSize:22,lineHeight:27,fontWeight:"900",color:welcomeTheme.ink},
  description:{fontSize:11,lineHeight:15,color:welcomeTheme.secondary},
  card:{backgroundColor:"#FDFBFF",borderColor:"#E7E1F1",borderWidth:1,borderRadius:14,padding:10,marginBottom:8},
  heading:{fontSize:14,fontWeight:"900",color:welcomeTheme.ink},
  small:{fontSize:11,lineHeight:15,color:welcomeTheme.secondary},
  link:{fontSize:11,fontWeight:"800",color:welcomeTheme.accent},
  row:{flexDirection:"row",gap:7,alignItems:"center"},
  banner:{borderRadius:14,overflow:"hidden",backgroundColor:"#6E28D9",flexDirection:"row",minHeight:94,marginBottom:8},
  bannerCopy:{padding:9,flex:1,justifyContent:"center",gap:3},
  bannerTitle:{fontSize:19,lineHeight:23,fontWeight:"900",color:"#FFFFFF"},
  bannerText:{fontSize:11,lineHeight:15,color:"#F4EBFF"},
  bannerAction:{alignSelf:"flex-start",justifyContent:"center",minHeight:layout.minimumTouchTarget,paddingHorizontal:9,borderRadius:14,backgroundColor:"#FFFFFF"},
  bannerArt:{width:"48%",alignSelf:"stretch"},
});
export function ReferenceHeader({title,description,onBack}:{title?:string;description?:string;onBack?:()=>void}) {
 return <View style={{marginBottom:7}}><View style={reference.header}>{onBack&&<TouchableOpacity accessibilityRole="button" accessibilityLabel="Back to profile" onPress={onBack} style={{width:48,minHeight:48,justifyContent:"center"}}><Text style={reference.link}>‹ Back</Text></TouchableOpacity>}<Image source={brand} style={reference.brand} accessible={false}/><Text style={reference.brandName}>Tayar.ai</Text></View>{title&&<Text accessibilityRole="header" style={reference.title}>{title}</Text>}{description&&<Text style={reference.description}>{description}</Text>}</View>;
}
export function ReferenceBanner({title,description,action,onPress}:{title:string;description:string;action?:string;onPress?:()=>void}) {
 const {fontScale,width}=useWindowDimensions();
 const stack=fontScale>1.2||width<340;
 return <View style={[reference.banner,stack&&{flexDirection:"column"}]}><GradientFill/><View style={reference.bannerCopy}><Text style={reference.bannerTitle}>{title}</Text><Text style={reference.bannerText}>{description}</Text>{action&&onPress&&<TouchableOpacity accessibilityRole="button" onPress={onPress} style={reference.bannerAction}><Text style={reference.link}>{action}</Text></TouchableOpacity>}</View><Image source={mentor} accessible={false} fadeDuration={0} resizeMode="cover" style={[reference.bannerArt,stack&&{width:"100%",height:100}]}/></View>;
}
