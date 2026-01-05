"use client";

import { useUser } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { IntelligentMyDay } from "@/components/intelligence/IntelligentMyDay";

export default function MyDayPage() {
  const { isSignedIn, isLoaded, user } = useUser();
  const router = useRouter();

  if (!isLoaded) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-white">
        <div className="animate-spin rounded-full h-32 w-32 border-b-2 border-blue-500" />
      </div>
    );
  }

  if (!isSignedIn) {
    router.push("/sign-in");
    return null;
  }

  // Get user ID from Clerk
  const userId = user?.id || "";

  return <IntelligentMyDay userId={userId} />;
}
