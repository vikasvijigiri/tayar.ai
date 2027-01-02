import React, { useState, type ReactNode } from "react";
import { ActivityIndicator, Image, StyleSheet, Text, TouchableOpacity, View, useWindowDimensions } from "react-native";
import { SurfaceCard } from "../../components/SurfaceCard";
import { ActionButton } from "../../components/ActionButton";
import { GradientFill } from "../../components/PremiumVisuals";
import { optionAnswerKey } from "../../domain/learnerInteractions";
import type { Question, AnswerFeedback } from "../../domain/contracts";
import { C, colors, visual, welcomeTheme } from "../../theme/tokens";
import { RestartSetConfirmation } from "./RestartSetConfirmation";

const brand = require("../home/assets/brand.jpg");
const mountain = require("../home/assets/today-mountain.jpg");
const questionArt = require("./assets/question.jpg");
const helpArt = require("./assets/help.jpg");
const celebration = require("./assets/celebration.jpg");

export function PracticeScreen({savedPractice,compactWidth,questions,questionIndex,questionStrategy,focusTopic,remainingSeconds,timerLabel,questionLoading,questionError,selectedAnswer,answerLoading,feedback,hint,hintLoading,pendingAnswer,onRestart,onHint,onSelect,onSubmit,onNext,onLoadMore,onProgress,onRevision,onBack}: {
  savedPractice?:ReactNode; compactWidth:boolean; questions:Question[]; questionIndex:number;
  questionStrategy:"baseline"|"mixed_baseline"|"weak_topic_focus"; focusTopic:{topic:string;accuracy_pct:number}|null;
  remainingSeconds:number; timerLabel:string; questionLoading:boolean; questionError:string; selectedAnswer:string; answerLoading:boolean;
  feedback:AnswerFeedback|null; hint:string; hintLoading:boolean; pendingAnswer:boolean;
  onRestart:()=>void; onHint:()=>void; onSelect:(key:string)=>void; onSubmit:()=>void; onNext:()=>void; onLoadMore:()=>void; onProgress:()=>void; onRevision:()=>void; onBack?:()=>void;
}) {
  const [restartOpen, setRestartOpen] = useState<"timer" | "footer" | null>(null);
  const {fontScale,width}=useWindowDimensions();
  const dense=fontScale<=1.05&&width>=360&&!compactWidth;
  const restartDisabled = answerLoading || questionLoading;
  const openRestart = (source: "timer" | "footer") => { if (!restartDisabled) setRestartOpen(source); };
  const dismissRestart = () => setRestartOpen(null);
  const confirmRestart = () => {
    if (restartDisabled || !restartOpen) return;
    setRestartOpen(null);
    onRestart();
  };
  const question=questions[questionIndex];
  const strategy=questionStrategy === "weak_topic_focus" && focusTopic
    ? `Adaptive focus · ${focusTopic.topic} · ${focusTopic.accuracy_pct}% recent accuracy`
    : questionStrategy === "mixed_baseline" && focusTopic
      ? `Mixed set · ${focusTopic.topic} needs attention; the verified bank is still too small for a full focused set.`
      : "Mixed verified practice";
  const hintDisabled=hintLoading||!!hint||questionLoading||answerLoading||remainingSeconds===0;

  return (<View testID={feedback?"answer-result-design-06":"practice-design-05"} style={ui.screen}>
    <View style={ui.brandRow}>
      <TouchableOpacity accessibilityRole="button" accessibilityLabel="Back to Today" onPress={onBack??onProgress} style={ui.back}><Text style={ui.backText}>‹</Text></TouchableOpacity>
      <Image source={brand} accessible={false} style={ui.brandIcon} fadeDuration={0}/>
      <Text style={ui.brandName}>Tayar.ai</Text>
    </View>
    {feedback ? <View style={[ui.resultHero, !dense&&ui.resultHeroFlow]}>
      <GradientFill/>
      {dense&&feedback.is_correct&&<Image source={celebration} accessible={false} resizeMode="cover" fadeDuration={0} style={ui.resultArt}/>}
      <View style={[ui.resultCopy,dense&&feedback.is_correct&&{maxWidth:"54%"}]}>
        <Text accessibilityRole="header" style={ui.resultTitle}>{feedback.is_correct?"✓ Correct!":"Keep learning"}</Text>
        <Text style={ui.resultDescription}>{feedback.is_correct?"Great job! Your answer is saved.":"Review the worked solution and try again."}</Text>
        <Text style={ui.resultBadge}>✓ Answer saved</Text>
      </View>
    </View> : <>
      <View style={[ui.intro,dense&&ui.introDense]}>
        {dense&&<Image source={mountain} accessible={false} resizeMode="stretch" fadeDuration={0} style={ui.mountain}/>}
        <Text accessibilityRole="header" style={ui.title}>Practice / Quiz</Text>
        <Text style={[ui.subtitle,dense&&{maxWidth:"62%"}]}>Test your understanding with verified questions.</Text>
      </View>
      {!!question&&<View style={ui.session} accessibilityLabel="8-MINUTE PRACTICE SET">
        <View style={ui.progressRow}>
          <Text style={ui.counter}>Question {questionIndex+1} of {questions.length}</Text>
          <View accessibilityRole="progressbar" accessibilityValue={{min:0,max:questions.length,now:questionIndex+1}} style={ui.track}>
            <View style={[ui.fill,{width:`${100*(questionIndex+1)/questions.length}%`}]}><GradientFill/></View>
          </View>
          <View style={ui.timerPill}><Text accessibilityLabel={`Time remaining: ${timerLabel}`} style={[ui.timerText,remainingSeconds<=60&&{color:C.red}]}>◷ {timerLabel}</Text></View>
        </View>
      </View>}
      <View style={ui.tagRow}>
        <Text style={ui.tag}>RRB NTPC · SOURCE-VERIFIED</Text><Text style={ui.strategy}>{strategy}</Text>
        {!!question&&<TouchableOpacity accessibilityRole="button" testID="practice-restart" accessibilityLabel="Restart set" disabled={restartDisabled} accessibilityState={{disabled:restartDisabled}} onPress={() => openRestart("timer")} style={ui.textAction}><Text style={ui.accentText}>Restart set ↻</Text></TouchableOpacity>}
      </View>
      {restartOpen === "timer" && <RestartSetConfirmation disabled={restartDisabled} onConfirm={confirmRestart} onDismiss={dismissRestart}/>}
      {!!question&&remainingSeconds===0&&<Text accessibilityRole="alert" style={ui.error}>Time is up. Restart the set to continue practicing.</Text>}
    </>}
    {questionLoading && !question ? <ActivityIndicator color={C.teal} style={{marginTop:18}}/> :
      questionError && !question ? <Text style={ui.error}>{questionError}</Text> :
      !question ? <Text style={ui.body}>No verified active questions are published yet. This workspace will only show questions verified against the uploaded railway PDFs.</Text> :
      <>
        <SurfaceCard style={[ui.card,feedback&&ui.resultCard]}>
          <View style={[ui.question,dense&&ui.questionDense,feedback&&ui.questionResult]}>
            <View style={ui.flex}>
              {feedback&&<Text style={ui.caption}>QUESTION {questionIndex+1} OF {questions.length}</Text>}
              <Text style={ui.questionText}>{question.question_text}</Text>
            </View>
            {dense&&<Image accessible={false} source={questionArt} resizeMode="cover" fadeDuration={0} style={[ui.questionArt,feedback&&ui.questionArtSmall]}/>}
          </View>
          {(question.options || []).map((option, idx) => {
            const raw=typeof option==="string"?option:(option.text || option.value || option.label || option.key || "");
            const key=optionAnswerKey(idx);
            const disabled=!!feedback || answerLoading || questionLoading || pendingAnswer || remainingSeconds===0;
            const correct=feedback?.answer_key===key;
            return <TouchableOpacity accessibilityRole="button" accessibilityLabel={"Answer option "+key+": "+raw} key={idx} accessibilityState={{selected:selectedAnswer===key,disabled}} disabled={disabled} onPress={()=>onSelect(key)} style={[ui.option,selectedAnswer===key&&ui.optionSelected,correct&&ui.optionCorrect]}>
              <View style={[ui.choice,correct&&ui.choiceCorrect]}><Text style={[ui.choiceText,correct&&{color:"#FFFFFF"}]}>{correct?"✓":key}</Text></View>
              <Text style={[ui.optionText,selectedAnswer===key&&ui.optionStrong]}>{raw}</Text>
              {correct&&<Text style={ui.correctLabel}>✓</Text>}
            </TouchableOpacity>;
          })}
        </SurfaceCard>
        {!feedback&&<>
          <TouchableOpacity accessibilityRole="button" onPress={onHint} disabled={hintDisabled} accessibilityState={{disabled:hintDisabled}} style={ui.hintAction}><Text style={ui.tag}>{hint?"Hint used":"Need a hint?"}</Text></TouchableOpacity>
          {hint!==""&&<View style={ui.hintPanel}><Text style={ui.caption}>HINT</Text><Text style={ui.body}>{hint}</Text></View>}
          <View style={ui.helpCard}>
            {dense&&<Image source={helpArt} accessible={false} resizeMode="cover" fadeDuration={0} style={ui.helpArt}/>}
            <View style={ui.flex}><Text style={ui.sectionTitle}>Need a bit of help?</Text><Text style={ui.body}>Use a hint to understand the key concept, without revealing the answer.</Text>
              <TouchableOpacity accessibilityRole="button" onPress={onHint} disabled={hintDisabled} accessibilityState={{disabled:hintDisabled,busy:hintLoading}} style={ui.explainButton}>
                {hintLoading?<ActivityIndicator color={C.teal}/>:<Text style={ui.accentText}>{hint?"Hint shown":"✦ Show hint"}</Text>}
              </TouchableOpacity>
            </View>
          </View>
        </>}
        {feedback&&<>
          <View style={ui.solutionHeading}><Text accessibilityRole="header" style={ui.sectionTitle}>Step-by-step explanation</Text></View>
          <SurfaceCard style={ui.solutionCard}>
            <View style={ui.solutionInner}>
              {dense&&<Image source={helpArt} accessible={false} resizeMode="cover" fadeDuration={0} style={ui.solutionArt}/>}
              <View style={[ui.flex,{gap:8}]}>
                <Text style={[ui.resultState,{color:feedback.is_correct?colors.success:C.red}]}>{feedback.is_correct?"Correct answer":"Not quite — review the method"}</Text>
                <Text style={ui.body}>Answer: {feedback.answer_key}</Text>
                {feedback.solution_steps?.map((step,i)=><View key={i} style={ui.stepRow}><View style={ui.stepNumber}><Text style={ui.choiceText}>{i+1}</Text></View><Text style={[ui.body,ui.flex]}>{step}</Text></View>)}
              </View>
            </View>
          </SurfaceCard>
          <View style={ui.sourceCard}><Text style={ui.sourceIcon}>✓</Text><View style={ui.flex}><Text style={ui.sectionTitle}>Source Verified</Text><Text style={ui.body}>Source: {feedback.source_document}{feedback.source_page?" · page "+feedback.source_page:""}</Text></View></View>
        </>}
        {questionError!==""&&<Text accessibilityRole="alert" style={ui.error}>{questionError}</Text>}
        {!feedback ? <ActionButton label={pendingAnswer ? "Retry same answer" : "Submit answer"} disabled={!selectedAnswer||questionLoading||(remainingSeconds===0&&!pendingAnswer)} loading={answerLoading} onPress={onSubmit} /> :
          <ActionButton label={questionIndex+1<questions.length?"Next question":"Load more questions"} onPress={questionIndex+1<questions.length?onNext:onLoadMore} disabled={answerLoading} loading={questionLoading} />}
      </>
    }
    <View style={ui.footer}>
      <ActionButton testID="practice-restart-footer" label="Start a new test / restart set ↻" disabled={restartDisabled} onPress={() => openRestart("footer")} variant="secondary" />
      {restartOpen === "footer" && <RestartSetConfirmation disabled={restartDisabled} onConfirm={confirmRestart} onDismiss={dismissRestart}/>}
      <View style={ui.linkRow}><TouchableOpacity accessibilityRole="button" onPress={onProgress} style={ui.textAction}><Text style={ui.accentText}>View analytics →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={onRevision} style={ui.textAction}><Text style={ui.accentText}>Revision plan →</Text></TouchableOpacity></View>
    </View>
    {savedPractice}
  </View>);
}

