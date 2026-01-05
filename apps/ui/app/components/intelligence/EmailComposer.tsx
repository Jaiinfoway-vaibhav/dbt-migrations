"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Send, Paperclip, AtSign, Smile, Bold, Italic, List } from "lucide-react";

interface EmailComposerProps {
  activity: any;
  onClose: () => void;
  onSend: (data: EmailData) => Promise<void>;
}

interface EmailData {
  to: string[];
  cc: string[];
  subject: string;
  body: string;
}

export function EmailComposer({ activity, onClose, onSend }: EmailComposerProps) {
  const [to, setTo] = useState<string>(activity.data?.sender || activity.data?.from || "");
  const [cc, setCc] = useState<string>("");
  const [subject, setSubject] = useState<string>(`Re: ${activity.data?.subject || ""}`);
  const [body, setBody] = useState<string>("");
  const [sending, setSending] = useState(false);
  const [showCc, setShowCc] = useState(false);

  const handleSend = async () => {
    try {
      setSending(true);

      const emailData: EmailData = {
        to: to.split(',').map(email => email.trim()).filter(Boolean),
        cc: cc.split(',').map(email => email.trim()).filter(Boolean),
        subject,
        body,
      };

      await onSend(emailData);
      onClose();
    } catch (error) {
      console.error("Failed to send email:", error);
      alert("Failed to send email. Please try again.");
    } finally {
      setSending(false);
    }
  };

  const quickReplies = [
    "Thanks for reaching out! I'll review this and get back to you by end of day.",
    "I'm looking into this now and will update you shortly.",
    "Can we schedule a quick call to discuss this further?",
    "Thanks! I've completed this and it's ready for your review.",
  ];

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
          <div className="flex items-center justify-between p-4 border-b border-gray-200 bg-gradient-to-r from-indigo-50 to-purple-50">
            <div>
              <h3 className="text-lg font-semibold text-gray-900">New Message</h3>
              <p className="text-sm text-gray-600">Reply to {activity.data?.sender || "recipient"}</p>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/50 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-gray-600" />
            </button>
          </div>

          {/* Email Fields */}
          <div className="p-4 space-y-3 border-b border-gray-200">
            <div className="flex items-center gap-2">
              <label className="text-sm font-medium text-gray-700 w-12">To:</label>
              <input
                type="text"
                value={to}
                onChange={(e) => setTo(e.target.value)}
                className="flex-1 px-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
                placeholder="recipient@example.com"
              />
              <button
                onClick={() => setShowCc(!showCc)}
                className="px-3 py-2 text-sm text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
              >
                Cc
              </button>
            </div>

            {showCc && (
              <div className="flex items-center gap-2">
                <label className="text-sm font-medium text-gray-700 w-12">Cc:</label>
                <input
                  type="text"
                  value={cc}
                  onChange={(e) => setCc(e.target.value)}
                  className="flex-1 px-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
                  placeholder="cc@example.com"
                />
              </div>
            )}

            <div className="flex items-center gap-2">
              <label className="text-sm font-medium text-gray-700 w-12">Subject:</label>
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="flex-1 px-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
              />
            </div>
          </div>

          {/* Quick Replies */}
          <div className="p-4 bg-gray-50 border-b border-gray-200">
            <p className="text-xs font-medium text-gray-700 mb-2">💡 Quick Replies:</p>
            <div className="flex flex-wrap gap-2">
              {quickReplies.map((reply, index) => (
                <button
                  key={index}
                  onClick={() => setBody(reply)}
                  className="px-3 py-1.5 text-xs bg-white border border-gray-200 rounded-lg hover:bg-indigo-50 hover:border-indigo-300 transition-colors"
                >
                  {reply.substring(0, 40)}...
                </button>
              ))}
            </div>
          </div>

          {/* Toolbar */}
          <div className="flex items-center gap-2 p-3 border-b border-gray-200 bg-gray-50">
            <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors" title="Bold">
              <Bold className="w-4 h-4 text-gray-600" />
            </button>
            <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors" title="Italic">
              <Italic className="w-4 h-4 text-gray-600" />
            </button>
            <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors" title="List">
              <List className="w-4 h-4 text-gray-600" />
            </button>
            <div className="w-px h-6 bg-gray-300 mx-1" />
            <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors" title="Attach">
              <Paperclip className="w-4 h-4 text-gray-600" />
            </button>
            <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors" title="Mention">
              <AtSign className="w-4 h-4 text-gray-600" />
            </button>
            <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors" title="Emoji">
              <Smile className="w-4 h-4 text-gray-600" />
            </button>
          </div>

          {/* Message Body */}
          <div className="flex-1 p-4 overflow-y-auto">
            <textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              className="w-full h-full min-h-[200px] p-3 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none"
              placeholder="Type your message here..."
            />
          </div>

          {/* Footer */}
          <div className="flex items-center justify-between p-4 border-t border-gray-200 bg-gray-50">
            <div className="text-sm text-gray-500">
              {body.length} characters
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
                disabled={sending || !to || !subject || !body}
                className="px-6 py-2 text-sm font-medium text-white bg-gradient-to-r from-indigo-500 to-purple-600 rounded-lg hover:from-indigo-600 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all flex items-center gap-2"
              >
                {sending ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    Sending...
                  </>
                ) : (
                  <>
                    <Send className="w-4 h-4" />
                    Send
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
