"use client";

import { useEffect, useRef, useState } from "react";
import { transcribe } from "@/lib/api";
import { useSettings } from "./Providers";

/** Records speech with MediaRecorder and sends it to /api/voice (Groq Whisper). */
export function MicButton({ onText, disabled }: { onText: (text: string) => void; disabled?: boolean }) {
  const { t } = useSettings();
  const [state, setState] = useState<"idle" | "recording" | "busy">("idle");
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const supported = typeof window !== "undefined" && typeof window.MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;

  useEffect(() => () => recRef.current?.stream.getTracks().forEach((tr) => tr.stop()), []);

  async function start() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunks.current = [];
      rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        setState("busy");
        try {
          const blob = new Blob(chunks.current, { type: rec.mimeType || "audio/webm" });
          const { transcript } = await transcribe(blob);
          if (transcript) onText(transcript);
        } catch {
          setError(t("chat.micError"));
        } finally {
          setState("idle");
        }
      };
      recRef.current = rec;
      rec.start();
      setState("recording");
      window.setTimeout(() => rec.state === "recording" && rec.stop(), 30000); // 30 s max
    } catch {
      setError(t("chat.micError"));
      setState("idle");
    }
  }

  function stop() {
    recRef.current?.state === "recording" && recRef.current.stop();
  }

  if (!supported) return null;
  return (
    <div className="relative">
      <button
        type="button"
        disabled={disabled || state === "busy"}
        onClick={state === "recording" ? stop : start}
        aria-label={state === "recording" ? t("chat.micStop") : t("chat.mic")}
        aria-pressed={state === "recording"}
        className={`grid h-12 w-12 place-items-center rounded-xl border text-xl ${state === "recording" ? "border-red-600 bg-red-50 text-red-700" : "border-line bg-card text-brand-dark"} disabled:opacity-50`}
      >
        {state === "busy" ? "…" : state === "recording" ? "■" : "🎤"}
      </button>
      {state === "busy" && <span className="sr-only" role="status">{t("chat.transcribing")}</span>}
      {error && (
        <p role="alert" className="absolute bottom-14 left-0 w-56 rounded-lg bg-ink p-2 text-xs text-white">
          {error}
        </p>
      )}
    </div>
  );
}
