"use client";

import { useRouter } from "next/navigation";
import { use, useEffect, useRef, useState, type FormEvent } from "react";
import { browser } from "react-dom";

import {
  ErrorNote,
  Loading,
  Shell,
  buttonClass,
  errorText,
  inputClass,
  useRequireAuth,
} from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { TOPIC_LABELS, type Interview } from "@/lib/types";

import Review from "./review";

export default function InterviewChat() {
  use(browser("Needs the sign-in session from browser storage."));
  useRequireAuth();
  const router = useRouter();
  const [interview, setInterview] = useState<Interview | null>(null);
  const [text, setText] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Starting again resumes an open interview.
    api<Interview>("/v1/interviews", { method: "POST" })
      .then(setInterview)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) router.replace("/onboarding");
        else setError(errorText(e));
      });
  }, [router]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [interview?.messages.length, pending]);

  async function onSend(e: FormEvent) {
    e.preventDefault();
    const message = text.trim();
    if (!message || !interview || pending) return;
    setPending(message);
    setText("");
    setError(null);
    try {
      setInterview(await api<Interview>(`/v1/interviews/${interview.id}/messages`, { body: { text: message } }));
    } catch (err) {
      setText(message); // keep what they typed so they can resend
      setError(errorText(err));
    } finally {
      setPending(null);
    }
  }

  if (!interview) {
    return (
      <Shell>
        {error ? <ErrorNote error={error} /> : <Loading label="Starting your chat…" />}
      </Shell>
    );
  }

  if (reviewing) {
    return (
      <Shell wide>
        <Review interview={interview} onBack={() => setReviewing(false)} />
      </Shell>
    );
  }

  const total = interview.covered.length + interview.missing.length;
  return (
    <Shell>
      <div className="mb-3">
        <div className="mb-1 flex justify-between text-xs text-emerald-800">
          <span>Your food habits</span>
          <span>
            {interview.covered.length} of {total} topics
          </span>
        </div>
        <div className="flex flex-wrap gap-1">
          {[...interview.covered, ...interview.missing].map((topic) => (
            <span
              key={topic}
              className={`rounded-full px-2 py-0.5 text-xs ${
                interview.covered.includes(topic) ? "bg-emerald-700 text-white" : "bg-emerald-100 text-emerald-800"
              }`}
            >
              {TOPIC_LABELS[topic] ?? topic}
            </span>
          ))}
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto pb-4" aria-live="polite">
        {interview.messages.map((m, i) => (
          <Bubble key={i} role={m.role} text={m.text} />
        ))}
        {pending && (
          <>
            <Bubble role="user" text={pending} />
            <p className="text-sm text-emerald-700">Typing…</p>
          </>
        )}
        <div ref={bottom} />
      </div>

      {interview.ready && (
        <div className="mb-3 rounded-xl border border-emerald-200 bg-white p-3 text-sm">
          <p className="mb-2 text-emerald-900">
            {interview.referral_ends_interview
              ? "Thank you. Please review what you shared."
              : interview.confirmed
                ? "All done! Check your profile before we save it."
                : "That covers everything. You can review your profile now, or keep chatting to correct anything."}
          </p>
          <button className={buttonClass} onClick={() => setReviewing(true)}>
            Review my profile
          </button>
        </div>
      )}

      <ErrorNote error={error} />
      <form onSubmit={onSend} className="sticky bottom-0 mt-2 flex gap-2 bg-emerald-50 py-2">
        <input
          aria-label="Your message"
          value={text}
          maxLength={1000}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type your answer…"
          className={inputClass}
          disabled={Boolean(pending)}
        />
        <button type="submit" disabled={!text.trim() || Boolean(pending)} className={buttonClass}>
          Send
        </button>
      </form>
    </Shell>
  );
}

function Bubble({ role, text }: { role: "user" | "agent"; text: string }) {
  const mine = role === "user";
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <p
        className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2 ${
          mine ? "rounded-br-sm bg-emerald-700 text-white" : "rounded-bl-sm bg-white text-emerald-950 shadow-sm"
        }`}
      >
        {text}
      </p>
    </div>
  );
}
