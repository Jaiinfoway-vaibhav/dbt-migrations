"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Send, Hash, AtSign, Smile, Bold, Italic, Code, Loader2 } from "lucide-react";

interface MessageComposerProps {
  activity: any;
  onClose: () => void;
  onSend: (data: MessageData) => Promise<void>;
}

interface MessageData {
  channel: string;
  thread_id?: string;
  content: string;
}

export function MessageComposer({ activity, onClose, onSend }: MessageComposerProps) {
  const [content, setContent] = useState<string>("");
  const [sending, setSending] = useState(false);

  const channel = activity.data?.channel || "general";
  const threadId = activity.data?.thread_ts || activity.data?.thread_id;
  const originalAuthor = activity.data?.author || activity.data?.sender || activity.data?.user || "someone";
  const originalMessage = activity.data?.text || activity.data?.content || "";

  const handleSend = async () => {
    if (!content.trim() || sending) return;

    try {
      setSending(true);

      const messageData: MessageData = {
        channel,
        thread_id: threadId,
        content,
      };

      await onSend(messageData);
      onClose();
    } catch (error) {
      console.error("Failed to send message:", error);
      alert("Failed to send message. Please try again.");
    } finally {
      setSending(false);
    }
  };

  const quickReplies = [
    "Thanks! I'll take a look at this.",
    "Got it, working on this now.",
    "Can we discuss this in a quick call?",
    "Done! ✅",
    "I'll get back to you shortly.",
  ];

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      handleSend();
    }
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20 }}
          animate={{ scale: 1, y: 0 }}
          exit={{ scale: 0.9, y: 20 }}
          onClick={(e) => e.stopPropagation()}
          className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] overflow-hidden flex flex-col"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-4 border-b border-gray-200 bg-gradient-to-r from-green-50 to-emerald-50">
            <div>
              <h3 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <Hash className="w-5 h-5 text-green-600" />
                {channel}
              </h3>
              <p className="text-sm text-gray-600">
                {threadId ? `Reply in thread to ${originalAuthor}` : `Reply to ${originalAuthor}`}
              </p>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/50 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-gray-600" />
            </button>
          </div>

          {/* Original Message Context */}
          {originalMessage && (
            <div className="p-4 bg-gray-50 border-b border-gray-200">
              <p className="text-xs font-medium text-gray-500 mb-1">Replying to:</p>
              <div className="p-3 bg-white border-l-4 border-green-500 rounded-r-lg">
                <p className="text-sm text-gray-700 line-clamp-2">{originalMessage}</p>
              </div>
            </div>
          )}

          {/* Quick Replies */}
          <div className="p-4 bg-gray-50 border-b border-gray-200">
            <p className="text-xs font-medium text-gray-700 mb-2">💡 Quick Replies:</p>
            <div className="flex flex-wrap gap-2">
              {quickReplies.map((reply, index) => (
                <button
                  key={index}
                  onClick={() => setContent(reply)}
                  className="px-3 py-1.5 text-xs bg-white border border-gray-200 rounded-lg hover:bg-green-50 hover:border-green-300 transition-colors"
                >
                  {reply}
                </button>
              ))}
            </div>
          </div>

          {/* Toolbar */}
          <div className="flex items-center gap-2 p-3 border-b border-gray-200 bg-gray-50">
            <button
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
              title="Bold (Ctrl+B)"
            >
              <Bold className="w-4 h-4 text-gray-600" />
            </button>
            <button
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
              title="Italic (Ctrl+I)"
            >
              <Italic className="w-4 h-4 text-gray-600" />
            </button>
            <button
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
              title="Code (Ctrl+Shift+C)"
            >
              <Code className="w-4 h-4 text-gray-600" />
            </button>
            <div className="w-px h-6 bg-gray-300 mx-1" />
            <button
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
              title="Mention someone"
            >
              <AtSign className="w-4 h-4 text-gray-600" />
            </button>
            <button
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
              title="Add emoji"
            >
              <Smile className="w-4 h-4 text-gray-600" />
            </button>
            <div className="ml-auto text-xs text-gray-500">
              {content.length} characters
            </div>
          </div>

          {/* Message Input */}
          <div className="flex-1 p-4 overflow-y-auto">
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              onKeyDown={handleKeyPress}
              placeholder="Type your message here... (Markdown supported)"
              className="w-full h-full min-h-[200px] p-3 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500 resize-none font-mono text-sm"
            />
          </div>

          {/* Markdown Help */}
          <div className="px-4 pb-4">
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
              <p className="text-xs text-blue-900">
                💡 <strong>Markdown supported:</strong> **bold** _italic_ `code` @mention #channel
              </p>
            </div>
          </div>

          {/* Footer */}
          <div className="flex items-center justify-between p-4 border-t border-gray-200 bg-gray-50">
            <div className="text-xs text-gray-500">
              Press <kbd className="px-2 py-1 bg-gray-200 rounded text-xs">Ctrl</kbd> +{" "}
              <kbd className="px-2 py-1 bg-gray-200 rounded text-xs">Enter</kbd> to send
            </div>
            <div className="flex gap-2">
              <button
                onClick={onClose}
                className="px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-200 rounded-lg transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleSend}
                disabled={sending || !content.trim()}
                className="px-6 py-2 text-sm font-medium text-white bg-gradient-to-r from-green-500 to-emerald-600 rounded-lg hover:from-green-600 hover:to-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all flex items-center gap-2"
              >
                {sending ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Sending...
                  </>
                ) : (
                  <>
                    <Send className="w-4 h-4" />
                    Send Message
                  </>
                )}
              </button>
            </div>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
