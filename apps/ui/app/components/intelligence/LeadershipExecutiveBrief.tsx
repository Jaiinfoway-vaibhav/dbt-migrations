'use client';

import { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import {
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  Minus,
  Target,
  GitBranch,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import { GRAPH_SERVICE_URL } from '@/lib/config/api-urls';

/**
 * Leadership Executive Brief Component
 *
 * Displays organizational intelligence for Leadership (CTO/CEO):
 * - Portfolio overview (all projects)
 * - Cross-project dependencies
 * - Organizational bottlenecks
 *
 * Answers the key questions:
 * - "What projects are off track?"
 * - "Where are the cross-project dependencies?"
 * - "Who are the organizational bottlenecks?"
 */

interface Project {
  project_id: string;
  project_name: string;
  health: string;
  status: string;
  strategic_priority: string;
  completion_percentage: number;
  deadline: string | null;
  owner_name: string;
  team_size: number;
  total_tasks: number;
  completed_tasks: number;
  blocked_tasks: number;
  overdue_tasks: number;
  is_behind_schedule: boolean;
}

interface Dependency {
  source_project: string;
  target_project: string;
  dependency_type: string;
  is_critical: boolean;
  risk_level: string;
  description: string;
  source_owner: string;
  target_owner: string;
}

interface Bottleneck {
  person_id: string;
  person_name: string;
  person_email: string;
  role: string;
  dependency_count: number;
  people_depending: number;
  overload_factor: number;
  current_load: number;
  capacity: number;
  critical_path_tasks: number;
  projects: string[];
}

interface LeadershipBriefData {
  portfolio: Project[];
  cross_project_dependencies: Dependency[];
  bottlenecks: Bottleneck[];
  summary: {
    total_projects: number;
    healthy_projects: number;
    at_risk_projects: number;
    critical_projects: number;
    high_risk_dependencies: number;
    active_bottlenecks: number;
    overall_portfolio_health: string;
  };
}

export default function LeadershipExecutiveBrief() {
  const [briefData, setBriefData] = useState<LeadershipBriefData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchLeadershipBrief() {
      try {
        setLoading(true);
        const response = await fetch(`${GRAPH_SERVICE_URL}/api/brief/leadership`, {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
          },
        });

        if (!response.ok) {
          throw new Error(`Failed to fetch leadership brief: ${response.statusText}`);
        }

        const data = await response.json();
        setBriefData(data);
      } catch (err) {
        console.error('Error fetching leadership brief:', err);
        setError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setLoading(false);
      }
    }

    fetchLeadershipBrief();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        <span className="ml-2 text-muted-foreground">Loading executive brief...</span>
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
          <CardDescription>Unable to load executive brief. Please try again later.</CardDescription>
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

  const priorityColors: Record<string, string> = {
    critical: 'bg-red-500',
    high: 'bg-orange-500',
    medium: 'bg-blue-500',
    low: 'bg-gray-500',
  };

  const overallHealthConfig = healthColors[briefData.summary.overall_portfolio_health] || healthColors.healthy;
  const OverallHealthIcon = overallHealthConfig.icon;

  return (
    <div className="space-y-6">
      {/* Executive Summary */}
      <Card className={`border-l-4 ${overallHealthConfig.bg}`}>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <OverallHealthIcon className={`h-6 w-6 ${overallHealthConfig.text}`} />
            Portfolio Health: {briefData.summary.overall_portfolio_health}
          </CardTitle>
          <CardDescription>Organization-wide project and resource overview</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
            <div>
              <p className="text-sm text-muted-foreground">Total Projects</p>
              <p className="text-2xl font-bold">{briefData.summary.total_projects}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Healthy</p>
              <p className="text-2xl font-bold text-green-600">
                {briefData.summary.healthy_projects}
              </p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">At Risk</p>
              <p className="text-2xl font-bold text-orange-600">
                {briefData.summary.at_risk_projects}
              </p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Critical</p>
              <p className="text-2xl font-bold text-red-600">
                {briefData.summary.critical_projects}
              </p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Dependencies</p>
              <p className="text-2xl font-bold">{briefData.summary.high_risk_dependencies}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Bottlenecks</p>
              <p className="text-2xl font-bold">{briefData.summary.active_bottlenecks}</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Detailed Tabs */}
      <Tabs defaultValue="portfolio" className="w-full">
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="portfolio">
            Portfolio ({briefData.portfolio.length})
          </TabsTrigger>
          <TabsTrigger value="dependencies">
            Dependencies ({briefData.cross_project_dependencies.length})
          </TabsTrigger>
          <TabsTrigger value="bottlenecks">
            Bottlenecks ({briefData.bottlenecks.length})
          </TabsTrigger>
        </TabsList>

        {/* Portfolio Tab */}
        <TabsContent value="portfolio" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>What projects are off track?</CardTitle>
              <CardDescription>Complete portfolio overview with health indicators</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.portfolio.length === 0 ? (
                <p className="text-center py-8 text-muted-foreground">No projects in portfolio</p>
              ) : (
                briefData.portfolio
                  .sort((a, b) => {
                    const healthOrder = { critical: 0, at_risk: 1, healthy: 2 };
                    return (
                      (healthOrder[a.health as keyof typeof healthOrder] || 3) -
                      (healthOrder[b.health as keyof typeof healthOrder] || 3)
                    );
                  })
                  .map((project) => {
                    const healthConfig = healthColors[project.health] || healthColors.healthy;
                    const HealthIcon = healthConfig.icon;

                    return (
                      <div
                        key={project.project_id}
                        className={`border-l-4 ${healthConfig.bg} pl-4 py-4 hover:bg-accent/50 rounded-r transition-colors`}
                      >
                        <div className="flex items-start justify-between mb-3">
                          <div className="flex-1">
                            <div className="flex items-center gap-2 mb-2">
                              <h4 className="font-semibold text-lg">{project.project_name}</h4>
                              <Badge variant="outline" className={`${healthConfig.bg} text-white`}>
                                <HealthIcon className="h-3 w-3 mr-1" />
                                {project.health}
                              </Badge>
                              <Badge
                                variant="outline"
                                className={`${priorityColors[project.strategic_priority]} text-white`}
                              >
                                <Target className="h-3 w-3 mr-1" />
                                {project.strategic_priority}
                              </Badge>
                              <Badge variant="secondary">{project.status}</Badge>
                            </div>

                            <p className="text-sm text-muted-foreground">
                              Owner: {project.owner_name} • Team: {project.team_size} people
                            </p>
                          </div>

                          <div className="text-right">
                            <div className="text-3xl font-bold">{project.completion_percentage}%</div>
                            <p className="text-xs text-muted-foreground">complete</p>
                          </div>
                        </div>

                        <div className="grid grid-cols-4 gap-4 text-sm mb-3">
                          <div>
                            <p className="text-muted-foreground text-xs">Total Tasks</p>
                            <p className="font-semibold">{project.total_tasks}</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground text-xs">Completed</p>
                            <p className="font-semibold text-green-600">{project.completed_tasks}</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground text-xs">Blocked</p>
                            <p className="font-semibold text-red-600">{project.blocked_tasks}</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground text-xs">Overdue</p>
                            <p className="font-semibold text-orange-600">{project.overdue_tasks}</p>
                          </div>
                        </div>

                        {/* Issues */}
                        {(project.is_behind_schedule || project.blocked_tasks > 0 || project.overdue_tasks > 0) && (
                          <div className="space-y-2">
                            {project.is_behind_schedule && (
                              <div className="bg-orange-500/10 p-2 rounded flex items-center gap-2">
                                <AlertTriangle className="h-4 w-4 text-orange-500" />
                                <p className="text-sm text-orange-600 font-medium">Behind schedule</p>
                              </div>
                            )}
                            {project.blocked_tasks > 0 && (
                              <div className="bg-red-500/10 p-2 rounded flex items-center gap-2">
                                <AlertCircle className="h-4 w-4 text-red-500" />
                                <p className="text-sm text-red-600 font-medium">
                                  {project.blocked_tasks} blocked task{project.blocked_tasks !== 1 ? 's' : ''}
                                </p>
                              </div>
                            )}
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

                        {project.deadline && (
                          <p className="text-xs text-muted-foreground mt-2">
                            Deadline: {new Date(project.deadline).toLocaleDateString()}
                          </p>
                        )}
                      </div>
                    );
                  })
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Dependencies Tab */}
        <TabsContent value="dependencies" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Where are the cross-project dependencies?</CardTitle>
              <CardDescription>
                Inter-project dependencies that could create cascading delays
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.cross_project_dependencies.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <GitBranch className="h-12 w-12 mx-auto mb-2 text-green-500" />
                  <p>No cross-project dependencies detected</p>
                </div>
              ) : (
                briefData.cross_project_dependencies.map((dep, index) => (
                  <div
                    key={`dep-${index}`}
                    className={`border-l-4 ${
                      dep.is_critical ? 'border-l-red-500' : 'border-l-orange-500'
                    } pl-4 py-3 hover:bg-accent/50 rounded-r transition-colors`}
                  >
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <GitBranch className="h-4 w-4 text-muted-foreground" />
                          <h4 className="font-semibold">
                            {dep.source_project} → {dep.target_project}
                          </h4>
                          {dep.is_critical && (
                            <Badge variant="destructive">Critical</Badge>
                          )}
                          <Badge variant="outline" className={dep.risk_level === 'high' ? 'bg-red-500 text-white' : ''}>
                            {dep.risk_level} risk
                          </Badge>
                        </div>

                        <p className="text-sm text-muted-foreground mb-2">{dep.description}</p>

                        <div className="grid grid-cols-2 gap-4 text-sm bg-muted p-2 rounded">
                          <div>
                            <p className="text-xs text-muted-foreground">Providing</p>
                            <p className="font-medium">{dep.source_owner}</p>
                          </div>
                          <div>
                            <p className="text-xs text-muted-foreground">Depending</p>
                            <p className="font-medium">{dep.target_owner}</p>
                          </div>
                        </div>

                        <Badge variant="secondary" className="mt-2">
                          {dep.dependency_type}
                        </Badge>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Bottlenecks Tab */}
        <TabsContent value="bottlenecks" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Who are the organizational bottlenecks?</CardTitle>
              <CardDescription>
                Key people with many dependencies or capacity constraints
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {briefData.bottlenecks.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <TrendingUp className="h-12 w-12 mx-auto mb-2 text-green-500" />
                  <p>No organizational bottlenecks detected</p>
                </div>
              ) : (
                briefData.bottlenecks
                  .sort((a, b) => b.dependency_count - a.dependency_count)
                  .map((bottleneck) => (
                    <div
                      key={bottleneck.person_id}
                      className="border-l-4 border-l-destructive pl-4 py-4 hover:bg-accent/50 rounded-r transition-colors"
                    >
                      <div className="flex items-start justify-between mb-3">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            <h4 className="font-semibold text-lg">{bottleneck.person_name}</h4>
                            <Badge variant="outline">{bottleneck.role}</Badge>
                            {bottleneck.overload_factor > 1 && (
                              <Badge variant="destructive">
                                {Math.round((bottleneck.overload_factor - 1) * 100)}% overloaded
                              </Badge>
                            )}
                          </div>

                          <p className="text-sm text-muted-foreground mb-3">{bottleneck.person_email}</p>

                          <div className="grid grid-cols-4 gap-4 text-sm">
                            <div>
                              <p className="text-muted-foreground text-xs">Dependencies</p>
                              <p className="font-bold text-lg">{bottleneck.dependency_count}</p>
                            </div>
                            <div>
                              <p className="text-muted-foreground text-xs">People Depending</p>
                              <p className="font-bold text-lg">{bottleneck.people_depending}</p>
                            </div>
                            <div>
                              <p className="text-muted-foreground text-xs">Current Load</p>
                              <p className="font-semibold">{bottleneck.current_load}h / {bottleneck.capacity}h</p>
                            </div>
                            <div>
                              <p className="text-muted-foreground text-xs">Critical Path</p>
                              <p className="font-semibold">{bottleneck.critical_path_tasks} tasks</p>
                            </div>
                          </div>

                          {bottleneck.projects && bottleneck.projects.length > 0 && (
                            <div className="mt-3">
                              <p className="text-xs text-muted-foreground mb-1">Active Projects:</p>
                              <div className="flex flex-wrap gap-1">
                                {bottleneck.projects.map((project) => (
                                  <Badge key={project} variant="secondary" className="text-xs">
                                    {project}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          )}

                          <div className="mt-3 bg-destructive/10 p-2 rounded">
                            <p className="text-sm font-medium text-destructive">
                              💡 Action Required: {bottleneck.people_depending} people are waiting on this
                              person. Consider redistributing work or clearing blockers.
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
      </Tabs>
    </div>
  );
}
