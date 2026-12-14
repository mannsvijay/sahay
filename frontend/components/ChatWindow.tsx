"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { sendChat, type ChatResponse, type Chip } from "@/lib/api";
import { readSession, removeSession, writeSession } from "@/lib/storage";
import { Disclaimer } from "./Disclaimer";
import { MicButton } from "./MicButton";
import { ModeToggles } from "./ModeToggles";
import { ProfilePanel } from "./ProfilePanel";
import { useSettings } from "./Providers";
import { ResultBlock } from "./ResultBlock";
import { RichText } from "./RichText";

interface Msg {
  id: number;
  role: "user" | "assistant";
  text: string;
  data?: ChatResponse;
}

const SID_KEY = "sahay.sid";
const MSG_KEY = "sahay.msgs";
const MAX_CHARS = 1000;

export function ChatWindow() {
  const { t, lang, simple, forOther } = useSettings();
  const [messages, setMessages] = useState<Msg[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const started = useRef(false);
  const [autoQ, setAutoQ] = useState<string | null>(null);

  const lastData = [...messages].reverse().find((m) => m.data)?.data;
  const last = messages[messages.length - 1];
  const chips: Chip[] = last?.role === "assistant" ? last.data?.chips ?? [] : [];

  const persist = useCallback((sid: string | null, msgs: Msg[]) => {
    if (sid) writeSession(SID_KEY, sid);
    writeSession(MSG_KEY, msgs.slice(-40));
  }, []);

  const send = useCallback(
    async (text: string, display?: string, patch?: Record<string, unknown>) => {
      const message = text.trim().slice(0, MAX_CHARS);
      if ((!message && !patch) || loading) return;
      setError(null);
      const userMsg: Msg | null = message ? { id: Date.now(), role: "user", text: display ?? message } : null;
      const base = userMsg ? [...messages, userMsg] : messages;
      setMessages(base);
      setInput("");
      setLoading(true);
      try {
        const data = await sendChat({
          session_id: sessionId,
          message,
          simple_mode: simple,
          for_someone_else: forOther,
          language_hint: lang,
          profile_patch: patch,
        });
        const next = [...base, { id: Date.now() + 1, role: "assistant" as const, text: data.reply, data }];
        setMessages(next);
        setSessionId(data.session_id);
        persist(data.session_id, next);
      } catch {
        setError(t("chat.error"));
        if (userMsg) setInput(message);
      } finally {
        setLoading(false);
        inputRef.current?.focus();
      }
    },
    [loading, messages, sessionId, simple, forOther, lang, persist, t],
  );

  // restore session, then handle ?q= from the landing page examples
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const sid = readSession<string | null>(SID_KEY, null);
    const msgs = readSession<Msg[]>(MSG_KEY, []);
    setSessionId(sid);
    setMessages(msgs);
    const q = new URLSearchParams(window.location.search).get("q");
    if (q) {
      window.history.replaceState(null, "", "/chat");
      setAutoQ(q);
    }
  }, []);

  useEffect(() => {
    if (autoQ) {
      setAutoQ(null);
      void send(autoQ);
    }
  }, [autoQ, send]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  function newChat() {
    removeSession(SID_KEY);
    removeSession(MSG_KEY);
    setSessionId(null);
    setMessages([]);
    setError(null);
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <ModeToggles />
        {messages.length > 0 && (
          <button type="button" onClick={newChat} className="ml-auto min-h-11 rounded-lg border border-line px-3 text-sm">
            ↺ {t("chat.newChat")}
          </button>
        )}
      </div>

      {lastData && lastData.profile_display.length > 0 && (
        <ProfilePanel rows={lastData.profile_display} profile={lastData.profile} disabled={loading} onPatch={(p) => send("", undefined, p)} />
      )}

      <div role="log" aria-live="polite" aria-label={t("a11y.chatLog")} className="flex flex-col gap-3">
        {messages.length === 0 && (
          <div className="rounded-2xl rounded-tl-sm border border-line bg-card p-4">
            <p>{t("chat.welcome")}</p>
          </div>
        )}
        {messages.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="ml-auto max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-tr-sm bg-brand px-4 py-2.5 text-white">
              {m.text}
            </div>
          ) : (
            <div key={m.id} className="max-w-full">
              <div className="rounded-2xl rounded-tl-sm border border-line bg-card px-4 py-3" lang={m.data?.language === "hi" ? "hi" : undefined}>
                <RichText text={m.text} />
              </div>
              {m.data && <ResultBlock data={m.data} />}
            </div>
          ),
        )}
        {loading && (
          <div className="w-fit rounded-2xl rounded-tl-sm border border-line bg-card px-4 py-3 text-muted" role="status">
            <span className="dots" aria-hidden>
              <span />
              <span />
              <span />
            </span>
            <span className="sr-only">{t("chat.sending")}</span>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {chips.length > 0 && !loading && (
        <div className="flex flex-wrap gap-2" aria-label="Quick answers">
          {chips.map((c) => (
            <button
              key={c.value}
              type="button"
              onClick={() => send(c.value, c.label)}
              className="min-h-11 rounded-full border border-brand bg-card px-4 font-semibold text-brand-dark hover:bg-brand-soft"
            >
              {c.label}
            </button>
          ))}
        </div>
      )}

      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      <form
        className="sticky bottom-0 flex items-end gap-2 bg-paper py-2"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <MicButton disabled={loading} onText={(txt) => send(txt)} />
        <label htmlFor="chat-input" className="sr-only">
          {t("chat.placeholder")}
        </label>
        <textarea
          id="chat-input"
          ref={inputRef}
          rows={1}
          maxLength={MAX_CHARS}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(input);
            }
          }}
          placeholder={t("chat.placeholder")}
          className="max-h-40 min-h-12 flex-1 resize-y rounded-xl border border-line bg-card px-3 py-3"
        />
        <button type="submit" disabled={loading || !input.trim()} className="min-h-12 rounded-xl bg-brand px-5 font-semibold text-white disabled:opacity-50">
          {t("chat.send")}
        </button>
      </form>
      <Disclaimer compact />
    </div>
  );
}
