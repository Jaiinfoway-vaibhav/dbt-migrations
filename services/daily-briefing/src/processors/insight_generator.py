"""Generate AI-powered insights from activities and correlations."""

import logging
import anthropic
import httpx
import json
from typing import List, Dict, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class InsightGenerator:
    """Generates intelligent insights using Claude over collected data."""

    def __init__(self, api_key: str, use_openrouter: bool = False, openrouter_model: str = "anthropic/claude-sonnet-4"):
        """Initialize insight generator.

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

    async def _call_llm(self, prompt: str, max_tokens: int = 1024) -> str:
        """Call LLM with the given prompt.

        Args:
            prompt: The prompt to send
            max_tokens: Maximum tokens to generate

        Returns:
            LLM response text
        """
        if self.use_openrouter:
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
                        "max_tokens": max_tokens
                    },
                    timeout=30.0
                )
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
        else:
            response = self.client.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text.strip()

    async def generate_insights(
        self,
        activities: List[dict],
        entities: dict,
        correlations: List[dict],
        risks: List[dict]
    ) -> List[dict]:
        """Generate comprehensive insights from collected data.

        Args:
            activities: List of activities
            entities: Extracted entities with counts
            correlations: Detected correlations
            risks: Detected risks

        Returns:
            List of insight dicts
        """
        insights = []

        # Priority insights
        priority_insights = await self._generate_priority_insights(activities)
        insights.extend(priority_insights)

        # Communication pattern insights
        pattern_insights = await self._generate_pattern_insights(
            activities, entities, correlations
        )
        insights.extend(pattern_insights)

        # Add risk insights
        for risk in risks:
            insights.append({
                "type": "risk",
                "title": risk.get("title"),
                "description": risk.get("description"),
                "severity": risk.get("severity"),
                "related_activity_ids": risk.get("activity_ids", []),
                "recommendation": risk.get("recommendation"),
                "metadata": risk
            })

        # Action item insights
        action_insights = await self._extract_action_items(activities)
        insights.extend(action_insights)

        # Trending topic insights
        topic_insights = self._generate_topic_insights(entities)
        insights.extend(topic_insights)

        logger.info(f"Generated {len(insights)} insights")

        return insights

    async def _generate_priority_insights(self, activities: List[dict]) -> List[dict]:
        """Generate insights about high-priority items."""
        insights = []

        # Count urgent/high priority items by type
        urgent_emails = [
            a for a in activities
            if a.get("activity_type") == "email"
            and a.get("data", {}).get("priority") in ["urgent", "high"]
        ]

        urgent_tasks = [
            a for a in activities
            if a.get("activity_type") == "task"
            and a.get("data", {}).get("priority") in ["urgent", "high"]
            and a.get("data", {}).get("status") != "done"
        ]

        if urgent_emails:
            # Use LLM to summarize urgent emails
            summary = await self._summarize_items_with_llm(
                urgent_emails,
                "Summarize the key urgent emails that need attention"
            )

            insights.append({
                "type": "priority",
                "title": f"{len(urgent_emails)} urgent emails require attention",
                "description": summary,
                "severity": "high",
                "related_activity_ids": [e.get("id") for e in urgent_emails],
                "recommendation": "Review and respond to urgent emails first",
                "metadata": {
                    "count": len(urgent_emails),
                    "item_type": "email"
                }
            })

        if urgent_tasks:
            summary = await self._summarize_items_with_llm(
                urgent_tasks,
                "Summarize the key urgent/high priority tasks"
            )

            insights.append({
                "type": "priority",
                "title": f"{len(urgent_tasks)} high-priority tasks pending",
                "description": summary,
                "severity": "high",
                "related_activity_ids": [t.get("id") for t in urgent_tasks],
                "recommendation": "Focus on completing high-priority tasks today",
                "metadata": {
                    "count": len(urgent_tasks),
                    "item_type": "task"
                }
            })

        return insights

    async def _generate_pattern_insights(
        self,
        activities: List[dict],
        entities: dict,
        correlations: List[dict]
    ) -> List[dict]:
        """Generate insights about communication patterns."""
        insights = []

        # Find most frequent collaborators
        people_by_mentions = sorted(
            entities.get("people", {}).values(),
            key=lambda p: p.get("mention_count", 0),
            reverse=True
        )[:5]

        if people_by_mentions:
            top_collaborators = ", ".join([
                f"{p.get('name')} ({p.get('mention_count')} interactions)"
                for p in people_by_mentions
            ])

            insights.append({
                "type": "collaboration",
                "title": "Top collaborators this period",
                "description": f"Most frequent interactions with: {top_collaborators}",
                "severity": "low",
                "related_activity_ids": [],
                "metadata": {
                    "top_people": people_by_mentions
                }
            })

        # Find most active projects
        projects_by_mentions = sorted(
            entities.get("projects", {}).values(),
            key=lambda p: p.get("mention_count", 0),
            reverse=True
        )[:3]

        if projects_by_mentions:
            active_projects = ", ".join([
                f"{p.get('name')} ({p.get('mention_count')} mentions)"
                for p in projects_by_mentions
            ])

            insights.append({
                "type": "project_activity",
                "title": "Most active projects",
                "description": f"Top projects: {active_projects}",
                "severity": "low",
                "related_activity_ids": [],
                "metadata": {
                    "top_projects": projects_by_mentions
                }
            })

        # Check for cross-tool correlations
        task_mentions = [c for c in correlations if c.get("type") == "task_mention"]
        if task_mentions:
            task_ids = list(set([c.get("task_id") for c in task_mentions]))
            insights.append({
                "type": "cross_tool",
                "title": f"{len(task_ids)} tasks discussed across email/Slack",
                "description": f"Tasks frequently referenced: {', '.join(task_ids[:5])}",
                "severity": "medium",
                "related_activity_ids": [c.get("source_activity_id") for c in task_mentions[:10]],
                "recommendation": "Check status of frequently discussed tasks",
                "metadata": {
                    "task_ids": task_ids
                }
            })

        return insights

    async def _extract_action_items(self, activities: List[dict]) -> List[dict]:
        """Extract action items from meetings and emails using LLM."""
        insights = []

        # Find meetings with transcripts or emails with specific patterns
        meetings = [
            a for a in activities
            if a.get("activity_type") == "meeting"
            and a.get("data", {}).get("transcript_text")
        ]

        action_emails = [
            a for a in activities
            if a.get("activity_type") == "email"
            and any(keyword in a.get("data", {}).get("subject", "").lower()
                    for keyword in ["action items", "follow up", "todo", "next steps"])
        ]

        if meetings:
            for meeting in meetings[:3]:  # Process top 3 meetings
                transcript = meeting["data"]["transcript_text"][:2000]

                prompt = f"""Extract action items from this meeting transcript:

