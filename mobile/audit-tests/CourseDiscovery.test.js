import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { AccessibilityInfo, Text } from "react-native";
import { MotionProvider, useMotionAllowed } from "../src/components/PremiumMotion";
import { CourseDiscovery } from "../src/components/CourseDiscovery";
import { BrandMark, MentorBanner, WelcomeArtwork } from "../src/components/PremiumVisuals";

jest.mock("react-native-safe-area-context", () => ({ SafeAreaView: require("react-native").View }));
const courses=[
  {id:"rrb_ntpc",title:"RRB NTPC",subtitle:"Mathematics",description:"Verified bank",status:"published",question_count:12,image_key:"railway"},
  {id:"ssc_cgl",title:"SSC CGL",subtitle:"Foundation",description:"Planned bank",status:"catalogue",question_count:0,image_key:"study"},
];

test("loading state is distinct from a network error",()=>{
  render(<CourseDiscovery courses={[]} status="loading" onPractice={jest.fn()}/>);
  expect(screen.getByText("Loading courses…")).toBeTruthy();
  expect(screen.queryByText("Course catalogue unavailable")).toBeNull();
});
test("failed catalogue can be retried",()=>{
  const retry=jest.fn();
  render(<CourseDiscovery courses={[]} status="error" onRetry={retry} onPractice={jest.fn()}/>);
  fireEvent.press(screen.getByRole("button",{name:"Retry courses"}));
  expect(retry).toHaveBeenCalledTimes(1);
});
test("search filters real catalogue data, including an empty search result",()=>{
  render(<CourseDiscovery courses={courses} onPractice={jest.fn()}/>);
  const search=screen.getByLabelText("Search courses and exams");
  fireEvent.changeText(search,"ssc");
  expect(screen.getByRole("button",{name:"View SSC CGL course details"})).toBeTruthy();
  expect(screen.queryByRole("button",{name:"View RRB NTPC course details"})).toBeNull();
  fireEvent.changeText(search,"not a real course");
  expect(screen.getByText("No matching courses")).toBeTruthy();
});
test("illustrated mentor call to action works",()=>{
  const action=jest.fn();
  render(<MentorBanner title="Learn" description="Verified practice" action="Explore" onPress={action}/>);
  fireEvent.press(screen.getByRole("button",{name:"Explore"}));
  expect(action).toHaveBeenCalledTimes(1);
});

test("published course detail starts only the selected verified course",()=>{
  const practice=jest.fn();
  render(<CourseDiscovery courses={courses} onPractice={practice}/>);
  fireEvent.press(screen.getByRole("button",{name:"View RRB NTPC course details"}));
  expect(screen.getByText("12 source-verified questions")).toBeTruthy();
  fireEvent.press(screen.getByRole("button",{name:"Start verified practice →"}));
  expect(practice).toHaveBeenCalledTimes(1);
  expect(practice).toHaveBeenCalledWith(courses[0]);
  expect(screen.queryByText("Course overview")).toBeNull();
});

test("unpublished catalogue course cannot initiate practice and back closes detail",()=>{
  const practice=jest.fn();
  render(<CourseDiscovery courses={courses} onPractice={practice}/>);
  fireEvent.press(screen.getByRole("button",{name:"View SSC CGL course details"}));
  expect(screen.getByText("Not yet available for enrolment")).toBeTruthy();
  expect(screen.queryByRole("button",{name:"Start verified practice →"})).toBeNull();
  fireEvent.press(screen.getByRole("button",{name:"← Back to courses"}));
  expect(screen.queryByText("Course overview")).toBeNull();
  expect(practice).not.toHaveBeenCalled();
});

test("compact catalogue omits search and handles an empty selection",()=>{
  render(<CourseDiscovery courses={[]} compact onPractice={jest.fn()}/>);
  expect(screen.queryByLabelText("Search courses and exams")).toBeNull();
  expect(screen.getByText("No courses in this selection yet.")).toBeTruthy();
});

test("failed catalogue without retry handler does not display a broken action",()=>{
  render(<CourseDiscovery courses={[]} status="error" onPractice={jest.fn()}/>);
  expect(screen.getByText("Course catalogue unavailable")).toBeTruthy();
  expect(screen.queryByRole("button",{name:"Retry courses"})).toBeNull();
});

