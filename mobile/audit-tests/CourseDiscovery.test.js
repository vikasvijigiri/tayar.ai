import React from "react";
import { fireEvent, render, screen } from "@testing-library/react-native";
import { CourseDiscovery } from "../src/components/CourseDiscovery";
import { MentorBanner } from "../src/components/PremiumVisuals";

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
