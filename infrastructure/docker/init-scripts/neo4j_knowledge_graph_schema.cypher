// ============================================
// Knowledge Graph Schema for Neo4j
// Intellibooks Studio - Daily Briefing System
// ============================================

// ============================================
// CONSTRAINTS & INDEXES
// ============================================

// Node uniqueness constraints
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT project_id_unique IF NOT EXISTS
FOR (proj:Project) REQUIRE proj.id IS UNIQUE;

CREATE CONSTRAINT document_id_unique IF NOT EXISTS
FOR (d:Document) REQUIRE d.id IS UNIQUE;

CREATE CONSTRAINT topic_id_unique IF NOT EXISTS
FOR (t:Topic) REQUIRE t.id IS UNIQUE;

CREATE CONSTRAINT tool_id_unique IF NOT EXISTS
FOR (tool:Tool) REQUIRE tool.id IS UNIQUE;

CREATE CONSTRAINT task_id_unique IF NOT EXISTS
FOR (task:Task) REQUIRE task.id IS UNIQUE;

CREATE CONSTRAINT meeting_id_unique IF NOT EXISTS
FOR (m:Meeting) REQUIRE m.id IS UNIQUE;

CREATE CONSTRAINT email_id_unique IF NOT EXISTS
FOR (e:Email) REQUIRE e.id IS UNIQUE;

CREATE CONSTRAINT message_id_unique IF NOT EXISTS
FOR (msg:Message) REQUIRE msg.id IS UNIQUE;

// Indexes for fast lookups
CREATE INDEX person_email IF NOT EXISTS
FOR (p:Person) ON (p.email);

CREATE INDEX person_name IF NOT EXISTS
FOR (p:Person) ON (p.name);

CREATE INDEX project_name IF NOT EXISTS
FOR (proj:Project) ON (proj.name);

CREATE INDEX document_filename IF NOT EXISTS
FOR (d:Document) ON (d.filename);

CREATE INDEX topic_name IF NOT EXISTS
FOR (t:Topic) ON (t.name);

CREATE INDEX task_status IF NOT EXISTS
FOR (task:Task) ON (task.status);

CREATE INDEX meeting_date IF NOT EXISTS
FOR (m:Meeting) ON (m.date);

// ============================================
// NODE TYPES & PROPERTIES
// ============================================

// Person
// Properties: id, name, email, role, department, timezone, profile_url
// Example:
// (:Person {
//   id: "person_sarah",
//   name: "Sarah Chen",
//   email: "sarah@company.com",
//   role: "Engineering Manager",
//   department: "Engineering",
//   timezone: "America/Los_Angeles",
//   profile_url: "https://company.com/people/sarah"
// })

// Project
// Properties: id, name, status, description, start_date, owner
// Example:
// (:Project {
//   id: "project_atlas",
//   name: "Project Atlas",
//   status: "active",
//   description: "Internal tool for sales team",
//   start_date: "2026-01-01",
//   owner: "sarah@company.com"
// })

// Document
// Properties: id, filename, type, source, size_bytes, created_at, url
// Example:
// (:Document {
//   id: "doc_12345",
//   filename: "Q4_Budget.xlsx",
//   type: "spreadsheet",
//   source: "email_attachment",
//   size_bytes: 45678,
//   created_at: "2026-01-02T10:00:00Z",
//   url: "https://drive.google.com/..."
// })

// Topic
// Properties: id, name, category, description
// Example:
// (:Topic {
//   id: "topic_budget",
//   name: "Budget",
//   category: "finance",
//   description: "Budget planning and approval"
// })

// Tool
// Properties: id, name, type, url
// Example:
// (:Tool {
//   id: "tool_slack",
//   name: "Slack",
//   type: "communication",
//   url: "https://workspace.slack.com"
// })

// Task
// Properties: id, title, status, priority, due_date, project_id
// Example:
// (:Task {
//   id: "task_jira_123",
//   title: "Fix authentication bug",
//   status: "complete",
//   priority: "high",
//   due_date: "2026-01-05",
//   project_id: "project_atlas"
// })

// Meeting
// Properties: id, title, date, duration_minutes, recording_url
// Example:
// (:Meeting {
//   id: "meeting_zoom_456",
//   title: "TechCorp Call",
//   date: "2026-01-02T10:30:00Z",
//   duration_minutes: 60,
//   recording_url: "https://zoom.us/rec/..."
// })

// Email
// Properties: id, subject, from, timestamp, has_attachments
// Example:
// (:Email {
//   id: "email_gmail_789",
//   subject: "Q4 Budget Approval Needed",
//   from: "mike@company.com",
//   timestamp: "2026-01-02T06:47:00Z",
//   has_attachments: true
// })

