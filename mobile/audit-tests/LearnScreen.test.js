import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { LearnScreen } from "../src/features/learn/LearnScreen";
jest.mock("react-native-safe-area-context",()=>({SafeAreaView:require("react-native").View}));
const courses=[
 {id:"rrb_ntpc",title:"RRB NTPC",subtitle:"Math",description:"Verified practice",status:"published",question_count:50},
 {id:"ssc_cgl",title:"SSC CGL",subtitle:"Foundation",description:"Coming soon",status:"catalogue",question_count:0},
];
const props={courses,catalogueStatus:"ready",onCatalogueRetry:jest.fn(),courseFilter:"All",onFilter:jest.fn(),onPractice:jest.fn(),onRevision:jest.fn(),onProgress:jest.fn(),onProfile:jest.fn(),serviceStatus:"online",compactWidth:false};
test("real course search, clear search and category navigation",()=>{
 const {rerender}=render(<LearnScreen {...props}/>);
 expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
 fireEvent.changeText(screen.getByLabelText("Search courses and exams"),"SSC");
 expect(screen.queryByRole("button",{name:"View RRB NTPC course details"})).toBeNull();
 fireEvent.press(screen.getByRole("button",{name:"Clear course search"}));
 expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
 fireEvent.press(screen.getByRole("button",{name:"SSC"}));
 expect(props.onFilter).toHaveBeenCalledWith("SSC");
 rerender(<LearnScreen {...props} courseFilter="SSC"/>);
 expect(screen.queryByRole("button",{name:"View RRB NTPC course details"})).toBeNull();
 fireEvent.press(screen.getByRole("button",{name:"See all courses"}));
 expect(props.onFilter).toHaveBeenCalledWith("All");
});
test("hero and profile link, planned courses do not expose a false purchase",()=>{
 render(<LearnScreen {...props}/>);
 fireEvent.press(screen.getByRole("button",{name:"Find my goal: open verified practice"}));
 fireEvent.press(screen.getByRole("button",{name:"Open profile and settings"}));
 expect(props.onPractice).toHaveBeenCalledTimes(1);
 expect(props.onProfile).toHaveBeenCalledTimes(1);
 fireEvent.press(screen.getByRole("button",{name:"View SSC CGL course details"}));
 expect(screen.getByText("Not yet available for enrolment")).toBeTruthy();
 expect(screen.queryByRole("button",{name:"Start verified practice →"})).toBeNull();
 fireEvent.press(screen.getByRole("button",{name:"← Back to courses"}));
 expect(screen.queryByText("Not yet available for enrolment")).toBeNull();
});

test("real study tools and status filters navigate or filter without inventing courses",()=>{
 const {rerender}=render(<LearnScreen {...props}/>);
 fireEvent.press(screen.getByRole("button",{name:"Daily Practice"}));
 fireEvent.press(screen.getByRole("button",{name:"Revision"}));
 fireEvent.press(screen.getByRole("button",{name:"Study Progress"}));
 expect(props.onPractice).toHaveBeenCalledTimes(1);
 expect(props.onRevision).toHaveBeenCalledTimes(1);
 expect(props.onProgress).toHaveBeenCalledTimes(1);
 fireEvent.press(screen.getByRole("button",{name:"Course availability filters"}));
 fireEvent.press(screen.getByRole("button",{name:"Available"}));
 expect(props.onFilter).toHaveBeenCalledWith("Available");
 rerender(<LearnScreen {...props} courseFilter="Available"/>);
 expect(screen.getByRole("button",{name:"View RRB NTPC course details"})).toBeTruthy();
 expect(screen.queryByRole("button",{name:"View SSC CGL course details"})).toBeNull();
 expect(screen.queryByRole("button",{name:"Study Progress"})).toBeNull();
 rerender(<LearnScreen {...props} courseFilter="Coming soon"/>);
 expect(screen.queryByRole("button",{name:"View RRB NTPC course details"})).toBeNull();
 expect(screen.getByRole("button",{name:"View SSC CGL course details"})).toBeTruthy();
});

