import React, { useState } from "react";
import { ActivityIndicator, Image, Modal, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import type { Course } from "../domain/contracts";
import { colors, visual, welcomeTheme } from "../theme/tokens";
import { MotionPressable, useMotionAllowed } from "./PremiumMotion";
import { ActionButton } from "./ActionButton";
import { FormField } from "./FormField";
import { GradientFill, VisualTile, CourseArtwork } from "./PremiumVisuals";
import { SafeAreaView } from "react-native-safe-area-context";

const detailMentor=require("../features/learn/assets/mentor.jpg");
const detailBrand=require("../features/home/assets/brand.jpg");
const todayArt=[require("../features/home/assets/course-1.jpg"),require("../features/home/assets/course-2.jpg"),require("../features/home/assets/course-3.jpg"),require("../features/home/assets/course-4.jpg")];
// Today-only cover illustrations adapt the owner's artwork to real exam topics,
// with mock bookmarks and third-party logos removed. Full course titles, status
// and descriptions remain live. Learn retains its existing distinct artworks.
const todayShortTitles:Record<string,string>={banking_foundation:"Banking Exams",defence_foundation:"Defence Exams"};
const todayCourseArt:Record<string,number>={rrb_ntpc:require("../features/home/assets/today-rrb-theme.jpg"),ssc_cgl:require("../features/home/assets/today-ssc-theme.jpg"),banking_foundation:require("../features/home/assets/today-banking-theme.jpg"),defence_foundation:require("../features/home/assets/today-defence-theme.jpg")};
const learnArt:Record<string,number>={rrb_ntpc:require("../features/learn/assets/rrb.jpg"),ssc_cgl:require("../features/learn/assets/ssc.jpg"),ssc_chsl:require("../features/learn/assets/foundation.jpg"),banking_foundation:require("../features/learn/assets/banking.jpg"),defence_foundation:require("../features/learn/assets/defence.jpg"),government_foundation:require("../features/learn/assets/government.jpg"),reasoning_aptitude:require("../features/learn/assets/reasoning.jpg")};
// The reference illustrations were cropped before the decorative mock bookmark.
 // Keep each real illustration at its source-relative width and use a clean palette
 // in the remaining space instead of stretching the character or adding a fake control.
const learnCoverGeometry:Record<string,{height:number;width:`${number}%`;gradient:string}> = {
  ssc_cgl:{height:53,width:"86%",gradient:"linear-gradient(180deg, #9E5CFA, #A05AFB 50%, #B373FB)"},
  rrb_ntpc:{height:53,width:"88%",gradient:"linear-gradient(180deg, #FCDE95, #FFE187 52%, #5B9889)"},
  banking_foundation:{height:49,width:"86%",gradient:"linear-gradient(180deg, #BE95FF, #C596FC 50%, #9B76FA)"},
  defence_foundation:{height:49,width:"88%",gradient:"linear-gradient(180deg, #B7EBD4, #B3EACB 50%, #81DAC4)"},
  government_foundation:{height:45,width:"86%",gradient:"linear-gradient(180deg, #D6A9FC, #DBB1FB 50%, #E9B6FB)"},
  reasoning_aptitude:{height:45,width:"88%",gradient:"linear-gradient(180deg, #FFB0DF, #FEBED6 50%, #FFCCBB)"},
};
type StudyAction={id:string;title:string;subtitle:string;detail:string;artwork:number;onPress:()=>void};
const palettes=[visual.lilac,visual.peach,visual.sky,visual.mint,visual.rose];
export function CourseDiscovery({courses,compact=false,todayDesign=false,learnDesign=false,externalQuery,studyActions=[],onLearnExpand,onPractice,status="ready",onRetry}:{courses:Course[];compact?:boolean;todayDesign?:boolean;learnDesign?:boolean;externalQuery?:string;studyActions?:StudyAction[];onLearnExpand?:()=>void;onPractice:(course:Course)=>void;status?:"loading"|"ready"|"error";onRetry?:()=>void}) {
  const motionAllowed=useMotionAllowed();
  const [query,setQuery]=useState("");
  const [selectedId,setSelectedId]=useState<string|null>(null);
  const selected=courses.find(course=>course.id===selectedId) ?? null;
  const {width,fontScale}=useWindowDimensions();
  const denseDesign=width>=360&&width<600&&fontScale<=1.05;
  const boundedCardSpace=width-2*Math.max(10,(width<360?16:width<430?20:24)-10);
  const todayCardWidth=Math.min(128,Math.max(76,Math.floor((boundedCardSpace-5*(Math.min(courses.length,4)-1))/Math.max(1,Math.min(courses.length,4)))));
  const activeQuery=externalQuery??query;
  const shown=courses.filter(c=>(c.title+" "+c.subtitle+" "+c.description).toLowerCase().includes(activeQuery.trim().toLowerCase()));
  const horizontal=compact&&fontScale<=1.3&&width>=360;
  const twoColumns=!compact&&width>=360&&fontScale<=1.25;
  const actions=learnDesign&&!activeQuery.trim()?studyActions:[];
  return <View testID={todayDesign&&status==="ready"&&shown.length>0?"today-course-rail":undefined} style={[s.root,(todayDesign||learnDesign)&&{marginBottom:0}]}>
    {!compact&&!learnDesign&&<FormField value={query} onChangeText={setQuery} placeholder="Search courses and exams" accessibilityLabel="Search courses and exams" testID="course-search"/>}
    {status==="loading"?<View style={s.empty}><ActivityIndicator color={colors.accentPrimary}/><Text accessibilityLiveRegion="polite" style={s.body}>Loading courses…</Text></View>:status==="error"?<View style={s.empty}><VisualTile glyph="↻"/><Text accessibilityLiveRegion="polite" style={s.title}>Course catalogue unavailable</Text><Text style={s.body}>Check your connection and try again.</Text>{onRetry&&<ActionButton label="Retry courses" onPress={onRetry}/>}</View>:!shown.length&&!actions.length?<View style={s.empty}><VisualTile glyph="▤"/><Text style={s.title}>No matching courses</Text><Text style={s.body}>{activeQuery.trim()?"Try a different search.":"No courses in this selection yet."}</Text></View>:
    <ScrollView horizontal={horizontal} scrollEnabled={horizontal} nestedScrollEnabled={horizontal} showsHorizontalScrollIndicator={false} contentContainerStyle={horizontal?(todayDesign?s.todayRail:s.rail):twoColumns?(learnDesign?s.learnGrid:s.grid):s.stack}>
      {shown.map((course,i)=>{const artGeometry=denseDesign&&learnDesign?learnCoverGeometry[course.id]:undefined;return <MotionPressable nativeAndroidFeedback key={course.id} testID={todayDesign?"today-course-"+course.id:undefined} accessibilityRole="button" accessibilityLabel={"View "+course.title+" course details"} onPress={()=>setSelectedId(course.id)} style={[s.card,horizontal&&s.horizontalCard,twoColumns&&s.gridCard,learnDesign&&twoColumns&&s.learnGridCard,(todayDesign||learnDesign)&&s.todayCard,denseDesign&&todayDesign&&s.todayCardDense,todayDesign&&horizontal&&{width:todayCardWidth}]}>
        <View style={[s.cover,{backgroundColor:palettes[i%palettes.length]},todayDesign&&s.todayCover,learnDesign&&s.learnCover,artGeometry&&{height:artGeometry.height,experimental_backgroundImage:artGeometry.gradient,alignItems:"flex-start"}]}>{learnDesign&&learnArt[course.id]?<Image source={learnArt[course.id]} resizeMode="stretch" fadeDuration={0} style={[{width:"100%",height:"100%"},artGeometry&&{width:artGeometry.width,marginLeft:3}]} accessible={false}/>:todayDesign?<Image source={todayCourseArt[course.id]??learnArt[course.id]??todayArt[i%todayArt.length]} resizeMode="stretch" fadeDuration={0} style={{width:"100%",height:"100%"}} accessible={false}/>:<CourseArtwork id={course.id}/>}</View>
        {todayDesign||learnDesign?<View style={[s.cardBody,s.todayBody,learnDesign&&s.learnCardBody,denseDesign&&learnDesign&&s.denseLearnBody,denseDesign&&todayDesign&&s.todayDenseBody]}>
          <Text style={[s.title,todayDesign?s.todayTitle:s.learnTitle,denseDesign&&learnDesign&&s.denseLearnTitle,denseDesign&&todayDesign&&s.todayDenseTitle]} numberOfLines={denseDesign&&todayDesign?2:undefined}>{denseDesign&&todayDesign?(todayShortTitles[course.id]??course.title):course.title}</Text>
          {learnDesign&&<Text style={[s.body,s.learnBody,denseDesign&&s.denseLearnSubtitle]} numberOfLines={denseDesign?1:undefined}>{course.subtitle}</Text>}
          {todayDesign&&denseDesign&&!!course.subtitle&&<Text style={s.todayDenseSubtitle} numberOfLines={1}>{course.subtitle}</Text>}
          <View style={[s.metaRow,denseDesign&&learnDesign&&s.denseLearnMeta,denseDesign&&todayDesign&&s.todayMetaRow]}><View style={[s.statusPill,denseDesign&&learnDesign&&s.denseLearnPill,denseDesign&&todayDesign&&s.todayStatusPill,course.status==="published"?s.publishedPill:s.plannedPill,denseDesign&&todayDesign&&course.status!=="published"&&(course.id==="ssc_cgl"||course.id==="banking_foundation")&&s.todayPlannedBlue]}>
            <Text style={[s.statusPillText,course.status==="published"?s.publishedText:s.plannedText,denseDesign&&todayDesign&&course.status!=="published"&&(course.id==="ssc_cgl"||course.id==="banking_foundation")&&s.todayPlannedBlueText]}>{course.status==="published"?(todayDesign?course.question_count+" questions":course.question_count+" verified questions"):"Coming soon"}</Text>
          </View>{learnDesign&&<View style={[s.cardArrow,denseDesign&&s.denseLearnArrow]}><Text accessible={false} style={s.cardArrowText}>→</Text></View>}</View>
        </View>:<View style={s.cardBody}><Text style={s.state}>{course.status==="published"?"AVAILABLE":"COMING SOON"}</Text><Text style={s.title}>{course.title}</Text><Text style={s.body}>{course.subtitle}</Text><Text style={s.meta}>{course.status==="published"?course.question_count+" verified questions":"Planned course"}  ›</Text></View>}
      </MotionPressable>})}
      {onLearnExpand&&<MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="See all courses" onPress={onLearnExpand} style={s.learnExpand}><Text style={s.learnExpandText}>See All →</Text></MotionPressable>}
      {actions.map(item=><MotionPressable nativeAndroidFeedback key={item.id} accessibilityRole="button" accessibilityLabel={item.title} onPress={item.onPress} style={[s.card,s.todayCard,twoColumns&&s.learnGridCard]}><Image source={item.artwork} resizeMode="cover" fadeDuration={0} style={[s.learnCover,{width:"100%"}]} accessible={false}/><View style={[s.todayBody,s.learnCardBody]}><Text style={s.learnTitle}>{item.title}</Text><Text style={[s.body,s.learnBody]}>{item.subtitle}</Text><Text style={[s.meta,s.todayMeta,s.learnMeta]}>Study tool · {item.detail}  ›</Text></View></MotionPressable>)}
    </ScrollView>}
    {selected&&status==="ready"&&<Modal visible animationType={motionAllowed?"slide":"none"} onRequestClose={()=>setSelectedId(null)}>
      <SafeAreaView style={s.modal} edges={["top","bottom"]}>
        <CourseDetail selected={selected} onClose={()=>setSelectedId(null)} onPractice={()=>{setSelectedId(null);onPractice(selected);}}/>
      </SafeAreaView>
    </Modal>}
  </View>;
}
/** Real course information only: mock ratings, mentor profiles, lecture counts and prices are intentionally excluded. */
function CourseDetail({selected,onClose,onPractice}:{selected:Course;onClose:()=>void;onPractice:()=>void}) {
  const {width,fontScale}=useWindowDimensions();
  const dense=width>=360&&fontScale<=1.05;
  const available=selected.status==="published"&&selected.id==="rrb_ntpc";
  const benefits=available?[
    {glyph:"▤",label:"Verified questions",tone:visual.lilac},
    {glyph:"◷",label:"Timed practice",tone:visual.peach},
    {glyph:"✓",label:"Worked solutions",tone:visual.sky},
    {glyph:"↗",label:"Progress tracking",tone:visual.mint},
  ]:[{glyph:"▤",label:"Content in preparation",tone:visual.lilac},{glyph:"◷",label:"Practice not yet available",tone:visual.peach}];
  const steps=[
    {glyph:"▤",title:"Start with source-verified questions",description:"Work through the published question bank.",tone:visual.lilac},
    {glyph:"◷",title:"Practice at your own pace",description:"Answer questions and track your time.",tone:visual.peach},
    {glyph:"✓",title:"Review worked solutions",description:"Learn from the explanation after each answer.",tone:visual.sky},
    {glyph:"↗",title:"Track your study progress",description:"Use your results to guide ongoing practice.",tone:visual.mint},
  ];
  return <View testID="course-details-design-04" style={d.root}>
    <ScrollView contentContainerStyle={[d.content,dense&&d.denseContent]}>
      <View style={d.header}>
        <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="← Back to courses" onPress={onClose} style={d.back}><Text style={d.backText}>← Back to courses</Text></MotionPressable>
        <View style={d.brand}><Image source={detailBrand} accessible={false} style={d.logo}/><Text style={d.wordmark}>Tayar.ai</Text></View>
      </View>
      <Text accessibilityRole="header" style={d.pageTitle}>Course Details</Text>
      <View style={[d.hero,!dense&&d.heroStack]}><GradientFill/><Image source={detailMentor} accessible={false} fadeDuration={0} resizeMode="stretch" style={[d.art,!dense&&d.artStack]}/><View style={[d.heroCopy,!dense&&d.heroCopyStack]}><Text accessibilityRole="header" style={d.heroTitle}>{selected.title}</Text><Text style={d.heroSubtitle}>{selected.subtitle}</Text><Text style={d.heroStatus}>{available?"Source-verified practice":"Course in preparation"}</Text></View></View>
      <View style={d.metrics}><View style={d.metric}><Text style={d.metricValue}>{selected.status==="published"?selected.question_count:"—"}</Text><Text style={d.metricLabel}>Verified questions</Text></View><View style={d.metric}><Text style={d.metricValue}>{available?"Available":"Coming soon"}</Text><Text style={d.metricLabel}>Availability</Text></View><View style={d.metric}><Text style={d.metricValue}>{available?"Self-paced":"Planned"}</Text><Text style={d.metricLabel}>Study format</Text></View></View>
      <Text accessibilityRole="header" style={d.section}>Course overview</Text>
      <Text style={d.body}>{selected.description}</Text>
      <Text style={d.verified}>{selected.status==="published"?selected.question_count+" source-verified questions":"Not yet available for enrolment"}</Text>
      <Text accessibilityRole="header" style={d.section}>What you’ll get</Text>
      <View style={d.tiles}>{benefits.map(item=><View key={item.label} style={[d.tile,{backgroundColor:item.tone},!dense&&d.tileWide]}><Text accessible={false} style={d.tileGlyph}>{item.glyph}</Text><Text style={d.tileLabel}>{item.label}</Text></View>)}</View>
      <Text accessibilityRole="header" style={d.section}>Course availability</Text>
      <View style={d.availability}><Text style={d.body}>{available?"The published question bank and worked solutions are ready.":"Course content is being prepared and cannot yet be purchased."}</Text></View>
      {available&&<><Text accessibilityRole="header" style={d.section}>▤  Your study routine</Text>{steps.map((step,i)=><View key={step.title} style={d.step}><View style={[d.stepArt,{backgroundColor:step.tone}]}><Text accessible={false} style={d.tileGlyph}>{step.glyph}</Text></View><View style={d.stepCopy}><Text style={d.stepNumber}>Step {i+1}</Text><Text style={d.stepTitle}>{step.title}</Text><Text style={d.body}>{step.description}</Text></View></View>)}</>}
      {!available&&<Text style={d.body}>Practice will become available after the source-verified question bank is published.</Text>}
    </ScrollView>
    {available&&<View style={d.footer}><View style={d.footerText}><Text style={d.metricValue}>{selected.question_count}</Text><Text style={d.metricLabel}>Verified questions</Text></View><View style={d.footerButton}><ActionButton label="Start verified practice →" onPress={onPractice}/></View></View>}
  </View>;
}
const d=StyleSheet.create({
  root:{flex:1,backgroundColor:welcomeTheme.canvas},
  content:{paddingHorizontal:16,paddingBottom:12,gap:10},denseContent:{paddingHorizontal:10,gap:6,paddingBottom:10},
  header:{flexDirection:"row",alignItems:"center",gap:8},back:{minHeight:48,justifyContent:"center",paddingHorizontal:2},backText:{fontSize:12,fontWeight:"800",color:welcomeTheme.accent},
  brand:{flexDirection:"row",alignItems:"center",gap:5},logo:{width:22,height:22,borderRadius:5},wordmark:{fontSize:18,fontWeight:"800",color:welcomeTheme.ink},
  pageTitle:{fontSize:16,fontWeight:"800",color:welcomeTheme.ink,includeFontPadding:false},
  hero:{minHeight:108,borderRadius:14,backgroundColor:visual.violetDeep,position:"relative",overflow:"hidden",justifyContent:"center"},
  heroStack:{paddingBottom:8},heroCopy:{width:"43%",padding:10,gap:4},heroCopyStack:{width:"100%"},heroTitle:{fontSize:19,lineHeight:22,fontWeight:"800",color:visual.white},heroSubtitle:{fontSize:11,lineHeight:13,color:visual.white},heroStatus:{fontSize:10,lineHeight:13,color:visual.white,fontWeight:"700"},art:{position:"absolute",right:0,top:0,bottom:0,width:"57%",height:"100%"},artStack:{position:"relative",width:"100%",height:120},
  metrics:{borderWidth:1,borderColor:welcomeTheme.border,borderRadius:12,backgroundColor:welcomeTheme.surface,flexDirection:"row",flexWrap:"wrap",paddingVertical:5},metric:{flexGrow:1,flexBasis:90,alignItems:"center",gap:2,paddingHorizontal:3},metricValue:{fontSize:12,fontWeight:"800",color:welcomeTheme.ink},metricLabel:{fontSize:9,color:welcomeTheme.secondary,textAlign:"center"},
  section:{fontSize:13,fontWeight:"800",color:welcomeTheme.ink,includeFontPadding:false},body:{fontSize:11,lineHeight:14,color:welcomeTheme.secondary,includeFontPadding:false},verified:{fontSize:11,fontWeight:"800",color:welcomeTheme.accent},
  tiles:{flexDirection:"row",flexWrap:"wrap",gap:5},tile:{flex:1,minHeight:65,borderRadius:11,paddingHorizontal:3,paddingVertical:6,alignItems:"center",justifyContent:"center",gap:3},tileWide:{flexBasis:132},tileGlyph:{fontSize:24,color:welcomeTheme.accent,fontWeight:"800"},tileLabel:{fontSize:10,fontWeight:"800",color:welcomeTheme.ink,textAlign:"center"},
  availability:{borderWidth:1,borderColor:welcomeTheme.border,borderRadius:11,backgroundColor:welcomeTheme.surface,padding:9},
  step:{flexDirection:"row",alignItems:"center",borderWidth:1,borderColor:welcomeTheme.border,borderRadius:11,backgroundColor:welcomeTheme.surface,gap:8,padding:4},stepArt:{width:68,minHeight:38,borderRadius:9,alignItems:"center",justifyContent:"center"},stepCopy:{flex:1,minWidth:0,gap:1},stepNumber:{fontSize:9,fontWeight:"800",color:welcomeTheme.accent},stepTitle:{fontSize:11,fontWeight:"800",color:welcomeTheme.ink},
  footer:{flexDirection:"row",alignItems:"center",gap:8,paddingHorizontal:10,paddingVertical:5,borderTopWidth:1,borderTopColor:welcomeTheme.border,backgroundColor:welcomeTheme.surface},footerText:{minWidth:76,alignItems:"center"},footerButton:{flex:1},
});
const s=StyleSheet.create({
  root:{marginBottom:20},learnCover:{height:53},learnCardBody:{paddingHorizontal:8,paddingVertical:5,gap:2},learnTitle:{includeFontPadding:false,fontSize:12,lineHeight:14,fontWeight:"800",color:colors.textPrimary},learnBody:{includeFontPadding:false,fontSize:11,lineHeight:13},learnMeta:{includeFontPadding:false,lineHeight:12},learnGrid:{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",columnGap:6,rowGap:6},learnGridCard:{width:"49%"},denseLearnBody:{paddingHorizontal:7,paddingVertical:3,gap:1},denseLearnTitle:{fontSize:11,lineHeight:13,letterSpacing:0.08},denseLearnSubtitle:{fontSize:10,lineHeight:11},denseLearnMeta:{minHeight:18},denseLearnPill:{paddingVertical:1},denseLearnArrow:{width:18,height:18,borderRadius:9},learnExpand:{width:"100%",minHeight:48,justifyContent:"center",alignItems:"flex-end",paddingHorizontal:4},learnExpandText:{fontSize:12,fontWeight:"800",color:welcomeTheme.accent},
  todayRail:{gap:5,paddingBottom:1,alignItems:"flex-start"},todayCard:{borderRadius:14,borderColor:welcomeTheme.border,backgroundColor:welcomeTheme.surface,elevation:2,shadowColor:welcomeTheme.shadow},todayCardDense:{minHeight:98,borderRadius:12,backgroundColor:"#F8F6FE",borderColor:"#E4DAF8",elevation:3},todayCover:{height:48},todayBody:{padding:5,gap:3},todayDenseBody:{flex:1,paddingHorizontal:5,paddingVertical:4,gap:2},todayTitle:{includeFontPadding:false,fontSize:10.5,lineHeight:12,fontWeight:"800"},todayDenseTitle:{minHeight:18,lineHeight:12,fontSize:10.5},todayDenseSubtitle:{includeFontPadding:false,fontSize:8.5,lineHeight:10,color:colors.textSecondary},todayMetaRow:{minHeight:14},todayStatusPill:{paddingVertical:1,paddingHorizontal:4},todayMeta:{includeFontPadding:false,fontSize:10},
  metaRow:{flexDirection:"row",alignItems:"center",gap:3,minHeight:17},statusPill:{flexShrink:1,borderRadius:9,paddingHorizontal:5,paddingVertical:3},publishedPill:{backgroundColor:"#DCF4E8"},plannedPill:{backgroundColor:welcomeTheme.lilac},todayPlannedBlue:{backgroundColor:"#DDEAFF"},todayPlannedBlueText:{color:"#1762BC"},statusPillText:{includeFontPadding:false,fontSize:9,fontWeight:"700",lineHeight:11},publishedText:{color:"#087A56"},plannedText:{color:"#5920C2"},cardArrow:{marginLeft:"auto",width:22,height:22,borderRadius:11,backgroundColor:welcomeTheme.lilac,alignItems:"center",justifyContent:"center"},cardArrowText:{includeFontPadding:false,color:welcomeTheme.accent,fontSize:14,lineHeight:16,fontWeight:"800"},
  rail:{gap:12,paddingBottom:8},stack:{gap:12},grid:{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",gap:8},gridCard:{width:"48%"},features:{flexDirection:"row",flexWrap:"wrap",gap:8},card:{borderWidth:1,borderColor:colors.border,borderRadius:22,backgroundColor:colors.surface,overflow:"hidden"},horizontalCard:{width:210},
  cover:{height:104,justifyContent:"center",alignItems:"center",overflow:"hidden"},coverGlyph:{fontSize:54,fontWeight:"900",color:visual.violetDeep,zIndex:1},coverCircle:{position:"absolute",width:156,height:156,borderRadius:78,backgroundColor:"#FFFFFF77",right:-25,top:10},
  cardBody:{padding:14,gap:6},state:{fontSize:11,fontWeight:"800",color:visual.violetDeep},title:{color:colors.textPrimary,fontSize:19,fontWeight:"900"},body:{color:colors.textSecondary,fontSize:14,lineHeight:21},meta:{color:colors.accentPrimary,fontSize:13,fontWeight:"800"},
  empty:{padding:18,borderRadius:22,backgroundColor:colors.surface,borderWidth:1,borderColor:colors.border,gap:8},modal:{flex:1,backgroundColor:colors.background},modalBody:{padding:20,gap:16},
});


