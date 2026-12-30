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
const todayPalette={streak:"#FDF0EF",goal:"#F3EAFD",continue:"#F0E8FC",lilac:"#F2E3FC",mint:"#DBF5E9",peach:"#FEEBDE",sky:"#DFEDFC"} as const;
// The clean split illustration excludes the mock greeting, avatar and bell.
const mountain=require("./assets/today-mountain.jpg"), mountainCloud=require("./assets/today-cloud.jpg");
const quickPractice=require("./assets/quick-practice.png"), quickCourses=require("./assets/quick-courses.png");
const mentor=require("./assets/mentor.jpg"), practice=require("./assets/practice.jpg"), brand=require("./assets/brand.jpg");
// Only isolated decorative artwork from the owner's design is reused. All
// headings, counters, catalogue cards and action controls are native and live.
const mentorWide=require("./assets/mentor-wide.jpg"), mentorLeaves=require("./assets/mentor-leaves.jpg"),
  heroLeft=require("./assets/hero-left.jpg"), practiceWide=require("./assets/practice-wide.jpg"),
  streakArt=require("./assets/streak-flame.jpg"), targetArt=require("./assets/goal-target.jpg"),
  clockArt=require("./assets/goal-clock.jpg"), metricBank=require("./assets/metric-bank.jpg"), metricAttempts=require("./assets/metric-attempts.jpg"), metricRecent=require("./assets/metric-recent.jpg"), metricOverall=require("./assets/metric-overall.jpg");
const clamp=(n:number)=>Math.max(0,Math.min(100,n));

