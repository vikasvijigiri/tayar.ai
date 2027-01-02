import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { TodayScreen } from "../src/features/home/TodayScreen";
jest.mock("react-native-safe-area-context", () => ({ SafeAreaView: require("react-native").View }));
const data={exam:{name:"RRB NTPC"},goal:{target_questions:10,completed_questions:3,progress_pct:30,streak_days:3},metrics:{total_attempts:7,overall_accuracy_pct:42,last_5_accuracy_pct:60},content:{verified_question_count:120},recommendation:{title:"Review arithmetic",detail:"A real recommendation",action:"review"}};
function props(overrides={}) {
  return {compactWidth:true,todayHome:data,todayLoading:false,todayError:"",hasQuestions:true,courses:[],catalogueStatus:"ready",onCatalogueRetry:jest.fn(),overallAccuracy:"—",lastFiveAccuracy:"—",primaryLabel:"Resume saved practice",onPractice:jest.fn(),onRetry:jest.fn(),onProgress:jest.fn(),onRevision:jest.fn(),onLearn:jest.fn(),onCourse:jest.fn(),onProfile:jest.fn(),serviceStatus:"online",...overrides};
}
test("dashboard uses real metrics and every shortcut has a destination",()=>{
  const p=props();render(<TodayScreen {...p}/>);
  expect(screen.getByText("3-Day Streak")).toBeTruthy();
  expect(screen.getByTestId("today-hero-title")).toBeTruthy();
  expect(screen.getByTestId("today-progress-summary")).toBeTruthy();
  expect(screen.getByText("3 / 10 questions")).toBeTruthy();
  expect(screen.getByText("42%")).toBeTruthy();
  expect(screen.queryByText("12-Day Streak")).toBeNull();
  for(const [label,callback] of [["Open profile and settings","onProfile"],["Explore courses","onLearn"],["View learning streak and progress","onProgress"],["Resume saved practice","onPractice"],["See Full Progress","onProgress"],["See All Courses","onLearn"],["Revision","onRevision"],["Daily practice","onPractice"],["Courses","onLearn"],["Study progress","onProgress"],["Open recommended focus","onRevision"]]){
    const before=p[callback].mock.calls.length;
    fireEvent.press(screen.getByRole("button",{name:label}));
    expect(p[callback]).toHaveBeenCalledTimes(before+1);
  }
});
test("failed plan exposes retry and practice without inventing data",()=>{
  const p=props({todayHome:null,todayError:"Network unavailable"});render(<TodayScreen {...p}/>);
  fireEvent.press(screen.getByRole("button",{name:"Retry today’s plan"}));
  fireEvent.press(screen.getByRole("button",{name:"Open practice"}));
  expect(p.onRetry).toHaveBeenCalledTimes(1);
  expect(p.onPractice).toHaveBeenCalledTimes(1);
  expect(screen.queryByText("3-Day Streak")).toBeNull();
  expect(screen.queryByTestId("today-progress-summary")).toBeNull();
});

test("dense Today keeps real course and shortcut navigation with compact action affordances",()=>{
  const rn=require("react-native");
  const dims=jest.spyOn(rn,"useWindowDimensions").mockReturnValue({width:411,height:731,scale:2.625,fontScale:1});
  try {
    const p=props({courses:[{id:"rrb_ntpc",title:"RRB NTPC",subtitle:"Quantitative aptitude",description:"Verified",status:"published",question_count:50,image_key:"study-notes"}]});
    render(<TodayScreen {...p}/>);
    expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
    expect(screen.queryByText("Quantitative aptitude")).toBeNull();
    expect(screen.getByText("50 questions")).toBeTruthy();
    expect(screen.getByTestId("today-course-rail")).toBeTruthy();
    fireEvent.press(screen.getByRole("button",{name:"View RRB NTPC course details"}));
    expect(screen.getByText("Quantitative aptitude")).toBeTruthy();
    fireEvent.press(screen.getByRole("button",{name:"← Back to courses"}));
    const quick=screen.getByTestId("today-quick-courses");
    expect(rn.StyleSheet.flatten(quick.props.style).minHeight).toBeGreaterThanOrEqual(48);
    fireEvent.press(quick);
    expect(p.onLearn).toHaveBeenCalledTimes(1);
    const all=screen.getByRole("button",{name:"See All Courses"});
    const slop=all.props.hitSlop;
    expect(rn.StyleSheet.flatten(all.props.style).minHeight+slop.top+slop.bottom).toBeGreaterThanOrEqual(48);
    fireEvent.press(all);
    expect(p.onLearn).toHaveBeenCalledTimes(2);
  } finally {dims.mockRestore();}
});

