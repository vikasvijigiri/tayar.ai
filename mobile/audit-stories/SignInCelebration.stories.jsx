import React, { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { SignInCelebration } from "../src/features/auth/SignInCelebration";

export default { title: "Learner UI/SignInCelebration", component: SignInCelebration };

function Preview() {
  const [burst, setBurst] = useState(0);
  return <View style={{ flex: 1, minHeight: 500, backgroundColor: "#F6F0FC", alignItems: "center", justifyContent: "center" }}>
    <Text style={{ fontSize: 24, color: "#080A25", fontWeight: "800" }}>Sign-in success motion preview</Text>
    <Pressable accessibilityRole="button" accessibilityLabel="Replay celebration" onPress={() => setBurst(value => value + 1)} style={{ marginTop: 16, backgroundColor: "#6B27E7", borderRadius: 24, minHeight: 48, paddingHorizontal: 20, justifyContent: "center" }}>
      <Text style={{ color: "#FFFFFF", fontWeight: "700" }}>Replay celebration</Text>
    </Pressable>
    {burst > 0 && <SignInCelebration key={burst} onComplete={() => {}}/>}
  </View>;
}

export const Replay = { render: () => <Preview/> };
