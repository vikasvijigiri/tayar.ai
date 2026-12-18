import React from "react";
import { Text, TouchableOpacity, View, useWindowDimensions } from "react-native";
import { MentorBanner, VisualTile } from "../../components/PremiumVisuals";
import { CourseDiscovery } from "../../components/CourseDiscovery";
import { PageHeader } from "../../components/PageHeader";
import { ActionButton } from "../../components/ActionButton";
import { Metric } from "../../components/Metric";
import type { Course, TodayHome } from "../../domain/contracts";
import { s } from "../../theme/appStyles";
import { C, visual } from "../../theme/tokens";

export function TodayScreen({compactWidth,todayHome,todayLoading,todayError,hasQuestions,courses,catalogueStatus,onCatalogueRetry,overallAccuracy,lastFiveAccuracy,primaryLabel,onPractice,onRetry,onProgress,onRevision,onLearn,onCourse}: {
  compactWidth:boolean; todayHome:TodayHome|null; todayLoading:boolean; todayError:string; hasQuestions:boolean;
  courses:Course[]; catalogueStatus:"loading"|"ready"|"error"; onCatalogueRetry:()=>void; overallAccuracy:string; lastFiveAccuracy:string; primaryLabel:string;
  onPractice:()=>void; onRetry:()=>void; onProgress:()=>void; onRevision:()=>void; onLearn:()=>void; onCourse:(course:Course)=>void;
}) {
  const {fontScale}=useWindowDimensions();
  const split=!compactWidth&&fontScale<=1.25;
  return (<>
        
        
        <PageHeader eyebrow="YOUR STUDY SPACE" leadingContent={<Text style={s.greeting}>{new Date().getHours()<12?"Good morning":new Date().getHours()<17?"Good afternoon":"Good evening"} 👋</Text>} title="Your learning dashboard" description="One focused set is enough to keep moving." compact={compactWidth} />
        <MentorBanner title="Your learning mentor is here" description="Keep learning with source-verified questions and personalised revision." action="Explore courses →" onPress={onLearn}/>
        <View style={s.examHero}>
          <View style={s.examHeroTop}><View style={s.examLogo}><Text style={s.examLogoText}>RRB</Text></View><View style={s.examHeroCopy}><Text style={s.examEyebrow}>PREPARING FOR</Text><Text style={s.examName}>RRB NTPC</Text></View></View>
        </View>
        {todayLoading && !todayHome ? <View style={s.todayStateCard}><View style={s.todaySkeleton}><View style={s.skeletonLineWide}/><View style={s.skeletonLine}/><View style={s.skeletonBlock}/></View></View> : todayError && !todayHome ? <View style={s.todayStateCard}><Text style={s.tag}>TODAY’S PLAN</Text><Text style={s.cardTitle}>Your plan is temporarily unavailable</Text><Text style={s.body}>{todayError}</Text><ActionButton label="Retry today’s plan" onPress={() => onRetry()} /><ActionButton label="Open practice" onPress={() => onPractice()} variant="secondary" /></View> : <>
          <View style={{flexDirection:split?"row":"column",gap:10,marginBottom:16}}>
            <View style={[s.todayGoalCard,{flex:1,backgroundColor:visual.peach,marginBottom:0}]}><VisualTile glyph="🔥" tone={visual.peach}/><Text style={s.todayEyebrow}>LEARNING STREAK</Text><Text style={s.todayGoalTitle}>{todayHome?todayHome.goal.streak_days+" days":"—"}</Text><Text style={s.todayGoalDetail}>Practise consistently to build momentum.</Text></View>
            <View style={[s.todayGoalCard,{flex:1,marginBottom:0}]}><VisualTile glyph="◎"/><Text style={s.todayEyebrow}>DAILY GOAL</Text><Text style={s.todayGoalTitle}>{todayHome?todayHome.goal.completed_questions+" / "+todayHome.goal.target_questions:"—"} questions</Text><View accessibilityRole="progressbar" accessibilityValue={{min:0,max:100,now:todayHome?.goal.progress_pct??0}} style={s.goalTrack}><View style={[s.goalFill,{width:`${todayHome?.goal.progress_pct??0}%`}]}/></View><Text style={s.todayGoalDetail}>{todayHome?todayHome.goal.progress_pct+"% complete":"Goal unavailable"}</Text></View>
          </View>
          {todayHome&&<Text style={[s.todayContentMeta,{marginBottom:12}]}>{todayHome.content.verified_question_count} verified questions · {todayHome.content.bank_version}</Text>}
          <Text style={s.section}>Your next best step</Text>
          <TouchableOpacity accessibilityRole="button" accessibilityLabel={primaryLabel} onPress={() => onPractice()} activeOpacity={0.86} style={s.continueCard}>
            <VisualTile glyph="▶"/><View style={s.continueCopy}><Text style={s.continueEyebrow}>RECOMMENDED FOR YOU</Text><Text style={s.continueTitle}>{primaryLabel}</Text><Text style={s.continueDetail}>{primaryLabel === "Resume saved practice" ? "Return to your active saved session." : hasQuestions ? "Open your current practice workspace." : "Practice with source-verified questions."}</Text></View><Text style={s.continueArrow}>›</Text>
          </TouchableOpacity>
          <View style={s.recommendationCard}><View style={s.recommendationIcon}><Text style={s.recommendationGlyph}>↗</Text></View><View style={{flex:1}}><Text style={s.todayEyebrow}>SMART FOCUS</Text><Text style={s.recommendationTitle}>{todayHome?.recommendation.title || "Build your baseline"}</Text><Text style={s.recommendationDetail}>{todayHome?.recommendation.detail || "Your next recommendation will appear after a few answers."}</Text></View><TouchableOpacity accessibilityRole="button" onPress={() => todayHome?.recommendation.action === "start_practice" ? onPractice() : onRevision()} style={s.recommendationButton}><Text style={s.recommendationButtonText}>Open</Text></TouchableOpacity></View>
          <View style={s.sectionHeader}><Text style={s.section}>Your progress</Text><TouchableOpacity accessibilityRole="button" onPress={() => onProgress()} style={s.textAction}><Text style={s.seeAll}>View all ›</Text></TouchableOpacity></View>
          <View style={s.grid}><Metric label="ACCURACY" value={todayHome?.metrics.overall_accuracy_pct == null ? overallAccuracy : `${todayHome.metrics.overall_accuracy_pct}%`} color={C.teal}/><Metric label="LAST 5" value={todayHome?.metrics.last_5_accuracy_pct == null ? lastFiveAccuracy : `${todayHome.metrics.last_5_accuracy_pct}%`} color={C.blue}/><Metric label="QUESTIONS" value={todayHome ? String(todayHome.metrics.total_attempts) : "—"} color={C.amber}/></View>
          <Text style={s.section}>Quick actions</Text>
          <View style={s.shortcutGrid}><Shortcut title="Practice" detail="Open practice workspace" onPress={onPractice}/><Shortcut title="Progress" detail="Accuracy and trends" onPress={() => onProgress()}/><Shortcut title="Revision" detail="Review weak topics" onPress={() => onRevision()}/><Shortcut title="Learn" detail="Topics and exam paths" onPress={() => onLearn()}/></View>
        </>}
          <View style={s.sectionHeader}><Text style={s.section}>Explore courses</Text><TouchableOpacity accessibilityRole="button" onPress={() => onLearn()} style={s.textAction}><Text style={s.seeAll}>See all</Text></TouchableOpacity></View>
          <CourseDiscovery courses={courses} status={catalogueStatus} onRetry={onCatalogueRetry} compact onPractice={onCourse} />
        </>);
}
function Shortcut({title,detail,onPress}:{title:string,detail:string,onPress:()=>void}) {
  const icon = title === "Practice" ? "▶" : title === "Progress" ? "↗" : title === "Revision" ? "↺" : "▦";
  return <TouchableOpacity accessibilityRole="button" onPress={onPress} style={s.shortcut}><View style={s.shortcutTop}><VisualTile glyph={icon}/><Text style={s.shortcutArrow}>›</Text></View><Text style={s.shortcutTitle}>{title}</Text><Text style={s.shortcutDetail}>{detail}</Text></TouchableOpacity>;
}

