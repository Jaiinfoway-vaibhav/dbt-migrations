// ============================================================================
// Intellibooks Knowledge Graph Schema
// ============================================================================
// This schema defines the canonical data model for work intelligence
// Version: 1.0
// Date: 2026-01-07

// ============================================================================
// CONSTRAINTS - Ensure data integrity
// ============================================================================

// Person constraints
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.email IS UNIQUE;

// Project constraints
CREATE CONSTRAINT project_id_unique IF NOT EXISTS
FOR (prj:Project) REQUIRE prj.id IS UNIQUE;

// Task constraints
CREATE CONSTRAINT task_id_unique IF NOT EXISTS
FOR (t:Task) REQUIRE t.id IS UNIQUE;

// Team constraints
CREATE CONSTRAINT team_id_unique IF NOT EXISTS
FOR (tm:Team) REQUIRE tm.id IS UNIQUE;

// Document constraints
CREATE CONSTRAINT document_id_unique IF NOT EXISTS
FOR (d:Document) REQUIRE d.id IS UNIQUE;

// Meeting constraints
CREATE CONSTRAINT meeting_id_unique IF NOT EXISTS
FOR (m:Meeting) REQUIRE m.id IS UNIQUE;

// Risk constraints
CREATE CONSTRAINT risk_id_unique IF NOT EXISTS
FOR (r:Risk) REQUIRE r.id IS UNIQUE;

// Milestone constraints
CREATE CONSTRAINT milestone_id_unique IF NOT EXISTS
FOR (ms:Milestone) REQUIRE ms.id IS UNIQUE;

// ============================================================================
// INDEXES - Optimize query performance
// ============================================================================

// Person indexes
CREATE INDEX person_role IF NOT EXISTS
FOR (p:Person) ON (p.role);

CREATE INDEX person_status IF NOT EXISTS
FOR (p:Person) ON (p.status);

// Project indexes
CREATE INDEX project_status IF NOT EXISTS
FOR (prj:Project) ON (prj.status);

CREATE INDEX project_health IF NOT EXISTS
FOR (prj:Project) ON (prj.health);

CREATE INDEX project_strategic_priority IF NOT EXISTS
FOR (prj:Project) ON (prj.strategic_priority);

// Task indexes
CREATE INDEX task_status IF NOT EXISTS
FOR (t:Task) ON (t.status);

CREATE INDEX task_priority IF NOT EXISTS
FOR (t:Task) ON (t.priority);

CREATE INDEX task_due_date IF NOT EXISTS
FOR (t:Task) ON (t.due_date);

// Full-text search indexes
CREATE FULLTEXT INDEX person_search IF NOT EXISTS
FOR (p:Person) ON EACH [p.name, p.email, p.skills];

CREATE FULLTEXT INDEX project_search IF NOT EXISTS
FOR (prj:Project) ON EACH [prj.name, prj.description];

CREATE FULLTEXT INDEX task_search IF NOT EXISTS
FOR (t:Task) ON EACH [t.title, t.description];

// ============================================================================
// NODE SCHEMAS - Property definitions
// ============================================================================

// Person Node
// Properties:
//   - id: Unique identifier (required)
//   - email: Email address (required, unique)
//   - name: Full name (required)
//   - role: Job role (IC, Manager, CTO, CEO, etc.)
//   - skills: Array of skill strings
//   - capacity: Weekly capacity in hours (default: 40)
//   - current_load: Current workload in hours (calculated)
//   - status: active, on_leave, inactive
//   - timezone: IANA timezone string
//   - created_at: ISO timestamp
//   - updated_at: ISO timestamp

// Project Node
// Properties:
//   - id: Unique identifier (required)
//   - name: Project name (required)
//   - description: Project description
//   - status: planning, active, on_hold, completed, cancelled
//   - health: healthy, at_risk, critical
//   - owner_id: Person ID of project owner
//   - deadline: ISO date
//   - strategic_priority: critical, high, medium, low
//   - completion_percentage: 0-100
//   - created_at: ISO timestamp
//   - updated_at: ISO timestamp

