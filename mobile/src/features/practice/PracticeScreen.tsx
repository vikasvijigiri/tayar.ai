import React, { type ReactNode } from "react";
import { ActivityIndicator, Alert, Text, TouchableOpacity, View } from "react-native";
import { PageHeader } from "../../components/PageHeader";
import { SurfaceCard } from "../../components/SurfaceCard";
import { ActionButton } from "../../components/ActionButton";
import { optionAnswerKey } from "../../domain/learnerInteractions";
import type { Question, AnswerFeedback } from "../../domain/contracts";
import { s } from "../../theme/appStyles";
import { C } from "../../theme/tokens";

export function PracticeScreen({savedPractice,compactWidth,questions,questionIndex,questionStrategy,focusTopic,remainingSeconds,timerLabel,questionLoading,questionError,selectedAnswer,answerLoading,feedback,hint,hintLoading,pendingAnswer,onRestart,onHint,onSelect,onSubmit,onNext,onLoadMore,onProgress,onRevision}: {
  savedPractice?:ReactNode; compactWidth:boolean; questions:Question[]; questionIndex:number;
  questionStrategy:"baseline"|"mixed_baseline"|"weak_topic_focus"; focusTopic:{topic:string;accuracy_pct:number}|null;
  remainingSeconds:number; timerLabel:string; questionLoading:boolean; questionError:string; selectedAnswer:string; answerLoading:boolean;
  feedback:AnswerFeedback|null; hint:string; hintLoading:boolean; pendingAnswer:boolean;
  onRestart:()=>void; onHint:()=>void; onSelect:(key:string)=>void; onSubmit:()=>void; onNext:()=>void; onLoadMore:()=>void; onProgress:()=>void; onRevision:()=>void;
}) {
  return (<>
          {savedPractice}
        <PageHeader eyebrow="RRB NTPC · QUANTITATIVE APTITUDE" title="Practice with purpose." description="Timed sets · verified questions · worked solutions" compact={compactWidth} />
        <SurfaceCard>
          <Text style={s.tag}>SOURCE-VERIFIED CONTENT</Text>
          <Text style={s.small}>{questionStrategy === "weak_topic_focus" && focusTopic ? `Adaptive focus · ${focusTopic.topic} · ${focusTopic.accuracy_pct}% recent accuracy` : questionStrategy === "mixed_baseline" && focusTopic ? `Mixed set · ${focusTopic.topic} needs attention; the verified bank is still too small for a full focused set.` : "Mixed verified practice · question focus adapts as your attempt history grows."}</Text>
          {questions.length > 0 && <>
            <View style={s.timerRow}>
              <View><Text style={s.timerCaption}>8-MINUTE PRACTICE SET</Text><Text style={[s.timerValue,remainingSeconds<=60&&{color:C.red}]}>{timerLabel}</Text></View>
              <TouchableOpacity accessibilityRole="button" disabled={answerLoading||questionLoading} onPress={() => Alert.alert("Start a new set?", "Your saved answers will remain in your history. The current set will be replaced.", [{text:"Cancel",style:"cancel"},{text:"Start new set",onPress:()=>{void onRestart();}}])} style={s.timerReset}><Text style={s.hintButtonText}>Restart set</Text></TouchableOpacity>
            </View>
            {remainingSeconds===0&&<Text style={[s.authMessage,{color:C.red}]}>Time is up. Restart the set to continue practicing.</Text>}
          </>}
          {questionLoading && questions.length === 0 ? <ActivityIndicator color={C.teal} style={{marginTop:18}}/> :
            questionError && questions.length === 0 ? <Text style={[s.body,{marginTop:12}]}>{questionError}</Text> :
            questions.length === 0 ? <Text style={[s.body,{marginTop:12}]}>No verified active questions are published yet. This workspace will only show questions verified against the uploaded railway PDFs.</Text> :
            <>
              <Text style={s.small}>QUESTION {questionIndex + 1} OF {questions.length}</Text>
              <Text style={s.cardTitle}>{questions[questionIndex].question_text}</Text>
              {!feedback && <TouchableOpacity accessibilityRole="button" onPress={onHint} disabled={hintLoading||!!hint||questionLoading||answerLoading||remainingSeconds===0} style={s.hintButton}>{hintLoading?<ActivityIndicator color={C.teal}/>:<Text style={s.hintButtonText}>{hint?"Hint used":"Need a hint?"}</Text>}</TouchableOpacity>}
              {hint!==""&&<View style={s.hintPanel}><Text style={s.tag}>HINT</Text><Text style={s.body}>{hint}</Text></View>}
              {(questions[questionIndex].options || []).map((option, idx) => {
                const raw = typeof option === "string" ? option : (option.text || option.value || option.label || option.key || "");
                const key = optionAnswerKey(idx);
                return <TouchableOpacity accessibilityRole="button" key={idx} accessibilityState={{selected:selectedAnswer===key,disabled:!!feedback || answerLoading || questionLoading || pendingAnswer || remainingSeconds===0}} disabled={!!feedback || answerLoading || questionLoading || pendingAnswer || remainingSeconds===0} onPress={() => onSelect(key)} style={[s.option,selectedAnswer===key&&s.optionSelected]}>
                  <Text style={[s.optionText,selectedAnswer===key&&s.optionTextSelected]}>{raw}</Text>
                </TouchableOpacity>;
              })}
              {feedback && <View style={[s.feedback,{borderColor:feedback.is_correct?C.teal:C.red}]}>
                <Text style={[s.feedbackTitle,{color:feedback.is_correct?C.teal:C.red}]}>{feedback.is_correct?"Correct answer":"Not quite — review the method"}</Text>
                <Text style={s.body}>Answer: {feedback.answer_key}</Text>
                {feedback.solution_steps?.map((step,i)=><Text key={i} style={s.body}>{i+1}. {step}</Text>)}
                <Text style={s.small}>Source: {feedback.source_document}{feedback.source_page?" · page "+feedback.source_page:""}</Text>
              </View>}
              {questionError!==""&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
              {!feedback ? <ActionButton label={pendingAnswer ? "Retry same answer" : "Submit answer"} disabled={!selectedAnswer||questionLoading||(remainingSeconds===0&&!pendingAnswer)} loading={answerLoading} onPress={onSubmit} /> :
                <ActionButton label={questionIndex+1<questions.length?"Next question":"Load more questions"} onPress={questionIndex+1<questions.length?onNext:onLoadMore} disabled={answerLoading} loading={questionLoading} />}
            </>
          }
          {questionError!==""&&questions.length===0&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
          <ActionButton label="Start a new test / restart set ↻" disabled={answerLoading||questionLoading} onPress={() => Alert.alert("Start a new set?", "Your saved answers will remain in your history.", [{text:"Cancel",style:"cancel"},{text:"Start new set",onPress:()=>{void onRestart();}}])} variant="secondary" />
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={() => onProgress()} style={s.crossLink}><Text style={s.crossLinkText}>View analytics →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => onRevision()} style={s.crossLink}><Text style={s.crossLinkText}>Revision plan →</Text></TouchableOpacity></View>
        </SurfaceCard>
        </>);
}
