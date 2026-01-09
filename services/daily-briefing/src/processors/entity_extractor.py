"""Extract entities from activities using LLM."""

import logging
import json
import anthropic
import httpx
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class EntityExtractor:
    """Extracts people, projects, clients, and topics from activities using Claude."""

    def __init__(self, api_key: str, use_openrouter: bool = False, openrouter_model: str = "anthropic/claude-sonnet-4"):
        """Initialize entity extractor.

        Args:
            api_key: API key (Anthropic or OpenRouter)
            use_openrouter: Whether to use OpenRouter instead of direct Anthropic API
            openrouter_model: Model to use when using OpenRouter
        """
        self.use_openrouter = use_openrouter
        self.openrouter_model = openrouter_model

        if use_openrouter:
            self.api_key = api_key
            self.client = None
        else:
            self.client = anthropic.Anthropic(api_key=api_key)
            self.api_key = None

    async def extract_entities_from_activity(self, activity: dict) -> dict:
        """Extract entities from a single activity.

        Args:
            activity: Activity dict with type and data

        Returns:
            Dict with people, projects, clients, topics, task_references
        """
        try:
            # Build text content based on activity type
            text_content = self._build_text_for_extraction(activity)

            # Skip if content is empty (return empty entities)
            if not text_content or not text_content.strip():
                logger.warning(f"Empty content for activity {activity.get('id')}, skipping entity extraction")
                return self._empty_entities()

            # Call Claude to extract entities
            prompt = f"""Extract structured entities from this work communication:

{text_content}

Return a JSON object with these exact fields (use empty arrays if nothing found):
{{
  "people": [
    {{"name": "Full Name", "email": "email@company.com", "role": "Job Title"}}
  ],
  "projects": [
    {{"name": "Project Name", "type": "internal or client"}}
  ],
  "clients": [
    {{"name": "Client/Company Name", "contact": "Contact Person"}}
  ],
  "topics": ["keyword1", "keyword2"],
  "task_references": ["JIRA-123", "TECH-456"]
}}

Rules:
- Only include explicitly mentioned entities
- For people: extract name, email (if present), role (if clear)
- For projects: look for project names like "Project Phoenix", "Acme deal"
- For clients: external companies mentioned
- For topics: main subjects/keywords (max 5)
- For task_references: look for patterns like JIRA-123, TECH-456, ENG-789, #123

Return ONLY valid JSON, no other text."""

            if self.use_openrouter:
                # Use OpenRouter API
                async with httpx.AsyncClient() as http_client:
                    response = await http_client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json"
                        },
                        json={
                            "model": self.openrouter_model,
                            "messages": [{"role": "user", "content": prompt}],
                            "max_tokens": 1024
                        },
                        timeout=30.0
                    )
                    response.raise_for_status()
                    result = response.json()
                    entities_text = result["choices"][0]["message"]["content"].strip()
            else:
                # Use direct Anthropic API
                response = self.client.messages.create(
                    model="claude-sonnet-4-5-20250929",
                    max_tokens=1024,
                    messages=[{"role": "user", "content": prompt}]
                )
                entities_text = response.content[0].text.strip()

            # Handle markdown code blocks if present
            if entities_text.startswith("```"):
                entities_text = entities_text.split("```")[1]
                if entities_text.startswith("json"):
                    entities_text = entities_text[4:]
                entities_text = entities_text.strip()

            entities = json.loads(entities_text)

            # Ensure all required keys exist
            return {
                "people": entities.get("people", []),
                "projects": entities.get("projects", []),
                "clients": entities.get("clients", []),
                "topics": entities.get("topics", []),
                "task_references": entities.get("task_references", [])
            }

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.error(f"Response was: {entities_text[:500]}")
            return self._empty_entities()
        except Exception as e:
            logger.error(f"Entity extraction failed for activity {activity.get('id')}: {e}")
            return self._empty_entities()

    def _build_text_for_extraction(self, activity: dict) -> str:
        """Build text content from activity based on type."""
        activity_type = activity.get("activity_type")
        data = activity.get("data", {})

        if activity_type == "email":
            return f"""
Type: Email
Subject: {data.get('subject', '')}
From: {data.get('from', {}).get('name', '')} <{data.get('from', {}).get('email', '')}>
To: {', '.join([f"{r.get('name', '')} <{r.get('email', '')}>" for r in data.get('to', [])])}
CC: {', '.join([f"{r.get('name', '')} <{r.get('email', '')}>" for r in data.get('cc', [])])}
Body Preview: {data.get('body_preview', '')[:500]}
"""

        elif activity_type == "message":
            # Handle both nested and flat data structures
            user_name = ""
            if isinstance(data.get('user'), dict):
                user_name = data.get('user', {}).get('name', '')
            elif isinstance(data.get('sender'), str):
                user_name = data.get('sender', '')

            message_text = data.get('text', '') or data.get('content', '')
            channel = data.get('channel', '')
            mentions = data.get('mentions', [])

            # Skip if message is empty
            if not message_text.strip() and not user_name.strip():
                return ""

            return f"""
Type: Slack/Chat Message
Channel: {channel}
User: {user_name}
Message: {message_text}
Mentions: {', '.join(mentions) if isinstance(mentions, list) else ''}
"""

        elif activity_type == "task":
            # Handle both nested and flat data structures
            project_name = ""
            if isinstance(data.get('project'), dict):
                project_name = data.get('project', {}).get('name', '')
            elif isinstance(data.get('project'), str):
                project_name = data.get('project', '')

            assignee_name = ""
            assignee_email = ""
            if isinstance(data.get('assignee'), dict):
                assignee_name = data.get('assignee', {}).get('name', '')
                assignee_email = data.get('assignee', {}).get('email', '')
            elif isinstance(data.get('assignee'), str):
                assignee_name = data.get('assignee', '')

            return f"""
Type: Task
Title: {data.get('title', '')}
Project: {project_name}
Assignee: {assignee_name} {f'<{assignee_email}>' if assignee_email else ''}
Description: {data.get('description', '')[:500]}
Status: {data.get('status', '')}
Priority: {data.get('priority', '')}
"""

        elif activity_type == "meeting":
            # Handle both list of dicts and list of strings for participants
            participants_list = data.get('participants', [])
            if participants_list and isinstance(participants_list[0], dict):
                participants = ', '.join([
                    f"{p.get('name', '')} <{p.get('email', '')}>"
                    for p in participants_list
                ])
            else:
                participants = ', '.join(participants_list) if isinstance(participants_list, list) else ''

            return f"""
Type: Meeting
Title: {data.get('title', '')}
Participants: {participants}
Agenda: {data.get('agenda', '')}
Transcript: {data.get('transcript_text', '')[:500]}
"""

        else:
            # Generic fallback
            return f"""
Type: {activity_type}
Data: {json.dumps(data, indent=2)[:1000]}
"""

    def _empty_entities(self) -> dict:
        """Return empty entities structure."""
        return {
            "people": [],
            "projects": [],
            "clients": [],
            "topics": [],
            "task_references": []
        }

    async def extract_from_batch(
        self,
        activities: List[dict],
        max_batch_size: int = 10
    ) -> dict:
        """Extract entities from batch of activities and aggregate.

        Args:
            activities: List of activity dicts
            max_batch_size: Process in batches to avoid rate limits

        Returns:
            Aggregated entities with mention counts
        """
        aggregated = {
            "people": {},      # key: email or name
            "projects": {},    # key: project name
            "clients": {},     # key: client name
            "topics": {},      # key: topic keyword
            "task_refs": {}    # key: task ID
        }

        for i, activity in enumerate(activities):
            if i % 10 == 0:
                logger.info(f"Extracting entities from activity {i}/{len(activities)}")

            try:
                entities = await self.extract_entities_from_activity(activity)

                # Aggregate people
                for person in entities.get("people", []):
                    key = person.get("email") or person.get("name")
                    if key:
                        if key not in aggregated["people"]:
                            aggregated["people"][key] = {
                                **person,
                                "mention_count": 1,
                                "first_seen": activity.get("timestamp"),
                                "last_seen": activity.get("timestamp"),
                                "activity_ids": [activity.get("id")]
                            }
                        else:
                            aggregated["people"][key]["mention_count"] += 1
                            aggregated["people"][key]["last_seen"] = activity.get("timestamp")
                            aggregated["people"][key]["activity_ids"].append(activity.get("id"))

                # Aggregate projects
                for project in entities.get("projects", []):
                    key = project.get("name")
                    if key:
                        if key not in aggregated["projects"]:
                            aggregated["projects"][key] = {
                                **project,
                                "mention_count": 1,
                                "activity_ids": [activity.get("id")]
                            }
                        else:
                            aggregated["projects"][key]["mention_count"] += 1
                            aggregated["projects"][key]["activity_ids"].append(activity.get("id"))

                # Aggregate clients
                for client in entities.get("clients", []):
                    key = client.get("name")
                    if key:
                        if key not in aggregated["clients"]:
                            aggregated["clients"][key] = {
                                **client,
                                "mention_count": 1,
                                "activity_ids": [activity.get("id")]
                            }
                        else:
                            aggregated["clients"][key]["mention_count"] += 1
                            aggregated["clients"][key]["activity_ids"].append(activity.get("id"))

                # Aggregate topics
                for topic in entities.get("topics", []):
                    if topic:
                        if topic not in aggregated["topics"]:
                            aggregated["topics"][topic] = {
                                "name": topic,
                                "mention_count": 1,
                                "activity_ids": [activity.get("id")]
                            }
                        else:
                            aggregated["topics"][topic]["mention_count"] += 1
                            aggregated["topics"][topic]["activity_ids"].append(activity.get("id"))

                # Aggregate task references
                for task_ref in entities.get("task_references", []):
                    if task_ref:
                        if task_ref not in aggregated["task_refs"]:
                            aggregated["task_refs"][task_ref] = {
                                "task_id": task_ref,
                                "mention_count": 1,
                                "activity_ids": [activity.get("id")]
                            }
                        else:
                            aggregated["task_refs"][task_ref]["mention_count"] += 1
                            aggregated["task_refs"][task_ref]["activity_ids"].append(activity.get("id"))

                # Store entities back in activity
                activity["entities"] = entities

            except Exception as e:
                logger.error(f"Error processing activity {activity.get('id')}: {e}")
                continue

        logger.info(
            f"Extracted: {len(aggregated['people'])} people, "
            f"{len(aggregated['projects'])} projects, "
            f"{len(aggregated['clients'])} clients, "
            f"{len(aggregated['topics'])} topics, "
            f"{len(aggregated['task_refs'])} task references"
        )

        return aggregated
