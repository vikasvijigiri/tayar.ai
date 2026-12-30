import React, {useEffect,useRef,useState} from "react";
import { ActivityIndicator, Animated, Image, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { MotionPressable, useMotionAllowed } from "../../components/PremiumMotion";
import { CourseDiscovery } from "../../components/CourseDiscovery";
import { welcomeTheme, layout } from "../../theme/tokens";
import { GradientFill } from "../../components/PremiumVisuals";
import type { Course, TodayHome } from "../../domain/contracts";

type Props = {
  compactWidth:boolean; todayHome:TodayHome|null; todayLoading:boolean; todayError:string; hasQuestions:boolean;
  courses:Course[]; catalogueStatus:"loading"|"ready"|"error"; onCatalogueRetry:()=>void; overallAccuracy:string; lastFiveAccuracy:string; primaryLabel:string;
  onPractice:()=>void; onRetry:()=>void; onProgress:()=>void; onRevision:()=>void; onLearn:()=>void; onCourse:(course:Course)=>void;
  displayName?:string|null; serviceStatus:"checking"|"online"|"offline"; onProfile:()=>void;
};

const ink=welcomeTheme.ink, purple=welcomeTheme.accent, secondary=welcomeTheme.secondary;
// Today uses the welcome palette with reference-matched, lower-saturation card surfaces.
const todayPalette={streak:"#FDF0EF",goal:"#F3EAFD",continue:"#F0E8FC",lilac:"#F2E3FC",mint:"#DDF6EB",peach:"#FDEDE3",sky:"#E3F0FC"} as const;
const mountain=require("../learn/assets/mountain-today.jpg");
const mentor=require("./assets/mentor.jpg"), practice=require("./assets/practice.jpg"), brand=require("./assets/brand.jpg");
const clamp=(n:number)=>Math.max(0,Math.min(100,n));

function Tap({children,onPress,label,style,hitSlop,hint,testID}:{children:React.ReactNode;onPress:()=>void;label:string;style?:import("react-native").StyleProp<import("react-native").ViewStyle>;hitSlop?:number;hint?:string;testID?:string}) {
  return <MotionPressable nativeAndroidFeedback testID={testID} accessibilityRole="button" accessibilityLabel={label} accessibilityHint={hint} onPress={onPress} hitSlop={hitSlop} android_ripple={{color:"#6B24DE22"}} style={style}>{children}</MotionPressable>;
}
function Section({title,icon,action,onPress}:{title:string;icon:string;action?:string;onPress?:()=>void}) {
  return <View style={ui.section}><Text accessibilityRole="header" style={ui.sectionTitle}><Text style={ui.sectionIcon}>{icon} </Text>{title}</Text>{action&&onPress&&<Tap label={action} onPress={onPress} style={ui.sectionAction} hitSlop={8}><Text style={ui.link}>{action} →</Text></Tap>}</View>;
}
function Bar({value,label}:{value:number;label:string}) {
  const pct=clamp(value);
  return <View accessibilityRole="progressbar" accessibilityLabel={label} accessibilityValue={{min:0,max:100,now:pct}} style={ui.track}><View style={[ui.fill,{width:`${pct}%`}]}><GradientFill/></View></View>;
}

// Celebrate a real increase in streak once, with native transforms and no JS frame loop.
function StreakFlame({days}:{days:number|null}) {
  const allowed=useMotionAllowed();
  const [scale]=useState(()=>new Animated.Value(1));
  const previous=useRef(days);
  useEffect(()=>{
    const prior=previous.current;
    previous.current=days;
    if(!allowed||prior==null||days==null||days<=prior){scale.setValue(1);return;}
    const animation=Animated.sequence([
      Animated.timing(scale,{toValue:1.17,duration:150,useNativeDriver:true,isInteraction:false}),
      Animated.timing(scale,{toValue:1,duration:220,useNativeDriver:true,isInteraction:false}),
    ]);
    animation.start();
    return()=>{animation.stop();scale.setValue(1);};
  },[days,allowed,scale]);
  return <Animated.Text accessible={false} importantForAccessibility="no" style={[ui.largeIcon,{transform:[{scale}]}]}>🔥</Animated.Text>;
}
function StreakMilestone({days}:{days:number|null}) {
  const count=Math.min(7,Math.max(0,days??0));
  return <View accessibilityRole="progressbar" accessibilityLabel="Seven-day streak milestone" accessibilityValue={{min:0,max:7,now:count}} style={ui.streakDots}>
    {Array.from({length:7},(_,index)=><View key={index} accessible={false} importantForAccessibility="no" style={ui.dotItem}><View style={[ui.dot,index<count&&ui.dotEarned]}><Text style={[ui.dotMark,index<count&&ui.dotMarkEarned]}>{index<count?"✓":"·"}</Text></View><Text style={ui.dotLabel}>{index+1}</Text></View>)}
  </View>;
}

export function TodayScreen({todayHome,todayLoading,todayError,hasQuestions,courses,catalogueStatus,onCatalogueRetry,overallAccuracy,lastFiveAccuracy,primaryLabel,onPractice,onRetry,onProgress,onRevision,onLearn,onCourse,displayName,serviceStatus,onProfile}:Props) {
  const {width,fontScale}=useWindowDimensions();
  const wide=width>=350&&fontScale<=1.2;
  const dense=width>=360&&width<600&&fontScale<=1.05;
  const hour=new Date().getHours(), greeting=hour<12?"Good morning":hour<17?"Good afternoon":"Good evening";
  const firstName=displayName?.trim().split(/\s+/)[0];
  const goal=todayHome?.goal;
  const metrics=[
    {icon:"▤",value:todayHome?String(todayHome.content.verified_question_count):"—",label:"Verified questions",bg:todayPalette.lilac,color:"#7028D9"},
    {icon:"ϟ",value:todayHome?String(todayHome.metrics.total_attempts):"—",label:"Questions attempted",bg:todayPalette.mint,color:"#1DA16D"},
    {icon:"◷",value:todayHome?.metrics.last_5_accuracy_pct==null?lastFiveAccuracy:`${todayHome.metrics.last_5_accuracy_pct}%`,label:"Last 5 accuracy",bg:todayPalette.peach,color:"#CB642C"},
    {icon:"▥",value:todayHome?.metrics.overall_accuracy_pct==null?overallAccuracy:`${todayHome.metrics.overall_accuracy_pct}%`,label:"Overall accuracy",bg:todayPalette.sky,color:"#197AC3"},
  ];
  const shortcuts=[
    {label:"Revision",icon:"↺",bg:welcomeTheme.lilac,color:"#7824D7",action:onRevision},
    {label:"Daily practice",icon:"◎",bg:welcomeTheme.peach,color:"#D56B24",action:onPractice},
    {label:"Courses",icon:"▤",bg:welcomeTheme.mint,color:"#13885C",action:onLearn},
    {label:"Study progress",icon:"▥",bg:welcomeTheme.sky,color:"#1672B9",action:onProgress},
  ];
  return <View style={[ui.root,dense&&ui.denseRoot]} testID="today-design-02">
    <View style={ui.referenceHeader}><View style={ui.brandRow}><View style={ui.brand}><Image source={brand} style={ui.brandIcon} fadeDuration={0} accessible={false}/><Text style={ui.brandName}>Tayar.ai</Text></View></View>
    <View style={ui.greeting}>{wide&&<Image source={mountain} style={ui.mountain} resizeMode="stretch" fadeDuration={0} accessible={false}/>}<Text accessibilityRole="header" style={ui.greetingTitle}>{greeting}{firstName?", "+firstName:""} 👋</Text><Text style={[ui.body,wide&&ui.greetingBody]}>Keep your learning streak alive and get closer to your goals!</Text></View><Tap label="Open profile and settings" onPress={onProfile} style={ui.avatar}><View style={ui.avatarVisual}><Text style={ui.avatarText}>{firstName?.charAt(0).toUpperCase()||"T"}</Text></View></Tap></View>
    {serviceStatus!=="online"&&<Text accessibilityLiveRegion="polite" style={ui.status}>{serviceStatus==="offline"?"Service unavailable · retry later":"Connecting to learning services…"}</Text>}
    <View style={[ui.hero,!wide&&ui.heroLarge]}>
      <Image source={mentor} resizeMode={dense?"stretch":"cover"} fadeDuration={0} style={[ui.heroArt,!wide&&ui.heroArtLarge]} accessible={false}/>
      <View style={[ui.heroCopy,dense&&ui.heroCopyDense,!wide&&ui.heroCopyLarge]}><Text testID="today-hero-title" accessibilityRole="header" style={ui.heroTitle}>Your Learning{dense?"\n":" "}<Text style={ui.heroHighlight}>Journey Starts Here</Text></Text><Text style={ui.heroDetail}>Learn smarter with verified questions and daily practice.</Text><Tap label="Explore courses" onPress={onLearn} style={[ui.heroButton,dense&&ui.heroButtonDense]}><View style={ui.heroPill}><View style={ui.playDot}><Text accessible={false} style={ui.playGlyph}>▶</Text></View><Text style={ui.heroButtonText}>Explore courses →</Text></View></Tap></View>
    </View>
    {todayLoading&&!todayHome?<View style={ui.state}><ActivityIndicator color={purple}/><Text accessibilityLiveRegion="polite" style={ui.body}>Loading your learning plan…</Text></View>:todayError&&!todayHome?<View style={ui.state}><Text accessibilityRole="header" style={ui.cardTitle}>Your plan is temporarily unavailable</Text><Text style={ui.body}>{todayError}</Text><Tap label="Retry today’s plan" onPress={onRetry} style={ui.retry}><Text style={ui.link}>Retry today’s plan</Text></Tap><Tap label="Open practice" onPress={onPractice} style={ui.retry}><Text style={ui.link}>Open practice</Text></Tap></View>:<>
      <View style={[ui.group,wide&&ui.row]}>
        <Tap label="View learning streak and progress" onPress={onProgress} style={[ui.goalCard,dense&&ui.goalDense,ui.streakCard]}><View style={ui.goalTitleRow}><StreakFlame days={goal?.streak_days??null}/><View style={ui.flex}><Text style={ui.cardTitle}>{goal?`${goal.streak_days}-Day Streak`:"Learning streak"}</Text><Text style={ui.small}>{goal&&goal.streak_days>0?"Keep your momentum going!":"Practise consistently."}</Text></View><View style={ui.goalArrow}><Text accessible={false} style={ui.goalArrowText}>›</Text></View></View><StreakMilestone days={goal?.streak_days??null}/></Tap>
        <View style={[ui.goalCard,dense&&ui.goalDense,ui.dailyCard]}><View style={ui.goalTitleRow}><Text accessible={false} style={ui.largeIcon}>🎯</Text><View style={ui.flex}><Text style={ui.cardTitle}>Daily Goal</Text><Text style={ui.small}>Practise {goal?goal.target_questions:"—"} questions today</Text></View>{dense&&<Text accessible={false} importantForAccessibility="no" style={ui.clockArt}>⏱️</Text>}</View><View style={[ui.goalBottom,!dense&&ui.goalBottomStack]}><View style={ui.flex}><Bar label="Daily goal progress" value={goal?.progress_pct??0}/></View><Text style={ui.goalCount}>{goal?`${goal.completed_questions} / ${goal.target_questions} questions`:"Goal unavailable"}</Text></View></View>
      </View>
      <Tap label={primaryLabel} onPress={onPractice} style={[ui.continueCard,dense&&ui.continueDense]}><Image source={practice} fadeDuration={0} style={[ui.practiceArt,!wide&&{width:64,height:64}]} resizeMode="contain" accessible={false}/><View style={ui.flex}><Text style={ui.link}>▶ {primaryLabel==="Resume saved practice"?"Continue Practice":"Daily Practice"}</Text><Text style={ui.cardTitle}>{primaryLabel}</Text><Text style={ui.small}>{primaryLabel==="Resume saved practice"?"Pick up where you left off":hasQuestions?"Your current practice workspace":todayHome?.exam.name||"RRB NTPC"}</Text></View><View style={ui.arrowCircle}><Text style={ui.arrow}>→</Text></View></Tap>
      <Tap testID={todayHome?"today-progress-summary":undefined} label="See Full Progress" hint={metrics.map(item=>item.label+": "+item.value).join(". ")} onPress={onProgress} style={ui.progressGroup}><View style={ui.progressHeader}><Text accessibilityRole="header" style={ui.sectionTitle}><Text style={ui.sectionIcon}>▥ </Text>Your Progress</Text><Text style={ui.link}>See Full Progress →</Text></View>
      <View style={[ui.metricGrid,wide&&ui.row]}>{metrics.map(item=><View key={item.label} style={[ui.metric,dense&&ui.metricDense,{backgroundColor:item.bg},!wide&&ui.metricHalf]}><View style={[ui.metricIconCircle,{backgroundColor:item.color+"18"}]}><Text style={[ui.metricIcon,{color:item.color}]}>{item.icon}</Text></View><View style={ui.metricText}><Text style={ui.metricValue}>{item.value}</Text><Text style={ui.metricLabel}>{item.label}</Text></View></View>)}</View></Tap>
    </>}
    <Tap label="See All Courses" onPress={onLearn} hitSlop={4} style={[ui.section,ui.courseSectionAction]}><Text accessibilityRole="header" style={ui.sectionTitle}><Text style={ui.sectionIcon}>▤ </Text>Explore Courses</Text><Text style={ui.link}>See All Courses →</Text></Tap>
    <CourseDiscovery courses={courses} status={catalogueStatus} onRetry={onCatalogueRetry} compact todayDesign onPractice={onCourse}/>
    <Section title="Quick Actions" icon="ϟ"/>
    <View style={[ui.metricGrid,wide&&ui.row]}>{shortcuts.map(item=><Tap key={item.label} label={item.label} onPress={item.action} style={[ui.shortcut,dense&&ui.shortcutDense,{backgroundColor:item.bg},!wide&&ui.metricHalf]}><View style={ui.shortcutPill}><Text style={[ui.metricIcon,{color:item.color}]}>{item.icon}</Text><Text style={ui.shortcutText}>{item.label}</Text></View></Tap>)}</View>
    {todayHome&&<View style={ui.recommendation}><View style={ui.flex}><Text style={ui.link}>Smart focus</Text><Text style={ui.cardTitle}>{todayHome.recommendation.title}</Text><Text style={ui.small}>{todayHome.recommendation.detail}</Text></View><Tap label="Open recommended focus" style={ui.cardLink} onPress={todayHome.recommendation.action==="start_practice"?onPractice:onRevision}><Text style={ui.link}>Open →</Text></Tap></View>}
  </View>;
}
const ui=StyleSheet.create({
  root:{gap:7,paddingBottom:12},denseRoot:{gap:6},referenceHeader:{position:"relative",gap:2,paddingBottom:1},flex:{flex:1,minWidth:0},brandRow:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",minHeight:31,paddingRight:48,paddingLeft:7},brand:{flexDirection:"row",alignItems:"center",gap:7},brandIcon:{width:24,height:24,borderRadius:5},brandName:{includeFontPadding:false,fontSize:18,fontWeight:"800",color:ink,letterSpacing:-0.3},avatar:{position:"absolute",top:0,right:0,width:48,height:48,alignItems:"center",justifyContent:"flex-start",paddingTop:3},avatarVisual:{width:34,height:34,borderRadius:17,borderWidth:1,borderColor:welcomeTheme.white,backgroundColor:welcomeTheme.lilac,alignItems:"center",justifyContent:"center"},avatarText:{fontSize:18,fontWeight:"800",color:purple},
  greeting:{gap:2,minHeight:44,justifyContent:"center",paddingLeft:7},mountain:{position:"absolute",width:"46%",height:53,right:0,bottom:-2},greetingBody:{maxWidth:"55%"},greetingTitle:{paddingRight:48,includeFontPadding:false,fontSize:17,fontWeight:"800",color:ink,letterSpacing:-0.25},body:{includeFontPadding:false,fontSize:10.5,lineHeight:12.5,color:secondary},status:{fontSize:12,color:secondary},
  hero:{backgroundColor:"#4430A6",experimental_backgroundImage:"linear-gradient(128deg, #392F95 0%, #4733B0 28%, #6950E8 52%, #9F63F3 100%)",borderRadius:14,minHeight:107,overflow:"hidden",justifyContent:"center"},heroArt:{position:"absolute",right:0,top:0,width:"64%",height:"100%"},heroCopy:{width:"47%",paddingHorizontal:15,paddingVertical:5,gap:3},heroCopyDense:{paddingBottom:32,minHeight:107,paddingTop:8},heroButtonDense:{position:"absolute",bottom:0,left:15},heroTitle:{includeFontPadding:false,fontSize:15.5,lineHeight:17,fontWeight:"800",color:"#FFFFFF"},heroHighlight:{color:"#F1C1FF"},heroDetail:{includeFontPadding:false,fontSize:9.5,lineHeight:11.5,color:"#F1E8FF"},heroButton:{alignSelf:"flex-start",minHeight:48,justifyContent:"center"},heroPill:{backgroundColor:welcomeTheme.surface,borderWidth:1,borderColor:welcomeTheme.white,borderRadius:20,paddingHorizontal:6,paddingVertical:3,flexDirection:"row",alignItems:"center",gap:4},playDot:{width:15,height:15,borderRadius:8,backgroundColor:purple,justifyContent:"center",alignItems:"center"},playGlyph:{color:"#FFF",fontSize:8,includeFontPadding:false},heroButtonText:{includeFontPadding:false,fontSize:9.5,color:purple,fontWeight:"800"},heroLarge:{paddingTop:110},heroArtLarge:{right:0,top:0,width:"100%",height:112},heroCopyLarge:{width:"100%"},
  group:{gap:8},row:{flexDirection:"row"},goalCard:{flex:1,minWidth:0,minHeight:90,padding:8,borderRadius:12,gap:5,borderWidth:1,borderColor:"#FFFFFF",elevation:1},goalDense:{minHeight:79,padding:8,gap:5,justifyContent:"space-between"},streakCard:{backgroundColor:todayPalette.streak,experimental_backgroundImage:"linear-gradient(120deg, #FFF2EC, #FBE7ED)"},streakDots:{flexDirection:"row",justifyContent:"space-between",gap:2},dotItem:{flex:1,alignItems:"center",gap:2},dot:{width:16,height:16,borderRadius:8,borderWidth:1,borderColor:"#D2C4D8",backgroundColor:"#FFF9F5",alignItems:"center",justifyContent:"center"},dotEarned:{backgroundColor:"#26BE72",borderColor:"#26BE72"},dotMark:{fontSize:11,color:"#A79AAC",fontWeight:"800",includeFontPadding:false},dotMarkEarned:{color:"#FFFFFF"},dotLabel:{fontSize:8,color:secondary,includeFontPadding:false},dailyCard:{backgroundColor:todayPalette.goal,experimental_backgroundImage:"linear-gradient(120deg, #F7F0FF, #EDE5FC)"},goalTitleRow:{flexDirection:"row",gap:5,alignItems:"center"},largeIcon:{fontSize:24},goalArrow:{width:18,height:18,borderRadius:9,backgroundColor:"#EBDDFA",alignItems:"center",justifyContent:"center"},goalArrowText:{fontSize:17,color:purple,includeFontPadding:false},clockArt:{fontSize:28,includeFontPadding:false},goalBottom:{flexDirection:"row",alignItems:"center",gap:5},goalBottomStack:{flexDirection:"column",alignItems:"stretch"},goalCount:{fontSize:9.5,color:ink,fontWeight:"700",includeFontPadding:false},cardTitle:{includeFontPadding:false,fontSize:13,fontWeight:"800",color:ink},small:{includeFontPadding:false,fontSize:11,lineHeight:13,color:secondary},cardLink:{minHeight:44,justifyContent:"center",alignSelf:"flex-start"},link:{includeFontPadding:false,fontSize:11,fontWeight:"800",color:purple},track:{height:7,backgroundColor:"#DDD4F0",borderRadius:8,overflow:"hidden"},fill:{height:7,borderRadius:8,backgroundColor:purple,overflow:"hidden"},
  continueCard:{flexDirection:"row",alignItems:"center",gap:8,minHeight:78,padding:7,backgroundColor:todayPalette.continue,experimental_backgroundImage:"linear-gradient(110deg, #F1E6FC, #F7F3FD 55%, #E7DDFB)",borderRadius:15,borderWidth:1,borderColor:"#FFFFFF"},continueDense:{minHeight:68,padding:4},practiceArt:{width:130,height:64,borderRadius:9},arrowCircle:{width:28,height:28,borderRadius:14,backgroundColor:"#E5D7FA",justifyContent:"center",alignItems:"center",marginRight:5},arrow:{color:purple,fontSize:20,lineHeight:22},section:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:6,minHeight:28},sectionTitle:{flexShrink:1,includeFontPadding:false,fontSize:13,fontWeight:"800",color:ink},sectionIcon:{color:purple,fontSize:15},courseSectionAction:{minHeight:layout.minimumTouchTarget},sectionAction:{minHeight:44,justifyContent:"center",alignItems:"flex-end",flexShrink:1},
  progressGroup:{gap:4,minHeight:48},progressHeader:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8,minHeight:24},metricGrid:{flexDirection:"row",flexWrap:"wrap",gap:6},metric:{flex:1,minWidth:0,minHeight:48,borderRadius:12,padding:5,gap:3,flexDirection:"row",alignItems:"center",justifyContent:"center",borderWidth:1,borderColor:"#FFFFFF"},metricText:{flex:1,minWidth:0},metricDense:{padding:4,gap:3},metricHalf:{flexBasis:"44%"},metricIconCircle:{width:29,height:29,borderRadius:15,alignItems:"center",justifyContent:"center"},metricIcon:{includeFontPadding:false,fontSize:20,fontWeight:"800"},metricValue:{includeFontPadding:false,fontSize:14,fontWeight:"900",color:ink},metricLabel:{includeFontPadding:false,fontSize:9.5,lineHeight:11,textAlign:"left",color:secondary},shortcut:{flex:1,minWidth:0,minHeight:48,borderRadius:12,borderWidth:1,borderColor:welcomeTheme.white,flexDirection:"row",justifyContent:"center",alignItems:"center",padding:5,gap:3},shortcutDense:{padding:3,gap:3},shortcutPill:{flexDirection:"row",alignItems:"center",justifyContent:"center",gap:3,flex:1},shortcutText:{flexShrink:1,includeFontPadding:false,fontSize:10,fontWeight:"800",textAlign:"center",color:ink},recommendation:{backgroundColor:"#F2EDFF",borderRadius:14,padding:12,flexDirection:"row",alignItems:"center",gap:8},state:{padding:15,borderRadius:16,backgroundColor:welcomeTheme.surface,gap:8},retry:{minHeight:44,justifyContent:"center"},
});