{transcript}

Return a JSON list of action items with this format:
[
  {{
    "text": "Send revised timeline document",
    "assigned_to": "sarah@company.com",
    "due_date": "2026-01-02",
    "priority": "high"
  }}
]

Only return the JSON array, no other text."""

                try:
                    action_items_text = await self._call_llm(prompt, max_tokens=1024)

                    # Handle markdown code blocks
                    if action_items_text.startswith("```"):
                        action_items_text = action_items_text.split("```")[1]
                        if action_items_text.startswith("json"):
                            action_items_text = action_items_text[4:]
                        action_items_text = action_items_text.strip()

                    action_items = json.loads(action_items_text)

                    if action_items:
                        insights.append({
                            "type": "action_items",
                            "title": f"{len(action_items)} action items from {meeting['data']['title']}",
                            "description": "\n".join([
                                f"• {item.get('text')} (assigned to: {item.get('assigned_to', 'unknown')})"
                                for item in action_items
                            ]),
                            "severity": "medium",
                            "related_activity_ids": [meeting.get("id")],
                            "recommendation": "Review and complete action items",
                            "metadata": {
                                "action_items": action_items,
                                "meeting_title": meeting["data"]["title"]
                            }
                        })

                except Exception as e:
                    logger.error(f"Failed to extract action items from meeting: {e}")
                    continue

        return insights

    def _generate_topic_insights(self, entities: dict) -> List[dict]:
        """Generate insights about trending topics."""
        insights = []

        # Get top topics by mention count
        topics_by_mentions = sorted(
            entities.get("topics", {}).values(),
            key=lambda t: t.get("mention_count", 0),
            reverse=True
        )[:5]

        if topics_by_mentions:
            trending_topics = ", ".join([
                f"{t.get('name')} ({t.get('mention_count')} mentions)"
                for t in topics_by_mentions
            ])

            insights.append({
                "type": "trending_topics",
                "title": "Trending topics this period",
                "description": f"Most discussed: {trending_topics}",
                "severity": "low",
                "related_activity_ids": [],
                "metadata": {
                    "topics": topics_by_mentions
                }
            })

        return insights

    async def _summarize_items_with_llm(
        self,
        items: List[dict],
        instruction: str
    ) -> str:
        """Use LLM to summarize a list of items."""
        try:
            # Build context from items
            items_text = []
            for item in items[:10]:  # Limit to 10 items to avoid token limits
                if item.get("activity_type") == "email":
                    data = item.get("data", {})
                    items_text.append(
                        f"- From {data.get('from', {}).get('name')}: "
                        f"{data.get('subject')} - {data.get('body_preview', '')[:100]}"
                    )
                elif item.get("activity_type") == "task":
                    data = item.get("data", {})
                    items_text.append(
                        f"- {data.get('title')} (Priority: {data.get('priority')}, "
                        f"Due: {data.get('due_date', 'Not set')})"
                    )

            items_context = "\n".join(items_text)

            prompt = f"""{instruction}:

