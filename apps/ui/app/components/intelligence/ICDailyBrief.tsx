'use client';

import { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { AlertCircle, CheckCircle2, Clock, Users, ArrowRight, Loader2 } from 'lucide-react';

/**
 * IC Daily Brief Component
 *
 * Displays personalized intelligence for Individual Contributors:
 * - Prioritized task list with reasoning
 * - Who is waiting on me
 * - Who I'm waiting on
 * - My collaboration network
 *
 * Answers the key questions:
 * - "What should I work on RIGHT NOW?"
 * - "Who needs me to unblock them?"
 * - "What am I blocked by?"
 */

interface Task {
  task_id: string;
  title: string;
  status: string;
  priority: string;
  due_date: string | null;
  priority_score: number;
  blocking_count: number;
  reason: string;
  is_overdue: boolean;
  days_overdue: number | null;
}

interface Person {
  person_id: string;
  name: string;
  email: string;
  task_title?: string;
  task_id?: string;
  reason?: string;
}

interface Collaborator {
  person_id: string;
  name: string;
  email: string;
  frequency: number;
  last_interaction: string;
  shared_projects: string[];
}

interface ICBriefData {
  priorities: Task[];
  dependencies: {
    waiting_on_me: Person[];
    waiting_on_others: Person[];
  };
  collaborators: Collaborator[];
  summary: {
    total_tasks: number;
    overdue_tasks: number;
    blocking_others: number;
    blocked_by_others: number;
    active_collaborators: number;
  };
}

interface ICDailyBriefProps {
  userId: string;
}

export default function ICDailyBrief({ userId }: ICDailyBriefProps) {
  const [briefData, setBriefData] = useState<ICBriefData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchICBrief() {
      try {
        setLoading(true);
        const response = await fetch(`http://localhost:8020/api/brief/ic`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            user_id: userId,
          }),
        });

        if (!response.ok) {
          throw new Error(`Failed to fetch IC brief: ${response.statusText}`);
        }

        const data = await response.json();
        setBriefData(data);
      } catch (err) {
        console.error('Error fetching IC brief:', err);
        setError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setLoading(false);
      }
    }

    if (userId) {
      fetchICBrief();
    }
  }, [userId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        <span className="ml-2 text-muted-foreground">Loading your daily brief...</span>
      </div>
    );
  }

  if (error) {
    return (
      <Card className="border-destructive">
        <CardHeader>
          <CardTitle className="text-destructive">Error Loading Brief</CardTitle>
          <CardDescription>{error}</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  if (!briefData) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Data Available</CardTitle>
          <CardDescription>Unable to load your daily brief. Please try again later.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const priorityColors: Record<string, string> = {
    urgent: 'bg-red-500',
    high: 'bg-orange-500',
    normal: 'bg-blue-500',
    low: 'bg-gray-500',
  };

  const statusColors: Record<string, string> = {
    todo: 'bg-gray-500',
    in_progress: 'bg-blue-500',
    blocked: 'bg-red-500',
    in_review: 'bg-purple-500',
    done: 'bg-green-500',
  };

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              My Tasks
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.total_tasks}</div>
            {briefData.summary.overdue_tasks > 0 && (
              <p className="text-xs text-destructive mt-1">
                {briefData.summary.overdue_tasks} overdue
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Waiting on Me
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.blocking_others}</div>
            <p className="text-xs text-muted-foreground mt-1">people need unblocking</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              I'm Waiting On
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.blocked_by_others}</div>
            <p className="text-xs text-muted-foreground mt-1">dependencies blocking me</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Active Collaborators
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.active_collaborators}</div>
            <p className="text-xs text-muted-foreground mt-1">people I work with</p>
          </CardContent>
        </Card>
      </div>

      {/* Detailed Tabs */}
      <Tabs defaultValue="priorities" className="w-full">
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="priorities">
            My Priorities ({briefData.priorities.length})
          </TabsTrigger>
          <TabsTrigger value="dependencies">
            Dependencies ({briefData.dependencies.waiting_on_me.length + briefData.dependencies.waiting_on_others.length})
          </TabsTrigger>
          <TabsTrigger value="network">
            Network ({briefData.collaborators.length})
          </TabsTrigger>
        </TabsList>

        {/* Priorities Tab */}
        <TabsContent value="priorities" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>What should I work on RIGHT NOW?</CardTitle>
              <CardDescription>
                Tasks prioritized by impact: blocking others, overdue, and priority
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.priorities.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <CheckCircle2 className="h-12 w-12 mx-auto mb-2 text-green-500" />
                  <p>All clear! No urgent tasks right now.</p>
                </div>
              ) : (
                briefData.priorities.map((task, index) => (
                  <div
                    key={task.task_id}
                    className="border-l-4 border-l-primary pl-4 py-3 hover:bg-accent/50 rounded-r transition-colors"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <span className="font-mono text-sm text-muted-foreground">
                            #{index + 1}
                          </span>
                          <h4 className="font-semibold">{task.title}</h4>
                        </div>

                        <div className="flex flex-wrap gap-2 mb-2">
                          <Badge variant="outline" className={priorityColors[task.priority] || 'bg-gray-500'}>
                            {task.priority}
                          </Badge>
                          <Badge variant="outline" className={statusColors[task.status] || 'bg-gray-500'}>
                            {task.status}
                          </Badge>
                          {task.blocking_count > 0 && (
                            <Badge variant="destructive">
                              <AlertCircle className="h-3 w-3 mr-1" />
                              Blocking {task.blocking_count} task{task.blocking_count > 1 ? 's' : ''}
                            </Badge>
                          )}
                          {task.is_overdue && (
                            <Badge variant="destructive">
                              <Clock className="h-3 w-3 mr-1" />
                              Overdue {task.days_overdue} day{task.days_overdue !== 1 ? 's' : ''}
                            </Badge>
                          )}
                        </div>

                        <p className="text-sm text-muted-foreground italic">{task.reason}</p>

                        {task.due_date && (
                          <p className="text-xs text-muted-foreground mt-1">
                            Due: {new Date(task.due_date).toLocaleDateString()}
                          </p>
                        )}
                      </div>

                      <div className="text-right">
                        <div className="text-sm font-mono font-bold text-primary">
                          Score: {Math.round(task.priority_score)}
                        </div>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Dependencies Tab */}
        <TabsContent value="dependencies" className="space-y-4">
          {/* Waiting on Me */}
          <Card>
            <CardHeader>
              <CardTitle>Who is waiting on me?</CardTitle>
              <CardDescription>
                People blocked by tasks I'm working on
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {briefData.dependencies.waiting_on_me.length === 0 ? (
                <p className="text-center py-4 text-muted-foreground">
                  Nobody is currently waiting on you
                </p>
              ) : (
                briefData.dependencies.waiting_on_me.map((person) => (
                  <div
                    key={`waiting-${person.person_id}-${person.task_id}`}
                    className="flex items-center justify-between p-3 border rounded-lg hover:bg-accent/50 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center">
                        <Users className="h-5 w-5 text-primary" />
                      </div>
                      <div>
                        <p className="font-medium">{person.name}</p>
                        <p className="text-sm text-muted-foreground">{person.task_title}</p>
                      </div>
                    </div>
                    <ArrowRight className="h-5 w-5 text-muted-foreground" />
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Waiting on Others */}
          <Card>
            <CardHeader>
              <CardTitle>Who am I waiting on?</CardTitle>
              <CardDescription>
                People I'm dependent on to unblock my work
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {briefData.dependencies.waiting_on_others.length === 0 ? (
                <p className="text-center py-4 text-muted-foreground">
                  You're not waiting on anyone
                </p>
              ) : (
                briefData.dependencies.waiting_on_others.map((person) => (
                  <div
                    key={`blocking-${person.person_id}-${person.task_id}`}
                    className="flex items-center justify-between p-3 border rounded-lg hover:bg-accent/50 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="h-10 w-10 rounded-full bg-orange-500/10 flex items-center justify-center">
                        <AlertCircle className="h-5 w-5 text-orange-500" />
                      </div>
                      <div>
                        <p className="font-medium">{person.name}</p>
                        <p className="text-sm text-muted-foreground">{person.task_title}</p>
                        {person.reason && (
                          <p className="text-xs text-muted-foreground italic mt-1">{person.reason}</p>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Network Tab */}
        <TabsContent value="network" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>My Collaboration Network</CardTitle>
              <CardDescription>
                People I'm actively working with
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {briefData.collaborators.length === 0 ? (
                <p className="text-center py-8 text-muted-foreground">
                  No recent collaborations found
                </p>
              ) : (
                briefData.collaborators.map((collab) => (
                  <div
                    key={collab.person_id}
                    className="p-4 border rounded-lg hover:bg-accent/50 transition-colors"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div>
                        <p className="font-medium">{collab.name}</p>
                        <p className="text-sm text-muted-foreground">{collab.email}</p>
                      </div>
                      <Badge variant="secondary">
                        {collab.frequency} interaction{collab.frequency > 1 ? 's' : ''}
                      </Badge>
                    </div>

                    {collab.shared_projects && collab.shared_projects.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-2">
                        {collab.shared_projects.map((project) => (
                          <Badge key={project} variant="outline" className="text-xs">
                            {project}
                          </Badge>
                        ))}
                      </div>
                    )}

                    <p className="text-xs text-muted-foreground mt-2">
                      Last interaction: {new Date(collab.last_interaction).toLocaleDateString()}
                    </p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
