import { Room, RoomEvent, Track } from "livekit-client";
import { useEffect, useRef, useState } from "react";
import * as api from "../api";
import { follow, upsert, type Line } from "../transcript";
import type { InterviewInfo, InterviewLanguage } from "../types";
import Loading from "./ui/Loading";

type Who = "you" | "interviewer";
type Phase = "loading" | "ready" | "connecting" | "live" | "finished" | "error";

const LANGUAGE_NAME: Record<InterviewLanguage, string> = { en: "English Interview", bn: "বাংলা ইন্টারভিউ" };
const when = (iso: string) => new Date(iso).toLocaleString([], { dateStyle: "full", timeStyle: "short" });
const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const friendly = (e: unknown) =>
  e instanceof api.ApiError && e.status === 404 ? "This interview link is not valid. Please use the link from your invitation email."
  : e instanceof api.ApiError && e.status === 503 ? e.message
  : e instanceof api.ApiError && e.status === 409 ? "This interview is not open right now."
  : e instanceof DOMException && (e.name === "NotAllowedError" || e.name === "NotFoundError") ? "The microphone is blocked or missing. Allow it in the browser, then press Join again."
  : "Something went wrong. Please try again, or reply to your invitation email.";

/** The candidate's page: notice and consent, then a voice call with the AI interviewer. Public (no sign-in); the personal code is the only credential. */
export default function InterviewJoin({ code }: { code: string }) {
  const [phase, setPhase] = useState<Phase>("loading");
  const [info, setInfo] = useState<InterviewInfo | null>(null);
  const [agree, setAgree] = useState(false);
  const [language, setLanguage] = useState<InterviewLanguage>("en");
  const [error, setError] = useState("");
  const [lines, setLines] = useState<Line<Who>[]>([]);
  const [left, setLeft] = useState(0);
  const [muted, setMuted] = useState(false);
  const room = useRef<Room | null>(null);
  const audio = useRef<HTMLDivElement>(null);

  useEffect(() => {
    window.history.replaceState(null, "", "/interview"); // the code is in memory only: it does not stay in the address bar or the history
    api.interviewInfo(code).then((i) => { setInfo(i); setLanguage(i.languages[0] ?? "en"); setPhase("ready"); }).catch((e) => { setError(friendly(e)); setPhase("error"); });
    return () => { room.current?.disconnect(); };
  }, [code]);

  useEffect(() => {
    if (phase !== "live") return;
    const t = setInterval(() => setLeft((s) => Math.max(s - 1, 0)), 1000);
    return () => clearInterval(t);
  }, [phase]);

  const join = async () => {
    setError(""); setPhase("connecting");
    const r = new Room({ audioCaptureDefaults: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, voiceIsolation: true } }); // the browser's own cleaning, strongest setting it offers
    try {
      const j = await api.interviewJoin(code, language);
      setLanguage(j.language); // a rejoin keeps the language chosen the first time
      r.on(RoomEvent.TrackSubscribed, (track) => { if (track.kind === Track.Kind.Audio) audio.current?.appendChild(track.attach()); });
      r.on(RoomEvent.TrackUnsubscribed, (track) => track.detach().forEach((el) => el.remove()));
      r.on(RoomEvent.Disconnected, () => { room.current = null; setPhase("finished"); });
      r.registerTextStreamHandler("lk.transcription", (reader, from) =>
        follow(reader, from.identity === r.localParticipant.identity ? ("you" as const) : ("interviewer" as const), (line) => setLines((l) => upsert(l, line))));
      await r.connect(j.url, j.token);
      await r.startAudio(); // browsers play sound only after a click: this runs inside the click
      await r.localParticipant.setMicrophoneEnabled(true);
      room.current = r; setLeft(j.seconds_left); setPhase("live");
    } catch (e) {
      r.disconnect(); setError(friendly(e)); setPhase("ready");
    }
  };

  const toggleMute = async () => { await room.current?.localParticipant.setMicrophoneEnabled(muted); setMuted(!muted); };
  const leave = () => room.current?.disconnect();

  return (
    <main className="interview">
      <h1>AI interview{info ? `: ${info.vacancy_title}` : ""}</h1>
      {phase === "loading" && <Loading />}
      {phase === "error" && <p role="alert" className="error">{error}</p>}

      {phase === "ready" && info && info.state === "early" && <p>Your interview opens at {when(info.opens_at)}. Please come back then using the same link.</p>}
      {phase === "ready" && info && info.state === "closed" && <p>This interview link is no longer open. Please reply to your invitation email to arrange another time.</p>}
      {phase === "ready" && info && info.state === "done" && <p>This interview is complete. Thank you. Our HR team will contact you about the next steps.</p>}

      {(phase === "ready" || phase === "connecting") && info && info.state === "open" && (
        <section aria-label="Before you start">
          <p>You will have a {info.minutes}-minute voice interview with an <strong>AI interviewer</strong>. It asks the same fixed, job-related questions of every candidate. It does not decide anything: a person from HR reviews the interview afterwards.</p>
          <ul>
            <li>Your voice is turned into text while you speak. We keep the text for HR review. We do not store audio.</li>
            <li>You can say &ldquo;human&rdquo; at any time to ask for a person to follow up instead.</li>
            <li>Use a quiet place. Do not say card numbers, passwords or ID numbers.</li>
          </ul>
          {info.languages.length > 1 && (
            <fieldset>
              <legend>Interview language / ইন্টারভিউয়ের ভাষা</legend>
              {info.languages.map((l) => (
                <label key={l} className="check" lang={l}>
                  <input type="radio" name="language" value={l} checked={language === l} onChange={() => setLanguage(l)} /> {LANGUAGE_NAME[l]}
                </label>
              ))}
              <p className="muted small">The whole interview stays in the language you choose.</p>
            </fieldset>
          )}
          <label className="check">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            I understand this is an AI interview, I agree to my answers being turned into text and kept for HR review, and I am the person who was invited.
          </label>
          {error && <p role="alert" className="error">{error}</p>}
          <button className="primary" disabled={!agree || phase === "connecting"} onClick={join}>{phase === "connecting" ? "Connecting…" : "Join the interview"}</button>
        </section>
      )}

      {phase === "live" && (
        <section aria-label="Interview">
          <p role="status"><strong>{LANGUAGE_NAME[language]} · Time left {clock(left)}.</strong> Speak when the interviewer finishes. Captions appear below.</p>
          <div className="voice-bar">
            <button onClick={toggleMute} aria-pressed={muted}>{muted ? "Unmute" : "Mute"}</button>
            <button onClick={leave}>End the interview</button>
          </div>
          <ul className="voice-log" aria-label="Captions" aria-live="polite" lang={language}>
            {lines.map((l) => <li key={l.id} className={l.who}><b>{l.who === "you" ? "You" : "Interviewer"}:</b> {l.text}</li>)}
          </ul>
        </section>
      )}

      {phase === "finished" && <p>The interview has ended. Thank you for your time. Our HR team will review it and contact you about the next steps. You can close this page.</p>}
      <div ref={audio} hidden />
    </main>
  );
}
