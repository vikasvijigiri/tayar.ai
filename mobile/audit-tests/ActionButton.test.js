import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { ActionButton } from "../src/components/ActionButton";

describe("ActionButton rendered contract", () => {
  test("renders a discoverable button and invokes the action", () => {
    const onPress = jest.fn();
    render(<ActionButton label="Continue" onPress={onPress} />);
    fireEvent.press(screen.getByRole("button", { name: "Continue" }));
    expect(onPress).toHaveBeenCalledTimes(1);
  });
  test.each([{ disabled: true }, { loading: true }])("blocks disabled actions: %j", props => {
    const onPress = jest.fn();
    render(<ActionButton label="Save" onPress={onPress} {...props} />);
    const button = screen.getByRole("button", { name: "Save" });
    expect(button.props.accessibilityState.disabled).toBe(true);
    fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
  });
  test("exposes a custom accessibility label and busy state", () => {
    render(<ActionButton label="Save" accessibilityLabel="Save answer" loading onPress={jest.fn()} />);
    expect(screen.getByRole("button", { name: "Save answer" }).props.accessibilityState.busy).toBe(true);
  });
  test.each(["secondary", "danger"])("renders %s actions", variant => {
    render(<ActionButton label="Action" variant={variant} onPress={jest.fn()} />);
    expect(screen.getByRole("button", { name: "Action" })).toBeTruthy();
  });
});