function Tap({children,onPress,label,style,hitSlop,hint,testID}:{children:React.ReactNode;onPress:()=>void;label:string;style?:import("react-native").StyleProp<import("react-native").ViewStyle>;hitSlop?:number|{top?:number;bottom?:number;left?:number;right?:number};hint?:string;testID?:string}) {
  return <MotionPressable nativeAndroidFeedback testID={testID} accessibilityRole="button" accessibilityLabel={label} accessibilityHint={hint} onPress={onPress} hitSlop={hitSlop} android_ripple={{color:"#6B24DE22"}} style={style}>{children}</MotionPressable>;
}
function Section({title,icon,action,onPress,compact=false}:{title:string;icon:string;action?:string;onPress?:()=>void;compact?:boolean}) {
  return <View style={[ui.section,compact&&ui.quickHeaderDense]}><Text accessibilityRole="header" style={ui.sectionTitle}><Text style={ui.sectionIcon}>{icon} </Text>{title}</Text>{action&&onPress&&<Tap label={action} onPress={onPress} style={ui.sectionAction} hitSlop={8}><Text style={ui.link}>{action} →</Text></Tap>}</View>;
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
  return <Animated.Image source={streakArt} resizeMode="contain" fadeDuration={0} accessible={false} importantForAccessibility="no" style={[ui.streakArt,{transform:[{scale}]}]}/>;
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
    {art:metricBank,icon:"▤",value:todayHome?String(todayHome.content.verified_question_count):"—",label:"Verified questions",bg:todayPalette.lilac,color:"#7028D9"},
    {art:metricAttempts,icon:"ϟ",value:todayHome?String(todayHome.metrics.total_attempts):"—",label:"Questions attempted",bg:todayPalette.mint,color:"#1DA16D"},
    {art:metricRecent,icon:"◷",value:todayHome?.metrics.last_5_accuracy_pct==null?lastFiveAccuracy:`${todayHome.metrics.last_5_accuracy_pct}%`,label:"Last 5 accuracy",bg:todayPalette.peach,color:"#CB642C"},
    {art:metricOverall,icon:"▥",value:todayHome?.metrics.overall_accuracy_pct==null?overallAccuracy:`${todayHome.metrics.overall_accuracy_pct}%`,label:"Overall accuracy",bg:todayPalette.sky,color:"#197AC3"},
  ];
  const shortcuts=[
    {id:"revision",label:"Revision",icon:"↺",bg:welcomeTheme.lilac,color:"#7824D7",action:onRevision},
    {id:"practice",label:"Daily practice",icon:"◎",bg:welcomeTheme.peach,color:"#D56B24",action:onPractice},
    {id:"courses",label:"Courses",icon:"▤",bg:welcomeTheme.mint,color:"#13885C",action:onLearn},
    {id:"progress",label:"Study progress",icon:"▥",bg:welcomeTheme.sky,color:"#1672B9",action:onProgress},
  ];
  return <View style={[ui.root,dense&&ui.denseRoot]} testID="today-design-02">
    <View style={[ui.referenceHeader,dense&&ui.referenceHeaderDense]}><View style={ui.brandRow}><View style={ui.brand}><Image source={brand} style={ui.brandIcon} fadeDuration={0} accessible={false}/><Text style={ui.brandName}>Tayar.ai</Text></View></View>
    <View style={[ui.greeting,dense&&ui.greetingDense]}>{wide&&<><Image source={mountain} style={[ui.mountain,dense&&ui.mountainDense]} resizeMode="stretch" fadeDuration={0} accessible={false}/>{dense&&<Image source={mountainCloud} style={ui.mountainCloud} resizeMode="stretch" fadeDuration={0} accessible={false}/>}</>}<Text accessibilityRole="header" style={ui.greetingTitle}>{greeting}{firstName?", "+firstName:""} 👋</Text><Text style={[ui.body,wide&&ui.greetingBody]}>Keep your learning streak alive and get closer to your goals!</Text></View><Tap label="Open profile and settings" onPress={onProfile} style={ui.avatar}><View style={ui.avatarVisual}><Text style={ui.avatarText}>{firstName?.charAt(0).toUpperCase()||"T"}</Text></View></Tap></View>
    {serviceStatus!=="online"&&<Text accessibilityLiveRegion="polite" style={ui.status}>{serviceStatus==="offline"?"Service unavailable · retry later":"Connecting to learning services…"}</Text>}
    <View style={[ui.hero,!wide&&ui.heroLarge]}>
      {dense?<><Image source={heroLeft} resizeMode="stretch" fadeDuration={0} style={ui.heroLeft} accessible={false}/><Image source={mentorWide} resizeMode="stretch" fadeDuration={0} style={ui.heroWideArt} accessible={false}/><Image source={mentorLeaves} resizeMode="stretch" fadeDuration={0} style={ui.heroLeaves} accessible={false}/><View pointerEvents="none" style={ui.heroBubble}/></>:<Image source={mentor} resizeMode="cover" fadeDuration={0} style={[ui.heroArt,!wide&&ui.heroArtLarge]} accessible={false}/>}

      <View style={[ui.heroCopy,dense&&ui.heroCopyDense,!wide&&ui.heroCopyLarge]}><Text testID="today-hero-title" accessibilityRole="header" style={ui.heroTitle}>Your Learning{dense?"\n":" "}<Text style={ui.heroHighlight}>Journey Starts Here</Text></Text><Text style={ui.heroDetail}>Learn smarter with verified questions and daily practice.</Text><Tap label="Explore courses" onPress={onLearn} style={[ui.heroButton,dense&&ui.heroButtonDense]}><View style={ui.heroPill}><View style={ui.playDot}><Text accessible={false} style={ui.playGlyph}>▶</Text></View><Text style={ui.heroButtonText}>Explore courses →</Text></View></Tap></View>
    </View>
    {todayLoading&&!todayHome?<View style={ui.state}><ActivityIndicator color={purple}/><Text accessibilityLiveRegion="polite" style={ui.body}>Loading your learning plan…</Text></View>:todayError&&!todayHome?<View style={ui.state}><Text accessibilityRole="header" style={ui.cardTitle}>Your plan is temporarily unavailable</Text><Text style={ui.body}>{todayError}</Text><Tap label="Retry today’s plan" onPress={onRetry} style={ui.retry}><Text style={ui.link}>Retry today’s plan</Text></Tap><Tap label="Open practice" onPress={onPractice} style={ui.retry}><Text style={ui.link}>Open practice</Text></Tap></View>:<>
      <View style={[ui.group,wide&&ui.row]}>
        <Tap label="View learning streak and progress" onPress={onProgress} style={[ui.goalCard,dense&&ui.goalDense,ui.streakCard]}><View style={ui.goalTitleRow}><StreakFlame days={goal?.streak_days??null}/><View style={ui.flex}><Text style={ui.cardTitle}>{goal?`${goal.streak_days}-Day Streak`:"Learning streak"}</Text><Text style={ui.small}>{goal&&goal.streak_days>0?"Keep your momentum going!":"Practise consistently."}</Text></View><View style={ui.goalArrow}><Text accessible={false} style={ui.goalArrowText}>›</Text></View></View><StreakMilestone days={goal?.streak_days??null}/></Tap>
        <View style={[ui.goalCard,dense&&ui.goalDense,ui.dailyCard]}><View style={ui.goalTitleRow}><Image source={targetArt} resizeMode="contain" fadeDuration={0} accessible={false} style={ui.targetArt}/><View style={ui.flex}><Text style={ui.cardTitle}>Daily Goal</Text><Text style={ui.small}>Practise {goal?goal.target_questions:"—"} questions today</Text></View>{dense&&<Image source={clockArt} resizeMode="contain" fadeDuration={0} accessible={false} importantForAccessibility="no" style={ui.clockArt}/>}</View><View style={[ui.goalBottom,!dense&&ui.goalBottomStack]}><View style={ui.flex}><Bar label="Daily goal progress" value={goal?.progress_pct??0}/></View><Text style={ui.goalCount}>{goal?`${goal.completed_questions} / ${goal.target_questions} questions`:"Goal unavailable"}</Text></View></View>
      </View>
      <Tap label={primaryLabel} onPress={onPractice} style={[ui.continueCard,dense&&ui.continueDense]}><Image source={dense?practiceWide:practice} fadeDuration={0} style={[ui.practiceArt,dense&&ui.practiceArtDense,!wide&&{width:64,height:64}]} resizeMode={dense?"stretch":"contain"} accessible={false}/><View style={ui.flex}><Text style={ui.link}>▶ {primaryLabel==="Resume saved practice"?"Continue Practice":"Daily Practice"}</Text><Text style={ui.cardTitle}>{primaryLabel}</Text><Text style={ui.small}>{primaryLabel==="Resume saved practice"?"Pick up where you left off":hasQuestions?"Your current practice workspace":todayHome?.exam.name||"RRB NTPC"}</Text></View><View style={ui.arrowCircle}><Text style={ui.arrow}>→</Text></View></Tap>
      <Tap testID={todayHome?"today-progress-summary":undefined} label="See Full Progress" hint={metrics.map(item=>item.label+": "+item.value).join(". ")} onPress={onProgress} style={[ui.progressGroup,dense&&ui.progressGroupDense]}><View style={[ui.progressHeader,dense&&ui.progressHeaderDense]}><Text accessibilityRole="header" style={ui.sectionTitle}><Text style={ui.sectionIcon}>▥ </Text>Your Progress</Text><Text style={ui.link}>See Full Progress →</Text></View>
      <View style={[ui.metricGrid,wide&&ui.row]}>{metrics.map(item=><View key={item.label} style={[ui.metric,dense&&ui.metricDense,{backgroundColor:item.bg},!wide&&ui.metricHalf]}><Image source={item.art} accessible={false} fadeDuration={0} resizeMode="contain" style={ui.metricArt}/><View style={ui.metricText}><Text style={ui.metricValue}>{item.value}</Text><Text style={ui.metricLabel}>{item.label}</Text></View></View>)}</View></Tap>
    </>}
    <Tap label="See All Courses" onPress={onLearn} hitSlop={dense?{top:14,bottom:14,left:0,right:0}:4} style={[ui.section,ui.courseSectionAction,dense&&ui.courseHeaderDense]}><Text accessibilityRole="header" style={ui.sectionTitle}><Text style={ui.sectionIcon}>▤ </Text>Explore Courses</Text><Text style={ui.link}>See All Courses →</Text></Tap>
    <CourseDiscovery courses={courses} status={catalogueStatus} onRetry={onCatalogueRetry} compact todayDesign onPractice={onCourse}/>
    <Section title="Quick Actions" icon="ϟ" compact={dense}/>
    <View style={[ui.metricGrid,wide&&ui.row]}>{shortcuts.map(item=><Tap key={item.id} testID={"today-quick-"+item.id} label={item.label} onPress={item.action} style={[ui.shortcut,dense&&ui.shortcutDense,!dense&&{backgroundColor:item.bg},!wide&&ui.metricHalf]}><View style={[ui.shortcutPill,dense&&ui.shortcutPillDense,dense&&{backgroundColor:item.bg}]}>{dense&&(item.id==="practice"||item.id==="courses")?<Image source={item.id==="practice"?quickPractice:quickCourses} accessible={false} fadeDuration={0} resizeMode="contain" style={{width:20,height:20,tintColor:item.color}}/>:<Text style={[ui.metricIcon,{color:item.color}]}>{item.icon}</Text>}<Text style={ui.shortcutText}>{dense&&item.id==="progress"?"Progress":dense&&item.id==="practice"?"Practice":item.label}</Text></View></Tap>)}</View>
    {todayHome&&<View style={ui.recommendation}><View style={ui.flex}><Text style={ui.link}>Smart focus</Text><Text style={ui.cardTitle}>{todayHome.recommendation.title}</Text><Text style={ui.small}>{todayHome.recommendation.detail}</Text></View><Tap label="Open recommended focus" style={ui.cardLink} onPress={todayHome.recommendation.action==="start_practice"?onPractice:onRevision}><Text style={ui.link}>Open →</Text></Tap></View>}
  </View>;
}
const ui=StyleSheet.create({
  root:{gap:7,paddingBottom:12},denseRoot:{gap:4},referenceHeader:{position:"relative",gap:2,paddingBottom:1},referenceHeaderDense:{paddingBottom:5},flex:{flex:1,minWidth:0},brandRow:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",minHeight:31,paddingRight:48,paddingLeft:7},brand:{flexDirection:"row",alignItems:"center",gap:7},brandIcon:{width:24,height:24,borderRadius:5},brandName:{includeFontPadding:false,fontSize:18,fontWeight:"800",color:ink,letterSpacing:-0.3},avatar:{position:"absolute",top:0,right:0,width:48,height:48,alignItems:"center",justifyContent:"flex-start",paddingTop:3},avatarVisual:{width:34,height:34,borderRadius:17,borderWidth:1,borderColor:welcomeTheme.white,backgroundColor:welcomeTheme.lilac,alignItems:"center",justifyContent:"center"},avatarText:{fontSize:18,fontWeight:"800",color:purple},
  greeting:{gap:2,minHeight:44,justifyContent:"center",paddingLeft:7},greetingDense:{minHeight:48},mountain:{position:"absolute",width:"44%",height:46,right:0,bottom:-3},mountainDense:{right:-10,bottom:-7,height:50},mountainCloud:{position:"absolute",right:"41.5%",bottom:-7,width:"7.7%",height:31},greetingBody:{maxWidth:"55%"},greetingTitle:{paddingRight:48,includeFontPadding:false,fontSize:17,fontWeight:"800",color:ink,letterSpacing:-0.25},body:{includeFontPadding:false,fontSize:10.5,lineHeight:12.5,color:secondary},status:{fontSize:12,color:secondary},
  hero:{backgroundColor:"#4430A6",experimental_backgroundImage:"linear-gradient(128deg, #392F95 0%, #4733B0 28%, #6950E8 52%, #9F63F3 100%)",borderRadius:14,minHeight:107,overflow:"hidden",justifyContent:"center"},heroArt:{position:"absolute",right:0,top:0,width:"64%",height:"100%"},heroLeft:{position:"absolute",left:0,top:0,width:"42.1%",height:"100%"},heroWideArt:{position:"absolute",right:0,top:0,width:"58%",height:"100%"},heroLeaves:{position:"absolute",left:"36.6%",bottom:0,width:"5.5%",height:"41.6%"},heroBubble:{position:"absolute",bottom:-10,left:-13,width:34,height:34,borderRadius:17,backgroundColor:"#16A5F5"},heroCopy:{width:"47%",paddingHorizontal:15,paddingVertical:5,gap:3},heroCopyDense:{paddingBottom:30,minHeight:107,paddingTop:9},heroButtonDense:{position:"absolute",bottom:-1,left:15},heroTitle:{includeFontPadding:false,fontSize:16,lineHeight:17,fontWeight:"800",color:"#FFFFFF"},heroHighlight:{color:"#F1C1FF"},heroDetail:{includeFontPadding:false,fontSize:9.5,lineHeight:11.5,color:"#F1E8FF"},heroButton:{alignSelf:"flex-start",minHeight:48,justifyContent:"center"},heroPill:{minWidth:122,backgroundColor:welcomeTheme.surface,borderWidth:1,borderColor:welcomeTheme.white,borderRadius:20,paddingHorizontal:6,paddingVertical:3,flexDirection:"row",alignItems:"center",gap:4},playDot:{width:15,height:15,borderRadius:8,backgroundColor:purple,justifyContent:"center",alignItems:"center"},playGlyph:{color:"#FFF",fontSize:8,includeFontPadding:false},heroButtonText:{includeFontPadding:false,fontSize:10,color:purple,fontWeight:"800"},heroLarge:{paddingTop:110},heroArtLarge:{right:0,top:0,width:"100%",height:112},heroCopyLarge:{width:"100%"},
  group:{gap:8},row:{flexDirection:"row"},goalCard:{flex:1,minWidth:0,minHeight:90,padding:8,borderRadius:12,gap:5,borderWidth:1,borderColor:"#FFFFFF",elevation:1},goalDense:{minHeight:78,padding:9,gap:4,justifyContent:"space-between"},streakCard:{backgroundColor:todayPalette.streak,experimental_backgroundImage:"linear-gradient(120deg, #FFF2EC, #FBE7ED)"},streakDots:{flexDirection:"row",justifyContent:"space-between",gap:2},dotItem:{flex:1,alignItems:"center",gap:2},dot:{width:16,height:16,borderRadius:8,borderWidth:1,borderColor:"#D2C4D8",backgroundColor:"#FFF9F5",alignItems:"center",justifyContent:"center"},dotEarned:{backgroundColor:"#26BE72",borderColor:"#26BE72"},dotMark:{fontSize:11,color:"#A79AAC",fontWeight:"800",includeFontPadding:false},dotMarkEarned:{color:"#FFFFFF"},dotLabel:{fontSize:8,color:secondary,includeFontPadding:false},dailyCard:{backgroundColor:todayPalette.goal,experimental_backgroundImage:"linear-gradient(120deg, #F7F0FF, #EDE5FC)"},goalTitleRow:{flexDirection:"row",gap:5,alignItems:"center"},streakArt:{width:29,height:34,borderRadius:4},targetArt:{width:27,height:27,borderRadius:4},goalArrow:{width:18,height:18,borderRadius:9,backgroundColor:"#EBDDFA",alignItems:"center",justifyContent:"center"},goalArrowText:{fontSize:17,color:purple,includeFontPadding:false},clockArt:{width:42,height:42,borderRadius:5},goalBottom:{flexDirection:"row",alignItems:"center",gap:8},goalBottomStack:{flexDirection:"column",alignItems:"stretch"},goalCount:{fontSize:9.5,color:ink,fontWeight:"700",includeFontPadding:false},cardTitle:{includeFontPadding:false,fontSize:13,fontWeight:"800",color:ink},small:{includeFontPadding:false,fontSize:11,lineHeight:13,color:secondary},cardLink:{minHeight:44,justifyContent:"center",alignSelf:"flex-start"},link:{includeFontPadding:false,fontSize:11,fontWeight:"800",color:purple},track:{height:8,backgroundColor:"#DFD5F3",borderRadius:8,overflow:"hidden"},fill:{height:8,borderRadius:8,backgroundColor:purple,overflow:"hidden"},
  continueCard:{flexDirection:"row",alignItems:"center",gap:8,minHeight:78,padding:7,backgroundColor:todayPalette.continue,experimental_backgroundImage:"linear-gradient(110deg, #F1E6FC, #F7F3FD 55%, #E7DDFB)",borderRadius:15,borderWidth:1,borderColor:"#FFFFFF"},continueDense:{minHeight:67,marginTop:5,padding:0,overflow:"hidden",elevation:1,shadowColor:welcomeTheme.shadow},practiceArt:{width:130,height:64,borderRadius:9},practiceArtDense:{width:137,height:66,borderRadius:0},arrowCircle:{width:28,height:28,borderRadius:14,backgroundColor:"#E5D7FA",justifyContent:"center",alignItems:"center",marginRight:5},arrow:{color:purple,fontSize:20,lineHeight:22},section:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:6,minHeight:28},sectionTitle:{flexShrink:1,includeFontPadding:false,fontSize:13,fontWeight:"800",color:ink},sectionIcon:{color:purple,fontSize:15},courseSectionAction:{minHeight:layout.minimumTouchTarget},courseHeaderDense:{minHeight:20},quickHeaderDense:{minHeight:18},sectionAction:{minHeight:44,justifyContent:"center",alignItems:"flex-end",flexShrink:1},
  progressGroup:{gap:4,minHeight:48},progressGroupDense:{gap:2},progressHeader:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8,minHeight:24},progressHeaderDense:{minHeight:19},metricGrid:{flexDirection:"row",flexWrap:"wrap",gap:6},metric:{flex:1,minWidth:0,minHeight:48,borderRadius:12,padding:5,gap:3,flexDirection:"row",alignItems:"center",justifyContent:"center",borderWidth:1,borderColor:"#FFFFFF"},metricText:{flex:1,minWidth:0},metricDense:{paddingHorizontal:5,paddingVertical:3,gap:3,minHeight:47,elevation:1,shadowColor:welcomeTheme.shadow},metricHalf:{flexBasis:"44%"},metricArt:{width:31,height:31,borderRadius:16},metricIcon:{includeFontPadding:false,fontSize:20,fontWeight:"800"},metricValue:{includeFontPadding:false,fontSize:14,fontWeight:"900",color:ink},metricLabel:{includeFontPadding:false,fontSize:9.5,lineHeight:11,textAlign:"left",color:secondary},shortcut:{flex:1,minWidth:0,minHeight:48,borderRadius:12,borderWidth:1,borderColor:welcomeTheme.white,flexDirection:"row",justifyContent:"center",alignItems:"center",padding:5,gap:3},shortcutDense:{padding:0,gap:0,borderWidth:0,alignItems:"flex-start",justifyContent:"flex-start"},shortcutPill:{flexDirection:"row",alignItems:"center",justifyContent:"center",gap:3,flex:1},shortcutPillDense:{height:31,flex:0,alignSelf:"stretch",width:"100%",borderRadius:12,borderWidth:1,borderColor:welcomeTheme.white,paddingHorizontal:3},shortcutText:{flexShrink:1,includeFontPadding:false,fontSize:10,fontWeight:"800",textAlign:"center",color:ink},recommendation:{backgroundColor:"#F2EDFF",borderRadius:14,padding:12,flexDirection:"row",alignItems:"center",gap:8},state:{padding:15,borderRadius:16,backgroundColor:welcomeTheme.surface,gap:8},retry:{minHeight:44,justifyContent:"center"},
});