const ui=StyleSheet.create({
  screen:{gap:5,paddingBottom:12},flex:{flex:1,minWidth:0},
  brandRow:{flexDirection:"row",alignItems:"center",gap:8,minHeight:48,paddingRight:6},back:{minWidth:48,minHeight:48,justifyContent:"center",alignItems:"center"},
  backText:{color:C.text,fontSize:30,fontWeight:"600",includeFontPadding:false},brandIcon:{width:27,height:27,borderRadius:5},brandName:{fontSize:19,fontWeight:"900",color:C.text,includeFontPadding:false},
  intro:{position:"relative",gap:3,paddingHorizontal:7,paddingBottom:6},introDense:{minHeight:62,justifyContent:"center"},mountain:{position:"absolute",right:0,bottom:0,width:"43%",height:52},title:{fontSize:21,lineHeight:27,fontWeight:"900",color:C.text,includeFontPadding:false},subtitle:{color:C.muted,fontSize:12,lineHeight:16,includeFontPadding:false},
  session:{backgroundColor:welcomeTheme.surface,borderWidth:1,borderColor:C.border,borderRadius:20,paddingHorizontal:10,paddingVertical:8,elevation:1},progressRow:{flexDirection:"row",alignItems:"center",gap:8},counter:{color:C.text,fontSize:12,fontWeight:"700"},track:{height:9,borderRadius:10,backgroundColor:"#E3DDF5",overflow:"hidden",flex:1,minWidth:24},fill:{height:"100%",borderRadius:10,overflow:"hidden",backgroundColor:C.teal},timerPill:{backgroundColor:visual.lilac,borderRadius:14,paddingHorizontal:9,paddingVertical:5},timerText:{color:C.teal,fontSize:13,fontWeight:"900"},sessionDetail:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:6},caption:{fontSize:10,lineHeight:14,fontWeight:"800",color:C.teal,letterSpacing:.3,flexShrink:1},accentText:{fontSize:12,fontWeight:"800",color:C.teal,textAlign:"center"},textAction:{minHeight:48,justifyContent:"center",paddingHorizontal:6},
  tagRow:{flexDirection:"row",flexWrap:"wrap",alignItems:"center",gap:6},tag:{fontSize:12,fontWeight:"800",color:C.teal,backgroundColor:visual.lilac,borderRadius:16,paddingHorizontal:12,paddingVertical:7},strategy:{color:C.muted,fontSize:11,flex:1},
  card:{borderRadius:18,padding:8,gap:7,marginBottom:0,backgroundColor:welcomeTheme.surface},resultCard:{gap:6},question:{flexDirection:"row",borderRadius:14,backgroundColor:"#F0E7FC",minHeight:86,alignItems:"center",gap:5,paddingLeft:11,paddingRight:7,paddingVertical:9,overflow:"hidden"},questionDense:{minHeight:94},questionResult:{minHeight:81},questionText:{color:C.text,fontSize:17,lineHeight:21,fontWeight:"900"},questionArt:{width:"27%",height:78,borderRadius:9},questionArtSmall:{height:70},
  option:{minHeight:48,paddingHorizontal:11,paddingVertical:7,borderRadius:16,borderWidth:1,borderColor:C.border,backgroundColor:"#F6F1FD",flexDirection:"row",alignItems:"center",gap:11},optionSelected:{borderColor:C.teal,backgroundColor:"#EDE3FF"},optionCorrect:{borderColor:colors.success,backgroundColor:visual.mint},choice:{width:25,height:25,borderRadius:13,borderWidth:1,borderColor:welcomeTheme.strongBorder,backgroundColor:"#FBF8FF",justifyContent:"center",alignItems:"center"},choiceCorrect:{backgroundColor:colors.success,borderColor:colors.success},choiceText:{color:visual.violetDeep,fontSize:11,fontWeight:"800"},optionText:{flex:1,fontSize:13,lineHeight:17,color:C.text},optionStrong:{fontWeight:"800"},correctLabel:{color:colors.success,fontSize:16,fontWeight:"900"},
  hintAction:{alignSelf:"flex-start",minHeight:48,justifyContent:"center"},hintPanel:{borderRadius:15,backgroundColor:visual.sky,padding:12,gap:4},helpCard:{borderRadius:16,minHeight:100,flexDirection:"row",alignItems:"center",gap:10,overflow:"hidden",backgroundColor:"#F3E5FC",padding:9,borderWidth:1,borderColor:"#FDF9FF"},helpArt:{width:"30%",height:98,borderRadius:12},sectionTitle:{fontSize:14,lineHeight:18,fontWeight:"900",color:C.text},body:{fontSize:12,lineHeight:17,color:C.muted},explainButton:{minHeight:48,justifyContent:"center",alignSelf:"flex-start",borderRadius:24},
  resultHero:{position:"relative",overflow:"hidden",borderRadius:14,minHeight:126,backgroundColor:visual.violetDeep,padding:12,justifyContent:"center"},resultHeroFlow:{minHeight:110},resultArt:{position:"absolute",right:0,bottom:0,width:"52%",height:"100%"},resultCopy:{gap:6},resultTitle:{fontSize:25,lineHeight:30,color:"#FFFFFF",fontWeight:"900"},resultDescription:{fontSize:12,lineHeight:16,color:"#FFFFFF"},resultBadge:{fontSize:11,color:visual.violetDeep,fontWeight:"900",backgroundColor:"#FFE6B4",borderRadius:16,padding:6,alignSelf:"flex-start"},
  solutionHeading:{paddingHorizontal:7,paddingVertical:4},solutionCard:{padding:10,marginBottom:0,gap:8,borderRadius:16},solutionInner:{flexDirection:"row",alignItems:"flex-start",gap:10,minHeight:112},solutionArt:{width:"32%",height:112,borderRadius:12},resultState:{fontSize:14,fontWeight:"900"},stepRow:{flexDirection:"row",alignItems:"flex-start",gap:10},stepNumber:{width:25,height:25,borderRadius:13,backgroundColor:visual.lilac,alignItems:"center",justifyContent:"center"},sourceCard:{flexDirection:"row",alignItems:"center",gap:10,minHeight:51,borderRadius:14,padding:10,borderColor:C.border,borderWidth:1,backgroundColor:welcomeTheme.surface},sourceIcon:{fontSize:25,color:C.teal,fontWeight:"900"},error:{color:C.red,fontSize:13,lineHeight:19},footer:{paddingHorizontal:2},linkRow:{flexDirection:"row",justifyContent:"space-around",flexWrap:"wrap",gap:4},
});
