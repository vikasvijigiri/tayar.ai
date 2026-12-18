import React from "react";
import { Text, View } from "react-native";
import { s } from "../theme/appStyles";
export function Metric({label,value,color}:{label:string,value:string,color:string}) {
  return <View style={s.metric}><View style={{width:7,height:7,borderRadius:4,backgroundColor:color,marginBottom:10}}/><Text style={s.metricLabel}>{label}</Text><Text style={s.metricValue}>{value}</Text></View>;
}
