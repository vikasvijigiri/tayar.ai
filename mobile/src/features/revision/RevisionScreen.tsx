import React from "react";
import { Image, StyleSheet, Text, TouchableOpacity, View, useWindowDimensions } from "react-native";
import { ActionButton } from "../../components/ActionButton";
import type { AttemptSummary } from "../../domain/contracts";
import { GradientFill } from "../../components/PremiumVisuals";
import { visual, colors, C, welcomeTheme } from "../../theme/tokens";

const brand=require("../home/assets/brand.jpg");
const mountain=require("../home/assets/today-mountain.jpg");
const mentor=require("./assets/mentor.jpg");
const practiceArtwork=require("./assets/practice.jpg");
const notesArtwork=require("./assets/notes.jpg");
const savedArtwork=require("./assets/saved.jpg");

export function RevisionScreen({summary, learnerServicesEnabled, compactWidth, onPractice, onProgress, onBack}: {
  summary: AttemptSummary | null; learnerServicesEnabled: boolean; compactWidth: boolean;
  onPractice: () => void; onProgress: () => void; onBack?:()=>void;
}) {
  const {fontScale,width}=useWindowDimensions();
  const dense=fontScale<=1.05&&width>=360&&!compactWidth;
  const topics=(summary?.topic_performance??[]).filter(t=>t.attempts>0).slice().sort((a,b)=>a.accuracy_pct-b.accuracy_pct).slice(0,3);
  const weakest=summary?.weakest_topic;
  const revisionTools=[
    {key:"practice",title:"Verified practice",detail:learnerServicesEnabled?"Open practice workspace":"Open mixed practice",art:practiceArtwork,action:onPractice,tone:visual.lilac},
    {key:"analytics",title:"Topic analytics",detail:"Review your progress",art:notesArtwork,action:onProgress,tone:visual.peach},
    ...(learnerServicesEnabled?[{key:"saved",title:"Saved practice",detail:"Resume saved revision",art:savedArtwork,action:onPractice,tone:visual.lilac}]:[]),
  ];
  return (<View testID="revision-design-08" style={ui.screen}>
    <View style={ui.brandRow}>
      {onBack&&<TouchableOpacity accessibilityRole="button" accessibilityLabel="Back to Today" onPress={onBack} style={ui.back}><Text style={ui.backText}>‹</Text></TouchableOpacity>}
      <Image source={brand} accessible={false} style={ui.brandIcon} fadeDuration={0}/>
      <Text style={ui.brandName}>Tayar.ai</Text>
    </View>
    <View style={[ui.intro,dense&&ui.introDense]}>
      {dense&&<Image source={mountain} accessible={false} resizeMode="stretch" fadeDuration={0} style={ui.mountain}/>}
      <Text accessibilityRole="header" style={ui.title}>Revision &amp; saved practice</Text>
      <Text style={[ui.body,dense&&{maxWidth:"62%"}]}>Revise weak topics, continue saved questions, and keep your concepts sharp.</Text>
    </View>
    <View style={[ui.hero,!dense&&ui.heroFlow]}>
      <GradientFill/>
      {dense&&<Image source={mentor} accessible={false} resizeMode="cover" fadeDuration={0} style={ui.heroArt}/>}
      <View style={[ui.heroCopy,dense&&{maxWidth:"55%"}]}>
        <Text style={ui.heroTitle}>Revise • Practise • Master</Text>
        <Text style={ui.heroBody}>Target weak areas and build lasting understanding.</Text>
        <TouchableOpacity accessibilityRole="button" onPress={onPractice} style={ui.heroButton}><Text style={ui.heroButtonText}>Resume revision →</Text></TouchableOpacity>
      </View>
    </View>
    <View style={ui.sectionHead}><Text accessibilityRole="header" style={ui.sectionTitle}>Weak topics</Text><TouchableOpacity accessibilityRole="button" onPress={onProgress} style={ui.link}><Text style={ui.linkText}>See all →</Text></TouchableOpacity></View>
    {topics.length ? <View style={[ui.topicRow,!dense&&ui.wrap]}>
      {topics.map((t,i)=><View key={t.slug} style={[ui.topic,{backgroundColor:[visual.rose,visual.peach,visual.sky][i]}]}>
        <View style={ui.topicHead}><Text style={ui.topicIcon}>{["◎","↗","✦"][i]}</Text><Text style={ui.topicName}>{t.topic}</Text></View>
        <Text style={ui.caption}>{t.accuracy_pct}% accuracy</Text>
        <View accessibilityRole="progressbar" accessibilityValue={{min:0,max:100,now:Math.max(0,Math.min(100,t.accuracy_pct))}} style={ui.track}><View style={[ui.fill,{backgroundColor:[ "#C33E8D","#C17A30","#3E83D0"][i],width:`${Math.max(0,Math.min(100,t.accuracy_pct))}%`}]}/></View>
        <Text style={ui.caption}>{t.attempts} attempts</Text>
      </View>)}
    </View> : <View style={ui.emptyCard}><Text style={ui.topicName}>Build a reliable baseline</Text><Text style={ui.body}>Topic insights appear after you answer verified questions.</Text></View>}
    <View style={ui.sectionHead}><Text accessibilityRole="header" style={ui.sectionTitle}>▤ Saved Questions &amp; Revision Sets</Text></View>
    <View style={[ui.toolRow,!dense&&ui.wrap]}>
      {revisionTools.map(tool=><TouchableOpacity key={tool.key} accessibilityRole="button" accessibilityLabel={tool.detail} onPress={tool.action} style={ui.tool}>
        <Image source={tool.art} accessible={false} resizeMode="cover" fadeDuration={0} style={[ui.toolArt,{backgroundColor:tool.tone}]}/>
        <View style={ui.toolCopy}><Text style={ui.topicName}>{tool.title}</Text><Text style={ui.caption}>{tool.detail}  ›</Text></View>
      </TouchableOpacity>)}
    </View>
    <View style={ui.sectionHead}><Text accessibilityRole="header" style={ui.sectionTitle}>⚡ Revision routine</Text></View>
    <View style={[ui.routineRow,!dense&&ui.wrap]}>
      {[
        {glyph:"▤",title:"Read the solution",description:"After a mistake."},
        {glyph:"◎",title:"Recall actively",description:"Try without looking."},
        {glyph:"↗",title:"Return later",description:"Compare results."},
      ].map((item,i)=><View key={item.title} style={[ui.routine,{backgroundColor:[visual.lilac,visual.sky,visual.mint][i]}]}><Text style={ui.routineIcon}>{item.glyph}</Text><Text style={ui.topicName}>{item.title}</Text><Text style={ui.caption}>{item.description}</Text></View>)}
    </View>
    <View style={ui.recommendation}>
      <Text accessibilityRole="header" style={ui.sectionTitle}>◎ Current priority</Text>
      <View style={ui.priorityRow}>
        {dense&&<Image source={savedArtwork} accessible={false} resizeMode="cover" fadeDuration={0} style={ui.priorityArt}/>}
        <View style={ui.flex}><Text style={ui.priorityTitle}>{weakest?weakest.topic:"Build a reliable baseline"}</Text>
          <Text style={ui.body}>{weakest?`Tracked accuracy: ${weakest.accuracy_pct}% across ${weakest.attempts} attempts. Review worked solutions and practise again after a short gap.`:"Answer verified questions to identify the topics that need more attention."}</Text>
        </View>
      </View>
    </View>
    <ActionButton label={learnerServicesEnabled ? "Open saved revision practice" : "Open mixed practice"} onPress={onPractice} variant="primary" />
    <ActionButton label="See topic analytics →" onPress={onProgress} variant="secondary" />
  </View>);
}

