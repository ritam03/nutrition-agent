"use client";

import { useRouter } from "next/navigation";
import { use, useEffect, useState, type FormEvent } from "react";
import { browser } from "react-dom";

import { ErrorNote, buttonClass, errorText, inputClass } from "@/components/ui";
import { nextStep } from "@/lib/api";
import { getAccessToken, sendCode, signOut, supabaseEnabled, verifyCode } from "@/lib/auth";

export default function LoginForm() {
  use(browser("The sign-in session lives in browser storage."));
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Already signed in: go straight to the next step.
    getAccessToken().then(async (token) => {
      if (!token) return;
      const step = await nextStep().catch(() => "/login" as const);
      if (step === "/login") await signOut(); // expired session: clear it, stay here
      else router.replace(step);
    });
  }, [router]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  function onEmail(e: FormEvent) {
    e.preventDefault();
    run(async () => {
      if (!supabaseEnabled) {
        // Local development: no email is sent.
        await verifyCode(email.trim(), "");
        router.replace(await nextStep());
        return;
      }
      await sendCode(email.trim());
      setSent(true);
    });
  }

  function onCode(e: FormEvent) {
    e.preventDefault();
    run(async () => {
      await verifyCode(email.trim(), code.trim());
      router.replace(await nextStep());
    });
  }

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-emerald-50 px-6">
      <div className="w-full max-w-sm space-y-6 rounded-2xl bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-2xl font-semibold text-emerald-900">Sign in</h1>
          <p className="mt-1 text-sm text-emerald-800">
            {sent ? `We sent a 6-digit code to ${email}.` : "We'll email you a sign-in code."}
          </p>
          {!supabaseEnabled && (
            <p className="mt-2 rounded bg-amber-50 px-2 py-1 text-xs text-amber-800">
              Development sign-in: no email is sent.
            </p>
          )}
        </div>
        {!sent ? (
          <form onSubmit={onEmail} className="space-y-4">
            <label className="block space-y-1">
              <span className="text-sm font-medium text-emerald-900">Email</span>
              <input
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className={inputClass}
              />
            </label>
            <button type="submit" disabled={busy} className={`${buttonClass} w-full`}>
              {busy ? "Please wait…" : supabaseEnabled ? "Send code" : "Continue"}
            </button>
          </form>
        ) : (
          <form onSubmit={onCode} className="space-y-4">
            <label className="block space-y-1">
              <span className="text-sm font-medium text-emerald-900">Code</span>
              <input
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6,10}"
                required
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className={`${inputClass} tracking-widest`}
              />
            </label>
            <button type="submit" disabled={busy} className={`${buttonClass} w-full`}>
              {busy ? "Checking…" : "Sign in"}
            </button>
            <button
              type="button"
              className="w-full text-sm text-emerald-700 hover:underline"
              onClick={() => {
                setSent(false);
                setCode("");
              }}
            >
              Use a different email
            </button>
          </form>
        )}
        <ErrorNote error={error} />
      </div>
    </main>
  );
}
