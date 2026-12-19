import React from "react";
import { FormField } from "../src/components/FormField";

export default {
  title: "Learner UI/FormField",
  component: FormField,
  args: { placeholder: "Learner name", accessibilityLabel: "Learner name", value: "", onChangeText: () => {} },
  argTypes: { onChangeText: { control: false } },
};

// Use real controlled-input behavior rather than a static visual facsimile.
function ControlledField({ value = "", onChangeText, ...args }) {
  const [text, setText] = React.useState(value);
  return (
    <FormField {...args} value={text} onChangeText={(next) => {
      setText(next);
      onChangeText?.(next);
    }} />
  );
}

const render = (args) => <ControlledField key={args.value} {...args} />;
export const Empty = { render };
export const Filled = { render, args: { value: "Demo learner" } };
export const ReadOnly = { render, args: { value: "Demo learner", editable: false } };
export const Phone = {
  render,
  args: { placeholder: "Phone", accessibilityLabel: "Phone number", keyboardType: "phone-pad", textContentType: "telephoneNumber", maxLength: 10 },
};
