import React from "react";
import { ActivityIndicator, Text, TouchableOpacity, View } from "react-native";
import { PageHeader } from "../../components/PageHeader";
import { SurfaceCard } from "../../components/SurfaceCard";
import { ActionButton } from "../../components/ActionButton";
import { Metric } from "../../components/Metric";
import type { AttemptSummary, AttemptHistoryItem } from "../../domain/contracts";
import { s } from "../../theme/appStyles";
import { C, visual, colors } from "../../theme/tokens";

import { MentorBanner, VisualTile } from "../../components/PremiumVisuals";

const percentWidth = (value:number): `${number}%` => `${Math.max(0,Math.min(100,value))}%`;
export function ProgressScreen({compactWidth,summary,overallAccuracy,lastFiveAccuracy,historyLoading,attemptHistory,onPractice,onRevision}:{
  compactWidth:boolean; summary:AttemptSummary|null; overallAccuracy:string; lastFiveAccuracy:string;
  historyLoading:boolean; attemptHistory:AttemptHistoryItem[]; onPractice:()=>void; onRevision:()=>void;
}) {
  return (<>
          <PageHeader eyebrow="YOUR GROWTH" title={"Look how far\nyou can go."} description="Real progress from your saved practice. Every attempt counts." compact={compactWidth} /><MentorBanner title="Keep going!" description={summary?.total_attempts ? `${summary.total_attempts} answers recorded. Every attempt counts.` : "Your progress story starts with one answer."} action="Continue learning →" onPress={onPractice}/>
          <View style={s.grid}><Metric label="OVERALL ACCURACY" value={overallAccuracy} color={C.teal}/><Metric label="LAST 5 ATTEMPTS" value={lastFiveAccuracy} color={C.blue}/><Metric label="QUESTIONS ANSWERED" value={summary?String(summary.total_attempts):"0"} color={C.teal}/><Metric label="AVG. RESPONSE TIME" value={summary?.average_time_seconds==null?"—":String(summary.average_time_seconds)+"s"} color={C.blue}/><Metric label="REPEAT ACCURACY" value={summary?.repeat_accuracy_pct==null?"—":String(summary.repeat_accuracy_pct)+"%"} color={C.amber}/></View><TouchableOpacity accessibilityRole="button" onPress={() => onRevision()} activeOpacity={0.82} style={s.revisionBanner}><View style={s.revisionIcon}><Text style={s.revisionGlyph}>↻</Text></View><View style={{flex:1}}><Text style={s.revisionTitle}>Your revision plan</Text><Text style={s.revisionText}>{summary?.weakest_topic ? `Focus on ${summary.weakest_topic.topic} next.` : "Your weak topics will appear here as you practise."}</Text></View><Text style={s.revisionArrow}>›</Text></TouchableOpacity>
          <SurfaceCard><VisualTile glyph="↗" tone={visual.sky}/><Text style={s.cardTitle}>Topic mastery</Text>{summary?.topic_performance?.length?summary.topic_performance.map(topic=><View key={topic.slug} style={s.topicRow}><View style={s.topicHeader}><Text style={s.topicName}>{topic.topic}</Text><Text style={s.topicAccuracy}>{topic.accuracy_pct}%</Text></View><View style={s.topicTrack}><View style={[s.topicFill,{width:percentWidth(topic.accuracy_pct)}]}/></View><Text style={s.small}>{topic.attempts} attempts · {topic.average_time_seconds}s average response time</Text></View>):<Text style={s.body}>Topic analytics appear after verified answers have been submitted and saved.</Text>}<Text style={[s.small,{marginTop:12}]}>Repeat accuracy is a simple signal from repeated questions, not a formal memory-retention score.</Text></SurfaceCard>
          <SurfaceCard>
            <View style={s.serviceHeading}><Text style={s.cardTitle}>Recent answer history</Text></View>{attemptHistory.length>0&&<View accessibilityLabel="Recent answer outcomes, oldest to newest" style={{flexDirection:"row",flexWrap:"wrap",gap:6,marginVertical:10}}>{attemptHistory.slice(0,10).reverse().map((a,i)=><View key={a.question_id+"-"+i} style={{width:25,height:34,borderRadius:8,backgroundColor:a.is_correct?visual.mint:visual.rose,alignItems:"center",justifyContent:"center"}}><Text style={{color:a.is_correct?colors.success:C.red,fontWeight:"900"}}>{a.is_correct?"✓":"×"}</Text></View>)}</View>}
            {historyLoading ? <ActivityIndicator color={C.teal} style={{marginTop:12}}/> : attemptHistory.length ? attemptHistory.slice(0,10).map((attempt,index)=><View key={attempt.question_id + "-" + index} style={s.historyRow}>
              <View style={s.serviceHeading}><Text style={[s.historyResult,{color:attempt.is_correct?C.teal:C.red}]}>{attempt.is_correct?"CORRECT":"REVIEW"}</Text><Text style={s.small}>{attempt.elapsed_ms==null?"—":(attempt.elapsed_ms/1000).toFixed(1)+"s"}</Text></View>
              <Text style={s.cardTitle}>{attempt.topic}</Text>
              <Text style={s.body}>{attempt.question_text}</Text>
              <Text style={s.small}>Your answer: {attempt.answer_given || "—"} · Source: {attempt.source_document || "verified source"}{attempt.source_page ? " · page " + attempt.source_page : ""}</Text>
            </View>) : <Text style={s.body}>Your answer history will appear here after the first saved response. If it stays empty, check service readiness and sign-in status.</Text>}
            <ActionButton label="Practice again →" onPress={() => onPractice()} variant="secondary" />
          </SurfaceCard>
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={onPractice} style={s.crossLink}><Text style={s.crossLinkText}>Open practice →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => onRevision()} style={s.crossLink}><Text style={s.crossLinkText}>Review weak topics →</Text></TouchableOpacity></View>
        </>);
}