const ui=StyleSheet.create({
  screen:{gap:5,paddingBottom:12},flex:{flex:1,minWidth:0},
  brandRow:{flexDirection:"row",alignItems:"center",gap:8,paddingHorizontal:6,minHeight:42},back:{minWidth:48,minHeight:48,justifyContent:"center",alignItems:"center"},backText:{fontSize:30,color:C.text,includeFontPadding:false,fontWeight:"600"},brandIcon:{width:27,height:27,borderRadius:5},brandName:{fontSize:19,fontWeight:"900",color:C.text,includeFontPadding:false},
  intro:{position:"relative",gap:3,paddingHorizontal:7,paddingBottom:5},introDense:{minHeight:63},mountain:{position:"absolute",right:0,bottom:0,width:"43%",height:52},title:{fontSize:19,lineHeight:24,fontWeight:"900",color:C.text,includeFontPadding:false},body:{fontSize:11.5,lineHeight:15.5,color:C.muted},
  hero:{position:"relative",minHeight:112,padding:12,justifyContent:"center",borderRadius:16,backgroundColor:visual.violetDeep,overflow:"hidden"},heroFlow:{minHeight:122},heroArt:{position:"absolute",right:0,bottom:0,width:"53%",height:"100%"},heroCopy:{gap:5},heroTitle:{color:"#FFFFFF",fontSize:20,lineHeight:24,fontWeight:"900"},heroBody:{color:"#FAF4FF",fontSize:11,lineHeight:15},heroButton:{backgroundColor:"#FFFFFF",alignSelf:"flex-start",minHeight:48,paddingHorizontal:11,justifyContent:"center",borderRadius:24},heroButtonText:{color:C.teal,fontSize:12,fontWeight:"800"},
  sectionHead:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:5,paddingHorizontal:6,minHeight:26},sectionTitle:{fontSize:14,lineHeight:19,fontWeight:"900",color:C.text,flexShrink:1},link:{minHeight:48,paddingHorizontal:4,justifyContent:"center"},linkText:{color:C.teal,fontSize:11,fontWeight:"800"},
  topicRow:{flexDirection:"row",gap:6},wrap:{flexWrap:"wrap"},topic:{flex:1,minWidth:99,padding:9,justifyContent:"center",borderRadius:14,minHeight:75,borderWidth:1,borderColor:"#FBF6FF",gap:4,elevation:1},topicHead:{flexDirection:"row",alignItems:"center",gap:5},topicIcon:{color:C.teal,fontSize:18,fontWeight:"900",flexShrink:0},topicName:{fontSize:11.5,lineHeight:15,fontWeight:"800",color:C.text,flexShrink:1},caption:{color:C.muted,fontSize:10,lineHeight:13},track:{height:6,borderRadius:6,overflow:"hidden",backgroundColor:"#DED4F1"},fill:{height:"100%",borderRadius:6},emptyCard:{borderRadius:12,padding:12,gap:5,backgroundColor:visual.sky},
  toolRow:{flexDirection:"row",gap:6},tool:{flex:1,minWidth:99,minHeight:100,overflow:"hidden",backgroundColor:welcomeTheme.surface,borderWidth:1,borderColor:C.border,borderRadius:12,elevation:1},toolArt:{width:"100%",height:61},toolCopy:{padding:7,gap:4},
  routineRow:{flexDirection:"row",gap:6},routine:{flex:1,minWidth:86,minHeight:76,padding:7,alignItems:"center",justifyContent:"center",borderRadius:12,gap:3},routineIcon:{fontSize:24,color:visual.violetDeep,fontWeight:"800"},
  recommendation:{borderRadius:15,backgroundColor:"#FAEAF3",borderWidth:1,borderColor:"#FFF8FB",padding:9,gap:4},priorityRow:{flexDirection:"row",gap:7,alignItems:"center"},priorityArt:{width:76,height:57,borderRadius:8},priorityTitle:{fontWeight:"900",color:C.text,fontSize:13,lineHeight:17},
});