{items_context}

Provide a concise 2-3 sentence summary of the key points."""

            return await self._call_llm(prompt, max_tokens=256)

        except Exception as e:
            logger.error(f"LLM summarization failed: {e}")
            return f"{len(items)} items requiring attention"

    async def generate_morning_briefing(
        self,
        activities: List[dict],
        insights: List[dict]
    ) -> dict:
        """Generate a comprehensive morning briefing summary.

        Args:
            activities: All activities from last 24 hours
            insights: Generated insights

        Returns:
            Structured morning briefing dict
        """
        # Group activities by type
        by_type = {
            "email": [],
            "message": [],
            "task": [],
            "meeting": [],
            "document": []
        }

        for activity in activities:
            activity_type = activity.get("activity_type")
            if activity_type in by_type:
                by_type[activity_type].append(activity)

        # Get urgent items
        urgent_items = [
            i for i in insights
            if i.get("severity") in ["high", "urgent"]
        ]

        # Use LLM to generate executive summary
        prompt = f"""Generate a concise morning briefing summary based on this data:

**Overnight Activity:**
- {len(by_type['email'])} emails
- {len(by_type['message'])} Slack messages
- {len(by_type['task'])} task updates
- {len(by_type['meeting'])} meetings

**Key Insights:**
{chr(10).join([f"- {i.get('title')}" for i in urgent_items[:5]])}

Provide a 3-4 sentence executive summary focusing on what needs immediate attention."""

        try:
            executive_summary = await self._call_llm(prompt, max_tokens=512)

        except Exception as e:
            logger.error(f"Failed to generate executive summary: {e}")
            executive_summary = f"You have {len(by_type['email'])} emails, {len(by_type['message'])} messages, and {len(urgent_items)} urgent items requiring attention."

        return {
            "summary": executive_summary,
            "urgent_items": urgent_items,
            "activity_counts": {
                "emails": len(by_type["email"]),
                "messages": len(by_type["message"]),
                "tasks": len(by_type["task"]),
                "meetings": len(by_type["meeting"]),
                "documents": len(by_type["document"])
            },
            "top_priorities": urgent_items[:3]
        }
