'use client';

import { useEffect, useState } from 'react';
import { format, parseISO, isValid } from 'date-fns';
import { DAILY_BRIEFING_URL } from "@/lib/config/api-urls";

interface Task {
  activity_id: string;
  data: {
    id: string;
    title: string;
    status: string;
    priority: string;
    assignee: {
      name: string;
      email: string;
    };
    due_date?: string;
    project?: string;
  };
  source: string;
  timestamp: string;
}

interface Props {
  userId: string;
  hours: number;
}

export function TaskBoard({ userId, hours }: Props) {
  const [loading, setLoading] = useState(true);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchTasks() {
      try {
        setLoading(true);
        setError(null);

        const response = await fetch(
          `${DAILY_BRIEFING_URL}/api/activities?user_id=${encodeURIComponent(userId)}&hours=${hours}&activity_type=task`
        );

        if (!response.ok) {
          throw new Error('Failed to fetch tasks');
        }

        const data = await response.json();
        setTasks(data.activities || []);
      } catch (err) {
        console.error('Error fetching tasks:', err);
        setError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setLoading(false);
      }
    }

    if (userId) {
      fetchTasks();
    }
  }, [userId, hours]);

  if (loading) {
    return (
      <div className="bg-white p-6 rounded-lg shadow animate-pulse">
        <div className="h-8 bg-gray-200 rounded w-1/4 mb-4"></div>
        <div className="grid grid-cols-3 gap-4">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="space-y-2">
              <div className="h-6 bg-gray-200 rounded"></div>
              <div className="h-24 bg-gray-200 rounded"></div>
              <div className="h-24 bg-gray-200 rounded"></div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white p-6 rounded-lg shadow">
        <h2 className="text-xl font-semibold mb-4 text-gray-900">Task Board</h2>
        <div className="text-red-600">Error: {error}</div>
      </div>
    );
  }

  // Group tasks by status
  const statuses = [
    { key: 'to_do', label: 'To Do', color: 'bg-gray-100' },
    { key: 'in_progress', label: 'In Progress', color: 'bg-blue-50' },
    { key: 'done', label: 'Done', color: 'bg-green-50' },
  ];

  const tasksByStatus = statuses.reduce((acc, status) => {
    acc[status.key] = tasks.filter((t) => {
      const taskStatus = t.data.status?.toLowerCase().replace(/\s+/g, '_');
      return taskStatus === status.key || (status.key === 'to_do' && !taskStatus);
    });
    return acc;
  }, {} as Record<string, Task[]>);

  const getPriorityColor = (priority: string) => {
    switch (priority?.toLowerCase()) {
      case 'urgent':
      case 'high':
        return 'text-red-600 bg-red-50';
      case 'medium':
        return 'text-yellow-600 bg-yellow-50';
      case 'low':
        return 'text-green-600 bg-green-50';
      default:
        return 'text-gray-600 bg-gray-50';
    }
  };

  return (
    <div className="bg-white p-3 sm:p-4 md:p-6 rounded-lg sm:rounded-xl shadow">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 sm:gap-4 mb-3 sm:mb-4 md:mb-6">
        <h2 className="text-base sm:text-lg md:text-xl font-semibold text-gray-900">Task Board</h2>
        <span className="text-xs sm:text-sm text-gray-500 whitespace-nowrap">
          {tasks.length} total tasks
        </span>
      </div>

      {tasks.length === 0 ? (
        <div className="text-center py-8 sm:py-12 text-gray-500 text-sm sm:text-base">
          No tasks found for this period
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 sm:gap-4">
          {statuses.map((status) => (
            <div key={status.key} className={`${status.color} p-2.5 sm:p-3 md:p-4 rounded-lg`}>
              <h3 className="font-semibold mb-2 sm:mb-3 text-gray-900 flex items-center justify-between text-sm sm:text-base">
                <span>{status.label}</span>
                <span className="text-xs sm:text-sm font-normal text-gray-600">
                  {tasksByStatus[status.key].length}
                </span>
              </h3>

              <div className="space-y-2 sm:space-y-3 max-h-64 sm:max-h-80 md:max-h-96 overflow-y-auto">
                {tasksByStatus[status.key].map((task) => (
                  <div
                    key={task.activity_id}
                    className="bg-white p-2 sm:p-3 rounded-lg shadow-sm border border-gray-200 hover:shadow-md transition-shadow"
                  >
                    {/* Task Title */}
                    <div className="font-medium text-xs sm:text-sm text-gray-900 mb-1.5 sm:mb-2 line-clamp-2">
                      {task.data.title}
                    </div>

                    {/* Priority Badge */}
                    <div className="flex items-center gap-1.5 sm:gap-2 mb-1.5 sm:mb-2 flex-wrap">
                      <span
                        className={`text-[10px] sm:text-xs px-1.5 sm:px-2 py-0.5 sm:py-1 rounded-full font-medium ${getPriorityColor(task.data.priority)}`}
                      >
                        {task.data.priority || 'Normal'}
                      </span>

                      {/* Source Badge */}
                      <span className="text-[10px] sm:text-xs px-1.5 sm:px-2 py-0.5 sm:py-1 rounded-full bg-purple-50 text-purple-600 font-medium">
                        {task.source}
                      </span>
                    </div>

                    {/* Assignee */}
                    {task.data.assignee && (
                      <div className="text-[10px] sm:text-xs text-gray-600 mb-1 truncate">
                        Assignee: {task.data.assignee.name}
                      </div>
                    )}

                    {/* Due Date */}
                    {task.data.due_date && (
                      <div className="text-xs text-gray-600 mb-1">
                        Due: {(() => {
                          try {
                            const dueDate = parseISO(task.data.due_date);
                            return isValid(dueDate) ? format(dueDate, 'MMM d, yyyy') : 'Invalid date';
                          } catch {
                            return 'Invalid date';
                          }
                        })()}
                      </div>
                    )}

                    {/* Project */}
                    {task.data.project && (
                      <div className="text-[10px] sm:text-xs text-gray-500 mt-1.5 sm:mt-2 truncate">
                        📁 {task.data.project}
                      </div>
                    )}
                  </div>
                ))}

                {tasksByStatus[status.key].length === 0 && (
                  <div className="text-center py-6 text-gray-400 text-sm">
                    No tasks
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
