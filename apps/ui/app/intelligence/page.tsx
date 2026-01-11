"use client";

import { useUser } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { RoleAwareIntelligence } from "@/components/intelligence/RoleAwareIntelligence";

/**
 * Dedicated Intelligence Dashboard Page
 *
 * This page provides a role-aware intelligence experience powered by Clerk RBAC.
 * Different users see completely different views based on their role:
 *
 * - IC (Individual Contributors): Personal tasks, dependencies, collaborators
 * - Managers: Team capacity, blocked work, project health
 * - Leadership: Portfolio overview, cross-project dependencies, bottlenecks
 *
 * Roles are automatically determined from Clerk authentication - no manual selection needed.
 */
export default function IntelligencePage() {
  const { isSignedIn, isLoaded } = useUser();
  const router = useRouter();

  // Show loading state
  if (!isLoaded) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-50">
        <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-blue-500" />
      </div>
    );
  }

  // Redirect to sign-in if not authenticated
  if (!isSignedIn) {
    router.push("/sign-in");
    return null;
  }

  // Render role-aware intelligence dashboard
  return <RoleAwareIntelligence />;
}
