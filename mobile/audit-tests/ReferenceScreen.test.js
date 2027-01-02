import React from "react";
import {render,screen,fireEvent} from "@testing-library/react-native";
import {ReferenceHeader,ReferenceBanner} from "../src/components/ReferenceScreen";
test("reference title remains semantic and back and banner controls are real actions",()=>{
  const onBack=jest.fn(),onPress=jest.fn();
  render(<><ReferenceHeader title="Your Progress" description="Saved practice analytics" onBack={onBack}/><ReferenceBanner title="Keep going!" description="Real recorded answers" action="Continue learning →" onPress={onPress}/></>);
  expect(screen.getByRole("header",{name:"Your Progress"})).toBeTruthy();
  fireEvent.press(screen.getByRole("button",{name:"Back to profile"}));
  fireEvent.press(screen.getByRole("button",{name:"Continue learning →"}));
  expect(onBack).toHaveBeenCalledTimes(1);
  expect(onPress).toHaveBeenCalledTimes(1);
});
