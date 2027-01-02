import React, { useState } from "react";
import { FlatList, Image, Modal, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import { ActionButton } from "../../components/ActionButton";
import { MotionPressable, useMotionAllowed } from "../../components/PremiumMotion";
import { SurfaceCard } from "../../components/SurfaceCard";
import { CourseDiscovery } from "../../components/CourseDiscovery";
import { filterCourses } from "../../domain/learnerInteractions";
import { welcomeTheme, layout } from "../../theme/tokens";
import { GradientFill } from "../../components/PremiumVisuals";
import type { Course } from "../../domain/contracts";

const mentor = require("./assets/mentor.jpg");
const brand = require("../home/assets/brand.jpg");
const mountain=require("./assets/mountain.jpg");
const practiceArt=require("../home/assets/practice.jpg"), revisionArt=require("./assets/foundation.jpg"), progressArt=require("./assets/study-tools.jpg");
const ink=welcomeTheme.ink, purple=welcomeTheme.accent, muted=welcomeTheme.secondary;
export function LearnScreen({courses,catalogueStatus,onCatalogueRetry,courseFilter,onFilter,onPractice,onRevision,onProgress,onProfile,displayName,serviceStatus}: {
  courses:Course[]; catalogueStatus:"loading"|"ready"|"error"; onCatalogueRetry:()=>void; courseFilter:string;
  onFilter:(value:string)=>void; onPractice:()=>void; onRevision:()=>void; onProgress:()=>void; onProfile:()=>void; displayName?:string|null;
  serviceStatus:"checking"|"online"|"offline"; compactWidth:boolean;
}) {
  const {width,fontScale}=useWindowDimensions();
  const wide=width>=350&&fontScale<=1.2;
  const [query,setQuery]=useState("");
  const [showAll,setShowAll]=useState(false);
  const [availabilityOpen,setAvailabilityOpen]=useState(false);
  const motionAllowed=useMotionAllowed();
  const visibleCourses = filterCourses(courses, courseFilter);
  const preferredOrder=["ssc_cgl","rrb_ntpc","banking_foundation","defence_foundation","government_foundation","reasoning_aptitude","ssc_chsl"];
  const sortRank=(id:string)=>preferredOrder.includes(id)?preferredOrder.indexOf(id):preferredOrder.length;
  const orderedCourses=[...visibleCourses].sort((a,b)=>sortRank(a.id)-sortRank(b.id));
  const chips=[{label:"All",glyph:"▦"},{label:"SSC",glyph:"◇"},{label:"RRB",glyph:"▣"},{label:"Banking",glyph:"▥"},{label:"Defence",glyph:"⛨"}];
  const featured=courseFilter==="All"&&!query.trim()&&!showAll;
  const displayedCourses=featured?orderedCourses.slice(0,6):orderedCourses;
  const canExpand=courseFilter!=="All"||(featured&&orderedCourses.length>6);
  const expand=()=>{setShowAll(true);onFilter("All");};
  const compactHero=width>=360&&width<600&&fontScale<=1.05;
  const studyActions=courseFilter==="All"?[
    {id:"practice-tool",title:"Daily Practice",subtitle:"Verified RRB NTPC questions",detail:"Start practice",artwork:practiceArt,onPress:onPractice},
    {id:"revision-tool",title:"Revision",subtitle:"Review difficult topics",detail:"Open revision",artwork:revisionArt,onPress:onRevision},
    {id:"progress-tool",title:"Study Progress",subtitle:"Your learning activity",detail:"View progress",artwork:progressArt,onPress:onProgress},
  ]:[];
  return <View style={ui.root} testID="learn-design-03">
    <View style={ui.referenceHeader}><View style={ui.brandRow}>
      <View style={ui.brand}><Image source={brand} style={ui.logo} accessible={false}/><Text style={ui.wordmark}>Tayar.ai</Text></View>

    </View>
    <View style={ui.heading}>{wide&&<Image source={mountain} resizeMode="stretch" fadeDuration={0} style={ui.mountain} accessible={false}/>}
      <Text style={ui.title} accessibilityRole="header">Learn &amp; Prepare 🎓</Text>
      <Text style={[ui.body,wide&&ui.headingBody]}>Exam-focused courses, structured learning, and verified practice.</Text>
    </View><MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Open profile and settings" onPress={onProfile} style={ui.avatar}><View style={ui.avatarVisual}><Text style={ui.avatarText}>{displayName?.trim().charAt(0).toUpperCase()||"T"}</Text></View></MotionPressable></View>
    {serviceStatus!=="online"&&<Text style={ui.body} accessibilityLiveRegion="polite">{serviceStatus==="checking"?"Connecting to learning services…":"Learning services temporarily unavailable"}</Text>}
    <View style={[ui.hero,!wide&&ui.heroStack]}>
      <Image source={mentor} resizeMode={compactHero?"stretch":"cover"} fadeDuration={0} style={[ui.heroArt,!wide&&ui.heroArtStack]} accessible={false}/>
      <View style={[ui.heroCopy,compactHero&&ui.heroCopyDense,!wide&&ui.heroCopyStack]}>
        <Text accessibilityRole="header" style={ui.heroTitle}>Choose your{compactHero?"\n":" "}<Text style={ui.heroHighlight}>exam goal</Text></Text>
        <Text style={ui.heroDetail}>Find courses and prepare with verified practice.</Text>
        <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Find my goal: open verified practice" onPress={onPractice} style={[ui.heroButton,compactHero&&ui.heroButtonDense]}><View style={ui.heroPill}><Text style={ui.heroButtonText}>Find My Goal →</Text></View></MotionPressable>
      </View>
    </View>
    <View style={[ui.searchRow,compactHero&&ui.searchRowDense]}>
      {compactHero&&<View style={ui.searchChrome} pointerEvents="none" accessible={false}/>}
      <Text accessible={false} style={ui.searchIcon}>⌕</Text>
      <TextInput value={query} onChangeText={setQuery} placeholder="Search courses, exams, or topics…" placeholderTextColor={muted} style={[ui.search,compactHero&&ui.searchDense]} accessibilityLabel="Search courses and exams" testID="course-search" autoCorrect={false} returnKeyType="search"/>
      {query.length>0&&<MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Clear course search" onPress={()=>setQuery("")} style={ui.clear}><Text style={ui.clearText}>×</Text></MotionPressable>}
      <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Course availability filters" accessibilityState={{expanded:availabilityOpen}} onPress={()=>setAvailabilityOpen(true)} style={[ui.filterAction,compactHero&&ui.filterActionDense]}><Text style={ui.filterGlyph}>✧</Text></MotionPressable>
    </View>
    <FlatList horizontal testID="course-filter-rail" showsHorizontalScrollIndicator={false} data={chips} initialNumToRender={chips.length} keyExtractor={chip=>chip.label} contentContainerStyle={[ui.chips,compactHero&&ui.chipsDense]} renderItem={({item:chip})=><MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel={chip.label} accessibilityState={{selected:courseFilter===chip.label}} onPress={() => onFilter(chip.label)} style={[ui.chip,compactHero&&ui.chipDense,compactHero&&width<600&&{width:(width-2*Math.max(10,(width<430?20:24)-10)-20)/5}]}><View style={[ui.chipVisual,compactHero&&ui.chipVisualDense,courseFilter===chip.label&&ui.chipActive]}>{courseFilter===chip.label&&<GradientFill/>}<Text accessible={false} style={[ui.chipGlyph,courseFilter===chip.label&&ui.chipTextActive]}>{chip.glyph}</Text><Text style={[ui.chipText,courseFilter===chip.label&&ui.chipTextActive]}>{chip.label}</Text></View></MotionPressable>}/>
    {canExpand&&(!compactHero||!displayedCourses.length||!!query.trim())?<MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="See all courses" onPress={expand} style={[ui.section,ui.sectionAction]}><Text style={ui.sectionTitle}>🔥 {courseFilter==="All"?"Explore Courses":courseFilter+" Courses"}</Text><Text style={ui.linkText}>See All →</Text></MotionPressable>:<View style={[ui.section,compactHero&&ui.sectionDense]}><Text accessibilityRole="header" style={ui.sectionTitle}>🔥 {courseFilter==="All"?"Explore Courses":courseFilter+" Courses"}</Text></View>}
    <CourseDiscovery courses={displayedCourses} studyActions={studyActions} status={catalogueStatus} onRetry={onCatalogueRetry} onPractice={onPractice} learnDesign externalQuery={query} onLearnExpand={canExpand&&compactHero&&displayedCourses.length>0&&!query.trim()?expand:undefined}/>
    <Modal transparent animationType={motionAllowed?"fade":"none"} visible={availabilityOpen} onRequestClose={()=>setAvailabilityOpen(false)}>
      <View style={ui.modalShade}><View style={ui.filterPanel}><Text accessibilityRole="header" style={ui.cardTitle}>Course availability</Text>
        {["All","Available","Coming soon"].map(option=><MotionPressable nativeAndroidFeedback key={option} accessibilityRole="button" accessibilityLabel={option} accessibilityState={{selected:courseFilter===option}} onPress={()=>{onFilter(option);setAvailabilityOpen(false);}} style={[ui.filterOption,courseFilter===option&&ui.filterOptionOn]}><Text style={ui.filterOptionText}>{option}</Text></MotionPressable>)}
        <ActionButton label="Close filters" variant="secondary" onPress={()=>setAvailabilityOpen(false)}/>
      </View></View>
    </Modal>
    <Text style={ui.sectionTitle} accessibilityRole="header">Your learning routine</Text>
    <SurfaceCard><Text style={ui.cardTitle}>New to government exams?</Text><Text style={ui.body}>Start with verified practice, review mistakes and build a daily study routine.</Text><ActionButton label="Find my starting level →" onPress={onPractice}/></SurfaceCard>
    <Text style={ui.sectionTitle} accessibilityRole="header">Learn with us in Nizamabad</Text>
    <SurfaceCard><Text style={ui.cardTitle}>A teacher beside you. A plan in your pocket.</Text><Text style={ui.body}>Use the app for daily practice and progress. Join classroom learning for guided teaching, doubt clearing and personal support at our Nizamabad coaching centre.</Text><Text style={ui.linkText}>NIZAMABAD · TELANGANA</Text></SurfaceCard>
  </View>;
}
const ui=StyleSheet.create({
 root:{gap:2,paddingBottom:16},referenceHeader:{position:"relative",gap:2,paddingBottom:2},brandRow:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",minHeight:34,paddingRight:48,paddingLeft:6},brand:{flexDirection:"row",alignItems:"center",gap:7},logo:{width:22,height:22,borderRadius:5},wordmark:{includeFontPadding:false,fontSize:18,fontWeight:"800",letterSpacing:-0.3,color:ink},avatar:{position:"absolute",top:0,right:0,width:48,height:48,alignItems:"center",justifyContent:"flex-start",paddingTop:3},avatarVisual:{width:34,height:34,borderRadius:17,backgroundColor:welcomeTheme.lilac,borderWidth:1,borderColor:welcomeTheme.white,alignItems:"center",justifyContent:"center"},avatarText:{fontSize:18,fontWeight:"800",color:purple},
 heading:{gap:2,minHeight:40,justifyContent:"center",paddingLeft:6},mountain:{position:"absolute",width:"37%",height:56,right:0,bottom:0},headingBody:{maxWidth:"60%"},title:{paddingRight:48,includeFontPadding:false,fontSize:18,fontWeight:"800",color:ink,letterSpacing:-0.25},body:{includeFontPadding:false,fontSize:10.5,color:muted,lineHeight:12.5},hero:{minHeight:107,borderRadius:14,backgroundColor:"#4023A6",experimental_backgroundImage:"linear-gradient(128deg, #35239F 0%, #4928B9 28%, #6A38EB 54%, #AD64F7 100%)",overflow:"hidden",flexDirection:"row",alignItems:"center"},heroArt:{position:"absolute",right:0,top:0,width:"65%",height:"100%"},heroCopy:{paddingVertical:5,paddingHorizontal:15,width:"45%",gap:3},heroCopyDense:{paddingBottom:35,minHeight:107},heroButtonDense:{position:"absolute",bottom:0,left:15},heroStack:{flexDirection:"column"},heroArtStack:{position:"relative",right:0,top:0,width:"100%",height:125},heroCopyStack:{width:"100%"},heroTitle:{includeFontPadding:false,fontSize:17,lineHeight:18,fontWeight:"800",color:"#FFFFFF"},heroHighlight:{color:"#F2BAFF"},heroDetail:{includeFontPadding:false,fontSize:10,color:"#FFFFFF",lineHeight:12},heroButton:{minHeight:48,justifyContent:"center",alignSelf:"flex-start"},heroPill:{paddingHorizontal:10,paddingVertical:5,borderRadius:20,backgroundColor:welcomeTheme.surface,borderWidth:1,borderColor:welcomeTheme.white,alignItems:"center"},heroButtonText:{includeFontPadding:false,fontWeight:"800",fontSize:11,color:purple},
 searchRow:{borderWidth:1,borderColor:welcomeTheme.strongBorder,borderRadius:26,backgroundColor:welcomeTheme.field,minHeight:layout.minimumTouchTarget,flexDirection:"row",alignItems:"center",paddingLeft:10},searchRowDense:{minHeight:layout.minimumTouchTarget,borderWidth:0,backgroundColor:"transparent",paddingLeft:10},searchChrome:{position:"absolute",left:0,right:0,top:9,bottom:9,borderRadius:24,backgroundColor:welcomeTheme.field,borderWidth:1,borderColor:welcomeTheme.border},searchIcon:{fontSize:20,color:muted},search:{flex:1,minWidth:0,paddingHorizontal:9,paddingVertical:6,fontSize:12,color:ink},searchDense:{minHeight:layout.minimumTouchTarget,paddingVertical:3,fontSize:11,includeFontPadding:false},clear:{minWidth:48,minHeight:48,alignItems:"center",justifyContent:"center"},clearText:{fontSize:22,color:purple},filterAction:{minWidth:48,minHeight:layout.minimumTouchTarget,alignItems:"center",justifyContent:"center"},filterActionDense:{minWidth:48,minHeight:layout.minimumTouchTarget},filterGlyph:{fontSize:18,color:purple,fontWeight:"800"},modalShade:{flex:1,backgroundColor:"#25153D66",alignItems:"center",justifyContent:"center",padding:24},filterPanel:{width:"100%",maxWidth:420,backgroundColor:"#FFFFFF",borderRadius:20,padding:16,gap:8},filterOption:{minHeight:48,borderRadius:12,justifyContent:"center",paddingHorizontal:12,backgroundColor:welcomeTheme.field},filterOptionOn:{backgroundColor:"#EDE3FF"},filterOptionText:{fontSize:14,fontWeight:"700",color:ink},
 chips:{gap:5,paddingRight:6},chipsDense:{flexGrow:1,paddingRight:0,gap:5},chip:{minHeight:48,minWidth:52,justifyContent:"center",alignItems:"center"},chipDense:{minHeight:layout.minimumTouchTarget,flexGrow:1,alignItems:"stretch"},chipVisual:{paddingHorizontal:9,paddingVertical:6,borderRadius:18,backgroundColor:welcomeTheme.lilac,flexDirection:"row",gap:4,justifyContent:"center",alignItems:"center",minWidth:48},chipVisualDense:{minHeight:26,paddingHorizontal:6,paddingVertical:4,borderWidth:1,borderColor:"#FFFFFF",elevation:1},chipGlyph:{fontSize:13,color:purple,fontWeight:"800"},chipActive:{backgroundColor:purple,overflow:"hidden"},chipText:{includeFontPadding:false,fontWeight:"800",color:ink,fontSize:11},chipTextActive:{color:"#FFFFFF"},
 section:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",minHeight:25,gap:8},sectionAction:{minHeight:layout.minimumTouchTarget},sectionDense:{minHeight:19,paddingVertical:1},sectionTitle:{includeFontPadding:false,fontSize:13,fontWeight:"800",color:ink},link:{minHeight:48,justifyContent:"center"},linkText:{fontSize:11,fontWeight:"800",color:purple},cardTitle:{fontSize:17,fontWeight:"800",color:ink},
});

