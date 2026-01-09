"use client";

import { useUser } from "@clerk/nextjs";

/**
 * User role types matching the intelligence system
 */
export type UserRole = 'IC' | 'Manager' | 'Leadership';

/**
 * Clerk role types (lowercase as stored in metadata)
 */
type ClerkRole = 'ic' | 'manager' | 'leadership';

/**
 * User role metadata from Clerk
 */
export interface UserRoleMetadata {
  role: ClerkRole;
  team_id?: string;
  department?: string;
  title?: string;
  org_level?: string;
}

/**
 * Hook return type
 */
export interface UseUserRoleReturn {
  /** Mapped role for the intelligence system */
  role: UserRole;
  /** Team ID from Clerk metadata */
  teamId: string | null;
  /** User's Clerk ID */
  userId: string;
  /** User's primary email */
  email: string;
  /** User's department */
  department: string | null;
  /** User's job title */
  title: string | null;
  /** Raw Clerk role */
  clerkRole: ClerkRole;
  /** Whether user data is still loading */
  isLoading: boolean;
  /** Whether user has a role assigned */
  hasRole: boolean;
  /** Full user metadata */
  metadata: UserRoleMetadata | null;
}

/**
 * Custom hook to extract and manage user role information from Clerk
 *
 * This hook automatically determines the user's role from Clerk's public metadata
 * and provides role-based information for the intelligence system.
 *
 * @example
 * ```tsx
 * function IntelligenceDashboard() {
 *   const { role, teamId, userId, isLoading } = useUserRole();
 *
 *   if (isLoading) return <Loading />;
 *
 *   return <IntelligenceBrief userId={userId} role={role} teamId={teamId} />;
 * }
 * ```
 */
export function useUserRole(): UseUserRoleReturn {
  const { user, isLoaded } = useUser();

  // Extract metadata from Clerk user
  const metadata = user?.publicMetadata as UserRoleMetadata | undefined;

  // Get Clerk role (default to 'ic' if not set)
  const clerkRole: ClerkRole = metadata?.role || 'ic';

  // Map Clerk role to intelligence system role
  const role: UserRole =
    clerkRole === 'leadership' ? 'Leadership' :
    clerkRole === 'manager' ? 'Manager' :
    'IC';

  // Extract other metadata
  const teamId = metadata?.team_id || null;
  const department = metadata?.department || null;
  const title = metadata?.title || null;

  // User identification
  const userId = user?.id || '';
  const email = user?.emailAddresses?.[0]?.emailAddress || '';

  // Check if user has a role assigned
  const hasRole = !!metadata?.role;

  return {
    role,
    teamId,
    userId,
    email,
    department,
    title,
    clerkRole,
    isLoading: !isLoaded,
    hasRole,
    metadata: metadata || null,
  };
}

/**
 * Helper function to check if user has a specific role
 *
 * @example
 * ```tsx
 * const { role } = useUserRole();
 * if (isRole(role, 'Manager')) {
 *   // Show manager-specific UI
 * }
 * ```
 */
export function isRole(userRole: UserRole, checkRole: UserRole): boolean {
  return userRole === checkRole;
}

/**
 * Helper function to check if user has any of the specified roles
 *
 * @example
 * ```tsx
 * const { role } = useUserRole();
 * if (hasAnyRole(role, ['Manager', 'Leadership'])) {
 *   // Show leadership UI
 * }
 * ```
 */
export function hasAnyRole(userRole: UserRole, roles: UserRole[]): boolean {
  return roles.includes(userRole);
}

/**
 * Helper function to get role-specific configuration
 *
 * @example
 * ```tsx
 * const { role } = useUserRole();
 * const config = getRoleConfig(role);
 * console.log(config.displayName); // "Individual Contributor"
 * ```
 */
export function getRoleConfig(role: UserRole) {
  const configs = {
    IC: {
      displayName: 'Individual Contributor',
      description: 'See your prioritized tasks, dependencies, and collaborators',
      icon: 'User',
      permissions: ['view_own_tasks', 'view_team_members'],
    },
    Manager: {
      displayName: 'Team Manager',
      description: 'Monitor team capacity, blocked work, and project health',
      icon: 'Users',
      permissions: ['view_own_tasks', 'view_team_members', 'view_team_analytics', 'manage_team'],
    },
    Leadership: {
      displayName: 'Executive Leadership',
      description: 'Get portfolio overview, cross-project dependencies, and organizational bottlenecks',
      icon: 'Building2',
      permissions: ['view_own_tasks', 'view_team_members', 'view_team_analytics', 'manage_team', 'view_org_analytics', 'strategic_planning'],
    },
  };

  return configs[role];
}
