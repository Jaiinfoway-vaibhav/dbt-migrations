"use client";

import React from 'react';
import { User, Users, Building2 } from 'lucide-react';

export type UserRole = 'IC' | 'Manager' | 'Leadership';

interface RoleSelectorProps {
  currentRole: UserRole;
  onRoleChange: (role: UserRole) => void;
  teamId?: string;
  onTeamIdChange?: (teamId: string) => void;
}

export default function RoleSelector({ currentRole, onRoleChange, teamId, onTeamIdChange }: RoleSelectorProps) {
  return (
    <div className="bg-white rounded-lg shadow mb-6">
      <div className="p-6 pb-4">
        <h3 className="text-lg font-semibold text-gray-900">Intelligence View</h3>
        <p className="text-sm text-gray-600 mt-1">Select your role to see personalized insights</p>
      </div>
      <div className="p-6 pt-0">
        <div className="flex items-center gap-4">
          <div className="flex-1">
            <label className="text-sm font-medium text-gray-700 mb-2 block">Your Role</label>
            <select
              value={currentRole}
              onChange={(e) => onRoleChange(e.target.value as UserRole)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
            >
              <option value="IC">Individual Contributor</option>
              <option value="Manager">Manager</option>
              <option value="Leadership">Leadership (CTO/CEO)</option>
            </select>
          </div>

          {currentRole === 'Manager' && onTeamIdChange && (
            <div className="flex-1">
              <label className="text-sm font-medium text-gray-700 mb-2 block">Team ID</label>
              <input
                type="text"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="e.g., team_engineering"
                value={teamId || ''}
                onChange={(e) => onTeamIdChange(e.target.value)}
              />
            </div>
          )}
        </div>

        <div className="mt-4 p-3 bg-blue-50 rounded-md">
          <p className="text-sm text-blue-800">
            {currentRole === 'IC' && (
              <span>
                <strong>IC View:</strong> See your prioritized tasks, who's waiting on you, and who you're waiting on.
              </span>
            )}
            {currentRole === 'Manager' && (
              <span>
                <strong>Manager View:</strong> Monitor team capacity, blocked work, and project health.
              </span>
            )}
            {currentRole === 'Leadership' && (
              <span>
                <strong>Leadership View:</strong> Get portfolio overview, cross-project dependencies, and organizational bottlenecks.
              </span>
            )}
          </p>
        </div>
      </div>
    </div>
  );
}
