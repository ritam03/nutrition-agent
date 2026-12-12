"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { ApiError } from "@/lib/api";
import { getAccessToken, signOut } from "@/lib/auth";

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <p className="p-8 text-center text-emerald-800">{label}</p>;
}

export function Shell({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  const router = useRouter();
  return (
    <div className="flex min-h-dvh flex-col bg-emerald-50 text-emerald-950">
      <header className="flex items-center justify-between border-b border-emerald-100 bg-white px-4 py-3">
        <Link href="/" className="font-semibold text-emerald-900">
          Nutrition Agent
        </Link>
        <button
          className="text-sm text-emerald-700 hover:underline"
          onClick={async () => {
            await signOut();
            router.replace("/login");
          }}
        >
          Sign out
        </button>
      </header>
      <main className={`mx-auto flex w-full flex-1 flex-col px-4 py-6 ${wide ? "max-w-3xl" : "max-w-xl"}`}>
        {children}
      </main>
      <footer className="px-4 pb-4 text-center text-xs text-emerald-700">
        Guidance for healthy adults. Not medical advice.
      </footer>
    </div>
  );
}

/** Sends signed-out visitors to the sign-in page. */
export function useRequireAuth() {
  const router = useRouter();
  useEffect(() => {
    getAccessToken().then((token) => {
      if (!token) router.replace("/login");
    });
  }, [router]);
}

export function errorText(e: unknown): string {
  if (e instanceof ApiError && e.status === 401) return "Please sign in again.";
  if (e instanceof Error) return e.message;
  return "Something went wrong. Please try again.";
}

export function ErrorNote({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">
      {error}
    </p>
  );
}

export const inputClass =
  "w-full rounded-lg border border-emerald-200 bg-white px-3 py-2 text-emerald-950 outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-200";

export const buttonClass =
  "rounded-lg bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50";

export const secondaryButtonClass =
  "rounded-lg border border-emerald-300 bg-white px-4 py-2 font-medium text-emerald-800 hover:bg-emerald-100 disabled:opacity-50";
