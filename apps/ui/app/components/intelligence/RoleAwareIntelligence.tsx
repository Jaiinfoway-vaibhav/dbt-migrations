"use client";

import React from 'react';
import { useUserRole, getRoleConfig } from '@/lib/hooks/use-user-role';
import ICDailyBrief from './ICDailyBrief';
import ManagerDailyBrief from './ManagerDailyBrief';
import LeadershipExecutiveBrief from './LeadershipExecutiveBrief';
import { Loader2, Shield, AlertCircle } from 'lucide-react';

/**
 * Role-aware intelligence dashboard that automatically adapts to the user's role
 *
 * This component uses Clerk RBAC to determine the user's role and displays
 * the appropriate intelligence view without requiring manual role selection.
 *
 * @example
 * ```tsx
 * // Simple usage - role is automatically detected
 * <RoleAwareIntelligence />
 * ```
 */
export function RoleAwareIntelligence() {
  const { role, teamId, userId, email, title, department, isLoading, hasRole } = useUserRole();
  const roleConfig = getRoleConfig(role);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-50">
        <div className="text-center">
          <Loader2 className="h-12 w-12 animate-spin text-blue-500 mx-auto mb-4" />
          <p className="text-gray-600">Loading your intelligence dashboard...</p>
        </div>
      </div>
    );
  }

  if (!userId) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-50">
        <div className="bg-red-50 border border-red-200 rounded-lg p-6 max-w-md">
          <div className="flex items-center gap-3 mb-3">
            <AlertCircle className="h-6 w-6 text-red-600" />
            <h3 className="text-lg font-semibold text-red-900">Authentication Required</h3>
          </div>
          <p className="text-sm text-red-700">
            Please sign in to access your intelligence dashboard.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Role Header */}
      <div className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-3 mb-2">
                <Shield className="h-6 w-6 text-blue-600" />
                <h1 className="text-2xl font-bold text-gray-900">
                  {roleConfig.displayName} Dashboard
                </h1>
              </div>
              <p className="text-sm text-gray-600">{roleConfig.description}</p>
            </div>

            <div className="text-right">
              <p className="text-sm font-medium text-gray-900">{email}</p>
              {title && <p className="text-xs text-gray-500">{title}</p>}
              {department && <p className="text-xs text-gray-500">{department}</p>}
              {teamId && role === 'Manager' && (
                <p className="text-xs text-blue-600 mt-1">Team: {teamId}</p>
              )}
            </div>
          </div>

          {/* Role indicator */}
          <div className="mt-4 flex items-center gap-2">
            <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
              {role} View
            </span>
            {!hasRole && (
              <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800">
                Default Role (No role assigned in Clerk)
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Intelligence Brief */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {role === 'IC' && <ICDailyBrief userId={userId} />}
        {role === 'Manager' && teamId && (
          <ManagerDailyBrief userId={userId} teamId={teamId} />
        )}
        {role === 'Leadership' && <LeadershipExecutiveBrief />}

        {/* Fallback for Manager without team */}
        {role === 'Manager' && !teamId && (
          <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-6">
            <h3 className="text-lg font-semibold text-yellow-900 mb-2">
              Team Assignment Required
            </h3>
            <p className="text-sm text-yellow-700">
              Your role is set to Manager, but no team is assigned. Please contact your
              administrator to assign you to a team.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

/**
 * Compact version without header - for embedding in other pages
 */
export function CompactRoleAwareIntelligence() {
  const { role, teamId, userId, isLoading } = useUserRole();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
      </div>
    );
  }

  if (!userId) {
    return (
      <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
        <p className="text-sm text-yellow-800">Please sign in to view intelligence</p>
      </div>
    );
  }

  return (
    <>
      {role === 'IC' && <ICDailyBrief userId={userId} />}
      {role === 'Manager' && teamId && (
        <ManagerDailyBrief userId={userId} teamId={teamId} />
      )}
      {role === 'Leadership' && <LeadershipExecutiveBrief />}

      {role === 'Manager' && !teamId && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
          <p className="text-sm text-yellow-800">Team assignment required for Manager view</p>
        </div>
      )}
    </>
  );
}
