"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  X,
  Mail,
  MessageSquare,
  FileText,
  Video,
  User,
  Calendar,
  Clock,
  Paperclip,
  Reply,
  Forward,
  Share2,
  ExternalLink,
  Download,
} from "lucide-react";
import { formatDistanceToNow, parseISO, isValid, format } from "date-fns";

interface FullContentViewerProps {
  activity: any;
  onClose: () => void;
  onReply?: () => void;
  onShare?: () => void;
}

export function FullContentViewer({ activity, onClose, onReply, onShare }: FullContentViewerProps) {
  const [loading, setLoading] = useState(false);
  const [fullActivity, setFullActivity] = useState<any>(activity);

  const activityType = activity.activity_type || "email";
  const data = fullActivity.data || {};

  useEffect(() => {
    // Optionally fetch full content from API if needed
    // For now, we'll use the activity data we already have
    setFullActivity(activity);
  }, [activity]);

  const renderEmailContent = () => (
    <div className="space-y-6">
      {/* Email Header */}
      <div className="border-b border-gray-200 pb-4">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">
          {data.subject || "No Subject"}
        </h2>

        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <span className="font-medium text-gray-700">From:</span>
            <p className="text-gray-900">{data.from || data.sender || "Unknown"}</p>
          </div>
          <div>
            <span className="font-medium text-gray-700">To:</span>
            <p className="text-gray-900">
              {Array.isArray(data.to) ? data.to.join(", ") : data.to || "You"}
            </p>
          </div>
          {data.cc && data.cc.length > 0 && (
            <div>
              <span className="font-medium text-gray-700">Cc:</span>
              <p className="text-gray-900">{Array.isArray(data.cc) ? data.cc.join(", ") : data.cc}</p>
            </div>
          )}
          <div>
            <span className="font-medium text-gray-700">Date:</span>
            <p className="text-gray-900">
              {activity.timestamp ? format(parseISO(activity.timestamp), "PPpp") : "Unknown"}
            </p>
          </div>
        </div>

        {/* Labels/Tags */}
        {data.labels && data.labels.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {data.labels.map((label: string, idx: number) => (
              <span
                key={idx}
                className="px-2 py-1 bg-blue-100 text-blue-700 text-xs font-medium rounded-full"
              >
                {label}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Email Body */}
      <div className="prose prose-sm max-w-none">
        <div className="whitespace-pre-wrap text-gray-900">
          {data.body || data.snippet || data.body_preview || "No content available"}
        </div>
      </div>

      {/* Attachments */}
      {data.attachments && data.attachments.length > 0 && (
        <div className="border-t border-gray-200 pt-4">
          <h3 className="text-sm font-medium text-gray-700 mb-3 flex items-center gap-2">
            <Paperclip className="w-4 h-4" />
            Attachments ({data.attachments.length})
          </h3>
          <div className="space-y-2">
            {data.attachments.map((attachment: any, idx: number) => (
              <div
                key={idx}
                className="flex items-center justify-between p-3 bg-gray-50 rounded-lg border border-gray-200"
              >
                <div className="flex items-center gap-3">
                  <FileText className="w-5 h-5 text-gray-600" />
                  <div>
                    <p className="text-sm font-medium text-gray-900">
                      {attachment.filename || attachment.name || `Attachment ${idx + 1}`}
                    </p>
                    {attachment.size && (
                      <p className="text-xs text-gray-500">
                        {(attachment.size / 1024).toFixed(1)} KB
                      </p>
                    )}
                  </div>
                </div>
                <button className="p-2 hover:bg-gray-200 rounded-lg transition-colors">
                  <Download className="w-4 h-4 text-gray-600" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  const renderMessageContent = () => (
    <div className="space-y-6">
      {/* Message Header */}
      <div className="border-b border-gray-200 pb-4">
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-gradient-to-r from-green-500 to-emerald-500 rounded-full flex items-center justify-center">
              <User className="w-6 h-6 text-white" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-gray-900">
                {data.author || data.sender || data.user || "Unknown"}
              </h3>
              <p className="text-sm text-gray-600">
                #{data.channel || "general"} • {activity.timestamp ? formatDistanceToNow(parseISO(activity.timestamp), { addSuffix: true }) : "Unknown time"}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Message Content */}
      <div className="prose prose-sm max-w-none">
        <div className="whitespace-pre-wrap text-gray-900 text-base">
          {data.text || data.content || "No content available"}
        </div>
      </div>

      {/* Reactions */}
      {data.reactions && data.reactions.length > 0 && (
        <div className="border-t border-gray-200 pt-4">
          <div className="flex flex-wrap gap-2">
            {data.reactions.map((reaction: any, idx: number) => (
              <span
                key={idx}
                className="px-3 py-1.5 bg-gray-100 rounded-full text-sm flex items-center gap-1"
              >
                <span>{reaction.emoji || reaction.name}</span>
                <span className="text-gray-600">{reaction.count || 1}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Thread Context */}
      {data.thread_ts && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
          <p className="text-xs text-blue-900">
            💬 This message is part of a thread with {data.reply_count || 0} replies
          </p>
        </div>
      )}
    </div>
  );

  const renderMeetingContent = () => (
    <div className="space-y-6">
      {/* Meeting Header */}
      <div className="border-b border-gray-200 pb-4">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">
          {data.title || data.name || "Untitled Meeting"}
        </h2>

        <div className="grid grid-cols-2 gap-4 text-sm">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-gray-600" />
            <div>
              <span className="font-medium text-gray-700">Start Time:</span>
              <p className="text-gray-900">
                {data.start_time ? format(parseISO(data.start_time), "PPp") : "Unknown"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-gray-600" />
            <div>
              <span className="font-medium text-gray-700">Duration:</span>
              <p className="text-gray-900">{data.duration || data.duration_minutes || 60} minutes</p>
            </div>
          </div>
        </div>
      </div>

      {/* Meeting Description */}
      {(data.description || data.agenda) && (
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-2">Description</h3>
          <div className="prose prose-sm max-w-none">
            <p className="text-gray-900">{data.description || data.agenda}</p>
          </div>
        </div>
      )}

      {/* Attendees */}
      {data.attendees && data.attendees.length > 0 && (
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-3 flex items-center gap-2">
            <User className="w-4 h-4" />
            Attendees ({data.attendees.length})
          </h3>
          <div className="grid grid-cols-2 gap-2">
            {data.attendees.map((attendee: any, idx: number) => (
              <div key={idx} className="flex items-center gap-2 p-2 bg-gray-50 rounded-lg">
                <div className="w-8 h-8 bg-indigo-500 rounded-full flex items-center justify-center">
                  <span className="text-white text-xs font-medium">
                    {(typeof attendee === 'string' ? attendee : attendee.email || attendee.name || 'U').charAt(0).toUpperCase()}
                  </span>
                </div>
                <span className="text-sm text-gray-900">
                  {typeof attendee === 'string' ? attendee : attendee.email || attendee.name || 'Unknown'}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Join Link */}
      {data.join_url && (
        <div className="border-t border-gray-200 pt-4">
          <a
            href={data.join_url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-center gap-2 px-6 py-3 bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-medium rounded-xl hover:from-purple-700 hover:to-indigo-700 transition-all shadow-lg"
          >
            <Video className="w-5 h-5" />
            Join Meeting
            <ExternalLink className="w-4 h-4" />
          </a>
        </div>
      )}
    </div>
  );

  const renderDocumentContent = () => (
    <div className="space-y-6">
      {/* Document Header */}
      <div className="border-b border-gray-200 pb-4">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">
          {data.name || data.title || "Untitled Document"}
        </h2>

        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <span className="font-medium text-gray-700">Type:</span>
            <p className="text-gray-900">{data.type || data.mime_type || "Unknown"}</p>
          </div>
          <div>
            <span className="font-medium text-gray-700">Size:</span>
            <p className="text-gray-900">
              {data.size_bytes ? `${(data.size_bytes / 1024).toFixed(1)} KB` : "Unknown"}
            </p>
          </div>
          <div>
            <span className="font-medium text-gray-700">Modified By:</span>
            <p className="text-gray-900">{data.modified_by || data.last_modified_by || "Unknown"}</p>
          </div>
          <div>
            <span className="font-medium text-gray-700">Modified:</span>
            <p className="text-gray-900">
              {data.modified_at ? formatDistanceToNow(parseISO(data.modified_at), { addSuffix: true }) : "Unknown"}
            </p>
          </div>
        </div>
      </div>

      {/* Document Preview Placeholder */}
      <div className="bg-gray-50 border-2 border-dashed border-gray-300 rounded-xl p-12 text-center">
        <FileText className="w-16 h-16 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600 font-medium mb-2">Document Preview</p>
        <p className="text-sm text-gray-500">
          Preview functionality coming soon. Use the buttons below to view or share the document.
        </p>
      </div>

      {/* Actions */}
      <div className="grid grid-cols-2 gap-3">
        {data.url && (
          <a
            href={data.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-center gap-2 px-6 py-3 bg-indigo-600 text-white font-medium rounded-xl hover:bg-indigo-700 transition-all"
          >
            <ExternalLink className="w-5 h-5" />
            Open Document
          </a>
        )}
        <button
          onClick={onShare}
          className="flex items-center justify-center gap-2 px-6 py-3 bg-gray-600 text-white font-medium rounded-xl hover:bg-gray-700 transition-all"
        >
          <Share2 className="w-5 h-5" />
          Share
        </button>
      </div>
    </div>
  );

  const renderContent = () => {
    switch (activityType) {
      case "email":
        return renderEmailContent();
      case "message":
        return renderMessageContent();
      case "meeting":
        return renderMeetingContent();
      case "document":
        return renderDocumentContent();
      default:
        return <p className="text-gray-600">Content type not supported</p>;
    }
  };

  const getIcon = () => {
    switch (activityType) {
      case "email":
        return <Mail className="w-6 h-6 text-white" />;
      case "message":
        return <MessageSquare className="w-6 h-6 text-white" />;
      case "meeting":
        return <Video className="w-6 h-6 text-white" />;
      case "document":
        return <FileText className="w-6 h-6 text-white" />;
      default:
        return <FileText className="w-6 h-6 text-white" />;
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
          className="bg-white rounded-2xl shadow-2xl w-full max-w-4xl max-h-[90vh] overflow-hidden flex flex-col"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-indigo-50 to-purple-50">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 bg-gradient-to-r from-indigo-600 to-purple-600 rounded-xl flex items-center justify-center">
                {getIcon()}
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900 capitalize">
                  {activityType} Details
                </h3>
                <p className="text-sm text-gray-600">Full content view</p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/50 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-gray-600" />
            </button>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto p-6">
            {loading ? (
              <div className="flex items-center justify-center h-full">
                <div className="text-center">
                  <div className="w-12 h-12 border-4 border-indigo-600 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
                  <p className="text-gray-600">Loading content...</p>
                </div>
              </div>
            ) : (
              renderContent()
            )}
          </div>

          {/* Footer Actions */}
          <div className="flex items-center justify-between p-6 border-t border-gray-200 bg-gray-50">
            <div className="flex gap-2">
              {(activityType === "email" || activityType === "message") && onReply && (
                <button
                  onClick={onReply}
                  className="px-6 py-2 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-medium rounded-lg hover:from-indigo-700 hover:to-purple-700 transition-all flex items-center gap-2"
                >
                  <Reply className="w-4 h-4" />
                  Reply
                </button>
              )}
              {activityType === "email" && (
                <button className="px-4 py-2 bg-gray-200 text-gray-700 font-medium rounded-lg hover:bg-gray-300 transition-all flex items-center gap-2">
                  <Forward className="w-4 h-4" />
                  Forward
                </button>
              )}
            </div>
            <button
              onClick={onClose}
              className="px-6 py-2 text-sm font-medium text-gray-700 hover:bg-gray-200 rounded-lg transition-colors"
            >
              Close
            </button>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
