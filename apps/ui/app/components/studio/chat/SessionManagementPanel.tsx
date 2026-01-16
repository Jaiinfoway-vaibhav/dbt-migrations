"use client";

import { FC, useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Plus, MessageSquare, Clock, Loader2, Trash2 } from "lucide-react";
import { formatDistanceToNow, format, isWithinInterval, subDays } from "date-fns";
import { listSessions, createNewSession } from "@/lib/api/sessions";
import type { Session } from "@/lib/api/sessions";

interface SessionManagementPanelProps {
    isOpen: boolean;
    onClose: () => void;
    userId: string;
    currentSessionId: string | null;
    onSessionSelect: (sessionId: string) => void;
    onNewSession: () => void;
    onSessionDelete?: (sessionId: string) => Promise<void>;
}

export const SessionManagementPanel: FC<SessionManagementPanelProps> = ({
    isOpen,
    onClose,
    userId,
    currentSessionId,
    onSessionSelect,
    onNewSession,
    onSessionDelete,
}) => {
    const [sessions, setSessions] = useState<Session[]>([]);
    const [isLoading, setIsLoading] = useState(false);
    const [isCreating, setIsCreating] = useState(false);
    const [deletingSessionId, setDeletingSessionId] = useState<string | null>(null);
    const [showDeleteConfirm, setShowDeleteConfirm] = useState<string | null>(null);

    // Load sessions when panel opens
    useEffect(() => {
        if (isOpen && userId) {
            loadSessions();
        }
    }, [isOpen, userId]);

    const loadSessions = async () => {
        setIsLoading(true);
        try {
            const response = await listSessions(userId);
            setSessions(response.sessions || []);
        } catch (error) {
            console.error("Failed to load sessions:", error);
        } finally {
            setIsLoading(false);
        }
    };

    const handleNewSession = async () => {
        setIsCreating(true);
        try {
            await onNewSession();
            // Reload sessions to show the new one
            await loadSessions();
            onClose();
        } catch (error) {
            console.error("Failed to create new session:", error);
        } finally {
            setIsCreating(false);
        }
    };

    const handleSessionClick = (sessionId: string) => {
        onSessionSelect(sessionId);
        onClose();
    };

    const handleDeleteClick = (e: React.MouseEvent, sessionId: string) => {
        e.stopPropagation(); // Prevent session selection
        setShowDeleteConfirm(sessionId);
    };

    const handleDeleteConfirm = async (sessionId: string) => {
        if (!onSessionDelete) return;
        
        setDeletingSessionId(sessionId);
        setShowDeleteConfirm(null);
        
        try {
            await onSessionDelete(sessionId);
            // Reload sessions list
            await loadSessions();
        } catch (error) {
            console.error("Failed to delete session:", error);
            alert(error instanceof Error ? error.message : "Failed to delete session. Please try again.");
        } finally {
            setDeletingSessionId(null);
        }
    };

    const handleDeleteCancel = () => {
        setShowDeleteConfirm(null);
    };

    const formatTime = (dateString: string | null) => {
        if (!dateString) return "";
        
        const date = new Date(dateString);
        const now = new Date();
        
        // Check if date is within the last 7 days
        const sevenDaysAgo = subDays(now, 7);
        const isWithinLastWeek = isWithinInterval(date, { start: sevenDaysAgo, end: now });
        
        if (isWithinLastWeek) {
            // Use formatDistanceToNow for relative time (e.g., "2 minutes ago", "3 hours ago")
            return formatDistanceToNow(date, { addSuffix: true });
        }
        
        // For dates older than 7 days, show formatted date
        return format(date, "MMM d");
    };

    return (
        <AnimatePresence>
            {isOpen && (
                <>
                    {/* Backdrop */}
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        onClick={onClose}
                        className="fixed inset-0 bg-black/20 z-40"
                    />
                    
                    {/* Panel */}
                    <motion.div
                        initial={{ x: "-100%" }}
                        animate={{ x: 0 }}
                        exit={{ x: "-100%" }}
                        transition={{ type: "spring", damping: 25, stiffness: 200 }}
                        className="fixed left-0 top-0 bottom-0 w-80 bg-white shadow-2xl z-50 flex flex-col"
                    >
                        {/* Header */}
                        <div className="flex items-center justify-between p-4 border-b border-gray-200 shrink-0">
                            <h2 className="text-lg font-semibold text-gray-900">Chat Sessions</h2>
                            <button
                                onClick={onClose}
                                className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                                aria-label="Close panel"
                            >
                                <X size={20} />
                            </button>
                        </div>

                        {/* New Session Button */}
                        <div className="p-4 border-b border-gray-200 shrink-0">
                            <button
                                onClick={handleNewSession}
                                disabled={isCreating}
                                className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-purple-600 hover:bg-purple-700 disabled:bg-purple-400 text-white rounded-lg font-medium transition-colors disabled:cursor-not-allowed"
                            >
                                {isCreating ? (
                                    <>
                                        <Loader2 size={18} className="animate-spin" />
                                        <span>Creating...</span>
                                    </>
                                ) : (
                                    <>
                                        <Plus size={18} />
                                        <span>New Chat</span>
                                    </>
                                )}
                            </button>
                        </div>

                        {/* Sessions List */}
                        <div className="flex-1 overflow-y-auto p-4">
                            {isLoading ? (
                                <div className="flex items-center justify-center py-12">
                                    <Loader2 size={24} className="text-gray-400 animate-spin" />
                                </div>
                            ) : sessions.length === 0 ? (
                                <div className="flex flex-col items-center justify-center py-12 text-center">
                                    <MessageSquare size={48} className="text-gray-300 mb-3" />
                                    <p className="text-sm font-medium text-gray-600 mb-1">No sessions yet</p>
                                    <p className="text-xs text-gray-400">Create your first chat session</p>
                                </div>
                            ) : (
                                <div className="space-y-2">
                                    {sessions.map((session) => {
                                        const isActive = session.session_id === currentSessionId;
                                        const isDeleting = deletingSessionId === session.session_id;
                                        const showConfirm = showDeleteConfirm === session.session_id;
                                        
                                        return (
                                            <div
                                                key={session.session_id}
                                                className={`relative w-full flex items-start gap-3 p-3 rounded-lg transition-all border group ${
                                                    isActive
                                                        ? "bg-purple-50 border-purple-200 shadow-sm"
                                                        : "bg-white border-gray-200 hover:bg-gray-50 hover:border-gray-300"
                                                } ${showConfirm ? "ring-2 ring-red-200" : ""}`}
                                            >
                                                {showConfirm ? (
                                                    // Confirmation dialog
                                                    <div className="flex-1 flex flex-col gap-2">
                                                        <p className="text-sm font-medium text-gray-900">
                                                            Delete this session?
                                                        </p>
                                                        <p className="text-xs text-gray-500 truncate">
                                                            This action cannot be undone. All messages and documents will be permanently deleted.
                                                        </p>
                                                        <div className="flex items-center gap-2 mt-1">
                                                            <button
                                                                onClick={() => handleDeleteConfirm(session.session_id)}
                                                                disabled={isDeleting}
                                                                className="px-3 py-1.5 text-xs font-medium text-white bg-red-600 hover:bg-red-700 disabled:bg-red-400 rounded-md transition-colors disabled:cursor-not-allowed"
                                                            >
                                                                {isDeleting ? (
                                                                    <>
                                                                        <Loader2 size={12} className="inline animate-spin mr-1" />
                                                                        Deleting...
                                                                    </>
                                                                ) : (
                                                                    "Delete"
                                                                )}
                                                            </button>
                                                            <button
                                                                onClick={handleDeleteCancel}
                                                                disabled={isDeleting}
                                                                className="px-3 py-1.5 text-xs font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 disabled:bg-gray-50 rounded-md transition-colors disabled:cursor-not-allowed"
                                                            >
                                                                Cancel
                                                            </button>
                                                        </div>
                                                    </div>
                                                ) : (
                                                    // Normal session item
                                                    <>
                                                        <button
                                                            onClick={() => handleSessionClick(session.session_id)}
                                                            className="flex-1 flex items-start gap-3 text-left w-full"
                                                        >
                                                            <div className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${
                                                                isActive
                                                                    ? "bg-purple-500"
                                                                    : "bg-gradient-to-br from-purple-400 to-purple-600"
                                                            }`}>
                                                                <MessageSquare className="w-5 h-5 text-white" />
                                                            </div>
                                                            <div className="flex-1 min-w-0">
                                                                <div className="flex items-center justify-between gap-2 mb-1 overflow-hidden">
                                                                    <p className={`text-sm font-medium truncate ${
                                                                        isActive ? "text-purple-900" : "text-gray-900"
                                                                    }`}>
                                                                        {session.title || "Untitled Chat"}
                                                                    </p>
                                                                    {isActive && (
                                                                        <span className="text-xs font-medium text-purple-600 bg-purple-100 px-2 py-0.5 rounded-full shrink-0">
                                                                            Active
                                                                        </span>
                                                                    )}
                                                                </div>
                                                                {session.last_message_preview && (
                                                                    <p className="text-xs text-gray-500 truncate line-clamp-1 mb-1">
                                                                        {session.last_message_preview}
                                                                    </p>
                                                                )}
                                                                <div className="flex items-center gap-1.5 text-xs text-gray-400">
                                                                    <Clock size={12} />
                                                                    <span>{formatTime(session.last_message_at || session.updated_at)}</span>
                                                                    {session.message_count > 0 && (
                                                                        <>
                                                                            <span>•</span>
                                                                            <span>{session.message_count} messages</span>
                                                                        </>
                                                                    )}
                                                                    {session.document_count > 0 && (
                                                                        <>
                                                                            <span>•</span>
                                                                            <span>{session.document_count} docs</span>
                                                                        </>
                                                                    )}
                                                                </div>
                                                            </div>
                                                        </button>
                                                        {onSessionDelete && (
                                                            <button
                                                                onClick={(e) => handleDeleteClick(e, session.session_id)}
                                                                disabled={isDeleting}
                                                                className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-md transition-colors shrink-0 opacity-0 group-hover:opacity-100 disabled:opacity-50 disabled:cursor-not-allowed"
                                                                aria-label="Delete session"
                                                            >
                                                                {isDeleting ? (
                                                                    <Loader2 size={16} className="animate-spin" />
                                                                ) : (
                                                                    <Trash2 size={16} />
                                                                )}
                                                            </button>
                                                        )}
                                                    </>
                                                )}
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>
                    </motion.div>
                </>
            )}
        </AnimatePresence>
    );
};
