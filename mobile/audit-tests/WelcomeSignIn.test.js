import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { WelcomeSignIn, nationalPhone } from "../src/features/auth/WelcomeSignIn";

const props = () => ({ phone: "", onPhoneChange: jest.fn(), onContinue: jest.fn(), onGoogle: jest.fn(), busy: false });

describe("approved welcome sign-in design", () => {
  test("renders native, accessible controls and approved feature labels", () => {
    const callbacks = props();
    render(<WelcomeSignIn {...callbacks}/>);
    expect(screen.getByRole("header")).toBeTruthy();
    ["Verified practice", "Smart revision", "Track progress"].forEach(label => expect(screen.getByText(label.replace(" ", "\n"))).toBeTruthy());
    const phone = screen.getByTestId("auth-phone");
    fireEvent.changeText(phone, "+91 9876543210");
    expect(callbacks.onPhoneChange).toHaveBeenCalledWith("9876543210");
    fireEvent.press(screen.getByRole("button", { name: "Continue" }));
    fireEvent.press(screen.getByRole("button", { name: "Continue with Google" }));
    expect(callbacks.onContinue).toHaveBeenCalledTimes(1);
    expect(callbacks.onGoogle).toHaveBeenCalledTimes(1);
  });
  test("does not strip valid national numbers starting with 91", () => {
    expect(nationalPhone("9123456789")).toBe("9123456789");
    expect(nationalPhone("+91 9123456789")).toBe("9123456789");
    expect(nationalPhone("12")).toBe("12");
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
