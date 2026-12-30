import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { LearnScreen } from "../src/features/learn/LearnScreen";
jest.mock("react-native-safe-area-context",()=>({SafeAreaView:require("react-native").View}));
const courses=[
 {id:"rrb_ntpc",title:"RRB NTPC",subtitle:"Math",description:"Verified practice",status:"published",question_count:50},
 {id:"ssc_cgl",title:"SSC CGL",subtitle:"Foundation",description:"Coming soon",status:"catalogue",question_count:0},
];
const props={courses,catalogueStatus:"ready",onCatalogueRetry:jest.fn(),courseFilter:"All",onFilter:jest.fn(),onPractice:jest.fn(),onProfile:jest.fn(),serviceStatus:"online",compactWidth:false};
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
