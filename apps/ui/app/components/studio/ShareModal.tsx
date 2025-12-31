import { FC, useState, useEffect, useRef } from "react";
import { X, Globe, Copy, Check, Loader2, Link as LinkIcon, Users, Trash2, Shield, UserPlus, Search } from "lucide-react";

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

interface ShareModalProps {
    isOpen: boolean;
    onClose: () => void;
    conversationId?: string;
    shareToken?: string;
    currentUserId?: string;
    onConversationCreated?: (conversationId: string) => void; // Callback when a new conversation is created
}

const ShareModal: FC<ShareModalProps> = ({
    isOpen,
    onClose,
    conversationId,
    shareToken: initialShareToken,
    currentUserId,
    onConversationCreated
}) => {
    const [shareToken, setShareToken] = useState(initialShareToken || "");
    const [loading, setLoading] = useState(false);
    const [copied, setCopied] = useState(false);
    const [error, setError] = useState("");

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

    const [actualConversationId, setActualConversationId] = useState<string | undefined>(undefined);
    const [isInitializing, setIsInitializing] = useState(false);

    // Create or get conversation from session ID
    useEffect(() => {
        if (isOpen && conversationId) {
            // Reset state when modal opens
            setActualConversationId(undefined);
            setError("");
            ensureConversation();
        }
    }, [isOpen, conversationId]);

    const ensureConversation = async () => {
        if (!conversationId || !currentUserId) return;

        setIsInitializing(true);
        setError("");

        // Check if conversationId is a UUID
        const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(conversationId);
        
        if (isUUID) {
            // Already a UUID, use it directly
            setActualConversationId(conversationId);
            await fetchCollaborators(conversationId);
            setIsInitializing(false);
            return;
        }

        // Session ID - need to create or get conversation
        try {
            const res = await fetch(`http://localhost:8004/api/conversations/`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-User-Id": currentUserId
                },
                body: JSON.stringify({
                    user_id: currentUserId,
                    title: "Shared Chat",
                    document_ids: [] as string[]
                })
            });

            if (res.ok) {
                const data = await res.json();
                // Extract UUID from response - it might be in different formats
                const convId = data.id || data.conversation_id || data.uuid;
                if (!convId) {
                    throw new Error("No conversation ID in response");
                }
                console.log("Created conversation with ID:", convId);
                setActualConversationId(convId);
                await fetchCollaborators(convId);
                
                // CRITICAL: Notify parent to switch to this conversation ID
                // This ensures User A switches from session-* to UUID when sharing
                if (onConversationCreated) {
                    console.log(`[ShareModal] Notifying parent to switch to conversation: ${convId}`);
                    onConversationCreated(convId);
                }
            } else {
                const errorData = await res.json().catch(() => ({ detail: "Failed to create conversation" }));
                const errorMsg = errorData.detail || errorData.message || JSON.stringify(errorData);
                console.error("Failed to create conversation:", errorMsg);
                setError(errorMsg);
            }
        } catch (err: any) {
            const errorMessage = err.message || "Failed to initialize conversation";
            setError(errorMessage);
        } finally {
            setIsInitializing(false);
        }
    };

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
            const res = await fetch(
                `http://localhost:8004/api/users/search?q=${encodeURIComponent(query)}&limit=10${currentUserId ? `&exclude_user_id=${currentUserId}` : ""}`
            );
            if (res.ok) {
                const data = await res.json();
                setSearchResults(data.users || []);
                setShowSearchResults(true);
            }
        } catch (err) {
            console.error("Failed to search users:", err);
            setSearchResults([]);
        } finally {
            setSearchLoading(false);
        }
    };

    const selectUser = (user: User) => {
        setNewCollaboratorId(user.clerk_user_id);
        setSearchQuery(user.name || user.email);
        setShowSearchResults(false);
        searchInputRef.current?.blur();
    };

    const fetchCollaborators = async (convId?: string) => {
        const id = convId || actualConversationId;
        if (!id) {
            console.warn("No conversation ID available for fetching collaborators");
            return;
        }
        
        // Ensure it's a UUID, not a session ID
        const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);
        if (!isUUID) {
            console.warn("Invalid conversation ID format:", id);
            return;
        }
        
        try {
            const res = await fetch(`http://localhost:8004/api/conversations/${id}/collaborators`, {
                headers: { "X-User-Id": currentUserId || "" }
            });
            if (res.ok) {
                const data = await res.json();
                setCollaborators(data);
            } else {
                const errorData = await res.json().catch(() => ({ detail: "Failed to fetch collaborators" }));
                console.error("Failed to fetch collaborators:", errorData.detail || errorData);
            }
        } catch (err) {
            console.error("Failed to fetch collaborators:", err);
        }
    };

    const handleAddCollaborator = async () => {
        if (!newCollaboratorId.trim() || !actualConversationId) return;

        setInviteLoading(true);
        setError("");
        const isEmail = newCollaboratorId.includes("@");
        try {
            const res = await fetch(`http://localhost:8004/api/conversations/${actualConversationId}/collaborators`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-User-Id": currentUserId || ""
                },
                body: JSON.stringify({
                    [isEmail ? "email" : "user_id"]: newCollaboratorId.trim(),
                    role: newCollaboratorRole
                })
            });

            if (!res.ok) {
                const errorData = await res.json().catch(() => ({ detail: "Failed to add collaborator" }));
                throw new Error(errorData.detail || errorData.message || "Failed to add collaborator");
            }

            const responseData = await res.json().catch(() => ({}));
            
            setNewCollaboratorId("");
            setSearchQuery("");
            setSearchResults([]);
            fetchCollaborators();
        } catch (err: any) {
            const errorMessage = err.message || (typeof err === 'string' ? err : "Failed to add collaborator. Verify the input.");
            setError(errorMessage);
        } finally {
            setInviteLoading(false);
        }
    };

    const handleRemoveCollaborator = async (userId: string) => {
        if (!actualConversationId) return;

        try {
            const res = await fetch(`http://localhost:8004/api/conversations/${actualConversationId}/collaborators/${userId}`, {
                method: "DELETE",
                headers: { "X-User-Id": currentUserId || "" }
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

    if (!isOpen) return null;

    const handlePublish = async () => {
        if (!actualConversationId) {
            setError("Please wait for conversation to be initialized");
            return;
        }

        setLoading(true);
        setError("");

        try {
            const res = await fetch(`http://localhost:8004/api/conversations/${actualConversationId}/publish`, {
                method: "POST",
                headers: { "X-User-Id": currentUserId || "" }
            });

            if (!res.ok) {
                const errorData = await res.json().catch(() => ({ detail: "Failed to publish conversation" }));
                throw new Error(errorData.detail || errorData.message || "Failed to publish conversation");
            }

            const data = await res.json();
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

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-2 md:p-4">
            <div className="bg-white rounded-xl md:rounded-2xl w-full max-w-md max-h-[90vh] md:max-h-[85vh] shadow-2xl overflow-hidden animate-in fade-in zoom-in duration-200 flex flex-col">

                {/* Header */}
                <div className="p-3 md:p-4 border-b border-gray-100 flex items-center justify-between shrink-0">
                    <h2 className="text-base md:text-lg font-semibold text-gray-900">Share Conversation</h2>
                    <button onClick={onClose} className="p-1 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors touch-manipulation">
                        <X size={20} />
                    </button>
                </div>

                {/* Content */}
                <div className="p-4 md:p-6 space-y-4 md:space-y-6 overflow-y-auto flex-1 min-h-0">

                    <div className="flex items-start gap-3 md:gap-4 p-3 md:p-4 bg-purple-50 rounded-lg md:rounded-xl border border-purple-100">
                        <div className="w-8 h-8 md:w-10 md:h-10 bg-white rounded-lg flex items-center justify-center text-purple-600 shadow-sm shrink-0">
                            <Globe size={18} className="md:w-5 md:h-5" />
                        </div>
                        <div className="min-w-0 flex-1">
                            <h3 className="font-medium text-sm md:text-base text-gray-900">Public Link</h3>
                            <p className="text-xs md:text-sm text-gray-500 mt-1">
                                Anyone with the link can view this conversation.
                            </p>
                        </div>
                    </div>

                    {error && (
                        <div className="p-3 bg-red-50 text-red-600 text-sm rounded-lg border border-red-100">
                            {error}
                        </div>
                    )}

                    {isInitializing ? (
                        <div className="flex justify-center">
                            <div className="flex items-center gap-2 text-gray-500">
                                <Loader2 className="animate-spin" size={18} />
                                <span>Initializing...</span>
                            </div>
                        </div>
                    ) : !shareToken ? (
                        <div className="flex justify-center">
                            <button
                                onClick={handlePublish}
                                disabled={loading || !actualConversationId}
                                className="flex items-center justify-center gap-2 px-4 md:px-6 py-2.5 md:py-3 bg-purple-600 hover:bg-purple-700 text-white text-sm md:text-base font-medium rounded-lg md:rounded-xl transition-all shadow-lg shadow-purple-200 disabled:opacity-70 disabled:cursor-not-allowed touch-manipulation w-full"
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
                                    className="flex-1 bg-gray-50 border border-gray-200 rounded-lg md:rounded-xl px-3 md:px-4 py-2 md:py-3 text-xs md:text-sm text-gray-600 focus:outline-none focus:ring-2 focus:ring-purple-500/20"
                                />
                                <button
                                    onClick={copyToClipboard}
                                    className="p-2 md:p-3 bg-white border border-gray-200 hover:bg-gray-50 rounded-lg md:rounded-xl text-gray-500 transition-colors shadow-sm touch-manipulation"
                                    title="Copy to clipboard"
                                >
                                    {copied ? <Check size={16} className="md:w-[18px] md:h-[18px] text-green-600" /> : <Copy size={16} className="md:w-[18px] md:h-[18px]" />}
                                </button>
                            </div>
                            <p className="text-xs text-center text-gray-400">
                                This link allows read-only access to the chat history.
                            </p>
                        </div>
                    )}

                    {!isInitializing && (
                    <div className="border-t border-gray-100 pt-6 space-y-4">
                        <div className="flex items-center gap-2 text-gray-900 font-medium">
                            <Users size={18} />
                            <h3>Collaborators</h3>
                        </div>

                        {/* Add Collaborator */}
                        <div className="flex flex-col gap-2 relative">
                            <div className="flex gap-2">
                                <div className="flex-1 relative">
                                    <div className="relative">
                                        <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                                        <input
                                            ref={searchInputRef}
                                            type="text"
                                            placeholder="Search users by name or email..."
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
                                                // Delay to allow click on search results
                                                setTimeout(() => setShowSearchResults(false), 200);
                                            }}
                                            className="w-full bg-white border border-gray-200 rounded-lg md:rounded-xl pl-9 md:pl-10 pr-3 py-2 text-xs md:text-sm outline-none focus:ring-2 focus:ring-purple-500/20"
                                        />
                                    </div>
                                    
                                    {/* Search Results Dropdown */}
                                    {showSearchResults && searchResults.length > 0 && (
                                        <div className="absolute z-50 w-full mt-1 bg-white border border-gray-200 rounded-lg md:rounded-xl shadow-lg max-h-48 md:max-h-60 overflow-y-auto">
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
                                    className="text-xs md:text-sm px-2 md:px-3 py-2 border border-gray-200 rounded-lg md:rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-purple-500/20 touch-manipulation"
                                >
                                    <option value="view">View</option>
                                    <option value="collaborate">Collaborate</option>
                                </select>
                                <button
                                    onClick={handleAddCollaborator}
                                    disabled={inviteLoading || !newCollaboratorId.trim()}
                                    className="p-2 md:p-2.5 bg-black text-white rounded-lg md:rounded-xl hover:bg-gray-800 transition-colors disabled:opacity-50 touch-manipulation shrink-0"
                                >
                                    {inviteLoading ? <Loader2 size={16} className="md:w-[18px] md:h-[18px] animate-spin" /> : <UserPlus size={16} className="md:w-[18px] md:h-[18px]" />}
                                </button>
                            </div>
                            <p className="text-[10px] text-gray-400 px-1">
                                Search by name or email. Users with "View" can only read, "Collaborate" can extend the chat.
                            </p>
                        </div>

                        {/* Collaborator List */}
                        <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                            {collaborators.length === 0 ? (
                                <p className="text-xs text-gray-400 text-center py-2 italic">No collaborators yet.</p>
                            ) : (
                                collaborators.map((collab) => (
                                    <div key={collab.id} className="flex items-center justify-between p-2 hover:bg-gray-50 rounded-lg transition-colors border border-transparent hover:border-gray-100">
                                        <div className="flex items-center gap-3 min-w-0">
                                            <div className="w-8 h-8 bg-purple-100 rounded-full flex items-center justify-center text-xs font-bold text-purple-600 shrink-0">
                                                {collab.user_id.charAt(0).toUpperCase()}
                                            </div>
                                            <div className="min-w-0">
                                                <p className="text-sm font-medium text-gray-900 truncate">
                                                    {collab.user_id}
                                                </p>
                                                <div className="flex items-center gap-1 text-[10px] text-gray-500">
                                                    <Shield size={10} />
                                                    <span className="capitalize">
                                                        {collab.role === "view" ? "View" : collab.role === "collaborate" ? "Collaborate" : collab.role}
                                                    </span>
                                                </div>
                                            </div>
                                        </div>
                                        <button
                                            onClick={() => handleRemoveCollaborator(collab.user_id)}
                                            className="p-1.5 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-all touch-manipulation shrink-0"
                                            title="Remove access"
                                        >
                                            <Trash2 size={14} />
                                        </button>
                                    </div>
                                ))
                            )}
                        </div>
                    </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default ShareModal;