// Task Node
// Properties:
//   - id: Unique identifier (required)
//   - title: Task title (required)
//   - description: Task description
//   - status: todo, in_progress, in_review, blocked, done, cancelled
//   - priority: urgent, high, normal, low
//   - assignee_id: Person ID of assignee
//   - project_id: Project ID
//   - due_date: ISO date
//   - estimated_effort: Estimated hours
//   - actual_effort: Actual hours spent
//   - blocking_count: Number of tasks this blocks (calculated)
//   - is_on_critical_path: Boolean
//   - created_at: ISO timestamp
//   - updated_at: ISO timestamp
//   - completed_at: ISO timestamp

// Team Node
// Properties:
//   - id: Unique identifier (required)
//   - name: Team name (required)
//   - manager_id: Person ID of team manager
//   - focus_areas: Array of focus area strings
//   - size: Number of members (calculated)
//   - created_at: ISO timestamp
//   - updated_at: ISO timestamp

// Document Node
// Properties:
//   - id: Unique identifier (required)
//   - name: Document name (required)
//   - type: Document type (pdf, docx, etc.)
//   - url: Document URL
//   - source: google_drive, notion, etc.
//   - modified_by_id: Person ID of last modifier
//   - modified_at: ISO timestamp
//   - created_at: ISO timestamp

// Meeting Node
// Properties:
//   - id: Unique identifier (required)
//   - title: Meeting title (required)
//   - start_time: ISO timestamp
//   - end_time: ISO timestamp
//   - duration_minutes: Meeting duration
//   - recording_url: Recording URL
//   - agenda: Meeting agenda text
//   - source: zoom, google_meet, etc.
//   - created_at: ISO timestamp

// Risk Node
// Properties:
//   - id: Unique identifier (required)
//   - type: deadline, capacity, dependency, quality, technical
//   - severity: critical, high, medium, low
//   - description: Risk description (required)
//   - probability: 0.0-1.0
//   - impact_score: 1-10
//   - mitigation_plan: Mitigation plan text
//   - status: open, mitigating, mitigated, accepted
//   - detected_at: ISO timestamp
//   - updated_at: ISO timestamp

// Milestone Node
// Properties:
//   - id: Unique identifier (required)
//   - name: Milestone name (required)
//   - project_id: Project ID (required)
//   - date: Target date (ISO date)
//   - status: upcoming, at_risk, achieved, missed
//   - is_critical_path: Boolean
//   - completion_percentage: 0-100
//   - created_at: ISO timestamp
//   - updated_at: ISO timestamp

// ============================================================================
// RELATIONSHIP SCHEMAS - Connection definitions
// ============================================================================

// Work Relationships
// (:Person)-[:ASSIGNED_TO {assigned_at, confidence}]->(:Task)
//   Properties:
//     - assigned_at: ISO timestamp
//     - confidence: 0.0-1.0 (for inferred assignments)

// (:Person)-[:OWNS {since}]->(:Project)
//   Properties:
//     - since: ISO timestamp

// (:Person)-[:MEMBER_OF {role, joined_at}]->(:Team)
//   Properties:
//     - role: team_member, tech_lead, etc.
//     - joined_at: ISO timestamp

// (:Task)-[:BELONGS_TO]->(:Project)

// (:Task)-[:BLOCKS {reason, impact}]->(:Task)
//   Properties:
//     - reason: Description of blocking relationship
//     - impact: high, medium, low

// (:Task)-[:DEPENDS_ON {type}]->(:Task)
//   Properties:
//     - type: technical, approval, information

// (:Task)-[:CONTRIBUTES_TO {weight}]->(:Milestone)
//   Properties:
//     - weight: Contribution weight (0.0-1.0)

// Dependency Relationships
// (:Person)-[:DEPENDS_ON {reason, impact, since}]->(:Person)
//   Properties:
//     - reason: Description of dependency
//     - impact: high, medium, low
//     - since: ISO timestamp

// (:Project)-[:DEPENDS_ON {type, critical}]->(:Project)
//   Properties:
//     - type: technical, resource, timeline
//     - critical: Boolean

// Collaboration Relationships
// (:Person)-[:COLLABORATES_WITH {frequency, last_interaction, projects}]->(:Person)
//   Properties:
//     - frequency: Interaction count
//     - last_interaction: ISO timestamp
//     - projects: Array of project IDs

// (:Person)-[:REPORTS_TO {since}]->(:Person)
//   Properties:
//     - since: ISO timestamp

