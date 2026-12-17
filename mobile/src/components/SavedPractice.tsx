import React, { useEffect, useRef, useState } from "react";
import { Share, Text, View } from "react-native";
import * as Crypto from "expo-crypto";
import { ActionButton } from "./ActionButton";
import { SurfaceCard } from "./SurfaceCard";
import { colors } from "../theme/tokens";
import { isQuestion, type Question } from "../domain/contracts";

type Fetcher = (url: string, init?: Parameters<typeof fetch>[1]) => Promise<Response>;
class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}
type SavedSession = { id: string; expires_at: string; completed_at: string | null;
  questions: Question[]; answers: { question_id: string; is_correct: boolean }[];
  unavailable_question_count: number };

export function SavedPractice({ baseUrl, fetcher, initialSessionId }: { baseUrl: string; fetcher: Fetcher; initialSessionId?: string | null }) {
  const [sessions, setSessions] = useState<{ id: string; created_at: string; expires_at?: string; completed_at?: string | null }[]>([]);
  const [session, setSession] = useState<SavedSession | null>(null);
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const [message, setMessage] = useState("");
  const [selected, setSelected] = useState("");
  const [now, setNow] = useState(Date.now());
  const active = useRef(true);
  const pendingCreate = useRef<{ id: string; mode: string } | null>(null);
  const pendingAnswer = useRef<{ key: string; session_id: string; question_id: string; answer_given: string; elapsed_ms: number } | null>(null);
  const started = useRef(Date.now());
  const textStyle = { color: colors.textPrimary, marginTop: 10 };

  const request = async (path: string, init?: Parameters<typeof fetch>[1]) => {
    const response = await fetcher(baseUrl + path, init);
    const body = await response.json().catch(() => null);
    if (!response.ok) throw new ApiError(typeof body?.detail === "string" ? body.detail : "Saved practice is unavailable.", response.status);
    return body;
  };
  const load = async (id: string) => {
    const body = await request("/v1/practice-sessions/" + id);
    if (!body || body.id !== id || !Array.isArray(body.questions) || !Array.isArray(body.answers)
      || !Number.isFinite(Date.parse(body.expires_at))
      || !body.questions.every(isQuestion)
      || !body.answers.every((a: { question_id?: unknown; is_correct?: unknown }) => a && typeof a.question_id === "string" && typeof a.is_correct === "boolean")) {
      throw new Error("Saved practice returned an invalid session.");
    }
    if (active.current) {
      if (body.answers.some((a: { question_id: string }) => id === pendingAnswer.current?.session_id && a.question_id === pendingAnswer.current?.question_id)) {
        pendingAnswer.current = null;
      }
      setSession(body); setSelected(""); started.current = Date.now();
    }
  };
  const perform = async (work: () => Promise<void>) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true); setMessage("");
    try { await work(); }
    catch (error) { if (active.current) setMessage(error instanceof Error ? error.message : "Please retry."); }
    finally { busyRef.current = false; if (active.current) setBusy(false); }
  };
  useEffect(() => {
    active.current = true;
    request("/v1/practice-sessions").then(body => {
      if (!Array.isArray(body?.sessions)) throw new Error("Invalid saved session list.");
      if (active.current) setSessions(body.sessions);
    }).catch(() => { if (active.current) setMessage("Could not load saved sessions. Try again shortly."); });
    if (initialSessionId) void perform(() => load(initialSessionId));
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => { active.current = false; clearInterval(timer); };
  }, [initialSessionId]);

  const create = (mode: "practice" | "revision") => perform(async () => {
    if (pendingAnswer.current) throw new Error("Confirm the pending answer before starting another session.");
    if (pendingCreate.current && pendingCreate.current.mode !== mode) {
      throw new Error("Retry the same session type to confirm the previous request first.");
    }
    const pending = pendingCreate.current || { id: Crypto.randomUUID(), mode };
    pendingCreate.current = pending;
    let created;
    try {
      created = await request("/v1/practice-sessions", { method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": pending.id },
        body: JSON.stringify({ count: 10, mode }) });
    } catch (error) {
      if (error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 429) {
        pendingCreate.current = null;
      }
      throw error;
    }
    if (created?.id !== pending.id) throw new Error("Session creation could not be confirmed.");
    await load(created.id);
    pendingCreate.current = null; pendingAnswer.current = null;
  });
  const question = session?.questions.find(q => !session.answers.some(a => a.question_id === q.id));
  const seconds = session ? Math.max(0, Math.ceil((Date.parse(session.expires_at) - now) / 1000)) : 0;
  const answer = (value: string) => perform(async () => {
    if (!question || !session) return;
    const pending = pendingAnswer.current || { key: Crypto.randomUUID(), session_id: session.id, question_id: question.id,
      answer_given: value, elapsed_ms: Math.min(3600000, Math.max(0, Date.now() - started.current)) };
    if (pending.session_id !== session.id || pending.question_id !== question.id || pending.answer_given !== value) {
      throw new Error("Retry the same answer to confirm the previous submission first.");
    }
    pendingAnswer.current = pending;
    const body = await request(`/v1/practice-sessions/${session.id}/answers`, { method: "POST",
      headers: { "Content-Type": "application/json", "Idempotency-Key": pending.key },
      body: JSON.stringify({ question_id: pending.question_id, answer_given: pending.answer_given, elapsed_ms: pending.elapsed_ms }) });
    if (body?.saved !== true || typeof body.is_correct !== "boolean") throw new Error("Answer save could not be confirmed.");
    await load(session.id);
    pendingAnswer.current = null;
    if (active.current) setMessage(body.is_correct ? "Correct. Your answer is saved." : "Saved. This mistake will become due for revision in 24 hours.");
  });
  const exportRecords = () => perform(async () => {
    const result: Record<string, unknown[]> = {};
    for (const dataset of ["attempts", "practice_sessions"]) {
      result[dataset] = [];
      let offset: number | null = 0;
      while (offset !== null) {
        if (!active.current) return;
        const body = await request(`/v1/me/export?dataset=${dataset}&limit=500&offset=${offset}`);
        if (!Array.isArray(body?.records) || (body.next_offset !== null
          && (!Number.isInteger(body.next_offset) || body.next_offset <= offset))) {
          throw new Error("Export pagination could not be verified.");
        }
        result[dataset].push(...body.records);
        offset = body.next_offset;
        if (result[dataset].length > 10000) throw new Error("This export is too large to share from the app. Use the paginated account export API.");
      }
    }
    if (active.current) await Share.share({ title: "Tayar learning data", message: JSON.stringify(result, null, 2) });
  });
  return <SurfaceCard>
    <Text style={textStyle}>Saved practice & revision</Text>
    <Text style={textStyle}>Eight-minute sessions are saved to your account. The timer keeps running when you leave.</Text>
    <ActionButton label="Start saved practice" onPress={() => create("practice")} disabled={busy} />
    <ActionButton label="Practise due mistakes" onPress={() => create("revision")} disabled={busy} variant="secondary" />
    {!session && sessions.slice(0, 5).map(item => <ActionButton key={item.id}
      label={(item.completed_at || !item.expires_at || Date.parse(item.expires_at) <= now ? "View session" : "Resume session") + " · " + new Date(item.created_at).toLocaleString()}
      onPress={() => perform(() => load(item.id))} disabled={busy} variant="secondary" />)}
    {session && <View>
      <Text style={textStyle}>{session.answers.length} answers saved · {seconds}s remaining</Text>
      {session.unavailable_question_count > 0 && <Text style={textStyle}>Some questions have been withdrawn and cannot be answered.</Text>}
      {question && !session.completed_at && (seconds > 0 || pendingAnswer.current) ? <>
        <Text style={textStyle}>{question.question_text}</Text>
        {question.options.map((option, i) => <ActionButton key={i} label={typeof option === "string" ? option : option.text || option.value || option.label || option.key || ""}
          onPress={() => setSelected("ABCD"[i])} disabled={busy || !!pendingAnswer.current} variant={selected === "ABCD"[i] ? "primary" : "secondary"} />)}
        <ActionButton label={pendingAnswer.current ? "Retry same answer" : "Submit selected answer"} onPress={() => answer(pendingAnswer.current?.answer_given || selected)} disabled={!selected && !pendingAnswer.current} loading={busy} />
      </> : <Text style={textStyle}>Session finished. {session.answers.filter(a => a.is_correct).length} correct answers.</Text>}
      <ActionButton label="Refresh saved results" onPress={() => perform(() => load(session.id))} disabled={busy} variant="secondary" />
    </View>}
    {message ? <Text accessibilityLiveRegion="polite" style={textStyle}>{message}</Text> : null}
    <ActionButton label="Export learning records" onPress={exportRecords} disabled={busy} variant="secondary" />
  </SurfaceCard>;
}
