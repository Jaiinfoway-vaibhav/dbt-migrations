"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Send,
  Sparkles,
  MessageSquare,
  Loader2,
  CheckCircle2,
  Mail,
  Video,
  Target,
  FileText,
} from "lucide-react";
import { DAILY_BRIEFING_URL } from "@/lib/config/api-urls";

interface DataChatProps {
  userId: string;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string; // ISO string format for Redux serialization
  relatedActivities?: any[];
}

export function DataChat({ userId }: DataChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content: "Hi! I can help you find information across your emails, messages, tasks, meetings, and documents. Try asking me something like:\n\n• \"Show me all emails about Project Petlinx\"\n• \"What tasks are due this week?\"\n• \"Who mentioned me in Slack today?\"\n• \"What meetings do I have tomorrow?\"",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: "user",
      content: input,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      // Get all activities from daily-briefing service (stored in database)
        const contextResponse = await fetch(`${DAILY_BRIEFING_URL}/api/activities?user_id=${encodeURIComponent(userId)}&hours=168`);

      if (!contextResponse.ok) {
        throw new Error("Failed to fetch activities from daily-briefing service");
      }

      const contextDataRaw = await contextResponse.json();

      // Transform from activity_stream format to grouped format
      const contextData: any = {
        emails: [],
        chats: [],
        tasks: [],
        meetings: [],
        documents: []
      };

      contextDataRaw.activities.forEach((activity: any) => {
        const item = {
          ...activity.data,
          id: activity.activity_id,
          source: activity.source,
          timestamp: activity.timestamp
        };

        switch (activity.activity_type) {
          case 'email':
            contextData.emails.push(item);
            break;
          case 'message':
            contextData.chats.push(item);
            break;
          case 'task':
            contextData.tasks.push(item);
            break;
          case 'meeting':
            contextData.meetings.push(item);
            break;
          case 'document':
            contextData.documents.push(item);
            break;
        }
      });

      // Process the query locally to find matching activities
      const query = input.toLowerCase();
      let matchedActivities: any[] = [];
      let responseText = "";

      // Check what the user is asking for
      if (query.includes('urgent') || query.includes('priority')) {
        // Filter urgent items
        const allActivities = [
          ...(contextData.emails || []).map((e: any) => ({ ...e, activity_type: 'email' })),
          ...(contextData.chats || []).map((c: any) => ({ ...c, activity_type: 'message' })),
          ...(contextData.tasks || []).map((t: any) => ({ ...t, activity_type: 'task' })),
          ...(contextData.meetings || []).map((m: any) => ({ ...m, activity_type: 'meeting' }))
        ];

        matchedActivities = allActivities.filter((a: any) =>
          a.labels?.includes('IMPORTANT') ||
          a.labels?.includes('UNREAD') ||
          a.is_read === false ||
          a.status === 'in progress'
        ).slice(0, 5);

        responseText = `I found ${matchedActivities.length} urgent items:\n\n`;
        const emailCount = matchedActivities.filter(a => a.activity_type === 'email').length;
        const taskCount = matchedActivities.filter(a => a.activity_type === 'task').length;
        const messageCount = matchedActivities.filter(a => a.activity_type === 'message').length;

        if (emailCount > 0) responseText += `• ${emailCount} unread emails\n`;
        if (taskCount > 0) responseText += `• ${taskCount} active tasks\n`;
        if (messageCount > 0) responseText += `• ${messageCount} messages\n`;
      } else if (query.includes('email')) {
        matchedActivities = (contextData.emails || []).slice(0, 5).map((e: any) => ({
          ...e,
          activity_type: 'email',
          data: { subject: e.subject, from: e.sender, snippet: e.snippet },
          priority: e.is_read === false ? 'high' : 'normal'
        }));
        responseText = `You have ${contextData.emails?.length || 0} emails. Here are the most recent ${matchedActivities.length}:`;
      } else if (query.includes('task') || query.includes('todo')) {
        matchedActivities = (contextData.tasks || []).slice(0, 5).map((t: any) => ({
          ...t,
          activity_type: 'task',
          data: { title: t.title, status: t.status, project: t.project },
          priority: t.status === 'in progress' ? 'high' : 'normal'
        }));
        responseText = `You have ${contextData.tasks?.length || 0} tasks. Here are ${matchedActivities.length} of them:`;
      } else if (query.includes('meeting')) {
        matchedActivities = (contextData.meetings || []).slice(0, 5).map((m: any) => ({
          ...m,
          activity_type: 'meeting',
          data: { title: m.title, start_time: m.start_time, duration_minutes: m.duration_minutes },
          priority: 'normal'
        }));
        responseText = `You have ${contextData.meetings?.length || 0} meetings. Here are the upcoming ones:`;
      } else if (query.includes('message') || query.includes('slack')) {
        matchedActivities = (contextData.chats || []).slice(0, 5).map((c: any) => ({
          ...c,
          activity_type: 'message',
          data: { text: c.content, author: c.sender, channel: c.channel },
          priority: 'normal'
        }));
        responseText = `You have ${contextData.chats?.length || 0} messages. Here are the most recent ${matchedActivities.length}:`;
      } else if (query.includes('document')) {
        matchedActivities = (contextData.documents || []).slice(0, 5).map((d: any) => ({
          ...d,
          activity_type: 'document',
          data: { name: d.name, type: d.type, modified_at: d.modified_at },
          priority: 'normal'
        }));
        responseText = `You have ${contextData.documents?.length || 0} documents. Here are some of them:`;
      } else {
        // General summary
        responseText = `Here's a summary of your activities:\n\n`;
        responseText += `• ${contextData.emails?.length || 0} emails\n`;
        responseText += `• ${contextData.chats?.length || 0} messages\n`;
        responseText += `• ${contextData.tasks?.length || 0} tasks\n`;
        responseText += `• ${contextData.meetings?.length || 0} meetings\n`;
        responseText += `• ${contextData.documents?.length || 0} documents\n\n`;
        responseText += `Try asking me things like:\n• "Show urgent emails"\n• "What tasks are in progress?"\n• "Show my meetings"\n• "What Slack messages do I have?"`;
      }

      const assistantMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: responseText,
        timestamp: new Date(),
        relatedActivities: matchedActivities,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (error) {
      console.error("Failed to query activities:", error);

      // Fallback response
      const fallbackMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content:
          "I'm having trouble accessing your activities right now. Please make sure the context-aggregator service is running on port 8006 and try clicking the Refresh button.",
        timestamp: new Date(),
      };

      setMessages((prev) => [...prev, fallbackMessage]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const getActivityIcon = (type: string) => {
    switch (type) {
      case "email":
        return <Mail className="w-4 h-4 text-blue-600" />;
      case "message":
        return <MessageSquare className="w-4 h-4 text-green-600" />;
      case "task":
        return <Target className="w-4 h-4 text-purple-600" />;
      case "meeting":
        return <Video className="w-4 h-4 text-red-600" />;
      case "document":
        return <FileText className="w-4 h-4 text-amber-600" />;
      default:
        return <CheckCircle2 className="w-4 h-4 text-gray-600" />;
    }
  };

  return (
    <div className="bg-white rounded-2xl shadow-lg p-6 h-[600px] flex flex-col">
      <div className="flex items-center gap-3 mb-4 pb-4 border-b border-gray-200">
        <div className="w-10 h-10 bg-gradient-to-r from-indigo-600 to-purple-600 rounded-xl flex items-center justify-center">
          <Sparkles className="w-5 h-5 text-white" />
        </div>
        <div>
          <h3 className="text-lg font-bold text-gray-900">Chat with Your Data</h3>
          <p className="text-sm text-gray-500">Ask me anything about your activities</p>
        </div>
      </div>

      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto mb-4 space-y-4">
        <AnimatePresence>
          {messages.map((message) => (
            <motion.div
              key={message.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 ${
                  message.role === "user"
                    ? "bg-gradient-to-r from-indigo-600 to-purple-600 text-white"
                    : "bg-gray-100 text-gray-900"
                }`}
              >
                <p className="text-sm whitespace-pre-wrap">{message.content}</p>

                {/* Related Activities */}
                {message.relatedActivities && message.relatedActivities.length > 0 && (
                  <div className="mt-3 space-y-2">
                    {message.relatedActivities.map((activity, idx) => (
                      <div
                        key={idx}
                        className="bg-white rounded-lg p-3 text-gray-900 border border-gray-200"
                      >
                        <div className="flex items-start gap-2">
                          {getActivityIcon(activity.activity_type)}
                          <div className="flex-1 min-w-0">
                            <div className="text-sm font-medium truncate">
                              {activity.data?.subject ||
                                activity.data?.title ||
                                activity.data?.name ||
                                "Activity"}
                            </div>
                            <div className="text-xs text-gray-500 mt-1">
                              {activity.data?.from ||
                                activity.data?.author ||
                                activity.data?.assignees?.[0] ||
                                "Unknown"}
                            </div>
                          </div>
                          <span
                            className={`px-2 py-1 text-xs font-medium rounded-full ${
                              activity.priority === "urgent"
                                ? "bg-red-100 text-red-700"
                                : activity.priority === "high"
                                ? "bg-orange-100 text-orange-700"
                                : "bg-blue-100 text-blue-700"
                            }`}
                          >
                            {activity.priority}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="text-xs opacity-75 mt-2">
                  {new Date(message.timestamp).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>

        {loading && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex justify-start"
          >
            <div className="bg-gray-100 rounded-2xl px-4 py-3">
              <Loader2 className="w-5 h-5 text-indigo-600 animate-spin" />
            </div>
          </motion.div>
        )}
      </div>

      {/* Input Area */}
      <div className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Ask me anything..."
          disabled={loading}
          className="flex-1 px-4 py-3 bg-gray-50 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-600 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed"
        />
        <button
          onClick={handleSend}
          disabled={!input.trim() || loading}
          className="px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-medium rounded-xl hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
        >
          {loading ? (
            <Loader2 className="w-5 h-5 animate-spin" />
          ) : (
            <>
              <Send className="w-5 h-5" />
              Send
            </>
          )}
        </button>
      </div>

      {/* Quick Suggestions */}
      <div className="mt-3 flex flex-wrap gap-2">
        {[
          "Show urgent emails",
          "What's due today?",
          "Summarize my tasks",
          "Who mentioned me?",
        ].map((suggestion, idx) => (
          <button
            key={idx}
            onClick={() => setInput(suggestion)}
            className="px-3 py-1 bg-gray-100 text-gray-700 text-xs rounded-full hover:bg-gray-200 transition-colors"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </div>
  );
}
