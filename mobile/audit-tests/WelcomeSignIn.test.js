import React from "react";
import { Platform, StyleSheet } from "react-native";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { WelcomeSignIn, nationalPhone, welcomeMetrics } from "../src/features/auth/WelcomeSignIn";

const props = () => ({ phone: "", onPhoneChange: jest.fn(), onContinue: jest.fn(), onGoogle: jest.fn(), busy: false });

describe("approved welcome sign-in design", () => {
  test("renders native, accessible controls and approved feature labels", () => {
    const callbacks = props();
    render(<WelcomeSignIn {...callbacks}/>);
    expect(screen.getByRole("header", {name:"Your exam journey starts here"})).toBeTruthy();
    ["Verified practice", "Smart revision", "Track progress"].forEach(label => expect(screen.getByText(label.replace(" ", "\n"))).toBeTruthy());
    const phone = screen.getByTestId("auth-phone");
    expect(StyleSheet.flatten(phone.props.style).minHeight).toBeGreaterThanOrEqual(48);
    fireEvent.changeText(phone, "+91 9876543210");
    expect(callbacks.onPhoneChange).toHaveBeenCalledWith("9876543210");
    fireEvent.press(screen.getByRole("button", { name: "Continue" }));
    fireEvent.press(screen.getByRole("button", { name: "Continue with Google" }));
    expect(callbacks.onContinue).toHaveBeenCalledTimes(1);
    expect(callbacks.onGoogle).toHaveBeenCalledTimes(1);
  });
  test.each([[320,568],[411,659],[393,790],[500,1000]])("controls remain at least 48dp on %s × %s", (w,h) => {
    const m = welcomeMetrics(w,h,1);
    expect(m.w).toBeLessThanOrEqual(w);
    expect(m.phone).toBeGreaterThanOrEqual(48);
    expect(m.primary).toBeGreaterThanOrEqual(48);
    expect(m.google).toBeGreaterThanOrEqual(48);
    expect(m.hero).toBeLessThan(h);
    expect(m.phoneVisual).toBeLessThanOrEqual(m.phone);
    expect(m.primaryVisual).toBeLessThanOrEqual(m.primary);
    expect(m.googleVisual).toBeLessThanOrEqual(m.google);
    expect(m.primaryGap).toBeGreaterThanOrEqual(0);
    expect(m.googleGap).toBeGreaterThanOrEqual(0);
  });
  test("does not strip valid national numbers starting with 91", () => {
    expect(nationalPhone("9123456789")).toBe("9123456789");
    expect(nationalPhone("+91 9123456789")).toBe("9123456789");
    expect(nationalPhone("12")).toBe("12");
  });
  test("hero aligns without changing flow and footer artwork is not inside a padded surface", () => {
    render(<WelcomeSignIn {...props()}/>);
    const hero=screen.getByRole("image",{name:"Tayar.ai — student learning with an AI companion"});
    const style=StyleSheet.flatten(hero.props.style);
    expect(style.transform[0].translateY).toBeGreaterThan(0);
    expect(style.transform[0].translateY).toBeLessThan(1);
    const footer=StyleSheet.flatten(screen.getByTestId("welcome-footer-surface").props.style);
    expect(footer.paddingHorizontal).toBeUndefined();
    expect(footer.paddingTop).toBeUndefined();
  });

  test("Android uses bundled heading typeface at standard font scale", () => {
    const previous=Platform.OS;
    Platform.OS="android";
    const dimensions=jest.spyOn(require("react-native"),"useWindowDimensions").mockReturnValue({width:411,height:790,fontScale:1,scale:2.625});
    try {
      render(<WelcomeSignIn {...props()}/>);
      expect(StyleSheet.flatten(screen.getByTestId("welcome-heading").props.style).fontFamily).toBe("TayarWelcomeBold");
    } finally { dimensions.mockRestore();Platform.OS=previous; }
  });

  test("footer uses honest live text rather than claims embedded in artwork", () => {
    render(<WelcomeSignIn {...props()}/>);
    expect(screen.getByText("Source-verified\npractice")).toBeTruthy();
    expect(screen.getByText("Personal\nprogress")).toBeTruthy();
    expect(screen.getByText("Secure &\nprivate")).toBeTruthy();
    expect(screen.queryByText(/500K|12\.6K/)).toBeNull();
  });
  test("busy and error state preserve accessibility", () => {
    const callbacks = props();
    render(<WelcomeSignIn {...callbacks} busy message="Please try again" error/>);
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.getByTestId("auth-phone").props.editable).toBe(false);
    expect(screen.getByRole("button", { name: "Continue" }).props.accessibilityState.disabled).toBe(true);
    expect(screen.getByRole("button", { name: "Continue with Google" }).props.accessibilityState.disabled).toBe(true);
  });
});

test("reference-ratio viewport uses the original visual coordinate scale",()=>{
  const m=welcomeMetrics(390,390*1672/941,1);
  expect(m.y).toBeCloseTo(m.x);
  expect(m.hero/m.y).toBeCloseTo(561);
  expect(m.tileHeight/m.y).toBeCloseTo(257);
  expect(m.tileArtHeight/m.y).toBeCloseTo(170);
  expect(m.phoneVisual/m.y).toBeCloseTo(95);
  expect(m.primaryVisual/m.y).toBeCloseTo(102);
  expect(m.googleVisual/m.y).toBeCloseTo(93);
});
test("large accessibility text expands the visual surface instead of clipping the text",()=>{
  const m=welcomeMetrics(320,600,1.5);
  expect(m.phoneVisual).toBeGreaterThanOrEqual(75);
  expect(m.primaryVisual).toBeGreaterThanOrEqual(72);
  expect(m.googleVisual).toBeGreaterThanOrEqual(72);
});
