import React from "react";
import { AccessibilityInfo, Animated, Platform, Text } from "react-native";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { MotionProvider, MotionPressable, ScreenArrival } from "../src/components/PremiumMotion";
import { motion } from "../src/theme/tokens";

describe("premium native motion",()=>{
  let listener, stop, remove;
  beforeEach(()=>{
    stop=jest.fn();remove=jest.fn();
    jest.spyOn(AccessibilityInfo,"isReduceMotionEnabled").mockResolvedValue(false);
    jest.spyOn(AccessibilityInfo,"addEventListener").mockImplementation((event,cb)=>{listener=cb;return {remove};});
    jest.spyOn(Animated,"timing").mockImplementation(()=>({start:jest.fn(), stop, reset:jest.fn()}));
  });
  afterEach(()=>jest.restoreAllMocks());
  const view=press=><MotionProvider><ScreenArrival><MotionPressable accessibilityRole="button" accessibilityLabel="Practice now" onPress={press}><Text>Practice now</Text></MotionPressable></ScreenArrival></MotionProvider>;
  test("bounded native screen and touch animations never delay the action",async()=>{
    const press=jest.fn();
    const {unmount}=render(view(press));
    await waitFor(()=>expect(Animated.timing).toHaveBeenCalledWith(expect.anything(),expect.objectContaining({duration:motion.standard,useNativeDriver:true,isInteraction:false})));
    const button=screen.getByRole("button",{name:"Practice now"});
    fireEvent(button,"pressIn",{nativeEvent:{}});
    fireEvent.press(button);
    fireEvent(button,"pressOut",{nativeEvent:{}});
    expect(press).toHaveBeenCalledTimes(1);
    expect(Animated.timing).toHaveBeenCalledWith(expect.anything(),expect.objectContaining({toValue:motion.pressScale,duration:motion.pressIn,useNativeDriver:true}));
    expect(Animated.timing).toHaveBeenCalledWith(expect.anything(),expect.objectContaining({toValue:1,duration:motion.fast,useNativeDriver:true}));
    unmount();
    expect(stop).toHaveBeenCalled();
    expect(remove).toHaveBeenCalled();
  });
  test("system reduce motion disables transforms but keeps interactions",async()=>{
    AccessibilityInfo.isReduceMotionEnabled.mockResolvedValue(true);
    const press=jest.fn();
    render(view(press));
    await act(async()=>{});
    const button=screen.getByRole("button",{name:"Practice now"});
    fireEvent(button,"pressIn",{nativeEvent:{}});
    fireEvent.press(button);
    fireEvent(button,"pressOut",{nativeEvent:{}});
    expect(press).toHaveBeenCalledTimes(1);
    expect(Animated.timing).not.toHaveBeenCalled();
  });
  test("changing motion preference cancels an active native animation",async()=>{
    render(view(jest.fn()));
    await waitFor(()=>expect(Animated.timing).toHaveBeenCalled());
    act(()=>listener(true));
    expect(stop).toHaveBeenCalled();
    const count=Animated.timing.mock.calls.length;
    fireEvent(screen.getByRole("button",{name:"Practice now"}),"pressIn",{nativeEvent:{}});
    expect(Animated.timing).toHaveBeenCalledTimes(count);
  });
});

test("Android login feedback uses native ripple without a redundant scale animation",async()=>{
  const os=Platform.OS;
  Platform.OS="android";
  const timing=jest.spyOn(Animated,"timing");
  const preference=jest.spyOn(AccessibilityInfo,"isReduceMotionEnabled").mockResolvedValue(false);
  try{
    const press=jest.fn(), pressIn=jest.fn(), pressOut=jest.fn();
    const {unmount}=render(<MotionProvider><MotionPressable nativeAndroidFeedback accessibilityRole="button" accessibilityLabel="Continue" onPress={press} onPressIn={pressIn} onPressOut={pressOut}><Text>Continue</Text></MotionPressable></MotionProvider>);
    await act(async()=>{});
    const button=screen.getByRole("button",{name:"Continue"});
    fireEvent(button,"pressIn",{nativeEvent:{}});
    fireEvent.press(button);
    fireEvent(button,"pressOut",{nativeEvent:{}});
    expect(press).toHaveBeenCalledTimes(1);
    expect(pressIn).toHaveBeenCalledTimes(1);
    expect(pressOut).toHaveBeenCalledTimes(1);
    expect(timing).not.toHaveBeenCalled();
    unmount();
  }finally{timing.mockRestore();preference.mockRestore();Platform.OS=os;}
});
