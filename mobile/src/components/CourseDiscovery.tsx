import React, { useState } from "react";
import { ActivityIndicator, Modal, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View, useWindowDimensions } from "react-native";
import type { Course } from "../domain/contracts";
import { colors, visual } from "../theme/tokens";
import { ActionButton } from "./ActionButton";
import { MentorBanner, VisualTile } from "./PremiumVisuals";
import { SafeAreaView } from "react-native-safe-area-context";

const palettes=[visual.lilac,visual.peach,visual.sky,visual.mint,visual.rose];
const glyphs=["▤","✦","◎","↗","▣"];
export function CourseDiscovery({courses,compact=false,onPractice,status="ready",onRetry}:{courses:Course[];compact?:boolean;onPractice:(course:Course)=>void;status?:"loading"|"ready"|"error";onRetry?:()=>void}) {
  const [query,setQuery]=useState("");
  const [selectedId,setSelectedId]=useState<string|null>(null);
  const selected=courses.find(course=>course.id===selectedId) ?? null;
  const {width,fontScale}=useWindowDimensions();
  const shown=courses.filter(c=>(c.title+" "+c.subtitle+" "+c.description).toLowerCase().includes(query.trim().toLowerCase()));
  const horizontal=compact&&fontScale<=1.3&&width>=360;
  return <View style={s.root}>
    {!compact&&<TextInput value={query} onChangeText={setQuery} placeholder="Search courses and exams" placeholderTextColor={colors.textSecondary} accessibilityLabel="Search courses and exams" style={s.search}/>}
    {status==="loading"?<View style={s.empty}><ActivityIndicator color={colors.accentPrimary}/><Text accessibilityLiveRegion="polite" style={s.body}>Loading courses…</Text></View>:status==="error"?<View style={s.empty}><VisualTile glyph="↻"/><Text accessibilityLiveRegion="polite" style={s.title}>Course catalogue unavailable</Text><Text style={s.body}>Check your connection and try again.</Text>{onRetry&&<ActionButton label="Retry courses" onPress={onRetry}/>}</View>:!shown.length?<View style={s.empty}><VisualTile glyph="▤"/><Text style={s.title}>No matching courses</Text><Text style={s.body}>{query.trim()?"Try a different search.":"No courses in this selection yet."}</Text></View>:
    <ScrollView horizontal={horizontal} scrollEnabled={horizontal} nestedScrollEnabled={horizontal} showsHorizontalScrollIndicator={false} contentContainerStyle={horizontal?s.rail:s.stack}>
      {shown.map((course,i)=><TouchableOpacity key={course.id} accessibilityRole="button" accessibilityLabel={"View "+course.title+" course details"} onPress={()=>setSelectedId(course.id)} style={[s.card,horizontal&&s.horizontalCard]}>
        <View style={[s.cover,{backgroundColor:palettes[i%palettes.length]}]}><Text style={s.coverGlyph} accessible={false}>{glyphs[i%glyphs.length]}</Text><View style={s.coverCircle}/></View>
        <View style={s.cardBody}><Text style={s.state}>{course.status==="published"?"AVAILABLE":"COMING SOON"}</Text><Text style={s.title}>{course.title}</Text><Text style={s.body}>{course.subtitle}</Text><Text style={s.meta}>{course.status==="published"?course.question_count+" verified questions":"Planned course"}  ›</Text></View>
      </TouchableOpacity>)}
    </ScrollView>}
    {selected&&status==="ready"&&<Modal visible animationType="slide" onRequestClose={()=>setSelectedId(null)}>
      <SafeAreaView style={s.modal} edges={["top","bottom"]}><ScrollView contentContainerStyle={s.modalBody}>
        <ActionButton label="← Back to courses" variant="secondary" onPress={()=>setSelectedId(null)}/>
        {selected&&<><MentorBanner title={selected.title} description={selected.subtitle}/><View style={s.empty}><VisualTile glyph="▤" tone={visual.sky}/><Text accessibilityRole="header" style={s.title}>Course overview</Text><Text style={s.body}>{selected.description}</Text><Text style={s.meta}>{selected.status==="published"?selected.question_count+" source-verified questions":"Not yet available for enrolment"}</Text></View>
          {selected.status==="published"&&selected.id==="rrb_ntpc"?<ActionButton label="Start verified practice →" onPress={()=>{setSelectedId(null);onPractice(selected);}}/>:<Text style={s.body}>Practice will become available after the source-verified question bank is published.</Text>}
        </>}
      </ScrollView></SafeAreaView>
    </Modal>}
  </View>;
}
const s=StyleSheet.create({
  root:{marginBottom:20},search:{minHeight:48,borderWidth:1,borderColor:colors.border,backgroundColor:colors.surface,borderRadius:18,paddingHorizontal:16,color:colors.textPrimary,marginBottom:16,fontSize:15},
  rail:{gap:12,paddingBottom:8},stack:{gap:12},card:{borderWidth:1,borderColor:colors.border,borderRadius:22,backgroundColor:colors.surface,overflow:"hidden"},horizontalCard:{width:210},
  cover:{height:104,justifyContent:"center",alignItems:"center",overflow:"hidden"},coverGlyph:{fontSize:54,fontWeight:"900",color:visual.violetDeep,zIndex:1},coverCircle:{position:"absolute",width:156,height:156,borderRadius:78,backgroundColor:"#FFFFFF77",right:-25,top:10},
  cardBody:{padding:14,gap:6},state:{fontSize:11,fontWeight:"800",color:visual.violetDeep},title:{color:colors.textPrimary,fontSize:19,fontWeight:"900"},body:{color:colors.textSecondary,fontSize:14,lineHeight:21},meta:{color:colors.accentPrimary,fontSize:13,fontWeight:"800"},
  empty:{padding:18,borderRadius:22,backgroundColor:colors.surface,borderWidth:1,borderColor:colors.border,gap:8},modal:{flex:1,backgroundColor:colors.background},modalBody:{padding:20,gap:16},
});
