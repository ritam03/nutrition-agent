import { Suspense } from "react";

import { Loading } from "@/components/ui";

import ProfileView from "./profile-view";

export const metadata = { title: "Your profile · Nutrition Agent" };

export default function ProfilePage() {
  return (
    <Suspense fallback={<Loading />}>
      <ProfileView />
    </Suspense>
  );
}
