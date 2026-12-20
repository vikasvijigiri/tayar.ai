import React from "react";
import { ActionButton } from "../src/components/ActionButton";

export default {
  title: "Learner UI/ActionButton",
  component: ActionButton,
  args: { label: "Continue", onPress: () => {} },
  argTypes: {
    variant: { control: "select", options: ["primary", "secondary", "danger"] },
    onPress: { control: false },
  },
};

export const Primary = {};
export const Secondary = { args: { label: "Retry", variant: "secondary" } };
export const Danger = { args: { label: "Remove", variant: "danger" } };
export const Disabled = { args: { label: "Continue", disabled: true } };
export const Busy = { args: { label: "Saving", loading: true } };
export const CustomAccessibleLabel = { args: { label: "Save", accessibilityLabel: "Save answer" } };
