"""Generate synthetic data to replace expensive MCP/Nango API calls during development."""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
import random
import uuid
import json
import httpx
import asyncio


class SyntheticDataGenerator:
    """Generates realistic fake data for development and testing using LLM."""

    def __init__(
        self,
        user_email: str = "vaibhav.srivastava@jaiinfoway.com",
        openrouter_api_key: Optional[str] = None,
        openrouter_model: str = "anthropic/claude-sonnet-4",
        use_llm: bool = False  # FAST MODE: Set to False to skip LLM calls and use templates only
    ):
        """Initialize with user context and OpenRouter configuration."""
        self.user_email = user_email
        self.user_name = "Vaibhav Srivastava"
        self.openrouter_api_key = openrouter_api_key
        self.openrouter_model = openrouter_model
        self.use_llm = use_llm and openrouter_api_key is not None  # Only use LLM if enabled AND key provided

        # Realistic company/project context
        self.team_members = [
            {"name": "Vishal Kumar", "email": "vishal@jaiinfoway.com", "role": "Senior Developer"},
            {"name": "Priya Singh", "email": "priya@jaiinfoway.com", "role": "Product Manager"},
            {"name": "Rahul Sharma", "email": "rahul@jaiinfoway.com", "role": "Tech Lead"},
            {"name": "Anita Desai", "email": "anita@jaiinfoway.com", "role": "UX Designer"},
            {"name": "Amit Patel", "email": "amit@jaiinfoway.com", "role": "Backend Engineer"},
            {"name": "Sarah Johnson", "email": "sarah@acmecorp.com", "role": "Client - Project Manager"},
            {"name": "Mike Chen", "email": "mike@techstartup.io", "role": "Client - CTO"},
        ]

        self.projects = [
            {"name": "Intellibooks Platform", "type": "internal", "client": None},
            {"name": "Acme Corp Integration", "type": "client", "client": "Acme Corp"},
            {"name": "TechStartup MVP", "type": "client", "client": "TechStartup Inc"},
            {"name": "Internal DevOps", "type": "internal", "client": None},
        ]

        self.clients = [
            {"name": "Acme Corp", "contact": "Sarah Johnson"},
            {"name": "TechStartup Inc", "contact": "Mike Chen"},
            {"name": "Global Finance Ltd", "contact": "David Lee"},
        ]

    async def _call_llm(self, prompt: str, max_tokens: int = 500) -> str:
        """Call OpenRouter LLM to generate realistic content."""
        if not self.openrouter_api_key:
            # Fallback to simple hardcoded generation if no API key
            return ""

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.openrouter_api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.openrouter_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": max_tokens,
                        "temperature": 0.9  # Higher temperature for more variety
                    },
                    timeout=30.0
                )
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
        except Exception as e:
            # Fallback to empty string if LLM call fails
            print(f"Warning: LLM call failed: {e}")
            return ""

    def _get_fallback_email_subjects(self) -> List[str]:
        """Fallback email templates when LLM is not available."""
        return [
            "RE: {project} - Sprint Review Meeting Tomorrow",
            "URGENT: Production deployment approval needed",
            "{project} - Weekly Status Update",
            "Question about API integration",
            "Meeting Notes: {project} Planning Session",
            "Code Review Request: PR #{pr_num}",
            "Bug Report: {feature} not working in production",
            "Client Feedback: {project}",
            "Team Standup - Action Items",
            "Performance Review Discussion",
        ]

    async def generate_emails(self, count: int, hours: int = 168) -> List[Dict]:
        """Generate synthetic emails using LLM."""
        emails = []
        now = datetime.now()

        # Generate all email subjects in bulk using LLM (only if enabled)
        if self.use_llm:
            projects_list = ", ".join([p["name"] for p in self.projects])
            team_list = ", ".join([f"{m['name']} ({m['role']})" for m in self.team_members])

            prompt = f"""Generate {count} realistic work email subjects for a software development company.
Context:
- Projects: {projects_list}
- Team: {team_list}
- Mix of urgent/normal emails, project updates, code reviews, bugs, meetings, client feedback
- Make them feel authentic and varied

Return ONLY a JSON array of {count} email subjects, nothing else.
Example format: ["Subject 1", "Subject 2", ...]"""

            llm_response = await self._call_llm(prompt, max_tokens=800)

            try:
                subjects = json.loads(llm_response)
            except:
                # Fallback to template-based if JSON parsing fails
                subjects = [random.choice(self._get_fallback_email_subjects()).format(
                    project=random.choice(self.projects)["name"],
                    pr_num=random.randint(100, 999),
                    feature=random.choice(["Dashboard", "API", "Authentication", "Reports"])
                ) for _ in range(count)]
        else:
            subjects = [random.choice(self._get_fallback_email_subjects()).format(
                project=random.choice(self.projects)["name"],
                pr_num=random.randint(100, 999),
                feature=random.choice(["Dashboard", "API", "Authentication", "Reports"])
            ) for _ in range(count)]

        for i in range(count):
            timestamp = now - timedelta(
                hours=random.randint(0, hours),
                minutes=random.randint(0, 59)
            )

            project = random.choice(self.projects)
            sender = random.choice(self.team_members)
            subject = subjects[i] if i < len(subjects) else f"Update on {project['name']}"

            is_urgent = any(word in subject.upper() for word in ["URGENT", "CRITICAL", "ASAP", "IMPORTANT"])
            is_read = random.random() < 0.7

            # Generate body snippet using LLM
            snippet = await self._generate_email_body_snippet_llm(subject, project, sender)

            email = {
                "id": str(uuid.uuid4()),
                "source": random.choice(["gmail", "zoho"]),
                "timestamp": timestamp.isoformat(),
                "subject": subject,
                "sender": f"{sender['name']} <{sender['email']}>",
                "recipients": [self.user_email],
                "snippet": snippet,
                "is_read": is_read,
                "has_attachments": random.random() < 0.2,
                "labels": self._generate_email_labels(is_urgent, is_read),
                "priority": "urgent" if is_urgent else ("high" if random.random() < 0.2 else "normal"),
                "project": project["name"],  # Add project for grouping
                "tags": [project["name"]],   # Also add as tags
            }
            emails.append(email)

        return emails

    async def _generate_email_body_snippet_llm(self, subject: str, project: Dict, sender: Dict) -> str:
        """Generate realistic email body snippet using LLM."""
        if self.use_llm:
            prompt = f"""Write a realistic 1-2 sentence email preview/snippet for this email.

Subject: {subject}
From: {sender['name']} ({sender['role']})
Project: {project['name']}
Recipient: {self.user_name}

Make it sound natural and professional. Return ONLY the email snippet text, nothing else."""

            snippet = await self._call_llm(prompt, max_tokens=150)
            if snippet:
                return snippet

        # Fallback to template-based
        fallback_snippets = [
            f"Hi {self.user_name}, I wanted to follow up on {project['name']}. Can we schedule a quick call to discuss the next steps?",
            f"Quick update on {project['name']}: we've completed the authentication module and are moving on to the dashboard.",
            f"I reviewed your code and have a few suggestions. The overall approach looks good, but we should optimize the database queries.",
            f"The client has requested some changes to the timeline. Let's discuss in our next meeting.",
            f"Attached is the updated design mockup. Please review and share your feedback by EOD.",
            f"FYI - the production deployment is scheduled for tomorrow at 10 AM. Please be available for monitoring.",
            f"Great progress this week! The demo went really well. Client is excited about the new features.",
            f"I'm stuck on implementing the payment integration. Do you have any experience with {random.choice(['Stripe', 'PayPal', 'Razorpay'])} API?",
        ]
        return random.choice(fallback_snippets)

    def _generate_email_labels(self, is_urgent: bool, is_read: bool) -> List[str]:
        """Generate Gmail-style labels."""
        labels = ["INBOX"]
        if not is_read:
            labels.append("UNREAD")
        if is_urgent:
            labels.append("IMPORTANT")
        if random.random() < 0.3:
            labels.append(random.choice(["CATEGORY_PERSONAL", "CATEGORY_UPDATES", "CATEGORY_FORUMS"]))
        return labels

    async def generate_slack_messages(self, count: int, hours: int = 168) -> List[Dict]:
        """Generate synthetic Slack messages using LLM."""
        messages = []
        now = datetime.now()

        channels = ["#general", "#engineering", "#product", "#random", "#alerts"]

        # Generate all Slack messages in bulk using LLM
        if self.openrouter_api_key:
            projects_list = ", ".join([p["name"] for p in self.projects])
            team_list = ", ".join([m['name'] for m in self.team_members])

            prompt = f"""Generate {count} realistic Slack messages for a software development team.
Context:
- Projects: {projects_list}
- Team: {team_list}
- Channels: {", ".join(channels)}
- Mix of: code reviews, deployment updates, questions, blockers, celebrations, meeting reminders

Return ONLY a JSON array of {count} message texts, nothing else.
Example format: ["Message 1", "Message 2", ...]"""

            llm_response = await self._call_llm(prompt, max_tokens=800)

            try:
                message_contents = json.loads(llm_response)
            except:
                # Fallback to template-based if JSON parsing fails
                message_contents = [random.choice(self._get_fallback_slack_messages()).format(
                    user=self.user_name.split()[0],
                    project=random.choice(self.projects)["name"],
                    url=f"https://app.example.com/feature/{random.randint(1, 100)}"
                ) for _ in range(count)]
        else:
            message_contents = [random.choice(self._get_fallback_slack_messages()).format(
                user=self.user_name.split()[0],
                project=random.choice(self.projects)["name"],
                url=f"https://app.example.com/feature/{random.randint(1, 100)}"
            ) for _ in range(count)]

        for i in range(count):
            timestamp = now - timedelta(
                hours=random.randint(0, hours),
                minutes=random.randint(0, 59)
            )

            project = random.choice(self.projects)
            sender = random.choice(self.team_members)
            content = message_contents[i] if i < len(message_contents) else f"Update on {project['name']}"
            channel = random.choice(channels)

            message = {
                "id": str(uuid.uuid4()),
                "source": "slack",
                "timestamp": timestamp.isoformat(),
                "channel": channel,
                "sender": sender["name"],
                "content": content,
                "thread_id": str(uuid.uuid4()) if random.random() < 0.3 else None,
                "reactions": self._generate_reactions() if random.random() < 0.4 else [],
                "project": project["name"],  # Add project for grouping
                "tags": [project["name"]],   # Also add as tags
            }
            messages.append(message)

        return messages

    def _get_fallback_slack_messages(self) -> List[str]:
        """Fallback Slack message templates when LLM is not available."""
        return [
            "Hey @{user}, can you review this PR when you get a chance?",
            "The deployment to staging is complete. Ready for testing.",
            "Who's free for a quick sync on {project}?",
            "Just pushed a fix for the authentication bug",
            "Client called - they want to discuss the timeline",
            "Great work on the demo today team! 🎉",
            "Does anyone know why the build is failing?",
            "Reminder: Sprint planning at 2 PM",
            "I'm blocked on the API integration. Anyone can help?",
            "The new feature is live! Check it out: {url}",
        ]

    def _generate_reactions(self) -> List[str]:
        """Generate Slack reactions."""
        reactions = ["👍", "🎉", "👀", "✅", "🚀", "💯"]
        return random.sample(reactions, k=random.randint(1, 3))

    async def generate_tasks(self, count: int, hours: int = 168) -> List[Dict]:
        """Generate synthetic ClickUp/project management tasks using LLM with dependencies."""
        tasks = []
        now = datetime.now()

        statuses = ["todo", "in_progress", "in_review", "done", "blocked"]
        priorities = ["low", "normal", "high", "urgent"]

        # Generate all task titles in bulk using LLM
        if self.openrouter_api_key:
            projects_list = ", ".join([p["name"] for p in self.projects])

            prompt = f"""Generate {count} realistic task titles for project management (ClickUp-style).
Context:
- Projects: {projects_list}
- Mix of: feature development, bug fixes, testing, documentation, refactoring, deployment, design work

Return ONLY a JSON array of {count} task titles, nothing else.
Example format: ["Task title 1", "Task title 2", ...]"""

            llm_response = await self._call_llm(prompt, max_tokens=800)

            try:
                task_titles = json.loads(llm_response)
            except:
                # Fallback to template-based if JSON parsing fails
                task_titles = [random.choice(self._get_fallback_task_titles()).format(
                    feature=random.choice(["Dashboard", "API", "Authentication", "Reports"]),
                    component=random.choice(["UserService", "PaymentModule", "Database", "Frontend"]),
                    project=random.choice([p["name"] for p in self.projects])
                ) for _ in range(count)]
        else:
            task_titles = [random.choice(self._get_fallback_task_titles()).format(
                feature=random.choice(["Dashboard", "API", "Authentication", "Reports"]),
                component=random.choice(["UserService", "PaymentModule", "Database", "Frontend"]),
                project=random.choice([p["name"] for p in self.projects])
            ) for _ in range(count)]

        for i in range(count):
            timestamp = now - timedelta(
                hours=random.randint(0, hours),
                minutes=random.randint(0, 59)
            )

            project = random.choice(self.projects)
            assignee = random.choice(self.team_members) if random.random() < 0.8 else None
            title = task_titles[i] if i < len(task_titles) else f"Update {project['name']}"

            status = random.choice(statuses)
            priority = random.choice(priorities)

            # Future due date
            due_date = (now + timedelta(days=random.randint(1, 30))).isoformat() if random.random() < 0.7 else None

            # Estimated effort (hours)
            estimated_effort = random.choice([2, 4, 8, 16, 24, 40])

            task = {
                "id": f"TASK-{random.randint(1000, 9999)}",
                "source": "clickup",
                "timestamp": timestamp.isoformat(),
                "updated_at": timestamp.isoformat(),
                "title": title,
                "status": status,
                "priority": priority,
                "assignee": assignee if assignee else None,  # Store full dict
                "assignee_email": assignee["email"] if assignee else None,
                "project": project["name"],
                "sprint": f"Sprint {random.randint(1, 10)}" if random.random() < 0.6 else None,
                "due_date": due_date,
                "estimated_effort": estimated_effort,
                "description": f"Implement {title.lower()} as part of {project['name']}",
                # Add dependencies (will be populated in post-processing)
                "blocks": [],
                "depends_on": [],
            }
            tasks.append(task)

        # Create some blocking relationships (20% of tasks block others)
        for i in range(len(tasks)):
            if random.random() < 0.2 and i < len(tasks) - 1:
                # This task blocks 1-2 future tasks
                num_blocked = random.randint(1, min(2, len(tasks) - i - 1))
                blocked_indices = random.sample(range(i + 1, len(tasks)), num_blocked)
                for j in blocked_indices:
                    tasks[i]["blocks"].append(tasks[j]["id"])
                    tasks[j]["depends_on"].append(tasks[i]["id"])
                    # If a task is blocked, set its status to blocked
                    if tasks[i]["status"] in ["todo", "in_progress"] and random.random() < 0.5:
                        tasks[j]["status"] = "blocked"

        return tasks

    def _get_fallback_task_titles(self) -> List[str]:
        """Fallback task title templates when LLM is not available."""
        return [
            "Implement user authentication flow",
            "Fix bug in payment processing",
            "Add analytics dashboard",
            "Update API documentation",
            "Optimize database queries",
            "Design new landing page",
            "Write unit tests for {feature}",
            "Deploy to production",
            "Client demo preparation",
            "Code refactoring - {component}",
            "Security audit for {project}",
            "Performance optimization",
        ]

    async def generate_meetings(self, count: int, hours: int = 168) -> List[Dict]:
        """Generate synthetic Zoom/calendar meetings using LLM."""
        meetings = []
        now = datetime.now()

        # Generate all meeting titles and agendas in bulk using LLM
        if self.openrouter_api_key:
            projects_list = ", ".join([p["name"] for p in self.projects])
            clients_list = ", ".join([c["name"] for c in self.clients])

            prompt = f"""Generate {count} realistic meeting titles and agendas for a software development team.
Context:
- Projects: {projects_list}
- Clients: {clients_list}
- Mix of: sprint planning, client syncs, standups, architecture reviews, demos, retrospectives

Return ONLY a JSON array of {count} objects with "title" and "agenda" fields.
Example format: [{{"title": "Meeting title", "agenda": "Agenda text"}}, ...]"""

            llm_response = await self._call_llm(prompt, max_tokens=1000)

            try:
                meeting_data = json.loads(llm_response)
            except:
                # Fallback to template-based if JSON parsing fails
                meeting_data = []
                for _ in range(count):
                    project = random.choice(self.projects)
                    client = random.choice(self.clients) if project["type"] == "client" else None
                    title_template = random.choice(self._get_fallback_meeting_titles())
                    meeting_data.append({
                        "title": title_template.format(
                            project=project["name"],
                            client=client["name"] if client else "Team"
                        ),
                        "agenda": f"Discuss {project['name']} progress and next steps"
                    })
        else:
            meeting_data = []
            for _ in range(count):
                project = random.choice(self.projects)
                client = random.choice(self.clients) if project["type"] == "client" else None
                title_template = random.choice(self._get_fallback_meeting_titles())
                meeting_data.append({
                    "title": title_template.format(
                        project=project["name"],
                        client=client["name"] if client else "Team"
                    ),
                    "agenda": f"Discuss {project['name']} progress and next steps"
                })

        for i in range(count):
            start_time = now - timedelta(
                hours=random.randint(0, hours),
                minutes=random.randint(0, 59)
            )

            duration = random.choice([30, 60, 90])
            end_time = start_time + timedelta(minutes=duration)

            project = random.choice(self.projects)
            client = random.choice(self.clients) if project["type"] == "client" else None

            meeting_info = meeting_data[i] if i < len(meeting_data) else {
                "title": f"{project['name']} - Team Meeting",
                "agenda": f"Discuss {project['name']} progress"
            }

            participants = random.sample(self.team_members, k=random.randint(2, 5))
            if client:
                participants.append({"name": client["contact"], "email": f"{client['contact'].lower().replace(' ', '.')}@{client['name'].lower().replace(' ', '')}.com", "role": "Client"})

            meeting = {
                "id": str(random.randint(10000000000, 99999999999)),
                "source": "zoom",
                "timestamp": start_time.isoformat(),
                "title": meeting_info.get("title", f"{project['name']} - Meeting"),
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "duration_minutes": duration,
                "participants": participants,  # Store full participant dicts
                "participant_names": [p["name"] for p in participants],  # Also store names for compatibility
                "recording_url": f"https://zoom.us/rec/{uuid.uuid4()}" if random.random() < 0.3 else None,
                "agenda": meeting_info.get("agenda", f"Discuss {project['name']} progress"),
                "project": project["name"],  # Add project for grouping
                "tags": [project["name"]],   # Also add as tags
            }
            meetings.append(meeting)

        return meetings

    def _get_fallback_meeting_titles(self) -> List[str]:
        """Fallback meeting title templates when LLM is not available."""
        return [
            "{project} - Sprint Planning",
            "Client Sync: {client}",
            "Technical Architecture Review",
            "Team Standup",
            "Performance Review: Q1 2026",
            "Product Roadmap Discussion",
            "Bug Triage Meeting",
            "Design Review Session",
        ]

    async def generate_documents(self, count: int, hours: int = 168) -> List[Dict]:
        """Generate synthetic Google Drive/document activities using LLM."""
        documents = []
        now = datetime.now()

        doc_types = [
            ("Requirements Document", "docx"),
            ("Design Mockup", "figma"),
            ("Project Plan", "xlsx"),
            ("Technical Spec", "pdf"),
            ("Meeting Notes", "docx"),
            ("Architecture Diagram", "png"),
        ]

        # Generate all document names in bulk using LLM
        if self.openrouter_api_key:
            projects_list = ", ".join([p["name"] for p in self.projects])

            prompt = f"""Generate {count} realistic document/file names for a software development project.
Context:
- Projects: {projects_list}
- Types: requirements docs, design mockups, plans, technical specs, meeting notes, diagrams

Return ONLY a JSON array of {count} document names (without file extensions), nothing else.
Example format: ["Document name 1", "Document name 2", ...]"""

            llm_response = await self._call_llm(prompt, max_tokens=600)

            try:
                doc_names = json.loads(llm_response)
            except:
                # Fallback to template-based if JSON parsing fails
                doc_names = [f"{random.choice(self.projects)['name']} - {doc_type}" for doc_type, _ in random.choices(doc_types, k=count)]
        else:
            doc_names = [f"{random.choice(self.projects)['name']} - {doc_type}" for doc_type, _ in random.choices(doc_types, k=count)]

        for i in range(count):
            timestamp = now - timedelta(
                hours=random.randint(0, hours),
                minutes=random.randint(0, 59)
            )

            project = random.choice(self.projects)
            modifier = random.choice(self.team_members)
            doc_type, extension = random.choice(doc_types)

            doc_name = doc_names[i] if i < len(doc_names) else f"{project['name']} - {doc_type}"

            document = {
                "id": str(uuid.uuid4()),
                "source": random.choice(["google_drive", "notion"]),
                "timestamp": timestamp.isoformat(),
                "modified_at": timestamp.isoformat(),
                "name": f"{doc_name}.{extension}",
                "type": extension,
                "modified_by": modifier["name"],
                "url": f"https://drive.google.com/file/{uuid.uuid4()}",
                "size_bytes": random.randint(1024, 10485760),  # 1KB to 10MB
                "project": project["name"],  # Add project for grouping
                "tags": [project["name"]],   # Also add as tags
            }
            documents.append(document)

        return documents

    async def generate_realistic_work_graph(self, user_email: str, user_id: str = None) -> Dict:
        """
        Generate realistic work scenario with meaningful relationships.

        Scenario: 3 projects, 8 people, 30 tasks with real dependencies

        Projects:
        1. "Intellibooks Platform v2.0" (active, healthy)
        2. "Client Portal Integration" (active, at_risk)
        3. "Internal DevOps Automation" (active, critical)

        This creates:
        - Task BLOCKS Task chains
        - Person DEPENDS_ON Person relationships
        - Project DEPENDS_ON Project relationships
        - Realistic capacity issues and bottlenecks

        Args:
            user_email: User's email address
            user_id: User's Clerk ID (if provided, will be assigned to first team member)
        """
        now = datetime.now()

        # Define our 8 team members with roles, capacity, and team assignments
        # If user_id is provided, assign it to the first person (YOU - Tech Lead)
        # Store original IDs for task assignment lookups
        current_user_id = user_id or "rahul_sharma"

        team = [
            {"id": current_user_id, "original_id": "rahul_sharma", "name": "Rahul Sharma", "email": user_email or "rahul.sharma@jaiinfoway.com", "role": "Tech Lead", "capacity": 40, "team_id": "team_product"},
            {"id": "vishal_kumar", "original_id": "vishal_kumar", "name": "Vishal Kumar", "email": "vishal.kumar2@jaiinfoway.com", "role": "Senior Developer", "capacity": 40, "team_id": "team_product"},
            {"id": "vaibhav_srivastava", "original_id": "vaibhav_srivastava", "name": "Vaibhav Srivastava", "email": "vaibhav.srivastava@jaiinfoway.com", "role": "Frontend Developer", "capacity": 40, "team_id": "team_product"},
            {"id": "abhishek_kumar", "original_id": "abhishek_kumar", "name": "Abhishek Kumar", "email": "abhishek.kumar@jaiinfoway.com", "role": "Backend Developer", "capacity": 40, "team_id": "team_product"},
            {"id": "priya_singh", "original_id": "priya_singh", "name": "Priya Singh", "email": "priya.singh@jaiinfoway.com", "role": "Product Manager", "capacity": 40, "team_id": "team_product"},
            {"id": "anita_desai", "original_id": "anita_desai", "name": "Anita Desai", "email": "anita.desai@jaiinfoway.com", "role": "UX Designer", "capacity": 40, "team_id": "team_product"},
            {"id": "amit_patel", "original_id": "amit_patel", "name": "Amit Patel", "email": "amit.patel@jaiinfoway.com", "role": "DevOps Engineer", "capacity": 40, "team_id": "team_infrastructure"},
            {"id": "raguvendra_pandey", "original_id": "raguvendra_pandey", "name": "Raguvendra Pandey", "email": "raghvendra.pandey@jaiinfoway.com", "role": "CTO", "capacity": 20, "team_id": "team_leadership"},  # Leadership has less IC work
        ]

        # Helper function to get team member by original_id (handles both original and user_id)
        def get_person(original_id: str):
            return next((m for m in team if m["original_id"] == original_id), team[0])

        # Define 3 projects with health and deadlines
        projects = [
            {
                "id": "proj_intellibooks_v2",
                "name": "Intellibooks Platform v2.0",
                "status": "active",
                "health": "healthy",
                "owner_id": "rahul_sharma",
                "deadline": (now + timedelta(days=45)).strftime("%Y-%m-%d"),
                "strategic_priority": "critical",
                "completion_percentage": 65,
            },
            {
                "id": "proj_client_portal",
                "name": "Client Portal Integration",
                "status": "active",
                "health": "at_risk",
                "owner_id": "priya_singh",
                "deadline": (now + timedelta(days=10)).strftime("%Y-%m-%d"),
                "strategic_priority": "high",
                "completion_percentage": 40,
                "depends_on_project": "proj_intellibooks_v2",  # Cross-project dependency
            },
            {
                "id": "proj_devops_automation",
                "name": "Internal DevOps Automation",
                "status": "active",
                "health": "critical",
                "owner_id": "amit_patel",
                "deadline": (now + timedelta(days=15)).strftime("%Y-%m-%d"),
                "strategic_priority": "critical",
                "completion_percentage": 30,
            }
        ]

        # Define 30 tasks with realistic blocking chains
        tasks = []

        # PROJECT 1: Intellibooks v2.0 (15 tasks)
        # Critical path: Database → API → Frontend

        # BLOCKER CHAIN 1: The Database Migration blocks everything
        task_db_migration = {
            "id": "TASK-1001",
            "title": "Database Schema Migration v2.0",
            "status": "in_progress",
            "priority": "urgent",
            "assignee_id": "amit_patel",
            "assignee": get_person("amit_patel"),
            "project_id": "proj_intellibooks_v2",
            "project": "Intellibooks Platform v2.0",
            "due_date": (now + timedelta(days=3)).strftime("%Y-%m-%d"),
            "estimated_effort": 16,
            "description": "Migrate database schema to support new features",
            "blocks": ["TASK-1002", "TASK-1003"],  # Blocks API and backend work
            "depends_on": [],
            "is_on_critical_path": True,
        }
        tasks.append(task_db_migration)

        # BLOCKED BY DATABASE
        task_api_refactor = {
            "id": "TASK-1002",
            "title": "API Authentication Refactoring",
            "status": "blocked",
            "priority": "urgent",
            "assignee_id": "abhishek_kumar",
            "assignee": get_person("abhishek_kumar"),
            "project_id": "proj_intellibooks_v2",
            "project": "Intellibooks Platform v2.0",
            "due_date": (now + timedelta(days=7)).strftime("%Y-%m-%d"),
            "estimated_effort": 12,
            "description": "Refactor API authentication to use new database schema",
            "blocks": ["TASK-1005", "TASK-2001"],  # Blocks frontend AND client portal
            "depends_on": ["TASK-1001"],
            "blocker_task_id": "TASK-1001",
            "is_on_critical_path": True,
        }
        tasks.append(task_api_refactor)

        task_backend_services = {
            "id": "TASK-1003",
            "title": "Backend Services Update",
            "status": "blocked",
            "priority": "high",
            "assignee_id": "vishal_kumar",
            "assignee": get_person("vishal_kumar"),
            "project_id": "proj_intellibooks_v2",
            "project": "Intellibooks Platform v2.0",
            "due_date": (now + timedelta(days=10)).strftime("%Y-%m-%d"),
            "estimated_effort": 20,
            "description": "Update backend services to work with new database",
            "blocks": ["TASK-1006"],
            "depends_on": ["TASK-1001"],
            "blocker_task_id": "TASK-1001",
            "is_on_critical_path": False,
        }
        tasks.append(task_backend_services)

        # BLOCKED BY API
        task_frontend_integration = {
            "id": "TASK-1005",
            "title": "Frontend Dashboard Integration",
            "status": "blocked",
            "priority": "high",
            "assignee_id": "vaibhav_srivastava",
            "assignee": get_person("vaibhav_srivastava"),
            "project_id": "proj_intellibooks_v2",
            "project": "Intellibooks Platform v2.0",
            "due_date": (now + timedelta(days=14)).strftime("%Y-%m-%d"),
            "estimated_effort": 16,
            "description": "Integrate new API with frontend dashboard",
            "blocks": ["TASK-1008"],
            "depends_on": ["TASK-1002"],
            "blocker_task_id": "TASK-1002",
            "is_on_critical_path": True,
        }
        tasks.append(task_frontend_integration)

        # More Intellibooks tasks (not blocked, various statuses)
        intellibooks_tasks = [
            {
                "id": "TASK-1004",
                "title": "UI/UX Design for Settings Page",
                "status": "in_progress",
                "priority": "normal",
                "assignee_id": "anita_desai",
                "assignee": get_person("anita_desai"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=5)).strftime("%Y-%m-%d"),
                "estimated_effort": 12,
                "description": "Design new settings page UI",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-1006",
                "title": "Email Notification System",
                "status": "blocked",
                "priority": "normal",
                "assignee_id": "vishal_kumar",
                "assignee": get_person("vishal_kumar"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=20)).strftime("%Y-%m-%d"),
                "estimated_effort": 8,
                "description": "Build email notification system",
                "blocks": [],
                "depends_on": ["TASK-1003"],
                "blocker_task_id": "TASK-1003",
            },
            {
                "id": "TASK-1007",
                "title": "Unit Tests for Core Modules",
                "status": "in_progress",
                "priority": "normal",
                "assignee_id": "abhishek_kumar",
                "assignee": get_person("abhishek_kumar"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=12)).strftime("%Y-%m-%d"),
                "estimated_effort": 10,
                "description": "Write comprehensive unit tests",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-1008",
                "title": "User Acceptance Testing",
                "status": "blocked",
                "priority": "high",
                "assignee_id": "priya_singh",
                "assignee": get_person("priya_singh"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=18)).strftime("%Y-%m-%d"),
                "estimated_effort": 6,
                "description": "Conduct UAT with beta users",
                "blocks": [],
                "depends_on": ["TASK-1005"],
                "blocker_task_id": "TASK-1005",
            },
            {
                "id": "TASK-1009",
                "title": "Performance Optimization",
                "status": "todo",
                "priority": "normal",
                "assignee_id": "rahul_sharma",
                "assignee": get_person("rahul_sharma"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=25)).strftime("%Y-%m-%d"),
                "estimated_effort": 14,
                "description": "Optimize application performance",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-1010",
                "title": "Documentation Update",
                "status": "in_progress",
                "priority": "low",
                "assignee_id": "vaibhav_srivastava",
                "assignee": get_person("vaibhav_srivastava"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=30)).strftime("%Y-%m-%d"),
                "estimated_effort": 4,
                "description": "Update technical documentation",
                "blocks": [],
                "depends_on": [],
            },
        ]
        tasks.extend(intellibooks_tasks)

        # PROJECT 2: Client Portal (10 tasks) - DEPENDS ON Intellibooks API

        task_client_portal_login = {
            "id": "TASK-2001",
            "title": "Client Portal Login Page",
            "status": "blocked",
            "priority": "urgent",
            "assignee_id": "vaibhav_srivastava",
            "assignee": get_person("vaibhav_srivastava"),
            "project_id": "proj_client_portal",
            "project": "Client Portal Integration",
            "due_date": (now + timedelta(days=5)).strftime("%Y-%m-%d"),
            "estimated_effort": 8,
            "description": "Build login page using Intellibooks API",
            "blocks": ["TASK-2002", "TASK-2003"],
            "depends_on": ["TASK-1002"],  # Cross-project dependency!
            "blocker_task_id": "TASK-1002",
            "is_on_critical_path": True,
        }
        tasks.append(task_client_portal_login)

        task_client_dashboard = {
            "id": "TASK-2002",
            "title": "Client Dashboard View",
            "status": "blocked",
            "priority": "urgent",
            "assignee_id": "vaibhav_srivastava",
            "assignee": get_person("vaibhav_srivastava"),
            "project_id": "proj_client_portal",
            "project": "Client Portal Integration",
            "due_date": (now + timedelta(days=8)).strftime("%Y-%m-%d"),
            "estimated_effort": 12,
            "description": "Build main dashboard for clients",
            "blocks": ["TASK-2005"],
            "depends_on": ["TASK-2001"],
            "blocker_task_id": "TASK-2001",
            "is_on_critical_path": True,
        }
        tasks.append(task_client_dashboard)

        # More client portal tasks
        client_portal_tasks = [
            {
                "id": "TASK-2003",
                "title": "Client Data API Integration",
                "status": "blocked",
                "priority": "high",
                "assignee_id": "abhishek_kumar",
                "assignee": get_person("abhishek_kumar"),
                "project_id": "proj_client_portal",
                "project": "Client Portal Integration",
                "due_date": (now + timedelta(days=7)).strftime("%Y-%m-%d"),
                "estimated_effort": 10,
                "description": "Integrate client data APIs",
                "blocks": [],
                "depends_on": ["TASK-2001"],
                "blocker_task_id": "TASK-2001",
            },
            {
                "id": "TASK-2004",
                "title": "Client Portal UI Design",
                "status": "in_progress",
                "priority": "high",
                "assignee_id": "anita_desai",
                "assignee": get_person("anita_desai"),
                "project_id": "proj_client_portal",
                "project": "Client Portal Integration",
                "due_date": (now + timedelta(days=4)).strftime("%Y-%m-%d"),
                "estimated_effort": 8,
                "description": "Design client portal UI/UX",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-2005",
                "title": "Client Demo Preparation",
                "status": "blocked",
                "priority": "urgent",
                "assignee_id": "priya_singh",
                "assignee": get_person("priya_singh"),
                "project_id": "proj_client_portal",
                "project": "Client Portal Integration",
                "due_date": (now + timedelta(days=9)).strftime("%Y-%m-%d"),
                "estimated_effort": 4,
                "description": "Prepare demo for client stakeholders",
                "blocks": [],
                "depends_on": ["TASK-2002"],
                "blocker_task_id": "TASK-2002",
            },
        ]
        tasks.extend(client_portal_tasks)

        # PROJECT 3: DevOps Automation (5 tasks) - CRITICAL, blocking other projects

        devops_tasks = [
            {
                "id": "TASK-3001",
                "title": "CI/CD Pipeline Setup",
                "status": "in_progress",
                "priority": "critical",
                "assignee_id": "amit_patel",
                "assignee": get_person("amit_patel"),
                "project_id": "proj_devops_automation",
                "project": "Internal DevOps Automation",
                "due_date": (now + timedelta(days=6)).strftime("%Y-%m-%d"),
                "estimated_effort": 20,
                "description": "Setup automated CI/CD pipeline",
                "blocks": ["TASK-3002"],
                "depends_on": [],
                "is_on_critical_path": True,
            },
            {
                "id": "TASK-3002",
                "title": "Infrastructure Monitoring",
                "status": "blocked",
                "priority": "high",
                "assignee_id": "amit_patel",
                "assignee": get_person("amit_patel"),
                "project_id": "proj_devops_automation",
                "project": "Internal DevOps Automation",
                "due_date": (now + timedelta(days=12)).strftime("%Y-%m-%d"),
                "estimated_effort": 12,
                "description": "Setup infrastructure monitoring tools",
                "blocks": [],
                "depends_on": ["TASK-3001"],
                "blocker_task_id": "TASK-3001",
            },
            {
                "id": "TASK-3003",
                "title": "Backup Automation",
                "status": "todo",
                "priority": "normal",
                "assignee_id": "amit_patel",
                "assignee": get_person("amit_patel"),
                "project_id": "proj_devops_automation",
                "project": "Internal DevOps Automation",
                "due_date": (now + timedelta(days=18)).strftime("%Y-%m-%d"),
                "estimated_effort": 8,
                "description": "Automate database backups",
                "blocks": [],
                "depends_on": [],
            },
        ]
        tasks.extend(devops_tasks)

        # Overload Rahul (Tech Lead) with too many tasks (create capacity issue)
        rahul_overload_tasks = [
            {
                "id": "TASK-4001",
                "title": "Code Review: Frontend PRs",
                "status": "in_progress",
                "priority": "high",
                "assignee_id": "rahul_sharma",
                "assignee": get_person("rahul_sharma"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=2)).strftime("%Y-%m-%d"),
                "estimated_effort": 6,
                "description": "Review all pending frontend pull requests",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-4002",
                "title": "Architecture Review for Q2",
                "status": "in_progress",
                "priority": "high",
                "assignee_id": "rahul_sharma",
                "assignee": get_person("rahul_sharma"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=5)).strftime("%Y-%m-%d"),
                "estimated_effort": 8,
                "description": "Review architecture plans for Q2",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-4003",
                "title": "Client Technical Presentation",
                "status": "in_progress",
                "priority": "high",
                "assignee_id": "rahul_sharma",
                "assignee": get_person("rahul_sharma"),
                "project_id": "proj_client_portal",
                "project": "Client Portal Integration",
                "due_date": (now + timedelta(days=4)).strftime("%Y-%m-%d"),
                "estimated_effort": 4,
                "description": "Present technical approach to client",
                "blocks": [],
                "depends_on": [],
            },
            {
                "id": "TASK-4004",
                "title": "Team Performance Reviews",
                "status": "todo",
                "priority": "normal",
                "assignee_id": "rahul_sharma",
                "assignee": get_person("rahul_sharma"),
                "project_id": "proj_intellibooks_v2",
                "project": "Intellibooks Platform v2.0",
                "due_date": (now + timedelta(days=7)).strftime("%Y-%m-%d"),
                "estimated_effort": 12,
                "description": "Conduct mid-year performance reviews",
                "blocks": [],
                "depends_on": [],
            },
        ]
        tasks.extend(rahul_overload_tasks)

        # Add timestamps to all tasks
        for task in tasks:
            if "timestamp" not in task:
                task["timestamp"] = (now - timedelta(days=random.randint(1, 14))).isoformat()
            if "updated_at" not in task:
                task["updated_at"] = task["timestamp"]
            if "source" not in task:
                task["source"] = "clickup"
            if "assignee_email" not in task:
                task["assignee_email"] = task.get("assignee", {}).get("email")

        return {
            "team": team,
            "projects": projects,
            "tasks": tasks,
            "metadata": {
                "scenario": "realistic_work_graph",
                "generated_at": now.isoformat(),
                "is_synthetic": True,
                "total_people": len(team),
                "total_projects": len(projects),
                "total_tasks": len(tasks),
                "total_blocking_relationships": sum(1 for t in tasks if t.get("blocks")),
                "overloaded_people": 1,  # Rahul
                "critical_path_tasks": sum(1 for t in tasks if t.get("is_on_critical_path")),
            }
        }

    async def generate_full_context(self, hours: int = 168) -> Dict:
        """Generate complete synthetic context matching MCP/Nango format."""
        # OPTIMIZED: Minimal counts to test all UI features quickly
        # Old: 60-86 activities, now: 15-20 activities (70% reduction)
        email_count = 5       # Was: 25-35, now: 5 (enough to test email timeline, urgent filter)
        message_count = 4     # Was: 12-18, now: 4 (enough to test chat sources)
        task_count = 4        # Was: 14-20, now: 4 (enough to test todo/in_progress/done/blocked)
        meeting_count = 2     # Was: 2-5, now: 2 (enough to test meeting cards)
        document_count = 2    # Was: 3-8, now: 2 (enough to test document activity)

        # Generate all data asynchronously
        emails = await self.generate_emails(email_count, hours)
        chats = await self.generate_slack_messages(message_count, hours)
        tasks = await self.generate_tasks(task_count, hours)
        meetings = await self.generate_meetings(meeting_count, hours)
        documents = await self.generate_documents(document_count, hours)

        return {
            "emails": emails,
            "chats": chats,
            "tasks": tasks,
            "meetings": meetings,
            "documents": documents,
            "metadata": {
                "generated_at": datetime.now().isoformat(),
                "time_range_hours": hours,
                "is_synthetic": True,
                "user_email": self.user_email,
            }
        }
