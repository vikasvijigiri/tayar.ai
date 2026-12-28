import React, { useState, type ReactNode } from "react";
import { ActivityIndicator, Modal, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { PageHeader } from "../../components/PageHeader";
import { SurfaceCard } from "../../components/SurfaceCard";
import { ActionButton } from "../../components/ActionButton";
import { optionAnswerKey } from "../../domain/learnerInteractions";
import type { Question, AnswerFeedback } from "../../domain/contracts";
import { s } from "../../theme/appStyles";
import { C, colors, radii, spacing, visual } from "../../theme/tokens";
import { MentorBanner, VisualTile } from "../../components/PremiumVisuals";

export function PracticeScreen({savedPractice,compactWidth,questions,questionIndex,questionStrategy,focusTopic,remainingSeconds,timerLabel,questionLoading,questionError,selectedAnswer,answerLoading,feedback,hint,hintLoading,pendingAnswer,onRestart,onHint,onSelect,onSubmit,onNext,onLoadMore,onProgress,onRevision}: {
  savedPractice?:ReactNode; compactWidth:boolean; questions:Question[]; questionIndex:number;
  questionStrategy:"baseline"|"mixed_baseline"|"weak_topic_focus"; focusTopic:{topic:string;accuracy_pct:number}|null;
  remainingSeconds:number; timerLabel:string; questionLoading:boolean; questionError:string; selectedAnswer:string; answerLoading:boolean;
  feedback:AnswerFeedback|null; hint:string; hintLoading:boolean; pendingAnswer:boolean;
  onRestart:()=>void; onHint:()=>void; onSelect:(key:string)=>void; onSubmit:()=>void; onNext:()=>void; onLoadMore:()=>void; onProgress:()=>void; onRevision:()=>void;
}) {
  const [restartOpen, setRestartOpen] = useState(false);
  const restartDisabled = answerLoading || questionLoading;
  const openRestart = () => { if (!restartDisabled) setRestartOpen(true); };
  const dismissRestart = () => setRestartOpen(false);
  const confirmRestart = () => {
    if (restartDisabled || !restartOpen) return;
    setRestartOpen(false);
    onRestart();
  };

  return (<>
          {savedPractice}
        <PageHeader eyebrow="RRB NTPC · QUANTITATIVE APTITUDE" title="Practice / Quiz" description="Timed sets · verified questions · worked solutions" compact={compactWidth} />
        {feedback&&<MentorBanner title={feedback.is_correct?"Correct!":"Keep learning"} description={feedback.is_correct?"Great job! Your answer is saved.":"Review the worked solution and try another question."}/>}
        <SurfaceCard>
          <Text style={s.tag}>SOURCE-VERIFIED CONTENT</Text>
          <Text style={s.small}>{questionStrategy === "weak_topic_focus" && focusTopic ? `Adaptive focus · ${focusTopic.topic} · ${focusTopic.accuracy_pct}% recent accuracy` : questionStrategy === "mixed_baseline" && focusTopic ? `Mixed set · ${focusTopic.topic} needs attention; the verified bank is still too small for a full focused set.` : "Mixed verified practice · question focus adapts as your attempt history grows."}</Text>
          {questions.length > 0 && <>
            <View style={s.timerRow}>
              <View><Text style={s.timerCaption}>8-MINUTE PRACTICE SET</Text><Text style={[s.timerValue,remainingSeconds<=60&&{color:C.red}]}>{timerLabel}</Text></View>
              <TouchableOpacity accessibilityRole="button" testID="practice-restart" accessibilityLabel="Restart set" disabled={restartDisabled} accessibilityState={{disabled:restartDisabled}} onPress={openRestart} style={s.timerReset}><Text style={s.hintButtonText}>Restart set</Text></TouchableOpacity>
            </View>
            {remainingSeconds===0&&<Text style={[s.authMessage,{color:C.red}]}>Time is up. Restart the set to continue practicing.</Text>}
          </>}
          {questionLoading && questions.length === 0 ? <ActivityIndicator color={C.teal} style={{marginTop:18}}/> :
            questionError && questions.length === 0 ? <Text style={[s.body,{marginTop:12}]}>{questionError}</Text> :
            questions.length === 0 ? <Text style={[s.body,{marginTop:12}]}>No verified active questions are published yet. This workspace will only show questions verified against the uploaded railway PDFs.</Text> :
            <>
              <Text style={s.small}>QUESTION {questionIndex + 1} OF {questions.length}</Text><View accessibilityRole="progressbar" accessibilityValue={{min:0,max:questions.length,now:questionIndex+1}} style={s.goalTrack}><View style={[s.goalFill,{width:`${100*(questionIndex+1)/questions.length}%`}]}/></View>
              <View style={{backgroundColor:visual.lilac,borderRadius:18,padding:14,marginTop:12}}><VisualTile glyph="◎"/><Text style={[s.cardTitle,{fontSize:20,lineHeight:28}]}>{questions[questionIndex].question_text}</Text></View>
              {!feedback && <TouchableOpacity accessibilityRole="button" onPress={onHint} disabled={hintLoading||!!hint||questionLoading||answerLoading||remainingSeconds===0} style={s.hintButton}>{hintLoading?<ActivityIndicator color={C.teal}/>:<Text style={s.hintButtonText}>{hint?"Hint used":"Need a hint?"}</Text>}</TouchableOpacity>}
              {hint!==""&&<View style={s.hintPanel}><Text style={s.tag}>HINT</Text><Text style={s.body}>{hint}</Text></View>}
              {(questions[questionIndex].options || []).map((option, idx) => {
                const raw = typeof option === "string" ? option : (option.text || option.value || option.label || option.key || "");
                const key = optionAnswerKey(idx);
                return <TouchableOpacity accessibilityRole="button" accessibilityLabel={"Answer option "+key+": "+raw} key={idx} accessibilityState={{selected:selectedAnswer===key,disabled:!!feedback || answerLoading || questionLoading || pendingAnswer || remainingSeconds===0}} disabled={!!feedback || answerLoading || questionLoading || pendingAnswer || remainingSeconds===0} onPress={() => onSelect(key)} style={[s.option,selectedAnswer===key&&s.optionSelected,feedback?.answer_key===key&&{backgroundColor:visual.mint,borderColor:colors.success}]}>
                  <View style={{flexDirection:"row",alignItems:"center",gap:12}}><View style={{width:30,height:30,borderRadius:15,borderWidth:1,borderColor:C.blue,alignItems:"center",justifyContent:"center",backgroundColor:feedback?.answer_key===key?colors.success:visual.lilac}}><Text style={{color:feedback?.answer_key===key?"#FFFFFF":C.text,fontWeight:"800"}}>{feedback?.answer_key===key?"✓":key}</Text></View><Text style={[s.optionText,{flex:1,fontSize:15,lineHeight:22},selectedAnswer===key&&s.optionTextSelected]}>{raw}</Text></View>
                </TouchableOpacity>;
              })}
              {!feedback&&<View style={{marginTop:14}}><MentorBanner title="Need a bit of help?" description="Use a hint to understand the key concept, without revealing the answer."/></View>}
              {feedback && <View style={[s.feedback,{borderColor:feedback.is_correct?colors.success:C.red}]}>
                <Text style={[s.feedbackTitle,{color:feedback.is_correct?colors.success:C.red}]}>{feedback.is_correct?"Correct answer":"Not quite — review the method"}</Text>
                <Text style={s.body}>Answer: {feedback.answer_key}</Text>
                <Text accessibilityRole="header" style={s.cardTitle}>Step-by-step explanation</Text>{feedback.solution_steps?.map((step,i)=><View key={i} style={{flexDirection:"row",gap:10,alignItems:"flex-start",paddingVertical:8}}><VisualTile glyph={String(i+1)}/><Text style={[s.body,{flex:1}]}>{step}</Text></View>)}
                <Text style={s.small}>Source: {feedback.source_document}{feedback.source_page?" · page "+feedback.source_page:""}</Text>
              </View>}
              {questionError!==""&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
              {!feedback ? <ActionButton label={pendingAnswer ? "Retry same answer" : "Submit answer"} disabled={!selectedAnswer||questionLoading||(remainingSeconds===0&&!pendingAnswer)} loading={answerLoading} onPress={onSubmit} /> :
                <ActionButton label={questionIndex+1<questions.length?"Next question":"Load more questions"} onPress={questionIndex+1<questions.length?onNext:onLoadMore} disabled={answerLoading} loading={questionLoading} />}
            </>
          }
          {questionError!==""&&questions.length===0&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
          <ActionButton label="Start a new test / restart set ↻" disabled={restartDisabled} onPress={openRestart} variant="secondary" />
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={() => onProgress()} style={s.crossLink}><Text style={s.crossLinkText}>View analytics →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => onRevision()} style={s.crossLink}><Text style={s.crossLinkText}>Revision plan →</Text></TouchableOpacity></View>
        </SurfaceCard>
        {restartOpen && <Modal transparent animationType="none" visible onRequestClose={dismissRestart}>
          <View style={restartStyles.backdrop}>
            <ScrollView contentContainerStyle={restartStyles.dialogContainer} keyboardShouldPersistTaps="handled">
              <View accessibilityViewIsModal style={restartStyles.dialog}>
                <Text testID="practice-restart-title" accessibilityRole="header" style={s.cardTitle}>Start a new set?</Text>
                <Text style={s.body}>Your saved answers will remain in your history. The current set will be replaced.</Text>
                <ActionButton testID="practice-restart-confirm" label="Start new set" disabled={restartDisabled} onPress={confirmRestart}/>
                <ActionButton testID="practice-restart-cancel" label="Cancel" variant="secondary" onPress={dismissRestart}/>
              </View>
            </ScrollView>
          </View>
        </Modal>}
        </>);
}

const restartStyles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: colors.overlay },
  dialogContainer: { flexGrow: 1, justifyContent: "center", alignItems: "center", padding: spacing.lg },
  dialog: { width: "100%", maxWidth: 440, padding: spacing.xl, borderRadius: radii.lg, backgroundColor: colors.surface },
});
