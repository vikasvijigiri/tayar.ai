import React from "react";
import { Text } from "react-native";
import { PageHeader } from "../src/components/PageHeader";

export default {
  title: "Learner UI/PageHeader",
  component: PageHeader,
  args: { eyebrow: "PRACTICE", title: "Your next lesson", description: "Choose a topic to keep learning." },
};

export const Standard = {};
export const Compact = { args: { compact: true } };
export const LongTitle = { args: { title: "Prepare for your next physics and mathematics practice session" } };
export const WithLeadingContent = { args: { leadingContent: <Text>Sample badge</Text> } };