// (:Person)-[:MANAGES {since}]->(:Team)
//   Properties:
//     - since: ISO timestamp

// Document Relationships
// (:Person)-[:CREATED]->(:Document)
// (:Person)-[:MODIFIED {modified_at}]->(:Document)
//   Properties:
//     - modified_at: ISO timestamp

// (:Document)-[:RELATES_TO]->(:Project)
// (:Document)-[:RELATES_TO]->(:Task)

// Meeting Relationships
// (:Person)-[:ATTENDED {duration_minutes}]->(:Meeting)
//   Properties:
//     - duration_minutes: Time attended

// (:Person)-[:ORGANIZED]->(:Meeting)

// (:Meeting)-[:ABOUT]->(:Project)
// (:Meeting)-[:ABOUT]->(:Task)

// Risk Relationships
// (:Risk)-[:IMPACTS {impact_description}]->(:Project|Task|Person)
//   Properties:
//     - impact_description: How the risk impacts the entity

// (:Risk)-[:CAUSED_BY {contribution_factor}]->(:Task|Person|Dependency)
//   Properties:
//     - contribution_factor: 0.0-1.0

// (:Person)-[:OWNS_RISK {assigned_at}]->(:Risk)
//   Properties:
//     - assigned_at: ISO timestamp

// ============================================================================
// COMPUTED PROPERTIES - Calculated at query time
// ============================================================================

// Person computed properties:
//   - current_load: SUM of estimated_effort for assigned tasks not done
//   - overload_factor: current_load / capacity
//   - blocked_task_count: COUNT of assigned tasks with status = blocked
//   - blocking_others_count: COUNT of people depending on their tasks

// Project computed properties:
//   - completion_rate: (completed_tasks / total_tasks)
//   - overdue_task_count: COUNT of tasks past due_date
//   - team_size: COUNT of distinct people with tasks in project
//   - risk_score: Aggregate of risk severity scores

// Task computed properties:
//   - days_until_due: due_date - current_date
//   - is_overdue: Boolean
//   - blocker_chain_depth: Length of longest BLOCKS path

// ============================================================================
// GRAPH PATTERNS - Common query patterns
// ============================================================================

// Pattern 1: Critical Path Tasks
// MATCH path = (start:Task {status: 'in_progress'})-[:BLOCKS*]->(end:Task)
// WHERE NOT (end)-[:BLOCKS]->()
// RETURN path ORDER BY length(path) DESC

// Pattern 2: Overloaded People
// MATCH (p:Person)-[:ASSIGNED_TO]->(t:Task)
// WHERE t.status IN ['todo', 'in_progress']
// WITH p, SUM(t.estimated_effort) as load
// WHERE load > p.capacity
// RETURN p, load

// Pattern 3: Dependency Chains
// MATCH path = (p1:Person)-[:DEPENDS_ON*]->(p2:Person)
// RETURN path ORDER BY length(path) DESC

// Pattern 4: Project Health
// MATCH (prj:Project)<-[:BELONGS_TO]-(t:Task)
// WITH prj,
//      COUNT(t) as total,
//      SUM(CASE WHEN t.status = 'done' THEN 1 ELSE 0 END) as done,
//      SUM(CASE WHEN t.due_date < date() AND t.status <> 'done' THEN 1 ELSE 0 END) as overdue
// RETURN prj, total, done, overdue, (done * 1.0 / total) as completion_rate

// Pattern 5: Collaboration Network
// MATCH (p1:Person)-[c:COLLABORATES_WITH]->(p2:Person)
// WHERE c.frequency > 5
// RETURN p1, p2, c.frequency

// ============================================================================
// NOTES
// ============================================================================

// 1. All timestamps are stored as ISO 8601 strings
// 2. All dates are stored as ISO 8601 date strings (YYYY-MM-DD)
// 3. IDs are UUIDs or source-specific identifiers (e.g., "JIRA-123")
// 4. Enums are stored as lowercase strings with underscores
// 5. Arrays are stored as JSON arrays
// 6. Confidence scores range from 0.0 (uncertain) to 1.0 (certain)
// 7. All nodes should have created_at and updated_at timestamps
// 8. Relationships should include timestamps when temporal information is relevant
