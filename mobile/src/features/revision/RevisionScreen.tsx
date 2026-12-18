import React from "react";
import { Text, View } from "react-native";
import { PageHeader } from "../../components/PageHeader";
import { SurfaceCard } from "../../components/SurfaceCard";
import { ActionButton } from "../../components/ActionButton";
import type { AttemptSummary } from "../../domain/contracts";
import { MentorBanner, VisualTile } from "../../components/PremiumVisuals";
import { visual, colors } from "../../theme/tokens";
import { s } from "../../theme/appStyles";

export function RevisionScreen({summary, learnerServicesEnabled, compactWidth, onPractice, onProgress}: {
  summary: AttemptSummary | null; learnerServicesEnabled: boolean; compactWidth: boolean;
  onPractice: () => void; onProgress: () => void;
}) {
  return (<>
          <PageHeader eyebrow="REVISION WORKSPACE" title="Revision & saved practice" description="Use recorded performance to choose what to revisit." compact={compactWidth} />
          <MentorBanner title="Revise • Practise • Master" description="Revisit weak areas and keep concepts sharp." action="Resume revision →" onPress={onPractice}/>
          <Text accessibilityRole="header" style={s.section}>Weak topics</Text><View style={{flexDirection:"row",flexWrap:"wrap",gap:8,marginBottom:16}}>{(summary?.topic_performance??[]).filter(t=>t.attempts>0).slice().sort((a,b)=>a.accuracy_pct-b.accuracy_pct).slice(0,3).map((t,i)=><View key={t.slug} style={{flexBasis:130,flexGrow:1,padding:12,borderRadius:18,backgroundColor:[visual.rose,visual.peach,visual.sky][i]}}><VisualTile glyph="◎"/><Text style={s.cardTitle}>{t.topic}</Text><Text style={s.body}>{t.accuracy_pct}% accuracy · {t.attempts} attempts</Text><View style={s.topicTrack}><View style={[s.topicFill,{width:`${Math.max(0,Math.min(100,t.accuracy_pct))}%`,backgroundColor:colors.accentPrimary}]}/></View></View>)}</View>{!summary?.topic_performance?.length&&<Text style={[s.body,{marginBottom:12}]}>Topic insights appear after you answer verified questions.</Text>}
          <SurfaceCard><VisualTile glyph="◎" tone={visual.peach}/><Text style={s.tag}>CURRENT PRIORITY</Text><Text style={s.cardTitle}>{summary?.weakest_topic?summary.weakest_topic.topic:"Build a reliable baseline"}</Text><Text style={s.body}>{summary?.weakest_topic?`Tracked accuracy: ${summary.weakest_topic.accuracy_pct}% across ${summary.weakest_topic.attempts} attempts. Review worked solutions and practise again after a short gap.`:"Answer verified questions first. Once enough attempts are recorded, this page highlights your lowest-accuracy topic."}</Text><ActionButton label={learnerServicesEnabled ? "Open saved revision practice" : "Open mixed practice"} onPress={() => onPractice()} variant="primary" /><ActionButton label="See topic analytics →" onPress={() => onProgress()} variant="secondary" /></SurfaceCard>
          <SurfaceCard><VisualTile glyph="▤" tone={visual.sky}/><Text style={s.cardTitle}>Revision routine</Text><Text style={s.body}>1. Re-read solution steps after a mistake.</Text><Text style={s.body}>2. Attempt another verified question without looking.</Text><Text style={s.body}>3. Return after a gap and compare accuracy and time.</Text><Text style={s.small}>This is a study workflow, not a claim that formal retention is already measured.</Text></SurfaceCard><View style={{marginBottom:12}}><Text style={s.section}>Saved practice</Text><ActionButton label="Open practice workspace" onPress={onPractice} variant="secondary"/></View><ActionButton label="Go to practice workspace →" onPress={() => onPractice()} variant="secondary" />
        </>);
}