test("full welcome artwork includes learner features; compact artwork avoids redundant content",()=>{
  const {rerender}=render(<WelcomeArtwork/>);
  expect(screen.getByRole("header",{name:"Your exam journey starts here"})).toBeTruthy();
  expect(screen.getByText("Verified practice")).toBeTruthy();
  expect(screen.getByText("Smart revision")).toBeTruthy();
  rerender(<WelcomeArtwork compact/>);
  expect(screen.getByRole("header",{name:"Your exam journey starts here"})).toBeTruthy();
  expect(screen.queryByText("Verified practice")).toBeNull();
});

test("brand mark exposes a heading without needing an image",()=>{
  render(<BrandMark/>);
  expect(screen.getByRole("header")).toBeTruthy();
});

test("Today illustrated compact rail renders real cards and preserves verified navigation",()=>{
  const practice=jest.fn();
  render(<CourseDiscovery courses={courses} compact todayDesign onPractice={practice}/>);
  expect(screen.queryByLabelText("Search courses and exams")).toBeNull();
  expect(screen.queryByText("Mathematics")).toBeNull();
  fireEvent.press(screen.getByRole("button",{name:"View RRB NTPC course details"}));
  expect(screen.getByText("12 source-verified questions")).toBeTruthy();
  fireEvent.press(screen.getByRole("button",{name:"Start verified practice →"}));
  expect(practice).toHaveBeenCalledWith(courses[0]);
});

test("Today illustrated catalogue course retains its coming-soon gate",()=>{
  const practice=jest.fn();
  render(<CourseDiscovery courses={courses} compact todayDesign onPractice={practice}/>);
  fireEvent.press(screen.getByRole("button",{name:"View SSC CGL course details"}));
  expect(screen.queryByRole("button",{name:"Start verified practice →"})).toBeNull();
  fireEvent.press(screen.getByRole("button",{name:"← Back to courses"}));
  expect(practice).not.toHaveBeenCalled();
});
test("Today layout handles noncompact callers without hiding course search",()=>{
  render(<CourseDiscovery courses={courses} todayDesign onPractice={jest.fn()}/>);
  expect(screen.getByLabelText("Search courses and exams")).toBeTruthy();
  expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
});

test("course detail uses the motion-enabled native modal without delaying the selected course",async()=>{
  const preference=jest.spyOn(AccessibilityInfo,"isReduceMotionEnabled").mockResolvedValue(false);
  const events=jest.spyOn(AccessibilityInfo,"addEventListener").mockReturnValue({remove:jest.fn()});
  function PreferenceIndicator(){return <Text>{useMotionAllowed()?"Motion enabled":"Motion disabled"}</Text>;}
  try {
    render(<MotionProvider><PreferenceIndicator/><CourseDiscovery courses={courses} compact todayDesign onPractice={jest.fn()}/></MotionProvider>);
    await waitFor(()=>expect(screen.getByText("Motion enabled")).toBeTruthy());
    fireEvent.press(screen.getByRole("button",{name:"View RRB NTPC course details"}));
    expect(screen.getByText("Course overview")).toBeTruthy();
  } finally {preference.mockRestore();events.mockRestore();}
});

test("unknown catalogue artwork falls back gracefully and Android modal close works",()=>{
  const {Modal}=require("react-native");
  const future={id:"future_exam",title:"Future exam",subtitle:"Planned",description:"Not released",status:"catalogue",question_count:0,image_key:"study"};
  const {rerender}=render(<CourseDiscovery courses={[future]} todayDesign compact onPractice={jest.fn()}/>);
  fireEvent.press(screen.getByRole("button",{name:"View Future exam course details"}));
  expect(screen.getByText("Not yet available for enrolment")).toBeTruthy();
  fireEvent(screen.UNSAFE_getByType(Modal),"requestClose");
  expect(screen.queryByText("Not yet available for enrolment")).toBeNull();
  rerender(<CourseDiscovery courses={[future]} learnDesign onPractice={jest.fn()}/>);
  expect(screen.getByRole("button",{name:"View Future exam course details"})).toBeTruthy();
});
test("Learn search suppresses study shortcuts and can show empty results",()=>{
  const action=jest.fn(), studyActions=[{id:"tool",title:"Study Progress",subtitle:"Learning activity",detail:"View progress",artwork:1,onPress:action}];
  const {rerender}=render(<CourseDiscovery courses={[]} learnDesign externalQuery="" studyActions={studyActions} onPractice={jest.fn()}/>);
  fireEvent.press(screen.getByRole("button",{name:"Study Progress"}));
  expect(action).toHaveBeenCalledTimes(1);
  rerender(<CourseDiscovery courses={[]} learnDesign externalQuery="not found" studyActions={studyActions} onPractice={jest.fn()}/>);
  expect(screen.getByText("No matching courses")).toBeTruthy();
  expect(screen.queryByRole("button",{name:"Study Progress"})).toBeNull();
});
test("compact and accessible font widths render stack layouts for both designs",()=>{
  const rn=require("react-native"), dimensions=jest.spyOn(rn,"useWindowDimensions");
  try {
    dimensions.mockReturnValue({width:320,height:640,scale:2,fontScale:1.45});
    const {rerender}=render(<CourseDiscovery courses={courses} compact todayDesign onPractice={jest.fn()}/>);
    expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
    rerender(<CourseDiscovery courses={courses} learnDesign onPractice={jest.fn()}/>);
    expect(screen.getByRole("button",{name:"View SSC CGL course details"})).toBeTruthy();
    dimensions.mockReturnValue({width:800,height:900,scale:2,fontScale:1});
    rerender(<CourseDiscovery courses={courses} learnDesign onPractice={jest.fn()}/>);
    expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
  } finally {dimensions.mockRestore();}
});

