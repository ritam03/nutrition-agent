// Sign-in. Production: Supabase email OTP (a 6-digit code). Local development without a
// Supabase project: the API's dev sign-in (DEV_AUTH=true), which only works when the API
// has no SUPABASE_URL, so it can never be used against production.
import { createClient, type SupabaseClient } from "@supabase/supabase-js";

import { API_URL } from "./config";

const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL;
const SUPABASE_ANON_KEY = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
const DEV_TOKEN_KEY = "nutrition-dev-token";

export const supabaseEnabled = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);

let client: SupabaseClient | null = null;

function supabase(): SupabaseClient {
  if (!client) client = createClient(SUPABASE_URL!, SUPABASE_ANON_KEY!);
  return client;
}

export async function getAccessToken(): Promise<string | null> {
  if (supabaseEnabled) {
    const { data } = await supabase().auth.getSession();
    return data.session?.access_token ?? null;
  }
  return localStorage.getItem(DEV_TOKEN_KEY);
}

export async function sendCode(email: string): Promise<void> {
  if (!supabaseEnabled) return; // dev sign-in needs no code
  const { error } = await supabase().auth.signInWithOtp({
    email,
    options: { shouldCreateUser: true },
  });
  if (error) throw new Error(error.message);
}

export async function verifyCode(email: string, code: string): Promise<void> {
  if (supabaseEnabled) {
    const { error } = await supabase().auth.verifyOtp({ email, token: code, type: "email" });
    if (error) throw new Error(error.message);
    return;
  }
  const res = await fetch(`${API_URL}/v1/dev/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    throw new Error("Sign-in isn't set up: add Supabase keys, or run the API with DEV_AUTH=true.");
  }
  const { access_token } = (await res.json()) as { access_token: string };
  localStorage.setItem(DEV_TOKEN_KEY, access_token);
}

export async function signOut(): Promise<void> {
  if (supabaseEnabled) await supabase().auth.signOut();
  localStorage.removeItem(DEV_TOKEN_KEY);
}
