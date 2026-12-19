import React from "react";
import { Platform } from "react-native";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { FormField } from "../src/components/FormField";
import { shouldUseCompactAuthLayout } from "../src/theme/authLayout";

describe("native login accessibility and responsive layout", () => {
  test.each([
    [411, 731, 24, 48, 1, true], // measured API-35 Pixel 2 profile
    [340, 900, 24, 24, 1, true],
    [430, 1000, 24, 24, 1.3, true],
    [430, 900, 24, 24, 1, false],
  ])("selects a compact login layout for constrained viewports (%s×%s)", (width, height, top, bottom, scale, expected) => {
    expect(shouldUseCompactAuthLayout(width, height, top, bottom, scale)).toBe(expected);
  });

  test("Android labels the input by a visible native label without replacing its value", () => {
    const prior = Platform.OS;
    Platform.OS = "android";
    try {
      const onChangeText = jest.fn();
      render(<FormField value="+91 " onChangeText={onChangeText} placeholder="Phone number" accessibilityLabel="Indian phone number" testID="auth-phone" />);
      const label = screen.getByText("Indian phone number");
      const input = screen.getByTestId("auth-phone");
      expect(input.props.accessibilityLabel).toBeUndefined();
      expect(input.props.accessibilityLabelledBy).toBe(label.props.nativeID);
      expect(input.props.value).toBe("+91 ");
      fireEvent.changeText(input, "+91 12345");
      expect(onChangeText).toHaveBeenCalledWith("+91 12345");
    } finally {
      Platform.OS = prior;
    }
  });
});