test("compact catalogue decoration preserves actual course names and unpublished status in details",()=>{
  const rn=require("react-native");
  const dims=jest.spyOn(rn,"useWindowDimensions").mockReturnValue({width:411,height:731,scale:2.625,fontScale:1});
  try {
    const p=props({courses:[{id:"banking_foundation",title:"Banking Exam Preparation",subtitle:"Banking aptitude",description:"Course overview text",status:"catalogue",question_count:0,image_key:"banking"},{id:"defence_foundation",title:"Defence Exam Preparation",subtitle:"Defence aptitude",description:"Course overview text",status:"catalogue",question_count:0,image_key:"defence"}]});
    render(<TodayScreen {...p}/>);
    expect(screen.getByText("Banking Exams")).toBeTruthy();
    expect(screen.getByText("Defence Exams")).toBeTruthy();
    expect(screen.getAllByText("Coming soon")).toHaveLength(2);
    const statusStyles=screen.getAllByText("Coming soon").map(node=>rn.StyleSheet.flatten(node.props.style).color);
    expect(statusStyles).toContain("#1762BC");
    expect(statusStyles).toContain("#5920C2");
    fireEvent.press(screen.getByRole("button",{name:"View Banking Exam Preparation course details"}));
    expect(screen.getByText("Banking Exam Preparation")).toBeTruthy();
    expect(screen.getByText("Banking aptitude")).toBeTruthy();
    expect(screen.queryByText("Start verified practice →")).toBeNull();
  } finally {dims.mockRestore();}
});

test("dense catalogue leaves room for four quick actions without shrinking their touch targets",()=>{
  const rn=require("react-native");
  const dims=jest.spyOn(rn,"useWindowDimensions").mockReturnValue({width:411,height:731,scale:2.625,fontScale:1});
  try {
    const entries=[["rrb_ntpc","RRB NTPC"],["ssc_cgl","SSC CGL"],["banking_foundation","Banking Exam Preparation"],["defence_foundation","Defence Exam Preparation"]];
    const courses=entries.map(([id,title],i)=>({id,title,subtitle:"Exam preparation",description:"Study coverage",status:i===0?"published":"catalogue",question_count:i===0?50:0,image_key:"study-notes"}));
    const p=props({courses});
    render(<TodayScreen {...p}/>);
    // Guard the compact vertical budget; never apply a fixed maxHeight or
    // hide overflow on the title/body for larger text or new catalogue names.
    for(const [id,title] of entries){
      const card=screen.getByTestId("today-course-"+id);
      const style=rn.StyleSheet.flatten(card.props.style);
      expect(style.minHeight).toBeGreaterThanOrEqual(100);
      expect(style.minHeight).toBeLessThanOrEqual(104);
      expect(style.maxHeight).toBeUndefined();
      expect(card.props.accessibilityLabel).toBe("View "+title+" course details");
    }
    expect(screen.getByTestId("today-quick-actions")).toBeTruthy();
    for(const key of ["revision","practice","courses","progress"]){
      const button=screen.getByTestId("today-quick-"+key);
      expect(rn.StyleSheet.flatten(button.props.style).minHeight).toBeGreaterThanOrEqual(48);
      expect(button.props.accessibilityRole).toBe("button");
    }
    expect(screen.getByText("Daily Practice")).toBeTruthy();
  } finally {dims.mockRestore();}
});

test("Today bundled Android heading font is scoped to standard font scale",()=>{
  const rn=require("react-native");
  const previous=rn.Platform.OS;
  rn.Platform.OS="android";
  const dims=jest.spyOn(rn,"useWindowDimensions").mockReturnValue({width:411,height:731,scale:2.625,fontScale:1});
  try {
    const p=props({courses:[{id:"rrb_ntpc",title:"RRB NTPC",subtitle:"Quantitative aptitude",description:"Verified",status:"published",question_count:50,image_key:"study-notes"}]});
    const {rerender}=render(<TodayScreen {...p}/>);
    const font=node=>rn.StyleSheet.flatten(node.props.style).fontFamily;
    expect(font(screen.getByTestId("today-hero-title"))).toBe("TayarTodayBold");
    expect(font(screen.getByText("Explore Courses"))).toBe("TayarTodayBold");
    expect(font(screen.getByText("RRB NTPC"))).toBe("TayarTodayBold");
    dims.mockReturnValue({width:411,height:731,scale:2.625,fontScale:1.4});
    rerender(<TodayScreen {...p}/>);
    expect(font(screen.getByTestId("today-hero-title"))).not.toBe("TayarTodayBold");
    expect(font(screen.getByText("Explore Courses"))).not.toBe("TayarTodayBold");
    expect(font(screen.getByText("RRB NTPC"))).not.toBe("TayarTodayBold");
  } finally {dims.mockRestore();rn.Platform.OS=previous;}
});
