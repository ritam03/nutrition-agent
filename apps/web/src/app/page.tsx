import Link from "next/link";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-4 bg-emerald-50 px-6 text-center">
      <h1 className="text-3xl font-semibold text-emerald-900">Nutrition Agent</h1>
      <p className="max-w-md text-lg text-emerald-800">
        Your AI dietitian. One short conversation about what you already eat, and a
        personal diet plan is ready right after.
      </p>
      <Link
        href="/login"
        className="rounded-lg bg-emerald-700 px-6 py-3 font-medium text-white hover:bg-emerald-800"
      >
        Get started
      </Link>
      <p className="text-sm text-emerald-700">
        Guidance for healthy adults. Not medical advice.
      </p>
    </main>
  );
}
