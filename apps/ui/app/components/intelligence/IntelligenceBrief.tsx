"use client";

import React, { useState, useEffect } from 'react';
import { Loader2, AlertTriangle, TrendingUp, Users, CheckCircle2, Clock, ArrowRight, AlertCircle } from 'lucide-react';
import { GRAPH_SERVICE_URL } from "@/lib/config/api-urls";

// Simple Card components
const Card = ({ children, className = "" }: { children: React.ReactNode; className?: string }) => (
  <div className={`bg-white rounded-lg shadow ${className}`}>{children}</div>
);

const CardHeader = ({ children }: { children: React.ReactNode }) => (
  <div className="p-6 pb-4">{children}</div>
);

const CardTitle = ({ children }: { children: React.ReactNode }) => (
  <h3 className="text-lg font-semibold text-gray-900">{children}</h3>
);

const CardDescription = ({ children }: { children: React.ReactNode }) => (
  <p className="text-sm text-gray-600 mt-1">{children}</p>
);

const CardContent = ({ children, className = "" }: { children: React.ReactNode; className?: string }) => (
  <div className={`p-6 pt-0 ${className}`}>{children}</div>
);

// Simple Badge component
const Badge = ({ children, variant = "default" }: { children: React.ReactNode; variant?: string }) => {
  const variants = {
    default: "bg-blue-100 text-blue-800",
    destructive: "bg-red-100 text-red-800",
    secondary: "bg-gray-100 text-gray-800",
    outline: "border border-gray-300 text-gray-700"
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${variants[variant as keyof typeof variants] || variants.default}`}>
      {children}
    </span>
  );
};

// Simple Alert component
const Alert = ({ children, variant = "default" }: { children: React.ReactNode; variant?: string }) => {
  const variants = {
    default: "bg-blue-50 border-blue-200 text-blue-800",
    destructive: "bg-red-50 border-red-200 text-red-800"
  };
  return (
    <div className={`flex items-start gap-3 p-4 rounded-lg border ${variants[variant as keyof typeof variants] || variants.default}`}>
      {children}
    </div>
  );
};

const AlertDescription = ({ children }: { children: React.ReactNode }) => (
  <div className="text-sm">{children}</div>
);

// Simple Tabs components
const Tabs = ({ children, defaultValue, className = "" }: { children: React.ReactNode; defaultValue: string; className?: string }) => {
  const [activeTab, setActiveTab] = useState(defaultValue);
  return (
    <div className={className} data-active-tab={activeTab}>
      {React.Children.map(children, child =>
        React.isValidElement(child) ? React.cloneElement(child as any, { activeTab, setActiveTab }) : child
      )}
    </div>
  );
};

const TabsList = ({ children, className = "", activeTab, setActiveTab }: any) => (
  <div className={`flex gap-1 border-b border-gray-200 ${className}`}>
    {React.Children.map(children, child =>
      React.isValidElement(child) ? React.cloneElement(child as any, { activeTab, setActiveTab }) : child
    )}
  </div>
);

const TabsTrigger = ({ children, value, activeTab, setActiveTab }: any) => (
  <button
    onClick={() => setActiveTab(value)}
    className={`flex-1 px-4 py-2 text-sm font-medium transition-colors ${
      activeTab === value
        ? 'border-b-2 border-blue-500 text-blue-600'
        : 'text-gray-600 hover:text-gray-900'
    }`}
  >
    {children}
  </button>
);

const TabsContent = ({ children, value, activeTab, className = "" }: any) => (
  activeTab === value ? <div className={className}>{children}</div> : null
);

interface IntelligenceBriefProps {
  userId: string;
  role: 'IC' | 'Manager' | 'Leadership';
  teamId?: string;
}

interface Task {
  id: string;
  title: string;
  status: string;
  priority: string;
  blocking_count?: number;
  reason?: string;
  due_date?: string;
}

interface Dependency {
  person_name: string;
  person_email?: string;
  blocked_task_title?: string;
  their_task_title?: string;
  my_task_title?: string;
}

interface Collaborator {
  name: string;
  email: string;
  interaction_count: number;
}

interface CapacityIssue {
  name: string;
  task_count: number;
  current_load: number;
  capacity: number;
  overload_hours: number;
  overload_factor: number;
}

interface BlockedWork {
  blocked_task: string;
  assignee: string;
  blocker_task: string;
  blocker_owner: string;
}

interface ProjectHealth {
  project_name: string;
  status: string;
  health: string;
  calculated_health?: string;
  completion_percentage: number;
  overdue_tasks: number;
  blocked_tasks?: number;
  strategic_priority?: string;
  risky_dependencies?: number;
}

interface Bottleneck {
  bottleneck_person: string;
  dependent_count: number;
  impact: string;
}

interface CrossProjectDependency {
  dependent_project: string;
  dependency_project: string;
  dependency_health: string;
  risk_assessment: string;
  risk_score?: number;
}

export default function IntelligenceBrief({ userId, role, teamId }: IntelligenceBriefProps) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [briefData, setBriefData] = useState<any>(null);

  useEffect(() => {
    fetchBrief();
  }, [userId, role, teamId]);

  const fetchBrief = async () => {
    setLoading(true);
    setError(null);

    try {
      let url = '';
      const options: RequestInit = {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      };

      if (role === 'IC') {
        url = `${GRAPH_SERVICE_URL}/api/brief/ic`;
        options.method = 'POST';
        options.body = JSON.stringify({ user_id: userId });
      } else if (role === 'Manager' && teamId) {
        url = `${GRAPH_SERVICE_URL}/api/brief/manager`;
        options.method = 'POST';
        options.body = JSON.stringify({ user_id: userId, team_id: teamId });
      } else if (role === 'Leadership') {
        url = `${GRAPH_SERVICE_URL}/api/brief/leadership`;
        options.method = 'GET';
      }

      const response = await fetch(url, options);

      if (!response.ok) {
        if (response.status === 503) {
          throw new Error('Knowledge graph service is not available. Please ensure Neo4j and the knowledge graph service are running.');
        }
        throw new Error(`Failed to fetch intelligence brief: ${response.statusText}`);
      }

      const data = await response.json();
      setBriefData(data);
    } catch (err: any) {
      console.error('Error fetching intelligence brief:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
        <span className="ml-3 text-gray-600">Loading intelligence brief...</span>
      </div>
    );
  }

  if (error) {
    return (
      <Alert variant="destructive">
        <AlertTriangle className="h-4 w-4" />
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }

  if (!briefData) {
    return (
      <Alert>
        <AlertCircle className="h-4 w-4" />
        <AlertDescription>No intelligence data available. Generate activities first.</AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      {role === 'IC' && <ICBriefView data={briefData} />}
      {role === 'Manager' && <ManagerBriefView data={briefData} />}
      {role === 'Leadership' && <LeadershipBriefView data={briefData} />}
    </div>
  );
}

function ICBriefView({ data }: { data: any }) {
  const priorities: Task[] = data.priorities || [];
  const waitingOnMe: Dependency[] = data.dependencies?.waiting_on_me || [];
  const waitingOnOthers: Dependency[] = data.dependencies?.waiting_on_others || [];
  const collaborators: Collaborator[] = data.collaborators || [];
  const summary = data.summary || {};

  return (
    <Tabs defaultValue="priorities" className="w-full">
      <TabsList className="grid w-full grid-cols-3">
        <TabsTrigger value="priorities">
          <CheckCircle2 className="h-4 w-4 mr-2" />
          Your Priorities
        </TabsTrigger>
        <TabsTrigger value="dependencies">
          <Users className="h-4 w-4 mr-2" />
          Dependencies
        </TabsTrigger>
        <TabsTrigger value="network">
          <TrendingUp className="h-4 w-4 mr-2" />
          Your Network
        </TabsTrigger>
      </TabsList>

      <TabsContent value="priorities" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>What should I focus on today?</CardTitle>
            <CardDescription>
              {priorities.length === 0
                ? "No tasks found. You're all clear!"
                : `${priorities.length} tasks prioritized by impact and urgency`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {priorities.map((task, index) => (
              <div key={task.id} className="border-l-4 border-blue-500 bg-gray-50 p-4 rounded">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="font-semibold text-gray-700">#{index + 1}</span>
                      <h4 className="font-medium text-gray-900">{task.title}</h4>
                    </div>
                    <p className="text-sm text-gray-600 mb-2">{task.reason || 'High priority task'}</p>
                    <div className="flex items-center gap-3">
                      <Badge variant={task.priority === 'urgent' ? 'destructive' : 'secondary'}>
                        {task.priority}
                      </Badge>
                      <span className="text-xs text-gray-500">{task.status}</span>
                      {task.blocking_count && task.blocking_count > 0 && (
                        <span className="text-xs text-orange-600 font-medium">
                          Blocking {task.blocking_count} {task.blocking_count === 1 ? 'task' : 'tasks'}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="dependencies" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Who is waiting on you?</CardTitle>
            <CardDescription>
              {waitingOnMe.length === 0
                ? "No one is blocked by your work"
                : `${waitingOnMe.length} ${waitingOnMe.length === 1 ? 'person is' : 'people are'} waiting on you`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {waitingOnMe.map((dep, index) => (
              <div key={index} className="bg-orange-50 border-l-4 border-orange-400 p-4 rounded">
                <div className="flex items-center gap-2 mb-2">
                  <AlertTriangle className="h-4 w-4 text-orange-600" />
                  <span className="font-medium text-gray-900">{dep.person_name}</span>
                  <span className="text-sm text-gray-500">is waiting on you</span>
                </div>
                <div className="text-sm text-gray-700 ml-6">
                  <p><strong>They need:</strong> {dep.blocked_task_title}</p>
                  <p><strong>You need to complete:</strong> {dep.my_task_title}</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Who are you waiting on?</CardTitle>
            <CardDescription>
              {waitingOnOthers.length === 0
                ? "You're not blocked by anyone"
                : `Waiting on ${waitingOnOthers.length} ${waitingOnOthers.length === 1 ? 'person' : 'people'}`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {waitingOnOthers.map((dep, index) => (
              <div key={index} className="bg-blue-50 border-l-4 border-blue-400 p-4 rounded">
                <div className="flex items-center gap-2 mb-2">
                  <Clock className="h-4 w-4 text-blue-600" />
                  <span className="font-medium text-gray-900">Waiting on {dep.person_name}</span>
                </div>
                <div className="text-sm text-gray-700 ml-6">
                  <p><strong>You need:</strong> {dep.my_task_title}</p>
                  <p><strong>They need to complete:</strong> {dep.their_task_title}</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="network" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Who are you working with?</CardTitle>
            <CardDescription>
              {collaborators.length === 0
                ? "No recent collaborations detected"
                : `${summary.active_collaborators || collaborators.length} active collaborators`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {collaborators.map((collab, index) => (
              <div key={index} className="flex items-center justify-between p-3 bg-gray-50 rounded">
                <div>
                  <p className="font-medium text-gray-900">{collab.name}</p>
                  <p className="text-xs text-gray-500">{collab.email}</p>
                </div>
                <Badge variant="secondary">
                  {collab.interaction_count} {collab.interaction_count === 1 ? 'interaction' : 'interactions'}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </TabsContent>
    </Tabs>
  );
}

function ManagerBriefView({ data }: { data: any }) {
  const capacityIssues: CapacityIssue[] = data.capacity_issues || [];
  const blockedWork: BlockedWork[] = data.blocked_work || [];
  const projectHealth: ProjectHealth[] = data.project_health || [];
  const summary = data.summary || {};

  return (
    <Tabs defaultValue="capacity" className="w-full">
      <TabsList className="grid w-full grid-cols-3">
        <TabsTrigger value="capacity">
          <Users className="h-4 w-4 mr-2" />
          Team Capacity
        </TabsTrigger>
        <TabsTrigger value="blockers">
          <AlertTriangle className="h-4 w-4 mr-2" />
          Blockers
        </TabsTrigger>
        <TabsTrigger value="projects">
          <TrendingUp className="h-4 w-4 mr-2" />
          Project Health
        </TabsTrigger>
      </TabsList>

      <TabsContent value="capacity" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Who is overloaded?</CardTitle>
            <CardDescription>
              {capacityIssues.length === 0
                ? "No capacity issues detected"
                : `${summary.overloaded_people || capacityIssues.length} team ${capacityIssues.length === 1 ? 'member is' : 'members are'} overloaded`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {capacityIssues.map((issue, index) => (
              <div key={index} className="border-l-4 border-red-500 bg-red-50 p-4 rounded">
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-medium text-gray-900 mb-2">{issue.name}</h4>
                    <div className="space-y-1 text-sm">
                      <p className="text-gray-700">
                        <strong>Current load:</strong> {issue.current_load}h / {issue.capacity}h capacity
                      </p>
                      <p className="text-red-600 font-medium">
                        Over capacity by {issue.overload_hours}h ({Math.round(issue.overload_factor * 100)}%)
                      </p>
                      <p className="text-gray-600">
                        {issue.task_count} active {issue.task_count === 1 ? 'task' : 'tasks'}
                      </p>
                    </div>
                  </div>
                  <Badge variant="destructive">Overloaded</Badge>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="blockers" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>What work is blocked?</CardTitle>
            <CardDescription>
              {blockedWork.length === 0
                ? "No blocked work detected"
                : `${summary.blocked_tasks || blockedWork.length} blocked ${blockedWork.length === 1 ? 'task' : 'tasks'}`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {blockedWork.map((block, index) => (
              <div key={index} className="border-l-4 border-orange-500 bg-orange-50 p-4 rounded">
                <div className="mb-2">
                  <h4 className="font-medium text-gray-900">{block.blocked_task}</h4>
                  <p className="text-sm text-gray-600">Assigned to: {block.assignee}</p>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <ArrowRight className="h-4 w-4 text-orange-600" />
                  <span className="text-gray-700">
                    Blocked by: <strong>{block.blocker_task}</strong> (Owner: {block.blocker_owner})
                  </span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="projects" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>How are projects doing?</CardTitle>
            <CardDescription>
              {projectHealth.length === 0
                ? "No active projects"
                : `${projectHealth.length} active ${projectHealth.length === 1 ? 'project' : 'projects'}`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {projectHealth.map((project, index) => {
              const healthStatus = project.calculated_health || project.health;
              const isAtRisk = healthStatus === 'at_risk' || healthStatus === 'critical';

              return (
                <div
                  key={index}
                  className={`border-l-4 p-4 rounded ${
                    healthStatus === 'critical'
                      ? 'border-red-500 bg-red-50'
                      : healthStatus === 'at_risk'
                      ? 'border-orange-500 bg-orange-50'
                      : 'border-green-500 bg-green-50'
                  }`}
                >
                  <div className="flex items-start justify-between mb-2">
                    <h4 className="font-medium text-gray-900">{project.project_name}</h4>
                    <Badge
                      variant={
                        healthStatus === 'critical'
                          ? 'destructive'
                          : healthStatus === 'at_risk'
                          ? 'secondary'
                          : 'default'
                      }
                    >
                      {healthStatus}
                    </Badge>
                  </div>
                  <div className="space-y-1 text-sm">
                    <p className="text-gray-700">
                      <strong>Progress:</strong> {project.completion_percentage}% complete
                    </p>
                    {project.overdue_tasks > 0 && (
                      <p className="text-orange-600">
                        {project.overdue_tasks} overdue {project.overdue_tasks === 1 ? 'task' : 'tasks'}
                      </p>
                    )}
                    {project.blocked_tasks && project.blocked_tasks > 0 && (
                      <p className="text-red-600">
                        {project.blocked_tasks} blocked {project.blocked_tasks === 1 ? 'task' : 'tasks'}
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </CardContent>
        </Card>
      </TabsContent>
    </Tabs>
  );
}

function LeadershipBriefView({ data }: { data: any }) {
  const portfolio: ProjectHealth[] = data.portfolio || [];
  const dependencies: CrossProjectDependency[] = data.cross_project_dependencies || [];
  const bottlenecks: Bottleneck[] = data.bottlenecks || [];
  const summary = data.summary || {};

  return (
    <Tabs defaultValue="portfolio" className="w-full">
      <TabsList className="grid w-full grid-cols-3">
        <TabsTrigger value="portfolio">
          <TrendingUp className="h-4 w-4 mr-2" />
          Portfolio
        </TabsTrigger>
        <TabsTrigger value="dependencies">
          <AlertTriangle className="h-4 w-4 mr-2" />
          Dependencies
        </TabsTrigger>
        <TabsTrigger value="bottlenecks">
          <Users className="h-4 w-4 mr-2" />
          Bottlenecks
        </TabsTrigger>
      </TabsList>

      <TabsContent value="portfolio" className="space-y-4 mt-6">
        <div className="grid grid-cols-4 gap-4 mb-6">
          <Card>
            <CardContent className="pt-6">
              <div className="text-2xl font-bold text-gray-900">{summary.total_projects || 0}</div>
              <p className="text-xs text-gray-500">Total Projects</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-6">
              <div className="text-2xl font-bold text-green-600">{summary.healthy_projects || 0}</div>
              <p className="text-xs text-gray-500">Healthy</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-6">
              <div className="text-2xl font-bold text-orange-600">{summary.at_risk_projects || 0}</div>
              <p className="text-xs text-gray-500">At Risk</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="pt-6">
              <div className="text-2xl font-bold text-red-600">{summary.critical_projects || 0}</div>
              <p className="text-xs text-gray-500">Critical</p>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Portfolio Overview</CardTitle>
            <CardDescription>All active projects and their health status</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {portfolio.map((project, index) => {
              const healthStatus = project.health;

              return (
                <div
                  key={index}
                  className={`border-l-4 p-4 rounded ${
                    healthStatus === 'critical'
                      ? 'border-red-500 bg-red-50'
                      : healthStatus === 'at_risk'
                      ? 'border-orange-500 bg-orange-50'
                      : 'border-green-500 bg-green-50'
                  }`}
                >
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <h4 className="font-medium text-gray-900">{project.project_name}</h4>
                      {project.strategic_priority && (
                        <Badge variant="outline" className="mt-1">
                          {project.strategic_priority} priority
                        </Badge>
                      )}
                    </div>
                    <Badge
                      variant={
                        healthStatus === 'critical'
                          ? 'destructive'
                          : healthStatus === 'at_risk'
                          ? 'secondary'
                          : 'default'
                      }
                    >
                      {healthStatus}
                    </Badge>
                  </div>
                  <div className="grid grid-cols-3 gap-4 text-sm mt-3">
                    <div>
                      <p className="text-gray-600">Progress</p>
                      <p className="font-medium">{project.completion_percentage}%</p>
                    </div>
                    <div>
                      <p className="text-gray-600">Overdue Tasks</p>
                      <p className="font-medium text-orange-600">{project.overdue_tasks}</p>
                    </div>
                    <div>
                      <p className="text-gray-600">Blocked Tasks</p>
                      <p className="font-medium text-red-600">{project.blocked_tasks || 0}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="dependencies" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Cross-Project Dependencies</CardTitle>
            <CardDescription>
              {dependencies.length === 0
                ? "No risky dependencies detected"
                : `${summary.high_risk_dependencies || 0} high-risk dependencies`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {dependencies.map((dep, index) => {
              const isHighRisk = (dep.risk_score || 0) >= 2;

              return (
                <div
                  key={index}
                  className={`border-l-4 p-4 rounded ${
                    isHighRisk ? 'border-red-500 bg-red-50' : 'border-yellow-500 bg-yellow-50'
                  }`}
                >
                  <div className="flex items-center gap-2 mb-2">
                    <AlertTriangle className={`h-4 w-4 ${isHighRisk ? 'text-red-600' : 'text-yellow-600'}`} />
                    <span className="font-medium text-gray-900">{dep.dependent_project}</span>
                    <ArrowRight className="h-4 w-4 text-gray-400" />
                    <span className="font-medium text-gray-900">{dep.dependency_project}</span>
                  </div>
                  <div className="ml-6 space-y-1 text-sm">
                    <p className="text-gray-700">
                      <strong>Dependency health:</strong> {dep.dependency_health}
                    </p>
                    <p className={isHighRisk ? 'text-red-600' : 'text-yellow-600'}>
                      {dep.risk_assessment}
                    </p>
                  </div>
                </div>
              );
            })}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="bottlenecks" className="space-y-4 mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Organization Bottlenecks</CardTitle>
            <CardDescription>
              {bottlenecks.length === 0
                ? "No bottlenecks detected"
                : `${summary.active_bottlenecks || bottlenecks.length} active ${bottlenecks.length === 1 ? 'bottleneck' : 'bottlenecks'}`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {bottlenecks.map((bottleneck, index) => (
              <div key={index} className="border-l-4 border-purple-500 bg-purple-50 p-4 rounded">
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-medium text-gray-900 mb-1">{bottleneck.bottleneck_person}</h4>
                    <p className="text-sm text-gray-700 mb-2">
                      {bottleneck.dependent_count} {bottleneck.dependent_count === 1 ? 'person is' : 'people are'} depending on this person
                    </p>
                    <p className="text-sm text-purple-700 font-medium">{bottleneck.impact}</p>
                  </div>
                  <Badge variant="secondary">
                    {bottleneck.dependent_count} dependent{bottleneck.dependent_count !== 1 ? 's' : ''}
                  </Badge>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </TabsContent>
    </Tabs>
  );
}
