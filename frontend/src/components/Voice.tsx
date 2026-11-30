import { Room, RoomEvent, Track } from "livekit-client";
import { useEffect, useRef, useState } from "react";
import * as api from "../api";

type Phase = "idle" | "connecting" | "live";
type Who = "you" | "assistant";
interface Line { id: string; who: Who; text: string }

const friendly = (e: unknown) =>
  e instanceof api.ApiError && e.status === 503 ? "Voice is not available right now."
  : e instanceof api.ApiError && e.status === 429 ? `Too many voice sessions. Try again in ${e.retryAfter ?? 60} seconds.`
  : e instanceof DOMException && (e.name === "NotAllowedError" || e.name === "NotFoundError") ? "The microphone is blocked or missing. Allow it in the browser and try again."
  : "Could not start the voice session. Please try again.";

/**
 * Talk to the assistant: your microphone goes to LiveKit, the voice worker turns speech into text (STT), the same assistant answers (Gemma), and a TTS
 * model speaks the reply back. The server decides who you are from your login (the token it gives us), never from anything said aloud.
 * Voice answers only questions about your own leave and holidays; anything that changes data is done in the text chat. The transcript is shown as plain text.
 */
export default function Voice({ onClose }: { onClose: () => void }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [muted, setMuted] = useState(false);
  const [speaker, setSpeaker] = useState<Who | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [error, setError] = useState("");
  const room = useRef<Room | null>(null);
  const audio = useRef<HTMLDivElement>(null);

  const stop = () => { room.current?.disconnect(); room.current = null; setPhase("idle"); setSpeaker(null); setMuted(false); };
  useEffect(() => () => { room.current?.disconnect(); }, []);

  const start = async () => {
    setError(""); setPhase("connecting");
    const r = new Room();
    try {
      const t = await api.voiceToken();
      r.on(RoomEvent.TrackSubscribed, (track) => { if (track.kind === Track.Kind.Audio) audio.current?.appendChild(track.attach()); }); // the assistant's voice
      r.on(RoomEvent.TrackUnsubscribed, (track) => track.detach().forEach((el) => el.remove()));
      r.on(RoomEvent.ActiveSpeakersChanged, (all) => setSpeaker(all.some((s) => !s.isLocal) ? "assistant" : all.length ? "you" : null));
      r.on(RoomEvent.Disconnected, () => { room.current = null; setPhase("idle"); setSpeaker(null); });
      r.registerTextStreamHandler("lk.transcription", async (reader, from) => {
        const text = (await reader.readAll()).trim();
        if (!text) return;
        // one speech segment can arrive as more than one stream: the same segment id replaces the line instead of adding a copy
        const line: Line = { id: reader.info.attributes?.["lk.segment_id"] ?? reader.info.id, who: from.identity === r.localParticipant.identity ? "you" : "assistant", text };
        setLines((l) => (l.some((x) => x.id === line.id) ? l.map((x) => (x.id === line.id ? line : x)) : [...l, line]));
      });
      await r.connect(t.url, t.token);
      await r.startAudio(); // browsers play sound only after a click: this runs inside the click
      await r.localParticipant.setMicrophoneEnabled(true);
      room.current = r; setPhase("live");
    } catch (e) {
      r.disconnect(); setPhase("idle"); setError(friendly(e));
    }
  };

  const toggleMute = async () => { await room.current?.localParticipant.setMicrophoneEnabled(muted); setMuted(!muted); };
  const close = () => { stop(); onClose(); };

  return (
    <section className="voice" aria-label="Voice conversation">
      <div className="voice-bar">
        <strong>Voice</strong>
        <span className="muted" role="status">
          {phase === "idle" && "Press Start, then speak."}
          {phase === "connecting" && "Connecting…"}
          {phase === "live" && (speaker === "assistant" ? "The assistant is speaking…" : speaker === "you" ? "Listening…" : muted ? "Microphone is muted." : "Speak now.")}
        </span>
        {phase === "idle" && <button className="primary" onClick={start}>Start</button>}
        {phase === "live" && <button onClick={toggleMute} aria-pressed={muted}>{muted ? "Unmute" : "Mute"}</button>}
        {phase === "live" && <button onClick={stop}>End</button>}
        <button onClick={close} aria-label="Close voice panel">Close</button>
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      {lines.length > 0 && (
        <ul className="voice-log" aria-label="Voice transcript">
          {lines.map((l) => <li key={l.id} className={l.who}><b>{l.who === "you" ? "You" : "Assistant"}:</b> {l.text}</li>)}
        </ul>
      )}
      <p className="muted small">Voice answers questions, like the text chat does, but it cannot submit or change anything: to apply for leave or confirm an action, use the text chat. Speech is processed on the company network and is not recorded.</p>
      <div ref={audio} hidden />
    </section>
  );
}
