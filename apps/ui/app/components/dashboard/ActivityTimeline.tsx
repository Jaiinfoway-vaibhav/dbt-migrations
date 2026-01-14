'use client';

import { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { format, parseISO, isValid } from 'date-fns';
import { DAILY_BRIEFING_URL } from "@/lib/config/api-urls";

interface Activity {
  activity_type: string;
  timestamp: string;
  source: string;
  summary: string;
}

interface Props {
  userId: string;
  days: number;
}

export function ActivityTimeline({ userId, days }: Props) {
  const [loading, setLoading] = useState(true);
  const [chartData, setChartData] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchActivities() {
      try {
        setLoading(true);
        setError(null);

        const response = await fetch(
          `${DAILY_BRIEFING_URL}/api/activities?user_id=${encodeURIComponent(userId)}&hours=${days * 24}`
        );

        if (!response.ok) {
          throw new Error('Failed to fetch activities');
        }

        const data = await response.json();
        const activities: Activity[] = data.activities || [];

        // Group activities by date and type
        const grouped: Record<string, any> = {};

        activities.forEach((activity) => {
          try {
            // Safely handle timestamp - it might be null, undefined, or invalid
            if (!activity || !activity.timestamp) {
              console.warn('Activity missing timestamp:', activity);
              return;
            }

            const parsedDate = parseISO(activity.timestamp);
            if (!isValid(parsedDate)) {
              console.warn('Invalid timestamp:', activity.timestamp);
              return;
            }

            const dateKey = format(parsedDate, 'MMM d, yyyy');

            if (!grouped[dateKey]) {
              grouped[dateKey] = {
                date: dateKey,
                timestamp: parsedDate.getTime(), // For sorting
                email: 0,
                message: 0,
                task: 0,
                meeting: 0,
                document: 0,
              };
            }

            const type = activity.activity_type;
            if (type in grouped[dateKey]) {
              grouped[dateKey][type]++;
            }
          } catch (err) {
            console.warn('Error parsing activity:', activity, err);
          }
        });

        // Convert to array and sort by timestamp
        const chartArray = Object.values(grouped).sort((a: any, b: any) =>
          a.timestamp - b.timestamp
        );

        setChartData(chartArray);
      } catch (err) {
        console.error('Error fetching activities:', err);
        setError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setLoading(false);
      }
    }

    if (userId) {
      fetchActivities();
    }
  }, [userId, days]);

  if (loading) {
    return (
      <div className="bg-white p-6 rounded-lg shadow animate-pulse">
        <div className="h-8 bg-gray-200 rounded w-1/4 mb-4"></div>
        <div className="h-64 bg-gray-200 rounded"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white p-6 rounded-lg shadow">
        <h2 className="text-xl font-semibold mb-4 text-gray-900">Activity Timeline</h2>
        <div className="text-red-600">Error: {error}</div>
      </div>
    );
  }

  return (
    <div className="bg-white p-3 sm:p-4 md:p-6 rounded-lg sm:rounded-xl shadow">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 sm:gap-4 mb-3 sm:mb-4">
        <h2 className="text-base sm:text-lg md:text-xl font-semibold text-gray-900">Activity Timeline</h2>
        <span className="text-xs sm:text-sm text-gray-500 whitespace-nowrap">
          Last {days} days • {chartData.length} data points
        </span>
      </div>

      {chartData.length === 0 ? (
        <div className="text-center py-8 sm:py-12 text-gray-500 text-sm sm:text-base">
          No activity data available for this period
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={250} className="sm:h-[300px]">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis
              dataKey="date"
              stroke="#6b7280"
              style={{ fontSize: '12px' }}
            />
            <YAxis
              stroke="#6b7280"
              style={{ fontSize: '12px' }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#fff',
                border: '1px solid #e5e7eb',
                borderRadius: '8px',
              }}
            />
            <Legend
              wrapperStyle={{ fontSize: '14px' }}
            />
            <Line
              type="monotone"
              dataKey="email"
              stroke="#3b82f6"
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
              name="Emails"
            />
            <Line
              type="monotone"
              dataKey="message"
              stroke="#10b981"
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
              name="Messages"
            />
            <Line
              type="monotone"
              dataKey="task"
              stroke="#f59e0b"
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
              name="Tasks"
            />
            <Line
              type="monotone"
              dataKey="meeting"
              stroke="#ef4444"
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
              name="Meetings"
            />
            <Line
              type="monotone"
              dataKey="document"
              stroke="#8b5cf6"
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
              name="Documents"
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