// Message (Slack/Teams)
// Properties: id, channel, content, timestamp
// Example:
// (:Message {
//   id: "msg_slack_abc",
//   channel: "#project-atlas",
//   content: "Deployment successful!",
//   timestamp: "2026-01-02T14:30:00Z"
// })

// ============================================
// RELATIONSHIP TYPES
// ============================================

// WORKED_ON
// From: Person
// To: Task, Project
// Properties: since, hours, last_activity
// Example: (Person)-[:WORKED_ON {since: "2026-01-01", hours: 4.5}]->(Task)

// MENTIONED_IN
// From: Person, Document, Task, Project
// To: Email, Message, Meeting
// Properties: timestamp, context
// Example: (Person)-[:MENTIONED_IN {timestamp: "2026-01-02T10:00:00Z", context: "email"}]->(Document)

// ASSIGNED_TO
// From: Task
// To: Person
// Properties: assigned_at, assigned_by
// Example: (Task)-[:ASSIGNED_TO {assigned_at: "2026-01-01"}]->(Person)

// CREATED_BY
// From: Document, Task, Project, Email, Message
// To: Person
// Properties: timestamp
// Example: (Document)-[:CREATED_BY {timestamp: "2026-01-02"}]->(Person)

// SHARED_IN
// From: Document
// To: Email, Message, Meeting
// Properties: timestamp, shared_by
// Example: (Document)-[:SHARED_IN {timestamp: "2026-01-02", shared_by: "mike@company.com"}]->(Meeting)

// RELATED_TO
// From: Task, Document, Email, Message
// To: Project, Topic
// Properties: strength, confidence
// Example: (Task)-[:RELATED_TO {strength: 0.85, confidence: 0.9}]->(Project)

// DISCUSSED_IN
// From: Topic, Project
// To: Meeting, Message
// Properties: timestamp, sentiment
// Example: (Topic)-[:DISCUSSED_IN {timestamp: "2026-01-02", sentiment: "positive"}]->(Meeting)

// BLOCKED_BY
// From: Task
// To: Task, Person, Tool
// Properties: reason, since
// Example: (Task)-[:BLOCKED_BY {reason: "staging access", since: "2026-01-02"}]->(Task)

// UPDATED_BY
// From: Document, Task, Project
// To: Person
// Properties: timestamp, changes
// Example: (Document)-[:UPDATED_BY {timestamp: "2026-01-02", changes: "Added Q4 data"}]->(Person)

// COLLABORATED_WITH
// From: Person
// To: Person
// Properties: frequency, last_interaction, tools
// Example: (Person)-[:COLLABORATED_WITH {frequency: 12, last_interaction: "2026-01-02", tools: ["slack", "email"]}]->(Person)

// ATTENDED
// From: Person
// To: Meeting
// Properties: role, duration_minutes
// Example: (Person)-[:ATTENDED {role: "organizer", duration_minutes: 60}]->(Meeting)

// SENT
// From: Person
// To: Email, Message
// Properties: timestamp
// Example: (Person)-[:SENT {timestamp: "2026-01-02T06:47:00Z"}]->(Email)

// RECEIVED
// From: Person
// To: Email
// Properties: timestamp, is_read
// Example: (Person)-[:RECEIVED {timestamp: "2026-01-02T06:47:00Z", is_read: false}]->(Email)

// ============================================
// COMMON QUERIES
// ============================================

// Query 1: Find all documents related to a project
// MATCH (proj:Project {name: "Project Atlas"})
//       -[:RELATED_TO*1..3]-(doc:Document)
// RETURN doc

// Query 2: Find people who collaborated on a task
// MATCH (task:Task {id: "task_123"})
//       <-[:WORKED_ON|MENTIONED_IN]-(person:Person)
// RETURN person, COUNT(*) as interactions
// ORDER BY interactions DESC

// Query 3: Find potential bottlenecks (people with many assignments)
// MATCH (person:Person)<-[:ASSIGNED_TO]-(task:Task {status: "in_progress"})
// WITH person, COUNT(task) as task_count
// WHERE task_count > 5
// RETURN person, task_count
// ORDER BY task_count DESC

// Query 4: Discover knowledge experts (by topic)
// MATCH (person:Person)-[r:MENTIONED_IN|WORKED_ON]->(entity)
//       -[:RELATED_TO]->(topic:Topic {name: "ML Infrastructure"})
// WITH person, COUNT(r) as mentions
// ORDER BY mentions DESC
// LIMIT 5
// RETURN person

// Query 5: Find documents shared in recent meetings
// MATCH (doc:Document)-[s:SHARED_IN]->(m:Meeting)
// WHERE m.date > datetime() - duration('P7D')
// RETURN doc, m, s.timestamp
// ORDER BY m.date DESC