test("dense card badges are truthful and full titles remain accessible",()=>{
  const rn=require("react-native"), dimensions=jest.spyOn(rn,"useWindowDimensions");
  try {
    dimensions.mockReturnValue({width:411,height:732,scale:2.625,fontScale:1});
    const {rerender}=render(<CourseDiscovery courses={courses} todayDesign compact onPractice={jest.fn()}/>);
    expect(screen.getByText("12 questions")).toBeTruthy();
    expect(screen.getByText("Coming soon")).toBeTruthy();
    expect(screen.getByRole("button",{name:"View SSC CGL course details"})).toBeTruthy();
    rerender(<CourseDiscovery courses={courses} learnDesign onPractice={jest.fn()}/>);
    expect(screen.getByText("12 verified questions")).toBeTruthy();
    expect(screen.getByText("Coming soon")).toBeTruthy();
    fireEvent.press(screen.getByRole("button",{name:"View SSC CGL course details"}));
    expect(screen.getByText("Not yet available for enrolment")).toBeTruthy();
    expect(screen.queryByRole("button",{name:"Start verified practice →"})).toBeNull();
  } finally {dimensions.mockRestore();}
});

test("dense Learn expansion retains a full touch target and detail exposes only actual services",()=>{
  const rn=require("react-native"), dimensions=jest.spyOn(rn,"useWindowDimensions");
  const expand=jest.fn(), practice=jest.fn();
  try {
    dimensions.mockReturnValue({width:411,height:732,scale:2.625,fontScale:1});
    render(<CourseDiscovery courses={courses} learnDesign onLearnExpand={expand} onPractice={practice}/>);
    const all=screen.getByRole("button",{name:"See all courses"});
    expect(rn.StyleSheet.flatten(all.props.style).minHeight).toBeGreaterThanOrEqual(48);
    fireEvent.press(all);
    expect(expand).toHaveBeenCalledTimes(1);
    fireEvent.press(screen.getByRole("button",{name:"View RRB NTPC course details"}));
    expect(screen.getByRole("header",{name:"Course Details"})).toBeTruthy();
    expect(screen.getByText("12 source-verified questions")).toBeTruthy();
    expect(screen.getByText("Worked solutions")).toBeTruthy();
    expect(screen.queryByText("Completion Certificate")).toBeNull();
    expect(screen.queryByText("Meet Your Mentors")).toBeNull();
    fireEvent.press(screen.getByRole("button",{name:"Start verified practice →"}));
    expect(practice).toHaveBeenCalledWith(courses[0]);
  } finally {dimensions.mockRestore();}
});

test("large font detail stacks, and a published course without supported practice cannot start",()=>{
  const rn=require("react-native"), dimensions=jest.spyOn(rn,"useWindowDimensions");
  const unsupported={...courses[1],status:"published",question_count:12};
  try {
    dimensions.mockReturnValue({width:320,height:640,scale:2,fontScale:1.5});
    render(<CourseDiscovery courses={[unsupported]} learnDesign onPractice={jest.fn()}/>);
    fireEvent.press(screen.getByRole("button",{name:"View SSC CGL course details"}));
    expect(screen.getByText("12 source-verified questions")).toBeTruthy();
    expect(screen.queryByRole("button",{name:"Start verified practice →"})).toBeNull();
    fireEvent.press(screen.getByRole("button",{name:"← Back to courses"}));
    expect(screen.queryByText("Course overview")).toBeNull();
  } finally {dimensions.mockRestore();}
});
