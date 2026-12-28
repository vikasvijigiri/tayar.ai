import React, { useState } from "react";
import { ScrollView } from "react-native";
import { WelcomeSignIn, welcomeBackground } from "../src/features/auth/WelcomeSignIn";
export default { title: "Learner UI/WelcomeSignIn", component: WelcomeSignIn };
function Preview({ error = false, busy = false }) {
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState(error ? "Enter your 10-digit Indian mobile number." : "");
  return <ScrollView style={{backgroundColor:welcomeBackground}}><WelcomeSignIn phone={phone} onPhoneChange={setPhone} onContinue={() => setMessage("Enter your 10-digit Indian mobile number.")} onGoogle={() => setMessage("Preview only — Google sign-in is not invoked.")} busy={busy} message={message} error={!!message}/></ScrollView>;
}
export const Standard = { render: () => <Preview/> };
export const Validation = { render: () => <Preview error/> };
export const Busy = { render: () => <Preview busy/> };
