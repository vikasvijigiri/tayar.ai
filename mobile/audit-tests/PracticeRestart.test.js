import React from "react";
import { render, screen, fireEvent } from "@testing-library/react-native";
import { PracticeScreen } from "../src/features/practice/PracticeScreen";

function props(overrides = {}) {
  return {
    compactWidth: false, questions: [], questionIndex: 0, questionStrategy: "baseline",
    focusTopic: null, remainingSeconds: 480, timerLabel: "8:00", questionLoading: false,
    questionError: "", selectedAnswer: "", answerLoading: false, feedback: null,
    hint: "", hintLoading: false, pendingAnswer: false, onRestart: jest.fn(),
    onHint: jest.fn(), onSelect: jest.fn(), onSubmit: jest.fn(), onNext: jest.fn(),
    onLoadMore: jest.fn(), onProgress: jest.fn(), onRevision: jest.fn(), ...overrides,
  };
}

test("starting a new set requires confirmation, and cancellation leaves history intact", () => {
  const p = props();
  render(<PracticeScreen {...p}/>);
  fireEvent.press(screen.getByRole("button", {name: "Start a new test / restart set ↻"}));
  expect(screen.getByTestId("practice-restart-title")).toBeTruthy();
  expect(p.onRestart).not.toHaveBeenCalled();
  fireEvent.press(screen.getByTestId("practice-restart-cancel"));
  expect(screen.queryByTestId("practice-restart-title")).toBeNull();
  expect(p.onRestart).not.toHaveBeenCalled();
  fireEvent.press(screen.getByRole("button", {name: "Start a new test / restart set ↻"}));
  fireEvent.press(screen.getByTestId("practice-restart-confirm"));
  expect(p.onRestart).toHaveBeenCalledTimes(1);
  expect(screen.queryByTestId("practice-restart-title")).toBeNull();
});

test("the timed-set restart uses the same accessible confirmation", () => {
  const p = props({questions: [{id: "q1", question_text: "Example", options: ["A", "B"]}]});
  render(<PracticeScreen {...p}/>);
  fireEvent.press(screen.getByTestId("practice-restart"));
  expect(screen.getByTestId("practice-restart-title")).toBeTruthy();
  fireEvent.press(screen.getByTestId("practice-restart-confirm"));
  expect(p.onRestart).toHaveBeenCalledTimes(1);
});

test("restart cannot be requested while questions are loading", () => {
  const p = props({questionLoading: true});
  render(<PracticeScreen {...p}/>);
  const trigger = screen.getByRole("button", {name: "Start a new test / restart set ↻"});
  expect(trigger.props.accessibilityState.disabled).toBe(true);
  fireEvent.press(trigger);
  expect(screen.queryByTestId("practice-restart-title")).toBeNull();
  expect(p.onRestart).not.toHaveBeenCalled();
});

test("switching restart triggers leaves exactly one confirmation, without replacing the set", () => {
  const p = props({questions: [{id: "q1", question_text: "Example", options: ["A", "B"]}]});
  render(<PracticeScreen {...p}/>);
  fireEvent.press(screen.getByTestId("practice-restart"));
  fireEvent.press(screen.getByTestId("practice-restart-footer"));
  expect(screen.getAllByTestId("practice-restart-title")).toHaveLength(1);
  expect(p.onRestart).not.toHaveBeenCalled();
  fireEvent.press(screen.getByTestId("practice-restart-confirm"));
  expect(p.onRestart).toHaveBeenCalledTimes(1);
  expect(screen.queryByTestId("practice-restart-title")).toBeNull();
});
