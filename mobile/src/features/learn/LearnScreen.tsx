import React, { useState } from "react";
import { Image, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import { ActionButton } from "../../components/ActionButton";
import { MotionPressable } from "../../components/PremiumMotion";
import { SurfaceCard } from "../../components/SurfaceCard";
import { CourseDiscovery } from "../../components/CourseDiscovery";
import { filterCourses } from "../../domain/learnerInteractions";
import type { Course } from "../../domain/contracts";

const mentor = require("./assets/mentor.jpg");
const brand = require("../home/assets/brand.jpg");
const ink="#171328", purple="#6321D5", muted="#5D556C";
export function LearnScreen({courses,catalogueStatus,onCatalogueRetry,courseFilter,onFilter,onPractice,onProfile,displayName,serviceStatus}: {
  courses:Course[]; catalogueStatus:"loading"|"ready"|"error"; onCatalogueRetry:()=>void; courseFilter:string;
  onFilter:(value:string)=>void; onPractice:()=>void; onProfile:()=>void; displayName?:string|null;
  serviceStatus:"checking"|"online"|"offline"; compactWidth:boolean;
}) {
  const {width,fontScale}=useWindowDimensions();
  const wide=width>=350&&fontScale<=1.2;
  const [query,setQuery]=useState("");
  const visibleCourses = filterCourses(courses, courseFilter);
  const chips=["All","SSC","RRB"];
  return <View style={ui.root} testID="learn-design-03">
    <View style={ui.brandRow}>
      <View style={ui.brand}><Image source={brand} style={ui.logo} accessible={false}/><Text style={ui.wordmark}>Tayar.ai</Text></View>
      <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Open profile and settings" onPress={onProfile} style={ui.avatar}><Text style={ui.avatarText}>{displayName?.trim().charAt(0).toUpperCase()||"T"}</Text></MotionPressable>
    </View>
    <View style={ui.heading}>
      <Text style={ui.title} accessibilityRole="header">Learn &amp; Prepare 🎓</Text>
      <Text style={ui.body}>Exam-focused courses, structured learning, and verified practice.</Text>
    </View>
    {serviceStatus!=="online"&&<Text style={ui.body} accessibilityLiveRegion="polite">{serviceStatus==="checking"?"Connecting to learning services…":"Learning services temporarily unavailable"}</Text>}
    <View style={[ui.hero,!wide&&ui.heroStack]}>
      <Image source={mentor} resizeMode="cover" fadeDuration={0} style={[ui.heroArt,!wide&&ui.heroArtStack]} accessible={false}/>
      <View style={[ui.heroCopy,!wide&&ui.heroCopyStack]}>
        <Text accessibilityRole="header" style={ui.heroTitle}>Choose your exam goal</Text>
        <Text style={ui.heroDetail}>Find the right course and practise verified questions.</Text>
        <MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Find my goal: open verified practice" onPress={onPractice} style={ui.heroButton}><Text style={ui.heroButtonText}>Find My Goal →</Text></MotionPressable>
      </View>
    </View>
    <View style={ui.searchRow}>
      <Text accessible={false} style={ui.searchIcon}>⌕</Text>
      <TextInput value={query} onChangeText={setQuery} placeholder="Search courses, exams, or topics…" placeholderTextColor={muted} style={ui.search} accessibilityLabel="Search courses and exams" testID="course-search" autoCorrect={false} returnKeyType="search"/>
      {query.length>0&&<MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Clear course search" onPress={()=>setQuery("")} style={ui.clear}><Text style={ui.clearText}>×</Text></MotionPressable>}
    </View>
    <View style={ui.chips}>{chips.map(chip=><MotionPressable nativeAndroidFeedback key={chip} accessibilityRole="button" accessibilityLabel={chip} accessibilityState={{selected:courseFilter===chip}} onPress={() => onFilter(chip)} style={[ui.chip,courseFilter===chip&&ui.chipActive]}><Text style={[ui.chipText,courseFilter===chip&&ui.chipTextActive]}>{chip}</Text></MotionPressable>)}</View>
    <View style={ui.section}><Text accessibilityRole="header" style={ui.sectionTitle}>🔥 {courseFilter==="All"?"Explore Courses":courseFilter+" Courses"}</Text>{courseFilter!=="All"&&<MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="See all courses" onPress={()=>onFilter("All")} style={ui.link}><Text style={ui.linkText}>See All →</Text></MotionPressable>}</View>
    <CourseDiscovery courses={visibleCourses} status={catalogueStatus} onRetry={onCatalogueRetry} onPractice={onPractice} learnDesign externalQuery={query}/>
    <Text style={ui.sectionTitle} accessibilityRole="header">Your learning routine</Text>
    <SurfaceCard><Text style={ui.cardTitle}>New to government exams?</Text><Text style={ui.body}>Start with verified practice, review mistakes and build a daily study routine.</Text><ActionButton label="Find my starting level →" onPress={onPractice}/></SurfaceCard>
    <Text style={ui.sectionTitle} accessibilityRole="header">Learn with us in Nizamabad</Text>
    <SurfaceCard><Text style={ui.cardTitle}>A teacher beside you. A plan in your pocket.</Text><Text style={ui.body}>Use the app for daily practice and progress. Join classroom learning for guided teaching, doubt clearing and personal support at our Nizamabad coaching centre.</Text><Text style={ui.linkText}>NIZAMABAD · TELANGANA</Text></SurfaceCard>
  </View>;
}
const ui=StyleSheet.create({
 root:{gap:9,paddingBottom:16},brandRow:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",minHeight:48},brand:{flexDirection:"row",alignItems:"center",gap:7},logo:{width:30,height:30,borderRadius:5},wordmark:{fontSize:24,fontWeight:"900",letterSpacing:-0.7,color:ink},avatar:{width:48,height:48,borderRadius:24,backgroundColor:"#E9DBFF",alignItems:"center",justifyContent:"center"},avatarText:{fontSize:18,fontWeight:"800",color:purple},
 heading:{gap:3},title:{fontSize:23,fontWeight:"900",color:ink,letterSpacing:-0.5},body:{fontSize:13,color:muted,lineHeight:18},hero:{minHeight:136,borderRadius:16,backgroundColor:"#6723DF",overflow:"hidden",flexDirection:"row",alignItems:"center"},heroArt:{position:"absolute",right:0,top:0,bottom:0,width:"58%",height:"100%"},heroCopy:{paddingVertical:12,paddingHorizontal:13,width:"54%",gap:6},heroStack:{flexDirection:"column"},heroArtStack:{position:"relative",width:"100%",height:125},heroCopyStack:{width:"100%"},heroTitle:{fontSize:21,lineHeight:24,fontWeight:"900",color:"#FFFFFF"},heroDetail:{fontSize:12,color:"#FFFFFF",lineHeight:16},heroButton:{minHeight:48,paddingHorizontal:10,borderRadius:24,backgroundColor:"#FFFFFF",justifyContent:"center",alignItems:"center",alignSelf:"flex-start"},heroButtonText:{fontWeight:"800",fontSize:12,color:purple},
 searchRow:{borderWidth:1,borderColor:"#E4DAF5",borderRadius:26,backgroundColor:"#FFFFFF",minHeight:48,flexDirection:"row",alignItems:"center",paddingLeft:13},searchIcon:{fontSize:25,color:muted},search:{flex:1,minWidth:0,paddingHorizontal:9,paddingVertical:8,fontSize:14,color:ink},clear:{minWidth:48,minHeight:48,alignItems:"center",justifyContent:"center"},clearText:{fontSize:22,color:purple},
 chips:{flexDirection:"row",gap:8,flexWrap:"wrap"},chip:{minHeight:48,minWidth:64,paddingHorizontal:15,borderRadius:24,backgroundColor:"#F0E9FC",justifyContent:"center",alignItems:"center"},chipActive:{backgroundColor:purple},chipText:{fontWeight:"800",color:ink,fontSize:13},chipTextActive:{color:"#FFFFFF"},
 section:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",minHeight:32,gap:8},sectionTitle:{fontSize:17,fontWeight:"900",color:ink},link:{minHeight:48,justifyContent:"center"},linkText:{fontSize:13,fontWeight:"800",color:purple},cardTitle:{fontSize:17,fontWeight:"800",color:ink},
});
