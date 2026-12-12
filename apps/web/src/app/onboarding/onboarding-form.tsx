"use client";

import { useRouter } from "next/navigation";
import { use, useState, type FormEvent, type ReactNode } from "react";
import { browser } from "react-dom";

import {
  ErrorNote,
  Shell,
  buttonClass,
  errorText,
  inputClass,
  useRequireAuth,
} from "@/components/ui";
import { api } from "@/lib/api";

const CM_PER_INCH = 2.54;

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block space-y-1">
      <span className="text-sm font-medium text-emerald-900">{label}</span>
      {children}
      {hint && <span className="block text-xs text-emerald-700">{hint}</span>}
    </label>
  );
}

export default function OnboardingForm() {
  use(browser("Needs the sign-in session from browser storage."));
  useRequireAuth();
  const router = useRouter();
  const [form, setForm] = useState({
    name: "",
    age: "",
    gender: "",
    heightCm: "",
    feet: "",
    inches: "",
    weight: "",
    waist: "",
    language: "en",
  });
  const [useFeet, setUseFeet] = useState(false);
  const [consents, setConsents] = useState({ terms: false, disclaimer: false, voice: false });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));

  function heightCm(): number {
    if (!useFeet) return Number(form.heightCm);
    return Math.round((Number(form.feet) * 12 + Number(form.inches || 0)) * CM_PER_INCH * 10) / 10;
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const age = Number(form.age);
    if (age < 18) {
      setError("This app is for adults 18 and over. Please talk to a doctor or a registered dietitian.");
      return;
    }
    setBusy(true);
    try {
      await api("/v1/me", {
        method: "PUT",
        body: {
          name: form.name.trim(),
          age,
          gender: form.gender,
          height_cm: heightCm(),
          weight_kg: Number(form.weight),
          waist_cm: form.waist ? Number(form.waist) : null,
          language: form.language,
          consent_terms: consents.terms,
          consent_disclaimer: consents.disclaimer,
          consent_voice: consents.voice,
        },
      });
      router.replace("/interview");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell>
      <h1 className="text-2xl font-semibold text-emerald-900">About you</h1>
      <p className="mt-1 mb-6 text-sm text-emerald-800">
        Under a minute. Then a short chat about what you usually eat.
      </p>
      <form onSubmit={onSubmit} className="space-y-4 rounded-2xl bg-white p-5 shadow-sm">
        <Field label="Name">
          <input required maxLength={100} value={form.name} onChange={(e) => set("name")(e.target.value)} className={inputClass} />
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label="Age">
            <input type="number" required min={1} max={80} value={form.age} onChange={(e) => set("age")(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Gender">
            <select required value={form.gender} onChange={(e) => set("gender")(e.target.value)} className={inputClass}>
              <option value="" disabled>
                Choose
              </option>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
            </select>
          </Field>
        </div>
        <div className="space-y-1">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-emerald-900">Height</span>
            <button type="button" className="text-xs text-emerald-700 hover:underline" onClick={() => setUseFeet((v) => !v)}>
              {useFeet ? "Use cm" : "Use feet and inches"}
            </button>
          </div>
          {useFeet ? (
            <div className="grid grid-cols-2 gap-4">
              <input aria-label="Feet" type="number" required min={3} max={7} placeholder="ft" value={form.feet} onChange={(e) => set("feet")(e.target.value)} className={inputClass} />
              <input aria-label="Inches" type="number" min={0} max={11} placeholder="in" value={form.inches} onChange={(e) => set("inches")(e.target.value)} className={inputClass} />
            </div>
          ) : (
            <input aria-label="Height in cm" type="number" required min={120} max={220} step="0.1" placeholder="cm" value={form.heightCm} onChange={(e) => set("heightCm")(e.target.value)} className={inputClass} />
          )}
        </div>
        <div className="grid grid-cols-2 gap-4">
          <Field label="Weight (kg)">
            <input type="number" required min={30} max={250} step="0.1" value={form.weight} onChange={(e) => set("weight")(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Waist (cm)" hint="Optional">
            <input type="number" min={40} max={250} step="0.1" value={form.waist} onChange={(e) => set("waist")(e.target.value)} className={inputClass} />
          </Field>
        </div>
        <Field label="Chat language">
          <select value={form.language} onChange={(e) => set("language")(e.target.value)} className={inputClass}>
            <option value="en">English</option>
            <option value="hi">हिन्दी (Hindi)</option>
            <option value="bn">বাংলা (Bengali)</option>
          </select>
        </Field>
        <fieldset className="space-y-2 border-t border-emerald-100 pt-4 text-sm text-emerald-900">
          <label className="flex gap-2">
            <input type="checkbox" required checked={consents.terms} onChange={(e) => setConsents((c) => ({ ...c, terms: e.target.checked }))} />
            I agree to the terms and to my data being used to give me advice.
          </label>
          <label className="flex gap-2">
            <input type="checkbox" required checked={consents.disclaimer} onChange={(e) => setConsents((c) => ({ ...c, disclaimer: e.target.checked }))} />
            I understand this is guidance for healthy adults, not medical advice.
          </label>
          <label className="flex gap-2">
            <input type="checkbox" checked={consents.voice} onChange={(e) => setConsents((c) => ({ ...c, voice: e.target.checked }))} />
            I&apos;m happy to use voice later (optional).
          </label>
        </fieldset>
        <ErrorNote error={error} />
        <button type="submit" disabled={busy} className={`${buttonClass} w-full`}>
          {busy ? "Saving…" : "Continue"}
        </button>
      </form>
    </Shell>
  );
}
