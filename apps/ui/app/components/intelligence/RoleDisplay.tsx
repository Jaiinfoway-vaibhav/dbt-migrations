"use client";

import React from 'react';
import { User, Users, Building2, Shield, CheckCircle } from 'lucide-react';
import { UserRole } from './RoleSelector';

interface RoleDisplayProps {
  currentRole: UserRole;
  teamId?: string;
  source?: 'clerk' | 'manual';
}

/**
 * Read-only role display component
 * Shows the user's role as determined by Clerk RBAC
 */
export default function RoleDisplay({ currentRole, teamId, source = 'clerk' }: RoleDisplayProps) {
  const getRoleIcon = () => {
    switch (currentRole) {
      case 'IC':
        return <User className="h-5 w-5 text-blue-600" />;
      case 'Manager':
        return <Users className="h-5 w-5 text-purple-600" />;
      case 'Leadership':
        return <Building2 className="h-5 w-5 text-green-600" />;
    }
  };

  const getRoleLabel = () => {
    switch (currentRole) {
      case 'IC':
        return 'Individual Contributor';
      case 'Manager':
        return 'Team Manager';
      case 'Leadership':
        return 'Executive Leadership (CTO/CEO)';
    }
  };

  const getRoleDescription = () => {
    switch (currentRole) {
      case 'IC':
        return 'See your prioritized tasks, who\'s waiting on you, and who you\'re waiting on.';
      case 'Manager':
        return 'Monitor team capacity, blocked work, and project health.';
      case 'Leadership':
        return 'Get portfolio overview, cross-project dependencies, and organizational bottlenecks.';
    }
  };

  return (
    <div className="bg-white rounded-lg shadow mb-6">
      <div className="p-6">
        <div className="flex items-start justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-50 rounded-lg">
              {getRoleIcon()}
            </div>
            <div>
              <h3 className="text-lg font-semibold text-gray-900">Your Intelligence View</h3>
              <p className="text-sm text-gray-600">Role-based personalized insights</p>
            </div>
          </div>

          {source === 'clerk' && (
            <div className="flex items-center gap-2 px-3 py-1 bg-green-50 border border-green-200 rounded-full">
              <Shield className="h-4 w-4 text-green-600" />
              <span className="text-xs font-medium text-green-700">Managed by Clerk</span>
            </div>
          )}
        </div>

        <div className="bg-gradient-to-r from-blue-50 to-purple-50 rounded-lg p-4 border border-blue-100">
          <div className="flex items-start gap-3">
            <div className="mt-0.5">
              {getRoleIcon()}
            </div>
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-1">
                <h4 className="font-medium text-gray-900">{getRoleLabel()}</h4>
                <CheckCircle className="h-4 w-4 text-green-600" />
              </div>
              <p className="text-sm text-gray-700 mb-3">
                {getRoleDescription()}
              </p>

              {currentRole === 'Manager' && teamId && (
                <div className="flex items-center gap-2 mt-2 pt-2 border-t border-blue-200">
                  <Users className="h-4 w-4 text-blue-600" />
                  <span className="text-sm font-medium text-gray-700">
                    Team: <span className="text-blue-600">{teamId}</span>
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>

        {source === 'clerk' && (
          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <p className="text-xs text-blue-800">
              <strong>🔒 Role automatically assigned:</strong> Your role and permissions are managed through Clerk authentication.
              Contact your administrator to change your role or team assignment.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
