import React from "react";
import { BrandMark, MentorBanner, VisualTile } from "../src/components/PremiumVisuals";
import { visual } from "../src/theme/tokens";

export default {
  title: "Learner UI/PremiumVisuals",
  component: MentorBanner,
  args: { title: "Learn. Practise. Grow.", description: "Build confidence with verified practice." },
  argTypes: { title: { control: "text" }, description: { control: "text" }, action: { control: "text" }, onPress: { control: false } },
};

export const Standard = {};
export const LongCopy = { args: { title: "Your next chapter starts here", description: "Practise with source-verified questions and track your personal progress." } };
export const WithAction = { args: { action: "Explore courses", onPress: () => {} } };
export const Brand = { render: () => <BrandMark /> };
export const CategoryTile = { render: () => <VisualTile glyph="↗" tone={visual.mint} /> };
