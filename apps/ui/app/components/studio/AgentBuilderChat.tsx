"use client";

import { useState, useRef, useEffect } from "react";
import { Send, Loader2, Bot, User, ChevronLeft, X } from "lucide-react";
import { SelectedTool } from "./AgentBuilderExplorer";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string; // ISO string format for Redux serialization
  suggestedTools?: SelectedTool[];
  clarificationQuestions?: string[];
  needsClarification?: boolean;
}

interface AgentBuilderChatProps {
  messages: Message[];
  onSendMessage: (message: string) => void;
  isProcessing?: boolean;
  onToolSuggestion?: (tools: SelectedTool[]) => void;
  onBack?: () => void;
  onClose?: () => void;
}

export default function AgentBuilderChat({
  messages,
  onSendMessage,
  isProcessing = false,
  onToolSuggestion,
  onBack,
  onClose,
}: AgentBuilderChatProps) {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = () => {
    if (!input.trim() || isProcessing) return;
    onSendMessage(input.trim());
    setInput("");
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex flex-col h-full rounded-br-2xl overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-gray-100 shrink-0">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 flex-1 min-w-0">
            <Bot size={18} className="text-indigo-600 shrink-0" />
            <h3 className="font-semibold text-gray-900 truncate">Agent Builder</h3>
          </div>
          {onClose && (
            <button
              onClick={onClose}
              className="p-1.5 bg-red-100  text-red-600 hover:bg-red-50 rounded-full transition-colors shrink-0 ml-2"
              title="Close Agent Builder"
            >
              <X size={18} />
            </button>
          )}
        </div>
        <p className="text-xs text-gray-500 mt-1">Describe the agent you want to build</p>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 min-h-0">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <Bot size={48} className="text-gray-300 mb-4" />
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Let&apos;s build your agent</h3>
            <p className="text-sm text-gray-500 max-w-md">
              Describe what you want your agent to do, and I&apos;ll suggest the best tools and configuration for it.
            </p>
          </div>
        ) : (
          <>
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex gap-3 ${message.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {message.role === "assistant" && (
                  <div className="w-8 h-8 rounded-full bg-indigo-100 flex items-center justify-center shrink-0">
                    <Bot size={16} className="text-indigo-600" />
                  </div>
                )}
                <div
                  className={`max-w-[80%] rounded-2xl px-4 py-3 ${
                    message.role === "user"
                      ? "bg-indigo-600 text-white"
                      : "bg-gray-100 text-gray-900"
                  }`}
                >
                  <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                  {message.needsClarification && message.clarificationQuestions && message.clarificationQuestions.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-gray-200">
                      <p className="text-xs font-medium text-indigo-700 mb-2">I need more information:</p>
                      <div className="space-y-2">
                        {message.clarificationQuestions.map((question, idx) => (
                          <div key={idx} className="text-xs text-gray-700 bg-indigo-50 rounded-lg px-3 py-2 border border-indigo-100">
                            {question}
                          </div>
                        ))}
                      </div>
                      <p className="text-xs text-gray-500 mt-2">Please provide more details so I can suggest the right tools for your agent.</p>
                    </div>
                  )}
                  {message.suggestedTools && message.suggestedTools.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-gray-200">
                      <p className="text-xs font-medium text-gray-700 mb-2">Suggested Tools:</p>
                      <div className="space-y-1">
                        {message.suggestedTools.map((tool, idx) => (
                          <div key={idx} className="text-xs text-gray-600">
                            • {tool.toolName} ({tool.server.replace("-mcp", "")})
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
                {message.role === "user" && (
                  <div className="w-8 h-8 rounded-full bg-indigo-600 flex items-center justify-center shrink-0">
                    <User size={16} className="text-white" />
                  </div>
                )}
              </div>
            ))}
            {isProcessing && (
              <div className="flex gap-3 justify-start">
                <div className="w-8 h-8 rounded-full bg-indigo-100 flex items-center justify-center shrink-0">
                  <Bot size={16} className="text-indigo-600" />
                </div>
                <div className="bg-gray-100 rounded-2xl px-4 py-3">
                  <div className="flex items-center gap-2">
                    <Loader2 size={14} className="text-gray-400 animate-spin" />
                    <span className="text-sm text-gray-500">Thinking...</span>
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* Input */}
      <div className="p-4 border-t border-gray-100 shrink-0">
        <div className="flex items-end gap-2">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Describe your agent..."
            rows={1}
            className="flex-1 px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none max-h-32"
            disabled={isProcessing}
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isProcessing}
            className="p-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed shrink-0"
          >
            {isProcessing ? (
              <Loader2 size={18} className="animate-spin" />
            ) : (
              <Send size={18} />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

