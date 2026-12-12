import { Suspense } from "react";

import { Loading } from "@/components/ui";

import InterviewChat from "./interview-chat";

export const metadata = { title: "Your food habits · Nutrition Agent" };

export default function InterviewPage() {
  return (
    <Suspense fallback={<Loading />}>
      <InterviewChat />
    </Suspense>
  );
}