test("reference catalogue categories are real filters and planned courses cannot start practice",()=>{
  const planned=[
    {id:"banking_foundation",title:"Banking Exam Preparation",subtitle:"Banking",description:"Not yet available",status:"catalogue",question_count:0},
    {id:"defence_foundation",title:"Defence Exam Preparation",subtitle:"Defence",description:"Not yet available",status:"catalogue",question_count:0},
    {id:"government_foundation",title:"Government Jobs Foundation",subtitle:"General exams",description:"Not yet available",status:"catalogue",question_count:0},
    {id:"reasoning_aptitude",title:"Reasoning & Aptitude",subtitle:"Reasoning",description:"Not yet available",status:"catalogue",question_count:0},
    {id:"ssc_chsl",title:"SSC CHSL",subtitle:"Foundation",description:"Not yet available",status:"catalogue",question_count:0},
  ];
  const data=[...courses,...planned];
  const {rerender}=render(<LearnScreen {...props} courses={data}/>);
  expect(screen.queryByRole("button",{name:"View SSC CHSL course details"})).toBeNull();
  fireEvent.press(screen.getByRole("button",{name:"See all courses"}));
  expect(screen.getByRole("button",{name:"View SSC CHSL course details"})).toBeTruthy();
  fireEvent.press(screen.getAllByRole("button",{name:"Banking"})[0]);
  expect(props.onFilter).toHaveBeenCalledWith("Banking");
  rerender(<LearnScreen {...props} courses={data} courseFilter="Banking"/>);
  expect(screen.getByRole("button",{name:"View Banking Exam Preparation course details"})).toBeTruthy();
  expect(screen.queryByRole("button",{name:"View RRB NTPC course details"})).toBeNull();
  fireEvent.press(screen.getByRole("button",{name:"View Banking Exam Preparation course details"}));
  expect(screen.getByText("Not yet available for enrolment")).toBeTruthy();
  expect(screen.queryByRole("button",{name:"Start verified practice →"})).toBeNull();
});

test("welcome theme is shared and compact search and filters retain 48dp touch targets",()=>{
  const rn=require("react-native");
  const {colors,welcomeTheme,layout}=require("../src/theme/tokens");
  expect(colors.background).toBe(welcomeTheme.canvas);
  expect(colors.textPrimary).toBe(welcomeTheme.ink);
  expect(colors.accentPrimary).toBe(welcomeTheme.accent);
  const dimensions=jest.spyOn(rn,"useWindowDimensions");
  try {
    dimensions.mockReturnValue({width:411,height:732,scale:2.625,fontScale:1});
    render(<LearnScreen {...props}/>);
    for(const name of ["Course availability filters","SSC","See all courses"]){
      const button=screen.queryByRole("button",{name});
      if(name==="See all courses"&&!button) continue;
      expect(button).toBeTruthy();
      expect(rn.StyleSheet.flatten(button.props.style).minHeight).toBeGreaterThanOrEqual(layout.minimumTouchTarget);
    }
  } finally {dimensions.mockRestore();}
});

test("compact catalogue expansion remains available both below featured cards and in empty filters",()=>{
  const rn=require("react-native"), dimensions=jest.spyOn(rn,"useWindowDimensions");
  const onFilter=jest.fn();
  try {
    dimensions.mockReturnValue({width:411,height:732,scale:2.625,fontScale:1});
    const {rerender}=render(<LearnScreen {...props} onFilter={onFilter} courseFilter="SSC"/>);
    fireEvent.press(screen.getByRole("button",{name:"See all courses"}));
    expect(onFilter).toHaveBeenCalledWith("All");
    rerender(<LearnScreen {...props} onFilter={onFilter} courseFilter="Banking"/>);
    const all=screen.getByRole("button",{name:"See all courses"});
    expect(rn.StyleSheet.flatten(all.props.style).minHeight).toBeGreaterThanOrEqual(48);
    fireEvent.press(all);
    expect(onFilter).toHaveBeenCalledTimes(2);
  } finally {dimensions.mockRestore();}
});
