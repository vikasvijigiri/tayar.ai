import React, { useState } from "react";
import { ActivityIndicator, Image, Modal, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import type { Course } from "../domain/contracts";
import { colors, visual } from "../theme/tokens";
import { MotionPressable, useMotionAllowed } from "./PremiumMotion";
import { ActionButton } from "./ActionButton";
import { FormField } from "./FormField";
import { MentorBanner, VisualTile, CourseArtwork, FeatureTile } from "./PremiumVisuals";
import { SafeAreaView } from "react-native-safe-area-context";

const todayArt=[require("../features/home/assets/course-1.jpg"),require("../features/home/assets/course-2.jpg"),require("../features/home/assets/course-3.jpg"),require("../features/home/assets/course-4.jpg")];
const learnArt:Record<string,number>={rrb_ntpc:require("../features/learn/assets/rrb.jpg"),ssc_cgl:require("../features/learn/assets/ssc.jpg"),ssc_chsl:require("../features/learn/assets/foundation.jpg")};
const palettes=[visual.lilac,visual.peach,visual.sky,visual.mint,visual.rose];
export function CourseDiscovery({courses,compact=false,todayDesign=false,learnDesign=false,externalQuery,onPractice,status="ready",onRetry}:{courses:Course[];compact?:boolean;todayDesign?:boolean;learnDesign?:boolean;externalQuery?:string;onPractice:(course:Course)=>void;status?:"loading"|"ready"|"error";onRetry?:()=>void}) {
  const motionAllowed=useMotionAllowed();
  const [query,setQuery]=useState("");
  const [selectedId,setSelectedId]=useState<string|null>(null);
  const selected=courses.find(course=>course.id===selectedId) ?? null;
  const {width,fontScale}=useWindowDimensions();
  const todayCardWidth=Math.min(128,Math.max(76,Math.floor((width-2*Math.max(12,(width<360?16:width<600?20:24)-6)-18)/4)));
  const activeQuery=externalQuery??query;
  const shown=courses.filter(c=>(c.title+" "+c.subtitle+" "+c.description).toLowerCase().includes(activeQuery.trim().toLowerCase()));
  const horizontal=compact&&fontScale<=1.3&&width>=360;
  const twoColumns=!compact&&width>=360&&fontScale<=1.25;
  return <View style={[s.root,(todayDesign||learnDesign)&&{marginBottom:0}]}>
    {!compact&&!learnDesign&&<FormField value={query} onChangeText={setQuery} placeholder="Search courses and exams" accessibilityLabel="Search courses and exams" testID="course-search"/>}
    {status==="loading"?<View style={s.empty}><ActivityIndicator color={colors.accentPrimary}/><Text accessibilityLiveRegion="polite" style={s.body}>Loading courses…</Text></View>:status==="error"?<View style={s.empty}><VisualTile glyph="↻"/><Text accessibilityLiveRegion="polite" style={s.title}>Course catalogue unavailable</Text><Text style={s.body}>Check your connection and try again.</Text>{onRetry&&<ActionButton label="Retry courses" onPress={onRetry}/>}</View>:!shown.length?<View style={s.empty}><VisualTile glyph="▤"/><Text style={s.title}>No matching courses</Text><Text style={s.body}>{activeQuery.trim()?"Try a different search.":"No courses in this selection yet."}</Text></View>:
    <ScrollView horizontal={horizontal} scrollEnabled={horizontal} nestedScrollEnabled={horizontal} showsHorizontalScrollIndicator={false} contentContainerStyle={horizontal?(todayDesign?s.todayRail:s.rail):twoColumns?s.grid:s.stack}>
      {shown.map((course,i)=><MotionPressable nativeAndroidFeedback key={course.id} accessibilityRole="button" accessibilityLabel={"View "+course.title+" course details"} onPress={()=>setSelectedId(course.id)} style={[s.card,horizontal&&s.horizontalCard,twoColumns&&s.gridCard,(todayDesign||learnDesign)&&s.todayCard,todayDesign&&horizontal&&{width:todayCardWidth}]}>
        <View style={[s.cover,{backgroundColor:palettes[i%palettes.length]},todayDesign&&s.todayCover,learnDesign&&s.learnCover]}>{learnDesign&&learnArt[course.id]?<Image source={learnArt[course.id]} resizeMode="cover" fadeDuration={0} style={{width:"100%",height:"100%"}} accessible={false}/>:todayDesign?<Image source={todayArt[i%todayArt.length]} resizeMode="cover" fadeDuration={0} style={{width:"100%",height:"100%"}} accessible={false}/>:<CourseArtwork id={course.id}/>}</View>
        <View style={[s.cardBody,(todayDesign||learnDesign)&&s.todayBody]}><Text style={[s.state,(todayDesign||learnDesign)&&s.todayState]}>{course.status==="published"?"AVAILABLE":"COMING SOON"}</Text><Text style={[s.title,todayDesign&&s.todayTitle,learnDesign&&s.learnTitle]}>{course.title}</Text>{!todayDesign&&<Text style={[s.body,learnDesign&&s.learnBody]}>{course.subtitle}</Text>}<Text style={[s.meta,(todayDesign||learnDesign)&&s.todayMeta]}>{course.status==="published"?course.question_count+" verified questions":"Planned course"}  ›</Text></View>
      </MotionPressable>)}
    </ScrollView>}
    {selected&&status==="ready"&&<Modal visible animationType={motionAllowed?"slide":"none"} onRequestClose={()=>setSelectedId(null)}>
      <SafeAreaView style={s.modal} edges={["top","bottom"]}><ScrollView contentContainerStyle={s.modalBody}>
        <ActionButton label="← Back to courses" variant="secondary" onPress={()=>setSelectedId(null)}/>
        {selected&&<><MentorBanner title={selected.title} description={selected.subtitle}/><View style={s.empty}><VisualTile glyph="▤" tone={visual.sky}/><Text accessibilityRole="header" style={s.title}>Course overview</Text><Text style={s.body}>{selected.description}</Text><Text style={s.meta}>{selected.status==="published"?selected.question_count+" source-verified questions":"Not yet available for enrolment"}</Text></View><Text accessibilityRole="header" style={s.title}>What you’ll get</Text><View style={s.features}><FeatureTile glyph="▤" label="Verified questions"/><FeatureTile glyph="◎" label="Timed practice" tone={visual.peach}/><FeatureTile glyph="↗" label="Progress tracking" tone={visual.mint}/></View><View style={s.empty}><Text accessibilityRole="header" style={s.title}>Course availability</Text><Text style={s.body}>{selected.status==="published"?"The published question bank and worked solutions are ready.":"Course content is being prepared and cannot yet be purchased."}</Text></View>
          {selected.status==="published"&&selected.id==="rrb_ntpc"?<ActionButton label="Start verified practice →" onPress={()=>{setSelectedId(null);onPractice(selected);}}/>:<Text style={s.body}>Practice will become available after the source-verified question bank is published.</Text>}
        </>}
      </ScrollView></SafeAreaView>
    </Modal>}
  </View>;
}
const s=StyleSheet.create({
  root:{marginBottom:20},learnCover:{height:74},learnTitle:{fontSize:15},learnBody:{fontSize:12,lineHeight:16},todayRail:{gap:6,paddingBottom:4},todayCard:{borderRadius:12,borderColor:"#E8DEF9"},todayCover:{height:65},todayBody:{padding:7,gap:4},todayState:{fontSize:8},todayTitle:{fontSize:12},todayMeta:{fontSize:10},
  rail:{gap:12,paddingBottom:8},stack:{gap:12},grid:{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",gap:8},gridCard:{width:"48%"},features:{flexDirection:"row",flexWrap:"wrap",gap:8},card:{borderWidth:1,borderColor:colors.border,borderRadius:22,backgroundColor:colors.surface,overflow:"hidden"},horizontalCard:{width:210},
  cover:{height:104,justifyContent:"center",alignItems:"center",overflow:"hidden"},coverGlyph:{fontSize:54,fontWeight:"900",color:visual.violetDeep,zIndex:1},coverCircle:{position:"absolute",width:156,height:156,borderRadius:78,backgroundColor:"#FFFFFF77",right:-25,top:10},
  cardBody:{padding:14,gap:6},state:{fontSize:11,fontWeight:"800",color:visual.violetDeep},title:{color:colors.textPrimary,fontSize:19,fontWeight:"900"},body:{color:colors.textSecondary,fontSize:14,lineHeight:21},meta:{color:colors.accentPrimary,fontSize:13,fontWeight:"800"},
  empty:{padding:18,borderRadius:22,backgroundColor:colors.surface,borderWidth:1,borderColor:colors.border,gap:8},modal:{flex:1,backgroundColor:colors.background},modalBody:{padding:20,gap:16},
});

