import React, { useState } from "react";
import { FlatList, Image, Text, TouchableOpacity, View } from "react-native";
import { PageHeader } from "../../components/PageHeader";
import { ActionButton } from "../../components/ActionButton";
import { Metric } from "../../components/Metric";
import type { Course, TodayHome } from "../../domain/contracts";
import { s } from "../../theme/appStyles";
import { C } from "../../theme/tokens";

export function TodayScreen({compactWidth,todayHome,todayLoading,todayError,hasQuestions,courses,overallAccuracy,lastFiveAccuracy,primaryLabel,onPractice,onRetry,onProgress,onRevision,onLearn,onCourse}: {
  compactWidth:boolean; todayHome:TodayHome|null; todayLoading:boolean; todayError:string; hasQuestions:boolean;
  courses:Course[]; overallAccuracy:string; lastFiveAccuracy:string; primaryLabel:string;
  onPractice:()=>void; onRetry:()=>void; onProgress:()=>void; onRevision:()=>void; onLearn:()=>void; onCourse:(course:Course)=>void;
}) {
  return (<>
        
        
        <PageHeader eyebrow="YOUR STUDY SPACE" leadingContent={<Text style={s.greeting}>{new Date().getHours()<12?"Good morning":new Date().getHours()<17?"Good afternoon":"Good evening"} 👋</Text>} title="What will you practise today?" description="One focused set is enough to keep moving." compact={compactWidth} />
        <View style={s.examHero}>
          <View style={s.examHeroTop}><View style={s.examLogo}><Text style={s.examLogoText}>RRB</Text></View><View style={s.examHeroCopy}><Text style={s.examEyebrow}>PREPARING FOR</Text><Text style={s.examName}>RRB NTPC</Text></View></View>
        </View>
        {todayLoading && !todayHome ? <View style={s.todayStateCard}><View style={s.todaySkeleton}><View style={s.skeletonLineWide}/><View style={s.skeletonLine}/><View style={s.skeletonBlock}/></View></View> : todayError && !todayHome ? <View style={s.todayStateCard}><Text style={s.tag}>TODAY’S PLAN</Text><Text style={s.cardTitle}>Your plan is temporarily unavailable</Text><Text style={s.body}>{todayError}</Text><ActionButton label="Retry today’s plan" onPress={() => onRetry()} /><ActionButton label="Open practice" onPress={() => onPractice()} variant="secondary" /></View> : <>
          <View style={s.todayGoalCard}>
            <View style={s.todayCardHeader}><View><Text style={s.todayEyebrow}>TODAY’S GOAL</Text><Text style={s.todayGoalTitle}>{todayHome?.goal.completed_questions ?? 0} of {todayHome?.goal.target_questions ?? 10} questions</Text></View><View style={s.streakPill}><Text style={s.streakGlyph}>✦</Text><Text style={s.streakText}>{todayHome?.goal.streak_days ?? 0} day streak</Text></View></View>
            <View style={s.goalTrack}><View style={[s.goalFill,{width:`${todayHome?.goal.progress_pct ?? 0}%`}]}/></View>
            <Text style={s.todayGoalDetail}>{todayHome?.goal.progress_pct ? `${todayHome.goal.progress_pct}% complete · keep your momentum.` : "A short verified set is ready when you are."}</Text>
            <Text style={s.todayContentMeta}>{todayHome ? `${todayHome.content.verified_question_count} verified questions · ${todayHome.content.bank_version}` : "Source-verified practice content"}</Text>
          </View>
          <Text style={s.section}>Your next best step</Text>
          <TouchableOpacity accessibilityRole="button" accessibilityLabel={primaryLabel} onPress={() => onPractice()} activeOpacity={0.86} style={s.continueCard}>
            <View style={s.continueIcon}><Text style={s.continueGlyph}>▶</Text></View><View style={s.continueCopy}><Text style={s.continueEyebrow}>RECOMMENDED FOR YOU</Text><Text style={s.continueTitle}>{primaryLabel}</Text><Text style={s.continueDetail}>{primaryLabel === "Resume saved practice" ? "Return to your active saved session." : hasQuestions ? "Open your current practice workspace." : "Practice with source-verified questions."}</Text></View><Text style={s.continueArrow}>›</Text>
          </TouchableOpacity>
          <View style={s.recommendationCard}><View style={s.recommendationIcon}><Text style={s.recommendationGlyph}>↗</Text></View><View style={{flex:1}}><Text style={s.todayEyebrow}>SMART FOCUS</Text><Text style={s.recommendationTitle}>{todayHome?.recommendation.title || "Build your baseline"}</Text><Text style={s.recommendationDetail}>{todayHome?.recommendation.detail || "Your next recommendation will appear after a few answers."}</Text></View><TouchableOpacity accessibilityRole="button" onPress={() => todayHome?.recommendation.action === "start_practice" ? onPractice() : onRevision()} style={s.recommendationButton}><Text style={s.recommendationButtonText}>Open</Text></TouchableOpacity></View>
          <View style={s.sectionHeader}><Text style={s.section}>Your progress</Text><TouchableOpacity accessibilityRole="button" onPress={() => onProgress()} style={s.textAction}><Text style={s.seeAll}>View all ›</Text></TouchableOpacity></View>
          <View style={s.grid}><Metric label="ACCURACY" value={todayHome?.metrics.overall_accuracy_pct == null ? overallAccuracy : `${todayHome.metrics.overall_accuracy_pct}%`} color={C.teal}/><Metric label="LAST 5" value={todayHome?.metrics.last_5_accuracy_pct == null ? lastFiveAccuracy : `${todayHome.metrics.last_5_accuracy_pct}%`} color={C.blue}/><Metric label="QUESTIONS" value={todayHome ? String(todayHome.metrics.total_attempts) : "—"} color={C.amber}/></View>
          <View style={s.sectionHeader}><Text style={s.section}>Explore courses</Text><TouchableOpacity accessibilityRole="button" onPress={() => onLearn()} style={s.textAction}><Text style={s.seeAll}>See all</Text></TouchableOpacity></View>
          <HomeCourseRail courses={courses} onCourse={onCourse} />
          <Text style={s.section}>Quick actions</Text>
          <View style={s.shortcutGrid}><Shortcut title="Practice" detail="Open practice workspace" onPress={onPractice}/><Shortcut title="Progress" detail="Accuracy and trends" onPress={() => onProgress()}/><Shortcut title="Revision" detail="Review weak topics" onPress={() => onRevision()}/><Shortcut title="Learn" detail="Topics and exam paths" onPress={() => onLearn()}/></View>
        </>}
        </>);
}
function HomeCourseRail({courses,onCourse}:{courses:Course[],onCourse:(course:Course)=>void}) {
  const visibleCourses = courses;
  const imageFor = (key:string) => key === "newspaper" ? "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=640&q=80" : key === "reasoning" ? "https://images.unsplash.com/photo-1509228468518-180dd4864904?w=640&q=80" : "https://images.unsplash.com/photo-1434030216411-0b793f4b4173?w=640&q=80";
  return <FlatList horizontal data={visibleCourses} keyExtractor={course=>course.id} showsHorizontalScrollIndicator={false} contentContainerStyle={s.courseRail} accessibilityLabel="Available courses" renderItem={({item:course})=><TouchableOpacity accessibilityRole="button" accessibilityLabel={`Open ${course.title} course`} onPress={() => onCourse(course)} activeOpacity={0.88} style={s.courseTile}>
      <CourseArtwork uri={imageFor(course.image_key)} title={course.title}/><View style={s.courseImageShade}/><View style={s.courseBadge}><Text style={s.courseBadgeText}>{course.status === "published"?"AVAILABLE":"CATALOGUE"}</Text></View>
      <View style={s.courseTileBody}><Text style={s.courseTileTitle}>{course.title}</Text><Text style={s.courseTileDetail}>{course.subtitle}</Text><View style={s.courseTileMeta}><Text style={s.courseTileMetaIcon}>◉</Text><Text style={s.courseTileMetaText}>{course.question_count ? `${course.question_count} verified questions` : "Details available"}</Text><Text style={s.courseTileArrow}>›</Text></View></View>
    </TouchableOpacity>} />;
}

function Shortcut({title,detail,onPress}:{title:string,detail:string,onPress:()=>void}) {
  const icon = title === "Practice" ? "▶" : title === "Progress" ? "↗" : title === "Revision" ? "↺" : "▦";
  return <TouchableOpacity accessibilityRole="button" onPress={onPress} style={s.shortcut}><View style={s.shortcutTop}><View style={s.shortcutIcon}><Text style={s.shortcutGlyph}>{icon}</Text></View><Text style={s.shortcutArrow}>›</Text></View><Text style={s.shortcutTitle}>{title}</Text><Text style={s.shortcutDetail}>{detail}</Text></TouchableOpacity>;
}

function CourseArtwork({uri,title}:{uri:string;title:string}) {
  const [failed,setFailed] = useState(false);
  return <View style={s.courseImage}><Text style={{color:C.text,fontWeight:"800",padding:12}}>{title}</Text>{!failed && <Image source={{uri}} onError={()=>setFailed(true)} style={[s.courseImage,{position:"absolute",top:0,left:0}]} accessibilityIgnoresInvertColors />}</View>;
}
