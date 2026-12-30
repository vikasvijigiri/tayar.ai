import React from "react";
import { AccessibilityInfo, Animated } from "react-native";
import { act, render, screen, waitFor } from "@testing-library/react-native";
import { CONFETTI_DURATION_MS, CONFETTI_PIECES, SignInCelebration } from "../src/features/auth/SignInCelebration";

describe("sign-in celebration", () => {
  let completion;
  let motionListener;
  let stop;
  let remove;
  beforeEach(() => {
    completion = undefined;
    motionListener = undefined;
    stop = jest.fn();
    remove = jest.fn();
    jest.spyOn(AccessibilityInfo, "isReduceMotionEnabled").mockResolvedValue(false);
    jest.spyOn(AccessibilityInfo, "addEventListener").mockImplementation((event, listener) => {
      expect(event).toBe("reduceMotionChanged");
      motionListener = listener;
      return { remove };
    });
    jest.spyOn(Animated, "timing").mockImplementation(() => ({
      start: callback => { completion = callback; },
      stop,
      reset: jest.fn(),
    }));
  });
  afterEach(() => jest.restoreAllMocks());

  test("plays one bounded native animation without blocking touches or accessibility", async () => {
    const onComplete = jest.fn();
    const { unmount } = render(<SignInCelebration onComplete={onComplete}/>);
    await waitFor(() => expect(screen.getByTestId("sign-in-confetti", { includeHiddenElements: true })).toBeTruthy());
    const overlay = screen.getByTestId("sign-in-confetti", { includeHiddenElements: true });
    expect(overlay.props.pointerEvents).toBe("none");
    expect(overlay.props.importantForAccessibility).toBe("no-hide-descendants");
    expect(overlay.children).toHaveLength(CONFETTI_PIECES);
    expect(Animated.timing).toHaveBeenCalledTimes(1);
    expect(Animated.timing.mock.calls[0][1]).toMatchObject({ duration: CONFETTI_DURATION_MS, useNativeDriver: true, isInteraction: false });
    act(() => completion({finished:true}));
    expect(screen.queryByTestId("sign-in-confetti", { includeHiddenElements: true })).toBeNull();
    expect(onComplete).toHaveBeenCalledTimes(1);
    unmount();
    expect(remove).toHaveBeenCalledTimes(1);
  });

  test("parent re-render keeps animation graph and latest completion callback", async () => {
    const first = jest.fn();
    const latest = jest.fn();
    const {rerender} = render(<SignInCelebration onComplete={first}/>);
    await waitFor(() => expect(screen.getByTestId("sign-in-confetti", {includeHiddenElements: true})).toBeTruthy());
    rerender(<SignInCelebration onComplete={latest}/>);
    expect(Animated.timing).toHaveBeenCalledTimes(1);
    act(() => completion({finished:true}));
    expect(first).not.toHaveBeenCalled();
    expect(latest).toHaveBeenCalledTimes(1);
    act(() => completion({finished:true}));
    expect(latest).toHaveBeenCalledTimes(1);
  });

  test("respects reduce motion and never starts a native animation", async () => {
    AccessibilityInfo.isReduceMotionEnabled.mockResolvedValue(true);
    const onComplete = jest.fn();
    render(<SignInCelebration onComplete={onComplete}/>);
    await waitFor(() => expect(onComplete).toHaveBeenCalledTimes(1));
    expect(Animated.timing).not.toHaveBeenCalled();
    expect(screen.queryByTestId("sign-in-confetti", { includeHiddenElements: true })).toBeNull();
  });

  test("stops promptly when reduced motion is enabled mid-burst", async () => {
    const onComplete = jest.fn();
    render(<SignInCelebration onComplete={onComplete}/>);
    await waitFor(() => expect(screen.getByTestId("sign-in-confetti", { includeHiddenElements: true })).toBeTruthy());
    act(() => motionListener(true));
    expect(stop).toHaveBeenCalled();
    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("sign-in-confetti", { includeHiddenElements: true })).toBeNull();
  });

  test("ignores preference resolution after unmount", async () => {
    let resolve;
    AccessibilityInfo.isReduceMotionEnabled.mockReturnValue(new Promise(r => { resolve = r; }));
    const onComplete = jest.fn();
    const { unmount } = render(<SignInCelebration onComplete={onComplete}/>);
    unmount();
    await act(async () => resolve(false));
    expect(Animated.timing).not.toHaveBeenCalled();
    expect(onComplete).not.toHaveBeenCalled();
    expect(remove).toHaveBeenCalledTimes(1);
  });
});
