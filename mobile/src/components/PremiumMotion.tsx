import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { AccessibilityInfo, Animated, Easing, Platform, Pressable, StyleSheet, type PressableProps, type StyleProp, type ViewStyle } from "react-native";
import { motion } from "../theme/tokens";

// One preference subscription for the app. Until the OS answers, never animate.
const MotionContext = createContext(false);
export function MotionProvider({children}:{children:React.ReactNode}) {
  const [allowed,setAllowed]=useState(false);
  useEffect(()=>{
    let active=true, changed=false;
    const subscription=AccessibilityInfo.addEventListener("reduceMotionChanged", value=>{
      changed=true;
      if(active) setAllowed(!value);
    });
    void AccessibilityInfo.isReduceMotionEnabled().then(value=>{
      if(active&&!changed) setAllowed(!value);
    }).catch(()=>{if(active&&!changed) setAllowed(false);});
    return ()=>{active=false;subscription.remove();};
  },[]);
  return <MotionContext.Provider value={allowed}>{children}</MotionContext.Provider>;
}
export const useMotionAllowed=()=>useContext(MotionContext);

const easeOut=Easing.out(Easing.cubic);
const NativePressable=Animated.createAnimatedComponent(Pressable);
type MotionPressableProps=Omit<PressableProps,"style"|"children"> & {style?:StyleProp<ViewStyle>;children:React.ReactNode;nativeAndroidFeedback?:boolean};

/** Immediate touch response, native-driver transform, no JS frame loop. */
export function MotionPressable({nativeAndroidFeedback=false,...props}:MotionPressableProps) {
  // Android's native ripple provides one feedback animation without simultaneously
  // scaling and recompositing the button's gradient, text and shadow layers.
  if(nativeAndroidFeedback&&Platform.OS==="android") {
    return <Pressable {...props} android_ripple={props.android_ripple??{color:"#6B24DE22"}}/>;
  }
  return <ScalePressable {...props}/>;
}

function ScalePressable({style,children,onPressIn,onPressOut,disabled,android_ripple,...props}:Omit<MotionPressableProps,"nativeAndroidFeedback">) {
  const allowed=useMotionAllowed();
  const [pressScale]=useState(()=>new Animated.Value(1));
  const running=useRef<Animated.CompositeAnimation|null>(null);
  const animate=(target:number,duration:number)=>{
    running.current?.stop();
    if(!allowed||disabled){pressScale.setValue(1);return;}
    const next=Animated.timing(pressScale,{toValue:target,duration,easing:easeOut,useNativeDriver:true,isInteraction:false});
    running.current=next;
    next.start();
  };
  useEffect(()=>{
    if(!allowed||disabled){running.current?.stop();pressScale.setValue(1);}
    return ()=>running.current?.stop();
  },[allowed,disabled,pressScale]);
  return <NativePressable {...props} disabled={disabled} android_ripple={android_ripple??{color:"#6B24DE22"}} onPressIn={event=>{animate(motion.pressScale,motion.pressIn);onPressIn?.(event);}} onPressOut={event=>{animate(1,motion.fast);onPressOut?.(event);}} style={[style,{transform:[{scale:pressScale}]}]}>{children}</NativePressable>;
}

/** Stable layout during tab changes; never hides text or delays navigation. */
export function ScreenArrival({children}:{children:React.ReactNode}) {
  const allowed=useMotionAllowed();
  const [opacity]=useState(()=>new Animated.Value(1));
  useEffect(()=>{
    if(!allowed){opacity.setValue(1);return;}
    opacity.setValue(motion.arrivalOpacity);
    const animation=Animated.timing(opacity,{toValue:1,duration:motion.standard,easing:easeOut,useNativeDriver:true,isInteraction:false});
    animation.start();
    return ()=>{animation.stop();opacity.setValue(1);};
  },[allowed,opacity]);
  return <Animated.View style={[styles.fill,{opacity}]}>{children}</Animated.View>;
}
const styles=StyleSheet.create({fill:{flex:1}});
