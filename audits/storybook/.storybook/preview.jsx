import React from "react";
import { View } from "react-native";
import { colors } from "../../../mobile/src/theme/tokens";

export default {
  parameters: { layout: "centered", options: { storySort: { method: "alphabetical" } } },
  decorators: [
    (Story) => (
      <View style={{ width: 320, maxWidth: "100%", backgroundColor: colors.background, padding: 16 }}>
        <Story />
      </View>
    ),
  ],
};
