/**
 * Claude API Integration Service
 *
 * Provides enhanced AI analysis using Claude API instead of rule-based logic
 */

import Anthropic from "@anthropic-ai/sdk";
import type { ActivityData, AIPrompt, AIFeatureType, AIInsight, QuickAction } from "./types";

// Initialize Claude client (you'll need to set ANTHROPIC_API_KEY env var)
// Note: Only initialize if API key is present to avoid errors
const anthropic = process.env.NEXT_PUBLIC_ANTHROPIC_API_KEY
  ? new Anthropic({
      apiKey: process.env.NEXT_PUBLIC_ANTHROPIC_API_KEY,
      dangerouslyAllowBrowser: true, // Required for Next.js client-side usage
    })
  : null;

export interface ClaudeAnalysisOptions {
  feature: AIFeatureType;
  activityData: ActivityData;
  userId: string;
  conversationHistory?: Array<{
    role: "user" | "assistant";
    content: string;
  }>;
}

export interface ClaudeAnalysisResult {
  prompt: AIPrompt;
  reasoning?: string; // Claude's explanation of analysis
  confidence?: number; // 0-1 confidence score
}

/**
 * Claude Service for AI-powered analysis
 */
export class ClaudeService {
  /**
   * Analyze activity data using Claude API
   */
  static async analyzeWithClaude(
    options: ClaudeAnalysisOptions
  ): Promise<ClaudeAnalysisResult> {
    const { feature, activityData, userId, conversationHistory = [] } = options;

    // Check if Claude API is available
    if (!anthropic) {
      throw new Error("Claude API not configured. Set NEXT_PUBLIC_ANTHROPIC_API_KEY in .env.local");
    }

    // Build prompt for Claude
    const systemPrompt = this.buildSystemPrompt(feature);
    const userPrompt = this.buildUserPrompt(feature, activityData);

    try {
      const response = await anthropic.messages.create({
        model: "claude-3-5-sonnet-20241022",
        max_tokens: 2048,
        system: systemPrompt,
        messages: [
          ...conversationHistory.map((msg) => ({
            role: msg.role,
            content: msg.content,
          })),
          {
            role: "user",
            content: userPrompt,
          },
        ],
      });

      // Parse Claude's response
      const content = response.content[0];
      if (content.type !== "text") {
        throw new Error("Unexpected response type from Claude");
      }

      const analysisResult = this.parseClaudeResponse(content.text, feature);

      return {
        prompt: analysisResult.prompt,
        reasoning: analysisResult.reasoning,
        confidence: analysisResult.confidence,
      };
    } catch (error) {
      console.error("[ClaudeService] Analysis failed:", error);

      // Fallback to basic analysis if Claude fails
      throw error;
    }
  }

  /**
   * Build system prompt for Claude based on feature type
   */
  private static buildSystemPrompt(feature: AIFeatureType): string {
    const basePrompt = `You are an intelligent productivity assistant analyzing user activity data.
Your role is to provide actionable insights and suggestions to help users manage their work effectively.

Respond in the following JSON format:
{
  "greeting": "A personalized, contextual greeting",
  "analysis": "Brief summary of what you observed",
  "insights": [
    {
      "id": "unique-id",
      "type": "warning|info|success|error",
      "message": "Insight message",
      "priority": "high|medium|low"
    }
  ],
  "quickActions": [
    {
      "id": "action-id",
      "label": "Action Label",
      "action": "action_type",
      "variant": "primary|secondary|ghost",
      "metadata": {}
    }
  ],
  "suggestions": ["Question 1?", "Question 2?"],
  "reasoning": "Explain your analysis process",
  "confidence": 0.85
}`;

    switch (feature) {
      case "ai-day-planner":
        return `${basePrompt}

Feature: AI Day Planner
Focus on: Workload analysis, time management, schedule optimization, task prioritization.
Look for: Overcommitment, gaps in schedule, meeting conflicts, deadline pressures.`;

      case "ai-meeting-assistant":
        return `${basePrompt}

Feature: AI Meeting Assistant
Focus on: Upcoming meetings, preparation needs, back-to-back meetings, meeting conflicts.
Look for: Missing agendas, unprepared meetings, schedule conflicts, long meeting days.`;

      case "ai-calendar-brain":
        return `${basePrompt}

Feature: AI Calendar Brain
Focus on: Calendar intelligence, time slot availability, meeting patterns, schedule health.
Look for: Free time blocks, booking patterns, calendar gaps, optimal meeting times.`;

      case "ai-email-concierge":
        return `${basePrompt}

Feature: AI Email Concierge
Focus on: Inbox prioritization, urgent emails, email categorization, response needs.
Look for: Urgent emails, important senders, overdue responses, email overload.`;

      case "ai-task-commander":
        return `${basePrompt}

Feature: AI Task Commander
Focus on: Task management, priority analysis, deadline tracking, workload balance.
Look for: Overdue tasks, high-priority items, task dependencies, workload distribution.`;

      case "ai-knowledge-navigator":
        return `${basePrompt}

Feature: AI Knowledge Navigator
Focus on: Document connections, knowledge patterns, information discovery, insights.
Look for: Related documents, knowledge gaps, useful connections, content themes.`;

      default:
        return basePrompt;
    }
  }

