export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-4 bg-emerald-50 px-6 text-center">
      <h1 className="text-3xl font-semibold text-emerald-900">Nutrition Agent</h1>
      <p className="max-w-md text-lg text-emerald-800">
        Your AI dietitian. One short conversation about what you already eat, and a
        personal diet plan is ready right after.
      </p>
      <p className="text-sm text-emerald-700">
        Guidance for healthy adults. Not medical advice.
      </p>
    </main>
  );
}
