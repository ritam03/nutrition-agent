"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";
import { browser } from "react-dom";

import { ErrorNote, Loading, Shell, errorText, secondaryButtonClass, useRequireAuth } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { SLOT_LABELS, type GoalOut, type ProfileOut, type Slot } from "@/lib/types";

export default function ProfileView() {
  use(browser("Needs the sign-in session from browser storage."));
  useRequireAuth();
  const router = useRouter();
  const [profile, setProfile] = useState<ProfileOut | null>(null);
  const [goal, setGoal] = useState<GoalOut | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<ProfileOut>("/v1/profiles/latest")
      .then(setProfile)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) router.replace("/interview");
        else setError(errorText(e));
      });
    api<GoalOut>("/v1/goals/active")
      .then(setGoal)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) setGoal(null);
        else setError(errorText(e));
      });
  }, [router]);

  if (error) {
    return (
      <Shell>
        <ErrorNote error={error} />
      </Shell>
    );
  }
  if (!profile || goal === undefined) {
    return (
      <Shell>
        <Loading />
      </Shell>
    );
  }

  const slots = (Object.keys(SLOT_LABELS) as Slot[]).filter((s) => profile.items.some((i) => i.slot === s));
  const t = goal?.targets;
  return (
    <Shell wide>
      <h1 className="mb-4 text-2xl font-semibold text-emerald-900">Your profile</h1>

      <section className="mb-5 rounded-2xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-medium text-emerald-900">Daily targets</h2>
        {t ? (
          <>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Stat label="Calories" value={`${t.kcal_per_day} kcal`} />
              <Stat label="Protein" value={`${t.protein_g} g`} />
              <Stat label="Fibre" value={`${t.fibre_g} g`} />
              <Stat label="Water" value={`${(t.water_ml / 1000).toFixed(1)} L`} />
            </dl>
            {t.warnings.map((w) => (
              <p key={w} className="mt-3 text-sm text-amber-800">
                {w}
              </p>
            ))}
          </>
        ) : (
          <p className="text-sm text-emerald-900">
            We haven&apos;t set a calorie target. Based on what you told us, a calorie plan
            needs a doctor&apos;s or registered dietitian&apos;s advice first, or your target
            weight needs another look. We&apos;ll still help with healthy-eating guidance.
          </p>
        )}
        <p className="mt-3 text-xs text-emerald-700">Your diet chart, built from these meals, comes next.</p>
      </section>

      {slots.map((slot) => (
        <section key={slot} className="mb-3 rounded-2xl bg-white p-4 shadow-sm">
          <h2 className="mb-2 font-medium text-emerald-900">{SLOT_LABELS[slot]}</h2>
          <ul className="space-y-1 text-emerald-950">
            {profile.items
              .filter((i) => i.slot === slot)
              .map((i, n) => (
                <li key={n} className="flex justify-between gap-2">
                  <span>{i.food_text}</span>
                  <span className="text-sm text-emerald-700">{i.grams ? `${Math.round(i.grams)} g` : "to estimate"}</span>
                </li>
              ))}
          </ul>
        </section>
      ))}

      <Link href="/interview" className={`${secondaryButtonClass} mt-2 self-start`}>
        Redo the interview
      </Link>
    </Shell>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-emerald-50 p-3">
      <dt className="text-xs text-emerald-700">{label}</dt>
      <dd className="text-lg font-semibold text-emerald-900">{value}</dd>
    </div>
  );
}
