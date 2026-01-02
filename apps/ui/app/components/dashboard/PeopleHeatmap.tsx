'use client';

import { useEffect, useState } from 'react';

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
          `http://localhost:8008/api/graph/collaborators?user_email=${encodeURIComponent(userId)}&days=${days}`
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
    <div className="bg-white p-6 rounded-lg shadow">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold text-gray-900">Collaboration Heatmap</h2>
        <span className="text-sm text-gray-500">
          {collaborators.length} collaborators
        </span>
      </div>

      {collaborators.length === 0 ? (
        <div className="text-center py-12 text-gray-500">
          <p>No collaboration data available</p>
          <p className="text-sm mt-2">Generate a daily briefing to see collaboration patterns</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 gap-2">
            {collaborators.map((collab) => {
              const intensity = collab.interactions / maxInteractions;
              const bgColor = `rgba(59, 130, 246, ${Math.max(intensity, 0.2)})`;
              const textColor = intensity > 0.5 ? 'text-white' : 'text-gray-900';

              return (
                <div
                  key={collab.email}
                  className={`p-3 rounded-lg text-center cursor-pointer hover:scale-105 transition-transform ${textColor}`}
                  style={{ backgroundColor: bgColor }}
                  title={`${collab.name}\n${collab.email}\n${collab.interactions} interactions\nChannels: ${collab.channels.join(', ')}`}
                >
                  <div className="text-sm font-medium truncate">
                    {collab.name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2)}
                  </div>
                  <div className="text-xs mt-1 font-semibold">{collab.interactions}</div>
                </div>
              );
            })}
          </div>

          {/* Legend */}
          <div className="mt-4 flex items-center justify-between text-xs text-gray-600">
            <div className="flex items-center gap-2">
              <span>Fewer interactions</span>
              <div className="flex gap-1">
                {[0.2, 0.4, 0.6, 0.8, 1.0].map((intensity) => (
                  <div
                    key={intensity}
                    className="w-6 h-4 rounded"
                    style={{ backgroundColor: `rgba(59, 130, 246, ${intensity})` }}
                  ></div>
                ))}
              </div>
              <span>More interactions</span>
            </div>
          </div>

          {/* Top Collaborators List */}
          <div className="mt-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-2">Top Collaborators:</h3>
            <div className="space-y-2">
              {collaborators.slice(0, 5).map((collab, index) => (
                <div key={collab.email} className="flex items-center justify-between text-sm">
                  <div className="flex items-center gap-2">
                    <span className="text-gray-500">{index + 1}.</span>
                    <span className="font-medium text-gray-900">{collab.name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-gray-600">{collab.interactions} interactions</span>
                    <div className="flex gap-1">
                      {collab.channels.map((channel) => (
                        <span
                          key={channel}
                          className="px-2 py-0.5 bg-gray-100 text-gray-600 rounded text-xs"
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
