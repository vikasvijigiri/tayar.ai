import React from "react";
import { Text, View } from "react-native";
import { s } from "../theme/appStyles";
import { visual } from "../theme/tokens";
import { VisualTile } from "./PremiumVisuals";
export function Metric({label,value,color}:{label:string;value:string;color:string}) {
  const time=label.includes("TIME"), accuracy=label.includes("ACCURACY");
  const tone=time?visual.peach:accuracy?visual.sky:visual.mint;
  return <View style={[s.metric,{backgroundColor:tone}]}><VisualTile glyph={time?"◷":accuracy?"◎":"↗"} tone={tone}/><Text style={[s.metricValue,{color}]}>{value}</Text><Text style={s.metricLabel}>{label}</Text></View>;
}
