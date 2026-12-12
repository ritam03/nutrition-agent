import { Suspense } from "react";

import { Loading } from "@/components/ui";

import OnboardingForm from "./onboarding-form";

export const metadata = { title: "About you · Nutrition Agent" };

export default function OnboardingPage() {
  return (
    <Suspense fallback={<Loading />}>
      <OnboardingForm />
    </Suspense>
  );
}
