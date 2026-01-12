'use client';

import { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { AlertTriangle, TrendingUp, TrendingDown, Minus, Users, Clock, Loader2 } from 'lucide-react';
import { GRAPH_SERVICE_URL } from "@/lib/config/api-urls";

/**
 * Manager Daily Brief Component
 *
 * Displays team intelligence for Managers:
 * - Team capacity issues (overloaded people)
 * - Blocked work in team
 * - Project health
 *
 * Answers the key questions:
 * - "Who on my team needs help?"
 * - "What work is blocked?"
 * - "How are our projects doing?"
 */

interface CapacityIssue {
  person_id: string;
  person_name: string;
  person_email: string;
  current_load: number;
  capacity: number;
  overload_hours: number;
  overload_percentage: number;
  task_count: number;
  high_priority_count: number;
}

interface BlockedTask {
  task_id: string;
  task_title: string;
  assignee_name: string;
  assignee_email: string;
  blocked_by_task_title: string;
  blocker_assignee: string;
  days_blocked: number;
  priority: string;
  project_name: string;
}

interface ProjectHealth {
  project_id: string;
  project_name: string;
  health: string;
  status: string;
  completion_percentage: number;
  total_tasks: number;
  completed_tasks: number;
  in_progress_tasks: number;
  blocked_tasks: number;
  overdue_tasks: number;
  team_size: number;
}

interface ManagerBriefData {
  capacity_issues: CapacityIssue[];
  blocked_work: BlockedTask[];
  project_health: ProjectHealth[];
  summary: {
    overloaded_people: number;
    blocked_tasks: number;
    at_risk_projects: number;
    critical_projects: number;
    total_team_capacity_usage: number;
  };
}

interface ManagerDailyBriefProps {
  userId: string;
  teamId: string;
}

export default function ManagerDailyBrief({ userId, teamId }: ManagerDailyBriefProps) {
  const [briefData, setBriefData] = useState<ManagerBriefData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchManagerBrief() {
      try {
        setLoading(true);
        const response = await fetch(
          `${GRAPH_SERVICE_URL}/api/brief/manager`,
          {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({
              user_id: userId,
              team_id: teamId,
            }),
          }
        );

        if (!response.ok) {
          throw new Error(`Failed to fetch manager brief: ${response.statusText}`);
        }

        const data = await response.json();
        setBriefData(data);
      } catch (err) {
        console.error('Error fetching manager brief:', err);
        setError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setLoading(false);
      }
    }

    if (userId && teamId) {
      fetchManagerBrief();
    }
  }, [userId, teamId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        <span className="ml-2 text-muted-foreground">Loading team brief...</span>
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
          <CardDescription>Unable to load team brief. Please try again later.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const healthColors: Record<string, { bg: string; icon: any; text: string }> = {
    healthy: {
      bg: 'bg-green-500',
      icon: TrendingUp,
      text: 'text-green-600',
    },
    at_risk: {
      bg: 'bg-orange-500',
      icon: Minus,
      text: 'text-orange-600',
    },
    critical: {
      bg: 'bg-red-500',
      icon: TrendingDown,
      text: 'text-red-600',
    },
  };

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Overloaded Team Members
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.overloaded_people}</div>
            {briefData.summary.overloaded_people > 0 && (
              <p className="text-xs text-destructive mt-1">Need capacity help</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Blocked Tasks
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.blocked_tasks}</div>
            <p className="text-xs text-muted-foreground mt-1">require intervention</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              At-Risk Projects
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{briefData.summary.at_risk_projects}</div>
            <p className="text-xs text-muted-foreground mt-1">need attention</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Critical Projects
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-destructive">
              {briefData.summary.critical_projects}
            </div>
            <p className="text-xs text-destructive mt-1">urgent action needed</p>
          </CardContent>
        </Card>
      </div>

      {/* Detailed Tabs */}
      <Tabs defaultValue="capacity" className="w-full">
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="capacity">
            Team Capacity ({briefData.capacity_issues.length})
          </TabsTrigger>
          <TabsTrigger value="blockers">
            Blockers ({briefData.blocked_work.length})
          </TabsTrigger>
          <TabsTrigger value="projects">
            Project Health ({briefData.project_health.length})
          </TabsTrigger>
        </TabsList>

        {/* Capacity Tab */}
        <TabsContent value="capacity" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Who on my team needs help?</CardTitle>
              <CardDescription>
                Team members with capacity issues (workload exceeds availability)
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.capacity_issues.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <Users className="h-12 w-12 mx-auto mb-2 text-green-500" />
                  <p>All team members have manageable workloads</p>
                </div>
              ) : (
                briefData.capacity_issues.map((issue) => (
                  <div
                    key={issue.person_id}
                    className="border-l-4 border-l-destructive pl-4 py-3 hover:bg-accent/50 rounded-r transition-colors"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <h4 className="font-semibold">{issue.person_name}</h4>
                          <Badge variant="destructive">
                            {issue.overload_percentage}% overloaded
                          </Badge>
                        </div>

                        <div className="grid grid-cols-2 gap-4 text-sm mt-2">
                          <div>
                            <p className="text-muted-foreground">Current Load</p>
                            <p className="font-semibold">{issue.current_load}h</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Capacity</p>
                            <p className="font-semibold">{issue.capacity}h</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Overload</p>
                            <p className="font-semibold text-destructive">
                              +{issue.overload_hours}h
                            </p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">Tasks</p>
                            <p className="font-semibold">
                              {issue.task_count} total ({issue.high_priority_count} high priority)
                            </p>
                          </div>
                        </div>

                        <div className="mt-3 bg-muted p-2 rounded">
                          <p className="text-xs font-medium text-muted-foreground">
                            💡 Recommendation: Redistribute {Math.ceil(issue.overload_hours / 8)} days
                            of work or extend deadlines
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Blockers Tab */}
        <TabsContent value="blockers" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>What work is blocked?</CardTitle>
              <CardDescription>
                Tasks that can't proceed due to dependencies
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.blocked_work.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <Clock className="h-12 w-12 mx-auto mb-2 text-green-500" />
                  <p>No blocked work in the team</p>
                </div>
              ) : (
                briefData.blocked_work.map((task) => (
                  <div
                    key={task.task_id}
                    className="border-l-4 border-l-orange-500 pl-4 py-3 hover:bg-accent/50 rounded-r transition-colors"
                  >
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex-1">
                        <h4 className="font-semibold">{task.task_title}</h4>
                        <p className="text-sm text-muted-foreground">
                          Assigned to: {task.assignee_name}
                        </p>
                      </div>
                      <Badge variant="outline" className="bg-orange-500 text-white">
                        {task.priority}
                      </Badge>
                    </div>

                    <div className="bg-muted p-3 rounded mt-2">
                      <p className="text-sm font-medium mb-1">
                        <AlertTriangle className="h-4 w-4 inline mr-1 text-orange-500" />
                        Blocked by: {task.blocked_by_task_title}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Owner: {task.blocker_assignee} • Blocked for {task.days_blocked} day
                        {task.days_blocked !== 1 ? 's' : ''}
                      </p>
                    </div>

                    <p className="text-xs text-muted-foreground mt-2">
                      Project: {task.project_name}
                    </p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Projects Tab */}
        <TabsContent value="projects" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>How are our projects doing?</CardTitle>
              <CardDescription>Project health and progress overview</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.project_health.length === 0 ? (
                <p className="text-center py-8 text-muted-foreground">
                  No projects assigned to this team
                </p>
              ) : (
                briefData.project_health.map((project) => {
                  const healthConfig = healthColors[project.health] || healthColors.healthy;
                  const HealthIcon = healthConfig.icon;

                  return (
                    <div
                      key={project.project_id}
                      className={`border-l-4 ${healthConfig.bg} pl-4 py-3 hover:bg-accent/50 rounded-r transition-colors`}
                    >
                      <div className="flex items-start justify-between mb-3">
                        <div>
                          <div className="flex items-center gap-2 mb-1">
                            <h4 className="font-semibold">{project.project_name}</h4>
                            <Badge variant="outline" className={`${healthConfig.bg} text-white`}>
                              <HealthIcon className="h-3 w-3 mr-1" />
                              {project.health}
                            </Badge>
                            <Badge variant="secondary">{project.status}</Badge>
                          </div>
                          <p className="text-sm text-muted-foreground">
                            {project.team_size} team member{project.team_size !== 1 ? 's' : ''}
                          </p>
                        </div>

                        <div className="text-right">
                          <div className="text-2xl font-bold">{project.completion_percentage}%</div>
                          <p className="text-xs text-muted-foreground">complete</p>
                        </div>
                      </div>

                      <div className="grid grid-cols-4 gap-3 text-sm">
                        <div>
                          <p className="text-muted-foreground text-xs">Total</p>
                          <p className="font-semibold">{project.total_tasks}</p>
                        </div>
                        <div>
                          <p className="text-muted-foreground text-xs">Done</p>
                          <p className="font-semibold text-green-600">{project.completed_tasks}</p>
                        </div>
                        <div>
                          <p className="text-muted-foreground text-xs">In Progress</p>
                          <p className="font-semibold text-blue-600">{project.in_progress_tasks}</p>
                        </div>
                        <div>
                          <p className="text-muted-foreground text-xs">Blocked</p>
                          <p className="font-semibold text-red-600">{project.blocked_tasks}</p>
                        </div>
                      </div>

                      {project.overdue_tasks > 0 && (
                        <div className="mt-3 bg-destructive/10 p-2 rounded flex items-center gap-2">
                          <AlertTriangle className="h-4 w-4 text-destructive" />
                          <p className="text-sm text-destructive font-medium">
                            {project.overdue_tasks} overdue task{project.overdue_tasks !== 1 ? 's' : ''}
                          </p>
                        </div>
                      )}

                      {/* Progress bar */}
                      <div className="mt-3">
                        <div className="h-2 w-full bg-muted rounded-full overflow-hidden">
                          <div
                            className={`h-full ${healthConfig.bg} transition-all duration-500`}
                            style={{ width: `${project.completion_percentage}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
