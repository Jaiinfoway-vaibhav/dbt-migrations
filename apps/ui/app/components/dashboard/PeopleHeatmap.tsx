'use client';

import { useEffect, useState } from 'react';
import { DAILY_BRIEFING_URL } from "@/lib/config/api-urls";

interface Collaborator {
  name: string;
  email: string;
  interactions: number;
  channels: string[];
}

interface Props {
  userId: string;
  days: number;
}

export function PeopleHeatmap({ userId, days }: Props) {
  const [loading, setLoading] = useState(true);
  const [collaborators, setCollaborators] = useState<Collaborator[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchCollaborators() {
      try {
        setLoading(true);
        setError(null);

        const response = await fetch(
          `${DAILY_BRIEFING_URL}/api/graph/collaborators?user_email=${encodeURIComponent(userId)}&days=${days}`
        );

        if (!response.ok) {
          throw new Error('Failed to fetch collaborators');
        }

        const data = await response.json();
        setCollaborators(data.collaborators || []);
      } catch (err) {
        console.error('Error fetching collaborators:', err);
        setError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setLoading(false);
      }
    }

    if (userId) {
      fetchCollaborators();
    }
  }, [userId, days]);

  if (loading) {
    return (
      <div className="bg-white p-6 rounded-lg shadow animate-pulse">
        <div className="h-8 bg-gray-200 rounded w-1/2 mb-4"></div>
        <div className="grid grid-cols-4 gap-2">
          {[...Array(8)].map((_, i) => (
            <div key={i} className="h-20 bg-gray-200 rounded"></div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white p-6 rounded-lg shadow">
        <h2 className="text-xl font-semibold mb-4 text-gray-900">Collaboration Heatmap</h2>
        <div className="text-yellow-600">
          <p>Knowledge graph not yet populated or service unavailable.</p>
          <p className="text-sm mt-2">Run daily briefing generation to populate the graph.</p>
        </div>
      </div>
    );
  }

  const maxInteractions = Math.max(...collaborators.map((c) => c.interactions), 1);

  return (
    <div className="bg-white p-3 sm:p-4 md:p-6 rounded-lg sm:rounded-xl shadow">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 sm:gap-4 mb-3 sm:mb-4">
        <h2 className="text-base sm:text-lg md:text-xl font-semibold text-gray-900">Collaboration Heatmap</h2>
        <span className="text-xs sm:text-sm text-gray-500 whitespace-nowrap">
          {collaborators.length} collaborators
        </span>
      </div>

      {collaborators.length === 0 ? (
        <div className="text-center py-8 sm:py-12 text-gray-500 text-sm sm:text-base">
          <p>No collaboration data available</p>
          <p className="text-xs sm:text-sm mt-2">Generate a daily briefing to see collaboration patterns</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 gap-1.5 sm:gap-2">
            {collaborators.map((collab) => {
              const intensity = collab.interactions / maxInteractions;
              const bgColor = `rgba(59, 130, 246, ${Math.max(intensity, 0.2)})`;
              const textColor = intensity > 0.5 ? 'text-white' : 'text-gray-900';

              return (
                <div
                  key={collab.email}
                  className={`p-2 sm:p-3 rounded-md sm:rounded-lg text-center cursor-pointer hover:scale-105 transition-transform ${textColor}`}
                  style={{ backgroundColor: bgColor }}
                  title={`${collab.name}\n${collab.email}\n${collab.interactions} interactions\nChannels: ${collab.channels.join(', ')}`}
                >
                  <div className="text-xs sm:text-sm font-medium truncate">
                    {collab.name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2)}
                  </div>
                  <div className="text-[10px] sm:text-xs mt-0.5 sm:mt-1 font-semibold">{collab.interactions}</div>
                </div>
              );
            })}
          </div>

          {/* Legend */}
          <div className="mt-3 sm:mt-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-[10px] sm:text-xs text-gray-600">
            <div className="flex items-center gap-1.5 sm:gap-2 flex-wrap">
              <span>Fewer</span>
              <div className="flex gap-0.5 sm:gap-1">
                {[0.2, 0.4, 0.6, 0.8, 1.0].map((intensity) => (
                  <div
                    key={intensity}
                    className="w-4 h-3 sm:w-5 sm:h-4 rounded"
                    style={{ backgroundColor: `rgba(59, 130, 246, ${intensity})` }}
                  ></div>
                ))}
              </div>
              <span>More</span>
            </div>
          </div>

          {/* Top Collaborators List */}
          <div className="mt-4 sm:mt-6">
            <h3 className="text-xs sm:text-sm font-semibold text-gray-700 mb-2">Top Collaborators:</h3>
            <div className="space-y-1.5 sm:space-y-2">
              {collaborators.slice(0, 5).map((collab, index) => (
                <div key={collab.email} className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-1 sm:gap-2 text-xs sm:text-sm">
                  <div className="flex items-center gap-1.5 sm:gap-2 min-w-0">
                    <span className="text-gray-500 shrink-0">{index + 1}.</span>
                    <span className="font-medium text-gray-900 truncate">{collab.name}</span>
                  </div>
                  <div className="flex items-center gap-1.5 sm:gap-2 flex-wrap">
                    <span className="text-gray-600 whitespace-nowrap">{collab.interactions} interactions</span>
                    <div className="flex gap-1 flex-wrap">
                      {collab.channels.map((channel) => (
                        <span
                          key={channel}
                          className="px-1.5 sm:px-2 py-0.5 bg-gray-100 text-gray-600 rounded text-[10px] sm:text-xs"
                        >
                          {channel}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
