import { Suspense } from "react";

import { Loading } from "@/components/ui";

import LoginForm from "./login-form";

export const metadata = { title: "Sign in · Nutrition Agent" };

export default function LoginPage() {
  return (
    <Suspense fallback={<Loading />}>
      <LoginForm />
    </Suspense>
  );
}