  /**
   * Build user prompt with activity data
   */
  private static buildUserPrompt(
    feature: AIFeatureType,
    activityData: ActivityData
  ): string {
    const { emails = [], tasks = [], meetings = [], messages = [], documents = [], stats } = activityData;

    return `Analyze the following user activity data and provide insights:

**Statistics:**
- Unread Emails: ${stats.unreadEmails}
- Urgent Emails: ${stats.urgentEmails}
- Total Tasks: ${stats.totalTasks}
- Urgent Tasks: ${stats.urgentTasks}
- Upcoming Meetings: ${stats.upcomingMeetings}
- Today's Meetings: ${stats.todaysMeetings}
- Unread Messages: ${stats.unreadMessages}
- Recent Documents: ${stats.recentDocuments}

**Emails:** ${emails.length} total
${emails.slice(0, 5).map((e) => `- ${e.subject} (from: ${e.from}, priority: ${e.priority}, read: ${e.isRead})`).join("\n")}

**Tasks:** ${tasks.length} total
${tasks.slice(0, 5).map((t) => `- ${t.title} (priority: ${t.priority}, due: ${t.dueDate || "no due date"}, status: ${t.status})`).join("\n")}

**Meetings:** ${meetings.length} total
${meetings.slice(0, 5).map((m) => `- ${m.title} (start: ${m.startTime}, duration: ${m.duration}min)`).join("\n")}

**Current Time:** ${new Date().toISOString()}

Please analyze this data and provide:
1. A personalized greeting that acknowledges their current workload
2. A brief analysis summary
3. 2-4 actionable insights with appropriate severity levels
4. 2-4 quick actions they can take right now
5. 2-3 conversation starters (questions they might ask)
6. Your reasoning for the analysis
7. Your confidence level (0-1)

Format your response as valid JSON.`;
  }

  /**
   * Parse Claude's JSON response
   */
  private static parseClaudeResponse(
    text: string,
    feature: AIFeatureType
  ): {
    prompt: AIPrompt;
    reasoning?: string;
    confidence?: number;
  } {
    try {
      // Extract JSON from response (Claude might wrap it in markdown)
      const jsonMatch = text.match(/\{[\s\S]*\}/);
      if (!jsonMatch) {
        throw new Error("No JSON found in Claude response");
      }

      const parsed = JSON.parse(jsonMatch[0]);

      // Transform to AIPrompt format
      const prompt: AIPrompt = {
        greeting: parsed.greeting || "Hello!",
        analysis: parsed.analysis || "",
        insights: parsed.insights || [],
        quickActions: parsed.quickActions || [],
        suggestions: parsed.suggestions || [],
      };

      return {
        prompt,
        reasoning: parsed.reasoning,
        confidence: parsed.confidence,
      };
    } catch (error) {
      console.error("[ClaudeService] Failed to parse Claude response:", error);
      throw new Error("Failed to parse Claude response");
    }
  }

  /**
   * Chat with Claude about user's activities
   */
  static async chatWithClaude(options: {
    userMessage: string;
    feature: AIFeatureType;
    activityData: ActivityData;
    conversationHistory: Array<{ role: "user" | "assistant"; content: string }>;
  }): Promise<string> {
    const { userMessage, feature, activityData, conversationHistory } = options;

    const systemPrompt = `You are an intelligent productivity assistant helping with ${feature}.
You have access to the user's activity data and should provide helpful, actionable responses.

User's Activity Data:
- Emails: ${activityData.emails?.length || 0}
- Tasks: ${activityData.tasks?.length || 0}
- Meetings: ${activityData.meetings?.length || 0}
- Messages: ${activityData.messages?.length || 0}

Be concise, friendly, and actionable. Provide specific suggestions based on their data.`;

    try {
      const response = await anthropic.messages.create({
        model: "claude-3-5-sonnet-20241022",
        max_tokens: 1024,
        system: systemPrompt,
        messages: [
          ...conversationHistory.map((msg) => ({
            role: msg.role,
            content: msg.content,
          })),
          {
            role: "user",
            content: userMessage,
          },
        ],
      });

      const content = response.content[0];
      if (content.type !== "text") {
        throw new Error("Unexpected response type from Claude");
      }

      return content.text;
    } catch (error) {
      console.error("[ClaudeService] Chat failed:", error);
      throw error;
    }
  }

  /**
   * Parse natural language command using Claude
   */
  static async parseCommand(options: {
    userCommand: string;
    activityData: ActivityData;
  }): Promise<{
    intent: string;
    action: string;
    parameters: Record<string, any>;
    confidence: number;
  }> {
    const { userCommand, activityData } = options;

    const systemPrompt = `You are a command parser for a productivity assistant.
Parse user commands into structured actions.

Available actions:
- schedule_meeting: Schedule a new meeting
- send_email: Send an email
- create_task: Create a task
- complete_task: Mark a task as complete
- reschedule_meeting: Reschedule an existing meeting
- find_time: Find available time slots
- prioritize_tasks: Re-prioritize tasks
- search_documents: Search documents
- open_feature: Open a specific AI feature

Respond in JSON format:
{
  "intent": "What the user wants to accomplish",
  "action": "The action to take",
  "parameters": {
    "key": "value"
  },
  "confidence": 0.85
}`;

    try {
      const response = await anthropic.messages.create({
        model: "claude-3-5-sonnet-20241022",
        max_tokens: 512,
        system: systemPrompt,
        messages: [
          {
            role: "user",
            content: `Parse this command: "${userCommand}"

Current context:
- User has ${activityData.tasks?.length || 0} tasks
- User has ${activityData.meetings?.length || 0} meetings
- Current time: ${new Date().toISOString()}`,
          },
        ],
      });

      const content = response.content[0];
      if (content.type !== "text") {
        throw new Error("Unexpected response type from Claude");
      }

      const jsonMatch = content.text.match(/\{[\s\S]*\}/);
      if (!jsonMatch) {
        throw new Error("No JSON found in Claude response");
      }

      return JSON.parse(jsonMatch[0]);
    } catch (error) {
      console.error("[ClaudeService] Command parsing failed:", error);
      throw error;
    }
  }
}
