"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Mail, MessageSquare, Link2, Copy, CheckCircle2, Loader2 } from "lucide-react";
import { EMAIL_SERVICE_URL, MESSAGE_SERVICE_URL } from "@/lib/config/api-urls";

interface ShareDocumentModalProps {
  activity: any;
  userId: string;
  onClose: () => void;
}

export function ShareDocumentModal({ activity, userId, onClose }: ShareDocumentModalProps) {
  const [shareMethod, setShareMethod] = useState<'email' | 'slack' | 'link'>('link');
  const [recipient, setRecipient] = useState('');
  const [message, setMessage] = useState('');
  const [sending, setSending] = useState(false);
  const [linkCopied, setLinkCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const documentData = activity.data || {};
  const documentName = documentData.name || documentData.title || 'Document';
  const documentUrl = documentData.url || documentData.web_view_link || documentData.link || '';

  const handleCopyLink = async () => {
    try {
      if (documentUrl) {
        await navigator.clipboard.writeText(documentUrl);
        setLinkCopied(true);
        setTimeout(() => setLinkCopied(false), 2000);
      } else {
        setError('No shareable link available for this document');
      }
    } catch (err) {
      setError('Failed to copy link to clipboard');
    }
  };

  const handleShare = async () => {
    if (!recipient.trim()) {
      setError('Please enter a recipient');
      return;
    }

    try {
      setSending(true);
      setError(null);

      if (shareMethod === 'email') {
        const response = await fetch(`${EMAIL_SERVICE_URL}/api/email/send`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_id: userId,
            to: recipient,
            subject: `Document shared: ${documentName}`,
            body: `${message}\n\nDocument: ${documentName}\nLink: ${documentUrl}`,
            metadata: {
              type: 'document_share',
              document_id: activity.activity_id
            }
          })
        });

        if (!response.ok) {
          throw new Error('Failed to send email');
        }

        setSuccess(true);
        setTimeout(() => {
          onClose();
        }, 1500);
      } else if (shareMethod === 'slack') {
        const response = await fetch(`${MESSAGE_SERVICE_URL}/api/message/send`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_id: userId,
            channel: recipient,
            message: `${message}\n\n📄 *${documentName}*\n${documentUrl}`,
            metadata: {
              type: 'document_share',
              document_id: activity.activity_id
            }
          })
        });

        if (!response.ok) {
          throw new Error('Failed to send Slack message');
        }

        setSuccess(true);
        setTimeout(() => {
          onClose();
        }, 1500);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to share document');
    } finally {
      setSending(false);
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
          className="bg-white dark:bg-gray-800 rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-700 bg-gradient-to-r from-indigo-50 to-purple-50 dark:from-indigo-950 dark:to-purple-950">
            <div>
              <h3 className="text-xl font-bold text-gray-900 dark:text-gray-100">Share Document</h3>
              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">{documentName}</p>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/50 dark:hover:bg-gray-700/50 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-gray-600 dark:text-gray-400" />
            </button>
          </div>

          {/* Content */}
          <div className="p-6 space-y-6">
            {/* Success Message */}
            {success && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                className="p-4 bg-green-50 dark:bg-green-950/20 border-2 border-green-200 dark:border-green-800 rounded-lg flex items-center gap-3"
              >
                <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-green-400" />
                <p className="text-sm font-medium text-green-900 dark:text-green-100">
                  Document shared successfully!
                </p>
              </motion.div>
            )}

            {/* Error Message */}
            {error && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                className="p-4 bg-red-50 dark:bg-red-950/20 border-2 border-red-200 dark:border-red-800 rounded-lg"
              >
                <p className="text-sm font-medium text-red-900 dark:text-red-100">{error}</p>
              </motion.div>
            )}

            {/* Share Method Tabs */}
            <div className="flex gap-2">
              <button
                onClick={() => setShareMethod('link')}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
                  shareMethod === 'link'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                }`}
              >
                <Link2 className="w-4 h-4" />
                Copy Link
              </button>
              <button
                onClick={() => setShareMethod('email')}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
                  shareMethod === 'email'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                }`}
              >
                <Mail className="w-4 h-4" />
                Email
              </button>
              <button
                onClick={() => setShareMethod('slack')}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium transition-all ${
                  shareMethod === 'slack'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                }`}
              >
                <MessageSquare className="w-4 h-4" />
                Slack
              </button>
            </div>

            {/* Link Sharing */}
            {shareMethod === 'link' && (
              <div className="space-y-4">
                <div className="p-4 bg-gray-50 dark:bg-gray-700/50 rounded-lg border border-gray-200 dark:border-gray-600">
                  <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">Document Link:</p>
                  <div className="flex items-center gap-2">
                    <input
                      type="text"
                      value={documentUrl || 'No link available'}
                      readOnly
                      className="flex-1 px-3 py-2 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-600 rounded-lg text-sm text-gray-900 dark:text-gray-100"
                    />
                    <button
                      onClick={handleCopyLink}
                      disabled={!documentUrl}
                      className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all flex items-center gap-2"
                    >
                      {linkCopied ? (
                        <>
                          <CheckCircle2 className="w-4 h-4" />
                          Copied!
                        </>
                      ) : (
                        <>
                          <Copy className="w-4 h-4" />
                          Copy
                        </>
                      )}
                    </button>
                  </div>
                </div>
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  Anyone with this link can access the document
                </p>
              </div>
            )}

            {/* Email/Slack Sharing */}
            {(shareMethod === 'email' || shareMethod === 'slack') && (
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    {shareMethod === 'email' ? 'Recipient Email' : 'Slack Channel/User'}
                  </label>
                  <input
                    type={shareMethod === 'email' ? 'email' : 'text'}
                    value={recipient}
                    onChange={(e) => setRecipient(e.target.value)}
                    placeholder={shareMethod === 'email' ? 'name@example.com' : '@user or #channel'}
                    className="w-full px-4 py-3 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Message (optional)
                  </label>
                  <textarea
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Add a message..."
                    rows={3}
                    className="w-full px-4 py-3 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none"
                  />
                </div>

                <button
                  onClick={handleShare}
                  disabled={sending || !recipient.trim()}
                  className="w-full px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-medium rounded-xl hover:from-indigo-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg flex items-center justify-center gap-2"
                >
                  {sending ? (
                    <>
                      <Loader2 className="w-5 h-5 animate-spin" />
                      Sending...
                    </>
                  ) : (
                    <>
                      {shareMethod === 'email' ? <Mail className="w-5 h-5" /> : <MessageSquare className="w-5 h-5" />}
                      Share via {shareMethod === 'email' ? 'Email' : 'Slack'}
                    </>
                  )}
                </button>
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end p-6 border-t border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/50">
            <button
              onClick={onClose}
              className="px-6 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-lg transition-colors"
            >
              Close
            </button>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