// Query 6: Find collaboration patterns
// MATCH (p1:Person)-[c:COLLABORATED_WITH]->(p2:Person)
// WHERE c.frequency > 10
// RETURN p1.name, p2.name, c.frequency, c.tools
// ORDER BY c.frequency DESC

// Query 7: Find blocked tasks and their blockers
// MATCH (task:Task)-[b:BLOCKED_BY]->(blocker)
// WHERE task.status = 'blocked'
// RETURN task, b.reason, blocker

// Query 8: Find topic trends (most discussed topics recently)
// MATCH (topic:Topic)-[d:DISCUSSED_IN]->(entity)
// WHERE entity.timestamp > datetime() - duration('P7D')
// WITH topic, COUNT(d) as discussion_count
// RETURN topic.name, discussion_count
// ORDER BY discussion_count DESC
// LIMIT 10

// Query 9: Find orphaned documents (not linked to any activity)
// MATCH (doc:Document)
// WHERE NOT (doc)-[:SHARED_IN|MENTIONED_IN]->()
// RETURN doc

// Query 10: Find person's activity timeline
// MATCH (person:Person {email: "sarah@company.com"})-[r]->(entity)
// WHERE entity.timestamp IS NOT NULL
// RETURN type(r) as activity_type, entity, r.timestamp
// ORDER BY r.timestamp DESC
// LIMIT 50

// ============================================
// AGGREGATION QUERIES
// ============================================

// Query 11: Count activities by person
// MATCH (p:Person)-[r]->()
// RETURN p.name, type(r) as relationship, COUNT(r) as count
// ORDER BY count DESC

// Query 12: Project health (tasks status distribution)
// MATCH (proj:Project)<-[:RELATED_TO]-(task:Task)
// RETURN proj.name,
//        task.status,
//        COUNT(task) as task_count
// ORDER BY proj.name, task_count DESC

// Query 13: Communication heatmap (who emails whom)
// MATCH (sender:Person)-[:SENT]->(email:Email)<-[:RECEIVED]-(receiver:Person)
// WHERE email.timestamp > datetime() - duration('P30D')
// RETURN sender.name, receiver.name, COUNT(email) as email_count
// ORDER BY email_count DESC

// ============================================
// RECOMMENDATION QUERIES
// ============================================

// Query 14: Suggest collaborators for a topic
// MATCH (person:Person)-[:WORKED_ON|MENTIONED_IN]->()
//       -[:RELATED_TO]->(topic:Topic {name: "Cloud Optimization"})
// WITH person, COUNT(*) as relevance
// ORDER BY relevance DESC
// LIMIT 5
// RETURN person.name, person.email, relevance

// Query 15: Suggest related documents for a task
// MATCH (task:Task)-[:RELATED_TO]->(project:Project)
//       <-[:RELATED_TO]-(doc:Document)
// WHERE task.id = "task_123"
// RETURN doc.filename, doc.type, doc.url
// LIMIT 10

// ============================================
// DATA CONSISTENCY FUNCTIONS
// ============================================

// Function to merge duplicate person nodes
// MATCH (p1:Person), (p2:Person)
// WHERE p1.email = p2.email AND id(p1) < id(p2)
// WITH p1, p2
// CALL apoc.refactor.mergeNodes([p1, p2], {properties: 'combine'})
// YIELD node
// RETURN node

// Function to clean up old activity nodes (if using activity nodes)
// MATCH (n)
// WHERE n.timestamp < datetime() - duration('P90D')
//   AND labels(n) IN ['Email', 'Message']
// DETACH DELETE n

// ============================================
// SAMPLE DATA INSERTION (for testing)
// ============================================

// Create sample persons
// CREATE (:Person {
//   id: "person_sarah",
//   name: "Sarah Chen",
//   email: "sarah@company.com",
//   role: "Engineering Manager",
//   department: "Engineering"
// })

// CREATE (:Person {
//   id: "person_mike",
//   name: "Mike Chen",
//   email: "mike@company.com",
//   role: "CFO",
//   department: "Finance"
// })

// Create sample project
// CREATE (:Project {
//   id: "project_atlas",
//   name: "Project Atlas",
//   status: "active",
//   description: "Internal sales tool",
//   start_date: "2026-01-01"
// })

// Create sample task
// CREATE (:Task {
//   id: "task_123",
//   title: "Fix authentication bug",
//   status: "complete",
//   priority: "high",
//   project_id: "project_atlas"
// })

// Create relationships
// MATCH (sarah:Person {id: "person_sarah"}), (task:Task {id: "task_123"})
// CREATE (sarah)-[:WORKED_ON {since: "2026-01-01", hours: 4.5}]->(task)

// MATCH (task:Task {id: "task_123"}), (proj:Project {id: "project_atlas"})
// CREATE (task)-[:RELATED_TO {strength: 0.9}]->(proj)

