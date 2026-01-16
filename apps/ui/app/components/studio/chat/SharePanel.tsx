"use client";

import { FC, useEffect, useState, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Globe, Copy, Check, Loader2, Link as LinkIcon, Users, Trash2, Shield, UserPlus, Search } from "lucide-react";
import { WEBSOCKET_HTTP_URL } from "@/lib/config/api-urls";
import { publishSession } from "@/lib/api/sessions";

interface User {
    id: string;
    clerk_user_id: string;
    email: string;
    name?: string;
    first_name?: string;
    last_name?: string;
    image_url?: string;
}

interface Collaborator {
    id: string;
    user_id: string;
    role: "view" | "collaborate";
    created_at: string;
}

interface SharePanelProps {
    isOpen: boolean;
    onClose: () => void;
    sessionId: string;
    userId: string;
    userRole: "owner" | "editor" | "viewer";
    shareToken?: string;
}

export const SharePanel: FC<SharePanelProps> = ({
    isOpen,
    onClose,
    sessionId,
    userId,
    userRole,
    shareToken: initialShareToken,
}) => {
    const [shareToken, setShareToken] = useState(initialShareToken || "");
    const [loading, setLoading] = useState(false);
    const [copied, setCopied] = useState(false);
    const [error, setError] = useState("");

    const isOwner = userRole === "owner";
    const canManageCollaborators = isOwner;

    // Collaborators state
    const [collaborators, setCollaborators] = useState<Collaborator[]>([]);
    const [newCollaboratorId, setNewCollaboratorId] = useState("");
    const [newCollaboratorRole, setNewCollaboratorRole] = useState<"view" | "collaborate">("view");
    const [inviteLoading, setInviteLoading] = useState(false);
    
    // User search state
    const [searchQuery, setSearchQuery] = useState("");
    const [searchResults, setSearchResults] = useState<User[]>([]);
    const [searchLoading, setSearchLoading] = useState(false);
    const [showSearchResults, setShowSearchResults] = useState(false);
    const searchTimeoutRef = useRef<NodeJS.Timeout | null>(null);
    const searchInputRef = useRef<HTMLInputElement>(null);

    // Load collaborators when panel opens
    useEffect(() => {
        if (isOpen && sessionId && userId) {
            fetchCollaborators(sessionId);
            if (initialShareToken) {
                setShareToken(initialShareToken);
            }
        }
    }, [isOpen, sessionId, userId, initialShareToken]);

    // User search with debounce
    useEffect(() => {
        if (searchTimeoutRef.current) {
            clearTimeout(searchTimeoutRef.current);
        }

        if (searchQuery.trim().length >= 2) {
            searchTimeoutRef.current = setTimeout(() => {
                searchUsers(searchQuery);
            }, 300);
        } else {
            setSearchResults([]);
            setShowSearchResults(false);
        }

        return () => {
            if (searchTimeoutRef.current) {
                clearTimeout(searchTimeoutRef.current);
            }
        };
    }, [searchQuery]);

    const searchUsers = async (query: string) => {
        if (!query || query.length < 2) return;

        setSearchLoading(true);
        try {
            // Commented out API search - allow direct input for public link access
            // Try API first
            // const res = await fetch(
            //     `${WEBSOCKET_HTTP_URL}/api/users/search?q=${encodeURIComponent(query)}&limit=10${userId ? `&exclude_user_id=${userId}` : ""}`
            // );
            // if (res.ok) {
            //     const data = await res.json();
            //     const apiUsers = data.users || [];
            //     if (apiUsers.length > 0) {
            //         setSearchResults(apiUsers);
            //         setShowSearchResults(true);
            //     } else {
            //         // No API results - allow adding by email/user_id directly
            //         setSearchResults([]);
            //         setShowSearchResults(false);
            //     }
            // } else {
            //     // API failed - allow adding by email/user_id directly
            //     setSearchResults([]);
            //     setShowSearchResults(false);
            // }
            
            // Allow adding by email/user_id directly for public link access
            setSearchResults([]);
            setShowSearchResults(false);
        } catch (err) {
            console.error("Failed to search users:", err);
            // Allow adding by email/user_id directly
            setSearchResults([]);
            setShowSearchResults(false);
        } finally {
            setSearchLoading(false);
        }
    };

    // Commented out hardcoded user search - now allows direct email/user_id input
    // const searchHardcodedUsers = (query: string) => {
    //     const hardcodedUsers: User[] = [
    //         {
    //             id: "user_1",
    //             clerk_user_id: "user_2qhG1sYwpvY03TdxYPrWpgXo1gp",
    //             email: "raghvendra.pandey@jaiinfoway.com",
    //             name: "Raguvendra Pandey",
    //             first_name: "Raguvendra",
    //             last_name: "Pandey",
    //         },
    //         {
    //             id: "user_2",
    //             clerk_user_id: "user_vishal_kumar",
    //             email: "vishal.kumar2@jaiinfoway.com",
    //             name: "Vishal Kumar",
    //             first_name: "Vishal",
    //             last_name: "Kumar",
    //         },
    //         {
    //             id: "user_3",
    //             clerk_user_id: "user_vaibhav_srivastava",
    //             email: "vaibhav.srivastava@jaiinfoway.com",
    //             name: "Vaibhav Srivastava",
    //             first_name: "Vaibhav",
    //             last_name: "Srivastava",
    //         },
    //         {
    //             id: "user_4",
    //             clerk_user_id: "user_abhishek_kumar",
    //             email: "abhishek.kumar@jaiinfoway.com",
    //             name: "Abhishek Kumar",
    //             first_name: "Abhishek",
    //             last_name: "Kumar",
    //         },
    //     ];

    //     const lowerQuery = query.toLowerCase();
    //     const filtered = hardcodedUsers.filter(
    //         (user) =>
    //             user.name?.toLowerCase().includes(lowerQuery) ||
    //             user.email.toLowerCase().includes(lowerQuery) ||
    //             user.first_name?.toLowerCase().includes(lowerQuery) ||
    //             user.last_name?.toLowerCase().includes(lowerQuery)
    //     );

    //     setSearchResults(filtered);
    //     setShowSearchResults(filtered.length > 0);
    // };

    const selectUser = (user: User) => {
        setNewCollaboratorId(user.clerk_user_id);
        setSearchQuery(user.name || user.email);
        setShowSearchResults(false);
        searchInputRef.current?.blur();
    };

    const fetchCollaborators = async (sessionIdParam?: string) => {
        const id = sessionIdParam || sessionId;
        if (!id) return;

        try {
            const res = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${id}/collaborators`, {
                headers: { "X-User-Id": userId }
            });
            if (res.ok) {
                const data = await res.json();
                setCollaborators(data);
            } else {
                const errorData = await res.json().catch(() => ({ detail: "Failed to fetch collaborators" }));
                setError(errorData.detail || "Failed to fetch collaborators");
            }
        } catch (err) {
            console.error("Failed to fetch collaborators:", err);
            setError("Failed to fetch collaborators");
        }
    };

    const handleAddCollaborator = async () => {
        if (!newCollaboratorId.trim() || !sessionId) return;

        setInviteLoading(true);
        setError("");
        const isEmail = newCollaboratorId.includes("@");
        
        // For public link access, allow adding anonymous users with dummy IDs
        // If it's not an email and not a valid user_id format, create a dummy user_id
        let collaboratorId = newCollaboratorId.trim();
        if (!isEmail && !collaboratorId.startsWith("user_") && !collaboratorId.includes("@")) {
            // Generate a dummy user_id for anonymous/public link access
            // Format: anonymous_<timestamp>_<random>
            collaboratorId = `anonymous_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
        }
        
        try {
            const res = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${sessionId}/collaborators`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-User-Id": userId
                },
                body: JSON.stringify({
                    [isEmail ? "email" : "user_id"]: collaboratorId,
                    role: newCollaboratorRole
                })
            });

            if (!res.ok) {
                const errorData = await res.json().catch(() => ({ detail: "Failed to add collaborator" }));
                throw new Error(errorData.detail || errorData.message || "Failed to add collaborator");
            }

            setNewCollaboratorId("");
            setSearchQuery("");
            setSearchResults([]);
            fetchCollaborators();
        } catch (err: any) {
            const errorMessage = err.message || "Failed to add collaborator. Verify the input.";
            setError(errorMessage);
        } finally {
            setInviteLoading(false);
        }
    };

    const handleRemoveCollaborator = async (collabUserId: string) => {
        if (!sessionId) return;

        try {
            const res = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${sessionId}/collaborators/${collabUserId}`, {
                method: "DELETE",
                headers: { "X-User-Id": userId }
            });

            if (res.ok) {
                fetchCollaborators();
            } else {
                const errorData = await res.json().catch(() => ({ detail: "Failed to remove collaborator" }));
                setError(errorData.detail || "Failed to remove collaborator");
            }
        } catch (err) {
            console.error("Failed to remove collaborator:", err);
            setError("Failed to remove collaborator");
        }
    };

    const handlePublish = async () => {
        if (!sessionId) {
            setError("Session ID is required");
            return;
        }

        setLoading(true);
        setError("");

        try {
            const data = await publishSession(sessionId, userId);
            setShareToken(data.share_token);
        } catch (err: any) {
            const errorMessage = err.message || "Failed to generate link. Please try again.";
            setError(errorMessage);
        } finally {
            setLoading(false);
        }
    };

    const shareUrl = typeof window !== 'undefined'
        ? `${window.location.origin}/share/${shareToken}`
        : "";

    const copyToClipboard = () => {
        navigator.clipboard.writeText(shareUrl);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    if (!isOpen) return null;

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
                        initial={{ x: "100%" }}
                        animate={{ x: 0 }}
                        exit={{ x: "100%" }}
                        transition={{ type: "spring", damping: 25, stiffness: 200 }}
                        className="fixed right-0 top-0 bottom-0 w-80 bg-white shadow-2xl z-50 flex flex-col"
                    >
                        {/* Header */}
                        <div className="flex items-center justify-between p-4 border-b border-gray-200 shrink-0">
                            <h2 className="text-lg font-semibold text-gray-900">Share Session</h2>
                            <button
                                onClick={onClose}
                                className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                                aria-label="Close panel"
                            >
                                <X size={20} />
                            </button>
                        </div>

                        {/* Content */}
                        <div className="flex-1 overflow-y-auto p-4 space-y-4">
                            <div className="flex items-start gap-3 p-3 bg-purple-50 rounded-lg border border-purple-100">
                                <div className="w-8 h-8 bg-white rounded-lg flex items-center justify-center text-purple-600 shadow-sm shrink-0">
                                    <Globe size={18} />
                                </div>
                                <div className="min-w-0 flex-1">
                                    <h3 className="font-medium text-sm text-gray-900">Public Link</h3>
                                    <p className="text-xs text-gray-500 mt-1">
                                        Anyone with the link can view this conversation.
                                    </p>
                                </div>
                            </div>

                            {error && (
                                <div className="p-3 bg-red-50 text-red-600 text-sm rounded-lg border border-red-100">
                                    {error}
                                </div>
                            )}

                            {!shareToken ? (
                                <div className="flex justify-center">
                                    <button
                                        onClick={handlePublish}
                                        disabled={loading || !sessionId || !isOwner}
                                        className="flex items-center justify-center gap-2 px-4 py-2.5 bg-purple-600 hover:bg-purple-700 text-white text-sm font-medium rounded-lg transition-all shadow-lg shadow-purple-200 disabled:opacity-70 disabled:cursor-not-allowed w-full"
                                    >
                                        {loading ? <Loader2 className="animate-spin" size={18} /> : <LinkIcon size={18} />}
                                        <span>Create Public Link</span>
                                    </button>
                                </div>
                            ) : (
                                <div className="space-y-3">
                                    <label className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                                        Public Link
                                    </label>
                                    <div className="flex items-center gap-2">
                                        <input
                                            type="text"
                                            value={shareUrl}
                                            readOnly
                                            className="flex-1 bg-gray-50 border border-gray-200 rounded-lg px-3 py-2 text-xs text-gray-600 focus:outline-none focus:ring-2 focus:ring-purple-500/20"
                                        />
                                        <button
                                            onClick={copyToClipboard}
                                            className="p-2 bg-white border border-gray-200 hover:bg-gray-50 rounded-lg text-gray-500 transition-colors shadow-sm"
                                            title="Copy to clipboard"
                                        >
                                            {copied ? <Check size={16} className="text-green-600" /> : <Copy size={16} />}
                                        </button>
                                    </div>
                                    <p className="text-xs text-center text-gray-400">
                                        This link allows read-only access to the chat history.
                                    </p>
                                </div>
                            )}

                            <div className="border-t border-gray-100 pt-4 space-y-4">
                                <div className="flex items-center gap-2 text-gray-900 font-medium">
                                    <Users size={18} />
                                    <h3>Collaborators</h3>
                                </div>

                                {!canManageCollaborators && (
                                    <div className="p-3 bg-yellow-50 border border-yellow-200 rounded-lg text-xs text-yellow-700">
                                        Only owners can manage collaborators
                                    </div>
                                )}
                                <div className={`flex flex-col gap-2 relative ${!canManageCollaborators ? 'opacity-50' : ''}`}>
                                    <div className="flex gap-2">
                                        <div className="flex-1 relative">
                                            <div className="relative">
                                                <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                                                <input
                                                    ref={searchInputRef}
                                                    type="text"
                                                    placeholder="Enter email or user ID..."
                                                    value={searchQuery}
                                                    onChange={(e) => {
                                                        setSearchQuery(e.target.value);
                                                        setNewCollaboratorId(e.target.value);
                                                    }}
                                                    onFocus={() => {
                                                        if (searchResults.length > 0) {
                                                            setShowSearchResults(true);
                                                        }
                                                    }}
                                                    onBlur={() => {
                                                        setTimeout(() => setShowSearchResults(false), 200);
                                                    }}
                                                    className="w-full bg-white border border-gray-200 rounded-lg pl-9 pr-3 py-2 text-xs outline-none focus:ring-2 focus:ring-purple-500/20"
                                                />
                                            </div>
                                            
                                            {showSearchResults && searchResults.length > 0 && (
                                                <div className="absolute z-50 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-48 overflow-y-auto">
                                                    {searchResults.map((user) => (
                                                        <div
                                                            key={user.id}
                                                            onClick={() => selectUser(user)}
                                                            className="p-3 hover:bg-gray-50 cursor-pointer flex items-center gap-3 border-b border-gray-100 last:border-b-0"
                                                        >
                                                            <div className="w-8 h-8 bg-purple-100 rounded-full flex items-center justify-center text-xs font-bold text-purple-600 shrink-0">
                                                                {user.name?.charAt(0).toUpperCase() || user.email.charAt(0).toUpperCase()}
                                                            </div>
                                                            <div className="flex-1 min-w-0">
                                                                <p className="text-sm font-medium text-gray-900 truncate">
                                                                    {user.name || user.email}
                                                                </p>
                                                                {user.name && (
                                                                    <p className="text-xs text-gray-500 truncate">{user.email}</p>
                                                                )}
                                                            </div>
                                                        </div>
                                                    ))}
                                                </div>
                                            )}
                                            
                                            {searchLoading && (
                                                <div className="absolute right-3 top-1/2 -translate-y-1/2">
                                                    <Loader2 size={16} className="animate-spin text-gray-400" />
                                                </div>
                                            )}
                                        </div>
                                        <select
                                            value={newCollaboratorRole}
                                            onChange={(e) => setNewCollaboratorRole(e.target.value as "view" | "collaborate")}
                                            className="text-xs px-2 py-2 border border-gray-200 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500/20"
                                        >
                                            <option value="view">View</option>
                                            <option value="collaborate">Collaborate</option>
                                        </select>
                                        <button
                                            onClick={handleAddCollaborator}
                                            disabled={inviteLoading || !newCollaboratorId.trim() || !canManageCollaborators}
                                            className="p-2 bg-black text-white rounded-lg hover:bg-gray-800 transition-colors disabled:opacity-50 shrink-0"
                                        >
                                            {inviteLoading ? <Loader2 size={16} className="animate-spin" /> : <UserPlus size={16} />}
                                        </button>
                                    </div>
                                    <p className="text-[10px] text-gray-400 px-1">
                                        Enter email or user ID. Public link users will be added as anonymous with dummy IDs. Users with &quot;View&quot; can only read, &quot;Collaborate&quot; can extend the chat.
                                    </p>
                                </div>

                                {/* Collaborator List */}
                                <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                                    {collaborators.length === 0 ? (
                                        <p className="text-xs text-gray-400 text-center py-2 italic">No collaborators yet.</p>
                                    ) : (
                                        collaborators.map((collab) => {
                                            // Generate display name - show "Anonymous User" for anonymous/dummy IDs
                                            const isAnonymous = collab.user_id.startsWith("anonymous_") || 
                                                               collab.user_id === "anonymous" ||
                                                               (!collab.user_id.includes("@") && !collab.user_id.startsWith("user_"));
                                            
                                            // Extract a short ID for display (last 6 chars after last underscore)
                                            let displayName: string;
                                            let displayInitial: string;
                                            
                                            if (isAnonymous) {
                                                // For anonymous users, show "Anonymous User" with a short ID
                                                const shortId = collab.user_id.includes("_") 
                                                    ? collab.user_id.split("_").pop()?.substring(0, 6) || "xxxxxx"
                                                    : collab.user_id.substring(0, 6);
                                                displayName = `Anonymous User (${shortId})`;
                                                displayInitial = "A";
                                            } else if (collab.user_id.includes("@")) {
                                                // Email format
                                                displayName = collab.user_id.split("@")[0];
                                                displayInitial = displayName.charAt(0).toUpperCase();
                                            } else {
                                                // User ID format
                                                displayName = collab.user_id.replace("user_", "User ");
                                                displayInitial = displayName.charAt(0).toUpperCase();
                                            }
                                            
                                            return (
                                                <div key={collab.id} className="flex items-center justify-between p-2 hover:bg-gray-50 rounded-lg transition-colors border border-transparent hover:border-gray-100">
                                                    <div className="flex items-center gap-3 min-w-0">
                                                        <div className="w-8 h-8 bg-purple-100 rounded-full flex items-center justify-center text-xs font-bold text-purple-600 shrink-0">
                                                            {displayInitial}
                                                        </div>
                                                        <div className="min-w-0">
                                                            <p className="text-sm font-medium text-gray-900 truncate">
                                                                {displayName}
                                                            </p>
                                                            <div className="flex items-center gap-1 text-[10px] text-gray-500">
                                                                <Shield size={10} />
                                                                <span className="capitalize">
                                                                    {collab.role === "view" ? "View" : collab.role === "collaborate" ? "Collaborate" : collab.role}
                                                                </span>
                                                            </div>
                                                        </div>
                                                    </div>
                                                    {canManageCollaborators && (
                                                        <button
                                                            onClick={() => handleRemoveCollaborator(collab.user_id)}
                                                            className="p-1.5 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-all shrink-0"
                                                            title="Remove access"
                                                        >
                                                            <Trash2 size={14} />
                                                        </button>
                                                    )}
                                                </div>
                                            );
                                        })
                                    )}
                                </div>
                            </div>
                        </div>
                    </motion.div>
                </>
            )}
        </AnimatePresence>
    );
};
