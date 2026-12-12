// Mirrors of the API's response models (apps/api/src/nutrition_api).

export type Slot =
  | "early_morning"
  | "breakfast"
  | "mid_morning"
  | "lunch"
  | "evening_snack"
  | "dinner"
  | "late_night";

export const SLOT_LABELS: Record<Slot, string> = {
  early_morning: "Early morning",
  breakfast: "Breakfast",
  mid_morning: "Mid-morning",
  lunch: "Lunch",
  evening_snack: "Evening snack",
  dinner: "Dinner",
  late_night: "Late night",
};

export const TOPIC_LABELS: Record<string, string> = {
  goal: "Goal",
  meal_pattern: "Meal times",
  typical_day: "Usual day",
  beverages: "Drinks",
  cooking: "Cooking",
  eating_out: "Eating out",
  food_style: "Food style",
  allergies: "Allergies",
  medical: "Health",
  lifestyle: "Lifestyle",
  practical_limits: "Practical limits",
};

export interface DraftItem {
  id: number;
  slot: Slot;
  day_type: "all" | "weekday" | "weekend";
  text: string;
  status: "ok" | "unknown_food" | "needs_unit";
  food_id: string | null;
  food_name: string | null;
  quantity: number | null;
  unit: string | null;
  grams: number | null;
  confidence: number;
}

export interface Interview {
  id: string;
  status: "open" | "complete";
  messages: { role: "user" | "agent"; text: string }[];
  covered: string[];
  missing: string[];
  ready: boolean;
  confirmed: boolean;
  referral: string[];
  referral_ends_interview: boolean;
  goal: {
    type: "lose" | "gain" | "maintain" | null;
    target_kg: number | null;
    target_date: string | null;
    pace: string | null;
    reason: string | null;
  };
  items: DraftItem[];
}

export interface ProfileItemIn {
  slot: Slot;
  day_type: DraftItem["day_type"];
  food_text: string;
  food_id: string | null;
  quantity: number | null;
  unit: string | null;
  confidence: number;
}

export interface Targets {
  kcal_per_day: number;
  protein_g: number;
  fat_g: number;
  carbs_g: number;
  fibre_g: number;
  water_ml: number;
  expected_weekly_change_kg: number;
  deadline_days: number | null;
  warnings: string[];
}

export interface GoalOut {
  id: string | null;
  accepted: boolean;
  decision: string;
  referral_reasons: string[];
  targets: Targets | null;
  suggested_target_date: string | null;
  message: string;
}

export interface ProfileOut {
  id: string;
  version: number;
  created_at: string;
  data: Record<string, unknown>;
  items: {
    slot: Slot;
    day_type: string;
    food_text: string;
    food_id: string | null;
    quantity: number | null;
    unit: string | null;
    grams: number | null;
    confidence: number;
  }[];
  unmatched: string[];
}
