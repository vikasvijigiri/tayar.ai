import React from "react";
import { Text, TouchableOpacity, View } from "react-native";
import { PageHeader } from "../../components/PageHeader";
import { SurfaceCard } from "../../components/SurfaceCard";
import { ActionButton } from "../../components/ActionButton";
import type { Course } from "../../domain/contracts";
import { filterCourses } from "../../domain/learnerInteractions";
import { s } from "../../theme/appStyles";

export function LearnScreen({courses, courseFilter, onFilter, onPractice, compactWidth}: {
  courses: Course[]; courseFilter: string; onFilter: (value: string) => void;
  onPractice: () => void; compactWidth: boolean;
}) {
  const visibleCourses = filterCourses(courses, courseFilter);
  return (<>
          <PageHeader eyebrow="EXAM LIBRARY" title="Choose your exam" description="Pick an exam goal and make every study session count." compact={compactWidth} />
          <View style={s.chipRow}>{["All","SSC","RRB"].map(chip=><TouchableOpacity key={chip} accessibilityRole="button" accessibilityState={{selected:courseFilter===chip}} onPress={() => onFilter(chip)} style={[s.filterChip,{minHeight:48,justifyContent:"center"},courseFilter===chip&&s.filterChipActive]}><Text style={[s.filterChipText,courseFilter===chip&&s.filterChipTextActive]}>{chip}</Text></TouchableOpacity>)}</View>
          <Text style={s.examSectionTitle}>Railway & government exams</Text>
          <View style={s.learnHero}>
            <View style={s.learnBadge}><Text style={s.learnBadgeText}>START HERE</Text></View>
            <Text style={s.learnHeroTitle}>New to government exams?</Text>
            <Text style={s.learnHeroBody}>That’s okay. Begin with a short diagnostic, understand your strengths, then follow a simple study routine. You do not need to plan everything yourself.</Text>
            <ActionButton label="Find my starting level  →" onPress={onPractice} variant="primary" />
          </View>
          {visibleCourses.map(course => course.status === "published" && course.id === "rrb_ntpc" ? <TouchableOpacity key={course.id} accessibilityRole="button" onPress={() => onPractice()} activeOpacity={0.84} style={s.courseCard}><View style={s.courseCopy}><Text style={s.courseTitle}>{course.title}</Text><Text style={s.courseDescription}>{course.description}</Text><Text style={s.courseMeta}>AVAILABLE NOW · OPEN PRACTICE</Text></View></TouchableOpacity> : <View key={course.id} style={[s.courseCard,s.courseMuted]}><View style={s.courseCopy}><Text style={s.courseTitle}>{course.title}</Text><Text style={s.courseDescription}>{course.description}</Text><Text style={s.comingSoon}>COMING SOON</Text></View></View>)}
          {!visibleCourses.length && <Text style={s.body}>No courses available in this category. Try again later.</Text>}
          <Text style={s.section}>Your learning routine</Text>
          <SurfaceCard>
            {[
              {n:"01",title:"Learn one concept",detail:"Understand the method before memorising shortcuts."},
              {n:"02",title:"Try a few questions",detail:"Apply the concept with guided practice."},
              {n:"03",title:"Review every mistake",detail:"See why an answer is right and what to improve."},
              {n:"04",title:"Return and revise",detail:"Revisit difficult topics after a gap."},
            ].map((step,index)=><View key={step.n} style={s.learningStep}><View style={s.stepNumber}><Text style={s.stepNumberText}>{step.n}</Text></View><View style={s.stepCopy}><Text style={s.stepTitle}>{step.title}</Text><Text style={s.small}>{step.detail}</Text></View>{index<3&&<View style={s.stepConnector}/>}</View>)}
          </SurfaceCard>
          <Text style={s.section}>Learn with us in Nizamabad</Text>
          <View style={s.classroomCard}><Text style={s.classroomEyebrow}>OFFLINE + ONLINE LEARNING</Text><Text style={s.classroomTitle}>A teacher beside you. A plan in your pocket.</Text><Text style={s.classroomBody}>Use the app for daily practice and progress. Join classroom learning for guided teaching, doubt clearing and personal support at our Nizamabad coaching centre.</Text><View style={s.classroomPill}><Text style={s.classroomPillText}>NIZAMABAD · TELANGANA</Text></View></View>
        </>);
}
