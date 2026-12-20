import React from "react";
import { fireEvent, render, screen } from "@testing-library/react-native";
import actionMeta, * as actions from "../audit-stories/ActionButton.stories";
import fieldMeta, * as fields from "../audit-stories/FormField.stories";
import pageMeta, * as pages from "../audit-stories/PageHeader.stories";

function renderStory(meta, story, overrides = {}) {
  const args = { ...meta.args, ...story.args, ...overrides };
  return render(story.render ? story.render(args) : React.createElement(meta.component, args));
}

describe("storybook learner component scenarios", () => {
  test.each([
    [actions.Primary, "Continue"],
    [actions.Secondary, "Retry"],
    [actions.Danger, "Remove"],
    [actions.CustomAccessibleLabel, "Save answer"],
  ])("renders an actionable button with the expected accessible label", (story, label) => {
    const onPress = jest.fn();
    renderStory(actionMeta, story, { onPress });
    fireEvent.press(screen.getByRole("button", { name: label }));
    expect(onPress).toHaveBeenCalledTimes(1);
  });

  test.each([
    [actions.Disabled, "Continue"],
    [actions.Busy, "Saving"],
  ])("blocks interaction for a disabled/busy button story", (story, label) => {
    const onPress = jest.fn();
    renderStory(actionMeta, story, { onPress });
    const button = screen.getByRole("button", { name: label });
    expect(button.props.accessibilityState.disabled).toBe(true);
    fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
  });

  test("controlled input shows edited value, calls the handler, and keeps its accessible name", () => {
    const onChangeText = jest.fn();
    renderStory(fieldMeta, fields.Empty, { onChangeText });
    const field = screen.getByLabelText("Learner name");
    expect(field.props.value).toBe("");
    fireEvent.changeText(field, "Demo Student");
    expect(onChangeText).toHaveBeenCalledWith("Demo Student");
    expect(screen.getByLabelText("Learner name").props.value).toBe("Demo Student");
  });

  test("read-only field displays the initial value and exposes editable=false", () => {
    renderStory(fieldMeta, fields.ReadOnly);
    const field = screen.getByLabelText("Learner name");
    expect(field.props.value).toBe("Demo learner");
    expect(field.props.editable).toBe(false);
  });

  test("phone field forwards input-mode and length constraints", () => {
    renderStory(fieldMeta, fields.Phone);
    const input = screen.getByLabelText("Phone number");
    expect(input.props.keyboardType).toBe("phone-pad");
    expect(input.props.textContentType).toBe("telephoneNumber");
    expect(input.props.maxLength).toBe(10);
  });

  test.each([pages.Standard, pages.Compact, pages.LongTitle])("exposes a header and description for the page story", (story) => {
    const title = story.args?.title || pageMeta.args.title;
    renderStory(pageMeta, story);
    expect(screen.getByRole("header", { name: title })).toBeTruthy();
    expect(screen.getByText(pageMeta.args.description)).toBeTruthy();
  });

  test("page header renders optional leading content", () => {
    renderStory(pageMeta, pages.WithLeadingContent);
    expect(screen.getByText("Sample badge")).toBeTruthy();
    expect(screen.getByRole("header", { name: pageMeta.args.title })).toBeTruthy();
  });
});

test.each(["GROWTH", "REVISION", "SUPPORT", "SERVICE", "LIBRARY", "LEARNING"])(
  "page header preserves accessible hierarchy in %s sections",
  (eyebrow) => {
    renderStory(pageMeta, pages.Standard, { eyebrow, title: "Learning section", description: "Section description" });
    expect(screen.getByText(eyebrow)).toBeTruthy();
    expect(screen.getByRole("header", { name: "Learning section" })).toBeTruthy();
    expect(screen.getByText("Section description")).toBeTruthy();
  }
);
