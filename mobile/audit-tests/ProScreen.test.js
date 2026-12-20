import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { ProScreen } from "../src/features/billing/ProScreen";

test("membership preview selects plans but cannot collect payment",()=>{
  render(<ProScreen onBack={jest.fn()}/>);
  const monthly=screen.getByRole("button",{name:"Monthly plan preview"});
  fireEvent.press(monthly);
  expect(screen.getByRole("button",{name:"Monthly plan preview"}).props.accessibilityState.selected).toBe(true);
  expect(screen.getByText("Selected plan: Monthly")).toBeTruthy();
  expect(screen.getByRole("button",{name:"Purchases unavailable"}).props.accessibilityState.disabled).toBe(true);
});
