"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ErrorNote, buttonClass, errorText, inputClass, secondaryButtonClass } from "@/components/ui";
import { api } from "@/lib/api";
import { SLOT_LABELS, type DraftItem, type Interview, type ProfileItemIn, type Slot } from "@/lib/types";

const GOAL_LABELS = { lose: "Lose weight", gain: "Gain weight", maintain: "Keep my weight" };

/** F1.2: the user sees the extracted profile and can edit it before it is saved. */
export default function Review({ interview, onBack }: { interview: Interview; onBack: () => void }) {
  const router = useRouter();
  const [items, setItems] = useState<DraftItem[]>(interview.items);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const slots = (Object.keys(SLOT_LABELS) as Slot[]).filter((s) => items.some((i) => i.slot === s));
  const goal = interview.goal;

  function setQuantity(id: number, value: string) {
    const quantity = value === "" ? null : Number(value);
    setItems((all) => all.map((i) => (i.id === id ? { ...i, quantity } : i)));
  }

  async function save() {
    setBusy(true);
    setError(null);
    const body: ProfileItemIn[] = items.map((i) => ({
      slot: i.slot,
      day_type: i.day_type,
      food_text: i.text,
      food_id: i.food_id,
      quantity: i.quantity && i.quantity > 0 ? i.quantity : null,
      unit: i.unit,
      confidence: i.confidence,
    }));
    try {
      await api(`/v1/interviews/${interview.id}/finish`, { body: { items: body } });
      router.replace("/profile");
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-emerald-900">Your usual day</h1>
        <p className="text-sm text-emerald-800">Fix any amounts, remove anything wrong, then save.</p>
      </div>

      {goal.type && (
        <section className="rounded-2xl bg-white p-4 shadow-sm">
          <h2 className="mb-1 font-medium text-emerald-900">Goal</h2>
          <p className="text-emerald-950">
            {GOAL_LABELS[goal.type]}
            {goal.target_kg ? ` to ${goal.target_kg} kg` : ""}
            {goal.target_date ? ` by ${new Date(goal.target_date).toLocaleDateString()}` : ""}
            {goal.pace && !goal.target_date ? ` (${goal.pace} pace)` : ""}
          </p>
        </section>
      )}

      {slots.map((slot) => (
        <section key={slot} className="rounded-2xl bg-white p-4 shadow-sm">
          <h2 className="mb-2 font-medium text-emerald-900">{SLOT_LABELS[slot]}</h2>
          <ul className="space-y-2">
            {items
              .filter((i) => i.slot === slot)
              .map((item) => (
                <li key={item.id} className="flex flex-wrap items-center gap-2">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-emerald-950">{item.food_name ?? item.text}</p>
                    <p className="text-xs text-emerald-700">
                      {item.day_type !== "all" && `${item.day_type}s · `}
                      {item.status === "unknown_food"
                        ? `"${item.text}": not in our food list yet, we'll estimate it`
                        : item.status === "needs_unit"
                          ? "Amount unclear: add how much"
                          : item.grams
                            ? `about ${Math.round(item.grams)} g`
                            : ""}
                    </p>
                  </div>
                  {item.food_id && (
                    <span className="flex items-center gap-1">
                      <input
                        aria-label={`Amount of ${item.food_name ?? item.text}`}
                        type="number"
                        min={0.25}
                        step={0.25}
                        value={item.quantity ?? ""}
                        onChange={(e) => setQuantity(item.id, e.target.value)}
                        className={`${inputClass} w-20`}
                      />
                      <span className="text-sm text-emerald-800">{item.unit}</span>
                    </span>
                  )}
                  <button
                    className="text-sm text-red-700 hover:underline"
                    onClick={() => setItems((all) => all.filter((i) => i.id !== item.id))}
                  >
                    Remove
                  </button>
                </li>
              ))}
          </ul>
        </section>
      ))}

      <ErrorNote error={error} />
      <div className="flex gap-3">
        <button className={secondaryButtonClass} onClick={onBack} disabled={busy}>
          Back to chat
        </button>
        <button className={buttonClass} onClick={save} disabled={busy}>
          {busy ? "Saving…" : "Looks right, save"}
        </button>
      </div>
    </div>
  );
}
