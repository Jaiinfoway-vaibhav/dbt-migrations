"use client";

import { useRef, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAppSelector, useAppDispatch } from "@/lib/store/hooks";
import { useRAGHistory } from "@/lib/hooks/use-rag-history";
import { selectUserId, selectIsSignedIn, selectIsLoaded } from "@/lib/store/selectors";
import {
  selectIsMobile,
  selectIsTablet,
  selectShowMobileSidebar,
  selectShowMobileStudio,
  selectIsSidebarCollapsed,
  selectIsStudioCollapsed,
  selectSidebarWidth,
  selectStudioWidth,
  selectSidebarMode,
  selectDocuments,
  selectUploadProgress,
  selectNotebookTitle,
  selectSelectedTools,
  selectSelectedTool,
  selectSelectedSubagents,
  selectChatMessages,
  selectIsProcessingChat,
  selectSuggestedAgentConfig,
  selectSelectedAgentId,
  selectSuggestedTools,
  selectCurrentSessionId,
  selectActiveSessionId,
  selectConversationMessages,
  selectIsLoadingConversation,
  selectUserConversationRole,
  selectPendingGeneration,
  selectIsInitialized,
  selectActiveSessionGlobalChat,
  selectShareToken,
  selectIsSharedSession,
  selectAllAgentMessages,
} from "@/lib/store/selectors/studioSelectors";
import {
  setMobileSidebar,
  setMobileStudio,
  setSidebarCollapsed,
  setStudioCollapsed,
  setSidebarMode,
  setSidebarWidth,
  SidebarMode,
} from "@/lib/store/slices/studioLayoutSlice";
import {
  openModal,
  setArchitectureGraphData,
} from "@/lib/store/slices/studioModalsSlice";
import {
  setDocuments,
  setNotebookTitle as setNotebookTitleDoc,
  clearDocuments,
} from "@/lib/store/slices/studioDocumentsSlice";
import {
  setPersistenceEnabled,
  setConversationMessages,
  setUserConversationRole,
  setIsLoadingConversation,
  setActiveSessionId,
  setGlobalChatMessages,
  addGlobalChatMessage,
  removeSessionFromState,
  setShareToken,
  setIsSharedSession,
  setShareTokenForSession,
} from "@/lib/store/slices/studioSessionSlice";
import {
  setSelectedTool,
  setSelectedTools,
  setSelectedSubagents,
  setSelectedAgentId,
  setChatMessages, // Deprecated: kept for backward compatibility
  addChatMessageForAgent,
  setChatMessagesForAgent,
  loadChatMessagesForAgent,
  clearChatMessagesForAgent,
  setIsProcessingChat,
  setSuggestedAgentConfig,
  setSuggestedTools,
} from "@/lib/store/slices/studioAgentsSlice";
import {
  addMessage as addAgentBuilderMessage,
  setIsProcessing as setAgentBuilderIsProcessing,
  reset as resetAgentBuilder,
} from "@/lib/store/slices/agentBuilderSlice";
import {
  selectAgentBuilderMessages,
  selectAgentBuilderIsProcessing,
} from "@/lib/store/selectors/agentBuilderSelectors";
import { useQuery } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import Sidebar from "@/components/studio/Sidebar";
import { UnifiedSidebar } from "@/components/studio/UnifiedSidebar";
import ChatPanel from "@/components/studio/ChatPanel";
import StudioPanel from "@/components/studio/StudioPanel";
import Header from "@/components/studio/Header";
import { SessionManagementPanel } from "@/components/studio/chat/SessionManagementPanel";
import ResizeHandle from "@/components/studio/ResizeHandle";
import ModalsContainer from "@/components/studio/ModalsContainer";
import DocumentHistoryPanel from "@/components/studio/DocumentHistoryPanel";
import UnifiedDocumentsPanel from "@/components/studio/UnifiedDocumentsPanel";
import MindMapHistoryPanel from "@/components/studio/MindMapHistoryPanel";
import { useLiveRecording } from "@/lib/useLiveRecording";
import { WebSocketProvider, useWebSocketContext } from "@/lib/websocket";
import { SelectedTool } from "@/components/studio/AgentBuilderExplorer";
import { useMCPServers } from "@/lib/hooks/use-mcp";
import { getNangoProviderKey, useNangoConnections } from "@/lib/hooks/use-nango-connections";
import { useAvailableTools } from "@/lib/hooks/use-available-tools";
import {
    listSessions,
    updateSessionTitle,
    fetchDocuments,
    getGlobalChatMessages,
    createNewSession,
    deleteSession,
    getPublicSession,
    getSessionWithRole,
} from "@/lib/api/sessions";
// Document operations are now handled by useStudioDocuments hook
import { getRAGStats, uploadAgentFile } from "@/lib/api/rag";
// import { useUploadAgentDocument } from "@/lib/hooks/use-agent-documents";
// import { getAgentDetails, suggestTools } from "@/lib/api/agent-factory";
import { useStudioLayout } from "@/lib/hooks/use-studio-layout";
import { useStudioDocuments } from "@/lib/hooks/use-studio-documents";
import { useStudioAgents } from "@/lib/hooks/use-studio-agents";
import { useStudioSession } from "@/lib/hooks/use-studio-session";
import { useStudioSessionInit } from "@/lib/hooks/use-studio-session-init";
import { createContentHandlers } from "@/lib/handlers/studio-content-handlers";
import { setLiveTranscript } from "@/lib/store/slices/studioModalsSlice";
import { setCurrentSessionId } from "@/lib/store/slices/studioSessionSlice";
import { ProactiveMonitor } from "@/lib/ai-features/proactiveMonitor";
import { ProactiveSuggestionsContainer } from "@/components/ai/ProactiveSuggestionCard";
import { ActionHandlers } from "@/lib/ai-features/actionHandlers";
import type { ProactiveSuggestion, QuickAction } from "@/lib/ai-features/types";
import { WEBSOCKET_HTTP_URL } from "@/lib/config/api-urls";



// Inner component that uses WebSocket context
function KnowledgePageContent({
    currentSessionId,
    onSessionChange,
}: {
    currentSessionId: string | null;
    onSessionChange: (id: string) => void;
}) {
    const dispatch = useAppDispatch();
    const wsContext = useWebSocketContext();
    // Use Redux for user state - ensures each user has their own isolated UI
    const userId = useAppSelector(selectUserId);
    const isSignedIn = useAppSelector(selectIsSignedIn);
    const isLoaded = useAppSelector(selectIsLoaded);
    
    // Generate anonymous user_id for anonymous users accessing via shareToken
    const [anonymousUserId, setAnonymousUserId] = useState<string | null>(null);
    const shareTokenFromRedux = useAppSelector(selectShareToken);
    useEffect(() => {
        if (shareTokenFromRedux && !userId) {
            // Generate or retrieve anonymous user_id from localStorage
            const storageKey = `anonymous_user_${shareToken}`;
            let anonId = localStorage.getItem(storageKey);
            if (!anonId) {
                anonId = `anonymous_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
                localStorage.setItem(storageKey, anonId);
            }
            setAnonymousUserId(anonId);
            console.log(`[Studio] Generated anonymous user_id for shareToken: ${anonId}`);
        } else {
            setAnonymousUserId(null);
        }
    }, [userId, shareTokenFromRedux]);
    
    // Use effectiveUserId: real userId if signed in, otherwise anonymousUserId for shared sessions
    const effectiveUserId = userId || anonymousUserId || undefined;
    const router = useRouter();
    const { data: mcpServers = [] } = useMCPServers();
    const { data: nangoConnections = [] } = useNangoConnections();

    // Fetch and cache available tools (MCP, custom, filesystem) in Redux
    useAvailableTools();

    // Redux state - layout
    const isMobile = useAppSelector(selectIsMobile);
    const isTablet = useAppSelector(selectIsTablet);
    const showMobileSidebar = useAppSelector(selectShowMobileSidebar);
    const showMobileStudio = useAppSelector(selectShowMobileStudio);
    const isSidebarCollapsed = useAppSelector(selectIsSidebarCollapsed);
    const isStudioCollapsed = useAppSelector(selectIsStudioCollapsed);
    const sidebarWidth = useAppSelector(selectSidebarWidth);
    const studioWidth = useAppSelector(selectStudioWidth);
    const sidebarMode = useAppSelector(selectSidebarMode);
    console.log("sidebarMode:", sidebarMode);
    const containerRef = useRef<HTMLDivElement>(null);

    // Studio action state - controls which view is shown
    // Start with empty string - user must explicitly select an action
    const [selectedStudioAction, setSelectedStudioAction] = useState<string>("");

    // Session panel state - for viewing chat history from header
    const [isSessionPanelOpen, setIsSessionPanelOpen] = useState(false);

    // AI context state - for AI feature integration with chat
    const [aiContext, setAIContext] = useState<import("@/lib/ai-features/types").AIContext | null>(null);

    // Proactive suggestions state - for background AI monitoring
    const [proactiveSuggestions, setProactiveSuggestions] = useState<ProactiveSuggestion[]>([]);

    // Active document tracking (for mind map and queries)
    const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);
    const [activeDocumentName, setActiveDocumentName] = useState<string | null>(null);

    console.log("[Studio Page] Current selectedStudioAction:", selectedStudioAction);
    console.log("[Studio Page] Active document:", activeDocumentId, activeDocumentName);

    // Use custom hooks for layout management
    const {
        startResizingSidebar,
        startResizingStudio,
    } = useStudioLayout({ containerRef });

    // Close mobile panels when switching modes
    useEffect(() => {
        if (isMobile) {
            dispatch(setMobileSidebar(false));
            dispatch(setMobileStudio(false));
        }
    }, [dispatch, sidebarMode, isMobile]);

    // Reset agent builder messages when entering create-agent mode
    useEffect(() => {
        if (sidebarMode === "create-agent") {
            // Reset agent builder messages when entering create-agent mode
            dispatch(resetAgentBuilder());
        }
    }, [sidebarMode, dispatch]);

    // Redux state - documents, agents, session
    const documents = useAppSelector(selectDocuments);
    const uploadProgress = useAppSelector(selectUploadProgress);
    const notebookTitle = useAppSelector(selectNotebookTitle);
    const selectedTools = useAppSelector(selectSelectedTools);
    const selectedTool = useAppSelector(selectSelectedTool);
    const selectedSubagents = useAppSelector(selectSelectedSubagents);
    const chatMessages = useAppSelector(selectChatMessages);
    const gchat = useAppSelector(selectActiveSessionGlobalChat)
    const AgentMessages = useAppSelector(selectAllAgentMessages);
    const chatMessagesByAgent = useAppSelector((state) => state.studioAgents.chatMessagesByAgent);
    const isProcessingChat = useAppSelector(selectIsProcessingChat);
    const agentBuilderMessages = useAppSelector(selectAgentBuilderMessages);
    const isProcessingAgentBuilder = useAppSelector(selectAgentBuilderIsProcessing);
    const suggestedAgentConfig = useAppSelector(selectSuggestedAgentConfig);
    const selectedAgentId = useAppSelector(selectSelectedAgentId);
    const [agentFileUploadConfig, setAgentFileUploadConfig] = useState<{
        allowFileUpload: boolean;
        allowedFileTypes: string[];
    }>({ allowFileUpload: false, allowedFileTypes: [] });
    const activeSessionId = useAppSelector((state) => state.studioSession.activeSessionId);

    // Fetch agent config when selectedAgentId changes
    useEffect(() => {
        const fetchAgentConfig = async () => {
            if (!selectedAgentId || !userId) {
                setAgentFileUploadConfig({ allowFileUpload: false, allowedFileTypes: [] });
                return;
            }

            try {
                const { getAgentDetails } = await import('@/lib/api/agent_factory');
                const agentInfo = await getAgentDetails(selectedAgentId);
                const metadata = agentInfo.metadata || {};
                setAgentFileUploadConfig({
                    allowFileUpload: metadata.allow_file_uploads || false,
                    allowedFileTypes: metadata.allowed_file_types || [],
                });
            } catch (error) {
                console.error('Failed to fetch agent config:', error);
                setAgentFileUploadConfig({ allowFileUpload: false, allowedFileTypes: [] });
            }
        };

        fetchAgentConfig();
    }, [selectedAgentId, userId]);

    // Session switching and new chat handlers
    const globalChats = useAppSelector((state) => state.studioSession.globalChats);
    const shareToken = useAppSelector(selectShareToken);
    
    // Check for shareToken in URL and load public session
    useEffect(() => {
        const loadSharedSession = async () => {
            const urlParams = new URLSearchParams(window.location.search);
            const urlShareToken = urlParams.get('shareToken');
            
            // Allow loading shared session even without userId (anonymous access)
            if (urlShareToken && urlShareToken !== shareToken) {
                try {
                    console.log(`[Studio] 🔗 Loading shared session with token: ${urlShareToken}${userId ? ` (user: ${userId})` : ' (anonymous)'}`);
                    dispatch(setIsLoadingConversation(true));
                    
                    // Pass userId if available, otherwise undefined (for anonymous access)
                    const session = await getPublicSession(urlShareToken, userId || undefined);
                    
                    // Set shared session state
                    dispatch(setShareToken(urlShareToken));
                    dispatch(setIsSharedSession(true));
                    dispatch(setShareTokenForSession({ sessionId: session.session_id, token: urlShareToken }));
                    dispatch(setCurrentSessionId(session.session_id));
                    dispatch(setActiveSessionId(session.session_id));
                    dispatch(setUserConversationRole(session.user_role || "viewer"));
                    
                    // Load all messages for the shared session (from all users)
                    // Note: getPublicSession returns all messages from /api/sessions/{session_id}?include_messages=true
                    // which only returns global chat messages (agent_id IS NULL). Agent messages need to be loaded separately.
                    if (session.messages && session.messages.length > 0) {
                        const reduxMessages = session.messages.map(msg => ({
                            id: msg.message_id,
                            role: msg.role as "user" | "assistant",
                            content: msg.content,
                            timestamp: msg.created_at || new Date().toISOString(),
                            metadata: {
                                ...(msg.metadata || {}),
                                // Include user_id and requesting_user_id for attribution
                                ...(msg.user_id ? { user_id: msg.user_id } : {}),
                                ...(msg.metadata?.requesting_user_id ? { requesting_user_id: msg.metadata.requesting_user_id } : {}),
                                sources: msg.sources,
                                intent: msg.intent,
                                rag_used: msg.rag_used,
                                processing_time_ms: msg.processing_time_ms,
                            },
                        }));
                        dispatch(setGlobalChatMessages({ sessionId: session.session_id, messages: reduxMessages }));
                        console.log(`[Studio] ✅ Loaded ${reduxMessages.length} global chat messages for shared session`);
                    } else {
                        dispatch(setGlobalChatMessages({ sessionId: session.session_id, messages: [] }));
                    }
                    
                    // Update URL without shareToken (use sessionId instead)
                    router.push(`/studio?sessionId=${session.session_id}`, { scroll: false });
                } catch (error) {
                    console.error(`[Studio] ❌ Failed to load shared session:`, error);
                    alert("Failed to load shared session. It may not exist or is no longer public.");
                    // Clear shareToken from URL
                    router.push('/studio', { scroll: false });
                } finally {
                    dispatch(setIsLoadingConversation(false));
                }
            } else if (!urlShareToken && shareToken) {
                // shareToken was removed from URL, clear shared session state
                dispatch(setShareToken(null));
                dispatch(setIsSharedSession(false));
            }
        };
        
        loadSharedSession();
    }, [userId, router, dispatch, shareToken]);
  
    // Handle session switching (Redux-first approach)
    const handleSessionSwitch = async (sessionId: string) => {
        console.log(`[Studio] Switching to session: ${sessionId}`);
        
        // Clean up any "none" entries in chatMessagesByAgent (should not exist)
        dispatch(clearChatMessagesForAgent('none'));
        
        // Check Redux store first
        const existingMessages = globalChats[sessionId];

        // clear ws messages
        wsContext?.clearMessages();
        
        if (existingMessages && existingMessages.length > 0) {
            // Load from Redux cache
            console.log(`[Studio] ✅ Loading ${existingMessages.length} messages from Redux cache`);
            dispatch(setActiveSessionId(sessionId));
            dispatch(setCurrentSessionId(sessionId));
            dispatch(setSelectedAgentId(null)); // Reset to global chat
            onSessionChange(sessionId);
            router.push(`/studio?sessionId=${sessionId}`, { scroll: false });
        } else {
            // Fetch from backend
            console.log(`[Studio] 📡 Fetching messages from backend for session: ${sessionId}`);
            dispatch(setIsLoadingConversation(true));
            dispatch(setActiveSessionId(sessionId));
            dispatch(setCurrentSessionId(sessionId));
            dispatch(setSelectedAgentId(null)); // Reset to global chat
            
            try {
                // getGlobalChatMessages() only returns global chat messages (agent_id IS NULL)
                // Agent-specific messages are loaded separately when an agent is selected
                const messages = await getGlobalChatMessages(sessionId, 100);
                const reduxMessages = messages.map(msg => ({
                    id: msg.message_id,
                    role: msg.role as "user" | "assistant",
                    content: msg.content,
                    timestamp: msg.created_at || new Date().toISOString(),
                    metadata: {
                        ...(msg.metadata || {}),
                        // Preserve user attribution for shared sessions
                        ...(msg.user_id ? { user_id: msg.user_id } : {}),
                        ...(msg.metadata?.requesting_user_id ? { requesting_user_id: msg.metadata.requesting_user_id } : {}),
                        sources: msg.sources,
                        intent: msg.intent,
                        rag_used: msg.rag_used,
                        processing_time_ms: msg.processing_time_ms,
                    },
                }));
                
                // Store global chat messages
                dispatch(setGlobalChatMessages({ sessionId, messages: reduxMessages }));
                console.log(`[Studio] ✅ Loaded and cached ${reduxMessages.length} global chat messages for session ${sessionId}`);
                
                // Reconnect WebSocket and update URL
                onSessionChange(sessionId);
                router.push(`/studio?sessionId=${sessionId}`, { scroll: false });
            } catch (error) {
                console.error(`[Studio] ❌ Failed to load session messages:`, error);
                alert("Failed to load session. Please try again.");
            } finally {
                dispatch(setIsLoadingConversation(false));
            }
        }
    };
    console.log({chatMessages, currentSessionId, activeSessionId, gchat, AgentMessages, wChat: wsContext?.messages})
    // Handle new chat creation
    const handleNewChat = async () => {
        console.log(`[Studio] 🆕 Creating new chat session`);
        console.log(`[Studio] Current activeSessionId before new chat:`, activeSessionId);
        console.log(`[Studio] Current globalChats keys:`, Object.keys(globalChats));
        console.log(`[Studio] Current globalChats:`, globalChats);
        
        if (!userId) {
            alert("Please sign in to create a new chat");
            return;
        }
        
        try {
            // Backend creates new session and generates session_id
            const newSession = await createNewSession(userId, "New Chat");
            const newSessionId = newSession.session_id;
            
            console.log(`[Studio] ✅ Created new session: ${newSessionId}`);
            console.log(`[Studio] 📝 Setting activeSessionId to: ${newSessionId}`);
            console.log(`[Studio] 📝 Setting currentSessionId to: ${newSessionId}`);
            console.log(`[Studio] 📝 Clearing selectedAgentId (setting to null)`);
            console.log(`[Studio] 📝 Initializing globalChats[${newSessionId}] = []`);
            
            // Switch to new session
            dispatch(setActiveSessionId(newSessionId));
            dispatch(setCurrentSessionId(newSessionId));
            dispatch(setSelectedAgentId(null)); // Reset to global chat
            dispatch(setGlobalChatMessages({ sessionId: newSessionId, messages: [] })); // Empty array for new session
            dispatch(clearChatMessagesForAgent('none')); // Clean up any "none" entries (should not exist)
            dispatch(clearDocuments()); // Clear documents from UI for new session

            console.log(`[Studio] ✅ Redux actions dispatched`);
            console.log(`[Studio] 📡 Calling onSessionChange with: ${newSessionId}`);

            // Reconnect WebSocket and update URL
            onSessionChange(newSessionId);
            router.push(`/studio?sessionId=${newSessionId}`, { scroll: false });
            
            console.log(`[Studio] ✅ New chat session setup complete`);
        } catch (error) {
            console.error(`[Studio] ❌ Failed to create new session:`, error);
            alert("Failed to create new chat. Please try again.");
        }
    };

    // Handle session deletion
    const handleSessionDelete = async (sessionId: string) => {
        if (!userId) {
            throw new Error("Please sign in to delete sessions");
        }

        const wasActiveSession = sessionId === activeSessionId || sessionId === currentSessionId;
        
        try {
            // Delete from backend (cascades to messages and documents)
            await deleteSession(sessionId, userId);
            
            // Remove from Redux state
            dispatch(removeSessionFromState(sessionId));
            
            // If deleted session was active, switch to another session
            if (wasActiveSession) {
                // Get remaining sessions
                const remainingSessions = await listSessions(userId);
                const otherSessions = remainingSessions.sessions.filter(s => s.session_id !== sessionId);
                
                if (otherSessions.length > 0) {
                    // Switch to the latest session
                    const latestSession = otherSessions[0]; // Sessions are sorted by last_message_at DESC
                    await handleSessionSwitch(latestSession.session_id);
                } else {
                    // No sessions left, create a new one
                    await handleNewChat();
                }
            }
        } catch (error) {
            console.error(`[Studio] ❌ Failed to delete session:`, error);
            throw error; // Re-throw to let SessionManagementPanel handle the error display
        }
    };

    // Load agent-specific messages when agent is selected
    useEffect(() => {
        const loadAgentMessages = async () => {
            if (!currentSessionId) return;
            
            try {
                const { getSessionMessagesForAgent } = await import('@/lib/api/sessions');
                const messages = await getSessionMessagesForAgent(
                    currentSessionId,
                    selectedAgentId,
                    100 // Load up to 100 messages
                );
                
                // Convert API messages to ChatMessage format
                const chatMessages = messages.map((msg) => {
                    // Safely convert timestamp to ISO string, handling all edge cases
                    let timestamp: string;
                    const created_at = msg.created_at as any;
                    if (created_at && typeof created_at === 'string' && created_at.trim() !== '') {
                        // Valid string - try to parse and convert to ISO
                        const date = new Date(created_at);
                        timestamp = isNaN(date.getTime()) ? new Date().toISOString() : date.toISOString();
                    } else if (created_at && typeof created_at === 'number') {
                        // Number - convert to ISO
                        const date = new Date(created_at);
                        timestamp = isNaN(date.getTime()) ? new Date().toISOString() : date.toISOString();
                    } else if (created_at && created_at instanceof Date) {
                        // Date object - convert to ISO
                        timestamp = isNaN(created_at.getTime()) ? new Date().toISOString() : created_at.toISOString();
                    } else {
                        // null, undefined, object, or invalid - use current time
                        timestamp = new Date().toISOString();
                    }
                    
                    // Extract sources from msg.sources or msg.metadata?.sources (similar to WebSocket handling)
                    const sources = Array.isArray(msg.sources)
                        ? msg.sources
                        : (msg.metadata && Array.isArray(msg.metadata.sources)
                            ? msg.metadata.sources
                            : []);
                    
                    return {
                        id: msg.message_id,
                        role: msg.role as "user" | "assistant",
                        content: msg.content,
                        timestamp,
                        // Include sources if available
                        ...(sources.length > 0 && { sources }),
                        // Include metadata (especially citations, suggested_followups) for display
                        metadata: {
                            ...(msg.metadata || {}),
                            // Preserve user attribution for shared sessions
                            ...(msg.user_id ? { user_id: msg.user_id } : {}),
                            ...(msg.metadata?.requesting_user_id ? { requesting_user_id: msg.metadata.requesting_user_id } : {}),
                            // Include other message fields in metadata for consistency
                            ...(msg.intent && { intent: msg.intent }),
                            ...(msg.rag_used !== undefined && { rag_used: msg.rag_used }),
                            ...(msg.processing_time_ms && { processing_time_ms: msg.processing_time_ms }),
                        },
                    };
                });
                
                dispatch(loadChatMessagesForAgent({ 
                    agentId: selectedAgentId, 
                    messages: chatMessages 
                }));
                
                console.log(
                    `[Studio] Loaded ${chatMessages.length} messages for agent ${selectedAgentId || 'none'} ` +
                    `in session ${currentSessionId}`
                );
            } catch (error) {
                console.error('Failed to load agent messages:', error);
                // Don't throw - just log the error, messages might not exist yet
            }
        };
        
        loadAgentMessages();
    }, [selectedAgentId, currentSessionId, dispatch]);

    // Sync WebSocket messages to Redux in real-time
    // Use a ref to track processed message IDs globally to avoid reprocessing
    // Since we route messages based on their agent_id (not selected agent), we track globally
    const processedMessageIdsRef = useRef<Set<string>>(new Set());
    const lastMessagesLengthRef = useRef<number>(0);
    
    useEffect(() => {
        if (!wsContext?.messages) return;

        const currentMessagesLength = wsContext.messages.length;
        // Only process if there are new messages
        if (currentMessagesLength <= lastMessagesLengthRef.current) {
            return;
        }

        lastMessagesLengthRef.current = currentMessagesLength;
        const processedSet = processedMessageIdsRef.current;

        // Process new WebSocket messages and add them to Redux
        // Route messages based on their agent_id, not the currently selected agent
        wsContext.messages.forEach((wsMsg) => {
            // Skip if already processed (track globally, not per agent)
            if (processedSet.has(wsMsg.id)) return;

            // 🔒 CRITICAL FIX: Validate message belongs to current session
            // Prevent messages from other sessions appearing in current session
            const msgSessionId = (wsMsg as any).session_id || wsMsg.metadata?.session_id;
            if (msgSessionId && currentSessionId && msgSessionId !== currentSessionId) {
                console.warn(`[Studio] ⚠️ Skipping message from different session: ${msgSessionId} (current: ${currentSessionId})`);
                processedSet.add(wsMsg.id); // Mark as processed to avoid reprocessing
                return;
            }

            // Extract agent_id from WebSocket message metadata
            const wsAgentId = wsMsg.metadata?.agent_id || null;
            console.log(`[Studio] 📨 Processing WebSocket message:`, {
                id: wsMsg.id,
                role: wsMsg.role,
                agent_id: wsAgentId,
                session_id: msgSessionId,
                content_preview: wsMsg.content?.substring(0, 50)
            });
            
            // Convert WebSocket message to ChatMessage format
            const chatMessage: any = {
                id: wsMsg.id,
                role: (wsMsg.role === "system" ? "assistant" : (wsMsg.role === "user" || wsMsg.role === "assistant" ? wsMsg.role : "assistant")) as "user" | "assistant",
                content: wsMsg.content,
                timestamp: wsMsg.timestamp 
                    ? (typeof wsMsg.timestamp === 'string' 
                        ? wsMsg.timestamp
                        : (wsMsg.timestamp as any) instanceof Date
                        ? (wsMsg.timestamp as Date).toISOString()
                        : new Date(wsMsg.timestamp as string | number).toISOString())
                    : new Date().toISOString(),
                sources: Array.isArray(wsMsg.metadata?.sources)
                    ? (wsMsg.metadata!.sources as Array<{
                        id: string;
                        content_preview: string;
                        score: number;
                        metadata: Record<string, unknown>;
                    }>)
                    : [],
                // Include metadata (especially suggested_followups) for display
                metadata: wsMsg.metadata || {},
            };
            
            // Route message based on agent_id from metadata (agent name, not UUID)
            // Messages are stored in Redux using agent name as key for now
            if (wsAgentId && typeof wsAgentId === 'string' && wsAgentId !== 'none' && wsAgentId !== 'chat-agent' && activeSessionId) {
                // Agent-specific message: Add to agent-specific Redux slice using agent name as key
                const agentMessages = chatMessagesByAgent[wsAgentId] || [];
                const existingMsgIndex = agentMessages.findIndex((msg: any) => msg.id === wsMsg.id);
                
                if (existingMsgIndex >= 0) {
                    // Message exists - update it with WebSocket metadata (for real-time updates like followups)
                    const updatedMessages = [...agentMessages];
                    updatedMessages[existingMsgIndex] = {
                        ...updatedMessages[existingMsgIndex],
                        ...chatMessage,
                        // Merge metadata, with WebSocket metadata taking precedence
                        metadata: {
                            ...(updatedMessages[existingMsgIndex].metadata || {}),
                            ...(wsMsg.metadata || {}),
                        },
                    };
                    dispatch(setChatMessagesForAgent({ 
                        agentId: wsAgentId, 
                        messages: updatedMessages 
                    }));
                    console.log(`[Studio] ✅ Updated existing message in Redux for agent ${wsAgentId} (from metadata)`);
                } else {
                    // New message - add it
                    dispatch(addChatMessageForAgent({ 
                        agentId: wsAgentId, 
                        message: chatMessage 
                    }));
                    console.log(`[Studio] ✅ Added new WebSocket message to Redux for agent ${wsAgentId} (from metadata): ${wsMsg.content.substring(0, 50)}...`);
                }
            } else if (activeSessionId) {
                // Global chat message (no agent_id or default chat agent): Add to global chat Redux slice
                const currentGlobalMessages = globalChats[activeSessionId] || [];
                const globalMsgIndex = currentGlobalMessages.findIndex(msg => msg.id === wsMsg.id);
                
                if (globalMsgIndex >= 0) {
                    // Message exists - update it
                    const updatedMessages = [...currentGlobalMessages];
                    updatedMessages[globalMsgIndex] = {
                        ...updatedMessages[globalMsgIndex],
                        ...chatMessage,
                        metadata: {
                            ...(updatedMessages[globalMsgIndex].metadata || {}),
                            ...(wsMsg.metadata || {}),
                        },
                    };
                    dispatch(setGlobalChatMessages({ sessionId: activeSessionId, messages: updatedMessages }));
                    console.log(`[Studio] ✅ Updated existing global chat message in Redux for session ${activeSessionId}`);
                } else {
                    // New message - add to global chat
                    dispatch(addGlobalChatMessage({ sessionId: activeSessionId, message: chatMessage }));
                    console.log(`[Studio] ✅ Added new WebSocket message to global chat Redux for session ${activeSessionId} (role: ${wsMsg.role})`);
                }
            }
            
            // Mark as processed (globally, not per agent)
            processedSet.add(wsMsg.id);
        });
    }, [wsContext?.messages?.length, selectedAgentId, chatMessages, dispatch, activeSessionId, globalChats, chatMessagesByAgent]); // Include activeSessionId, globalChats, and chatMessagesByAgent for routing
    const suggestedTools = useAppSelector(selectSuggestedTools);
    const conversationMessages = useAppSelector(selectConversationMessages);
    const activeSessionGlobalChat = useAppSelector(selectActiveSessionGlobalChat);
    const isLoadingConversation = useAppSelector(selectIsLoadingConversation);
    const userConversationRole = useAppSelector(selectUserConversationRole);
    const shareTokenFromState = useAppSelector(selectShareToken);
    const isSharedFromState = useAppSelector(selectIsSharedSession);
    const pendingGeneration = useAppSelector(selectPendingGeneration);

    // Meeting recording state - managed at page level so it persists when modal closes
    const meetingRecordingHook = useLiveRecording({
        chunkDuration: 10,
        userId: userId || undefined,
        onTranscriptUpdate: (transcript) => {
            dispatch(setLiveTranscript(transcript));
        },
        onSessionStart: (sessionId) => {
            console.log("[Studio] Meeting recording started:", sessionId);
        },
        onSessionStop: async () => {
            console.log("[Studio] Meeting recording stopped");
            dispatch(setLiveTranscript(""));
        },
        onError: (error) => {
            console.error("[Studio] Meeting recording error:", error);
        },
    });


    // RAG History hook for document and mind map history panels
    const { 
        showDocumentHistory,
        showMindMapHistory,
        toggleDocumentHistory,
        toggleMindMapHistory,
        closeDocumentHistory,
        closeMindMapHistory,
    } = useRAGHistory();


    // Use custom hooks
    const {
        handleDeleteDocument,
        handleClearAll,
        handleClearKnowledgeBase,
    } = useStudioDocuments(userId || "");

    const {
        handleAgentSelect,
        handleAgentEdit,
        handleAgentDelete,
        handleSendChatMessage,
    } = useStudioAgents(userId || "");

    // AI Context handler - opens AI feature in chat
    const handleOpenInChat = (feature: import("@/lib/ai-features/types").AIFeatureType, context: import("@/lib/ai-features/types").AIContext) => {
        console.log("[Studio] Opening AI feature in chat:", feature);
        setAIContext(context);
        // Optionally focus input or scroll to chat
    };

    // Proactive suggestion handlers
    const handleProactiveSuggestionAction = async (
        suggestion: ProactiveSuggestion,
        action: QuickAction
    ) => {
        console.log("[Studio] Proactive action:", suggestion.title, action.label);

        // Execute action handler
        const result = await ActionHandlers.executeAction(action, {
            onNavigate: (feature: string, params?: any) => {
                console.log("[Studio] Navigate to:", feature, params);
                // Update selected action if needed
                if (feature.startsWith("ai-")) {
                    setSelectedStudioAction(feature);
                }
            },
        });

        // Show result
        if (result.success) {
            console.log("[Studio] Action completed:", result.message);
        } else {
            console.error("[Studio] Action failed:", result.message);
        }
    };

    const handleDismissProactiveSuggestion = (suggestionId: string) => {
        setProactiveSuggestions((prev) =>
            prev.map((s) =>
                s.id === suggestionId ? { ...s, dismissed: true } : s
            )
        );
    };

    // Start proactive monitoring when user is signed in
    useEffect(() => {
        if (!userId || !isSignedIn) {
            return;
        }

        console.log("[Studio] Starting proactive monitoring for user:", userId);

        // Start monitoring (checks every 5 minutes)
        const cleanup = ProactiveMonitor.startMonitoring(
            userId,
            (suggestion) => {
                console.log("[Studio] New proactive suggestion:", suggestion.title);
                setProactiveSuggestions((prev) => [...prev, suggestion]);
            },
            5 * 60 * 1000 // 5 minutes
        );

        return cleanup;
    }, [userId, isSignedIn]);

    // Session loading is handled by useStudioSession hook
    useStudioSession();

    // Update Redux session ID when prop changes
    useEffect(() => {
        if (currentSessionId) {
            dispatch(setCurrentSessionId(currentSessionId));
        }
    }, [dispatch, currentSessionId]);

    // Use TanStack Query for RAG stats
    const { data: stats } = useQuery({
        queryKey: ["ragStats"],
        queryFn: getRAGStats,
        refetchInterval: 30000, // Refetch every 30 seconds
        staleTime: 10000, // Consider data stale after 10 seconds
    });

    // Redirect if not signed in
    useEffect(() => {
        if (isLoaded && !isSignedIn) {
            router.push("/sign-in");
        }
    }, [isLoaded, isSignedIn, router]);

    // Load documents and session info for the current session
    useEffect(() => {
        const loadSessionData = async () => {
            if (!currentSessionId) return;

            try {
                // Fetch session details and persistence status
                const response = await listSessions();
                dispatch(setPersistenceEnabled(response.persistence_enabled));

                // Find current session to get title
                const currentSession = response.sessions.find((s: any) => s.session_id === currentSessionId);
                if (currentSession?.title) {
                    dispatch(setNotebookTitleDoc(currentSession.title));
                }

                // Load documents for this session from the database
                const docs = await fetchDocuments(currentSessionId);
                if (docs.length > 0) {
                    dispatch(setDocuments(docs.map((doc: any) => ({
                        id: doc.document_id,
                        filename: doc.filename,
                        chunks: doc.chunks_count || 0,
                        uploadedAt: doc.created_at || new Date().toISOString(), // Store as ISO string for Redux serialization
                        status: doc.status as "processing" | "ready" | "error",
                    }))));
                    console.log(`Loaded ${docs.length} documents for session ${currentSessionId}`);
                }
            } catch (error) {
                console.error("Failed to load session data:", error);
            }
        };

        if (isLoaded && isSignedIn && currentSessionId) {
            loadSessionData();
        }
    }, [dispatch, isLoaded, isSignedIn, currentSessionId]);

    // Get persistence enabled from Redux
    const persistenceEnabled = useAppSelector((state) => state.studioSession.persistenceEnabled);

    // Update notebook title based on first document
    useEffect(() => {
        if (documents.length > 0 && notebookTitle === "Knowledge Base") {
            const firstDoc = documents[0];
            const name = firstDoc.filename.replace(/\.[^/.]+$/, ""); // Remove extension
            dispatch(setNotebookTitleDoc(name));
            // Update title in database if we have a session
            if (currentSessionId && persistenceEnabled) {
                updateSessionTitle(currentSessionId, name).catch(console.error);
            }
        }
    }, [dispatch, documents, notebookTitle, currentSessionId, persistenceEnabled]);

    // RAG Query handler - uses WebSocket for smart handler processing
    const handleQuery = (query: string, documentId?: string | null) => {
        if (!query.trim()) return;

        console.log(`[Studio] 🔍 Sending query: "${query.trim()}"`);
        console.log(`[Studio] 📄 Document ID:`, documentId);
        console.log(`[Studio] 🔌 WebSocket connected:`, wsContext?.isConnected);
        console.log(`[Studio] 📋 Session ID:`, currentSessionId);
        console.log(`[Studio] 👤 User ID:`, userId);
        console.log(`[Studio] 🌐 WebSocket URL:`, wsContext ? 'initialized' : 'NOT initialized');

        // Use WebSocket's sendMessage - it goes through smart handler
        // which auto-detects intent (general_chat vs knowledge_query)
        if (wsContext?.isConnected && currentSessionId) {
            console.log(`[Studio] ✅ Sending via WebSocket to session ${currentSessionId}`);
            // Pass documentId as metadata if available
            if (documentId) {
                wsContext.sendMessage(query.trim(), currentSessionId, { document_id: documentId });
            } else {
                wsContext.sendMessage(query.trim(), currentSessionId);
            }
        } else {
            console.error(`[Studio] ❌ Cannot send - WS connected: ${wsContext?.isConnected}, Session: ${currentSessionId}`);
            console.error(`[Studio] 🔴 WebSocket context:`, wsContext);
            alert("⚠️ Chat connection lost. Please refresh the page to reconnect.");
        }
    };

    // Content handlers
    const contentHandlers = createContentHandlers(dispatch);
    const handleItemClickFromStudio = contentHandlers.handleItemClickFromStudio;

    // NOTE: All handlers (handleFileUpload, handleTextUpload, handleDeleteDocument,
    // handleClearAll, handleClearKnowledgeBase, handleAgentSelect, handleAgentEdit,
    // handleAgentDelete) are now provided by useStudioDocuments and useStudioAgents hooks
    // above. The duplicate definitions below have been removed.

    // Handle action selection
    const handleActionSelect = async (action: string) => {
        console.log("[Studio] Action selected:", action);

        // Handle document-history action by opening the unified documents panel
        if (action === "document-history") {
            toggleDocumentHistory();
            return;
        }

        // For all other actions, update the selected action
        setSelectedStudioAction(action);
    };

    // Track previous mode and store valid sources width
    const prevModeRef = useRef(sidebarMode);
    const savedSourcesWidthRef = useRef<number | null>(null);
    const currentSidebarWidthRef = useRef(sidebarWidth);
    const isResizingRef = useRef(false); // Flag to prevent useEffect from interfering during resize

    // Keep ref in sync with state
    useEffect(() => {
        currentSidebarWidthRef.current = sidebarWidth;
    }, [sidebarWidth]);

    // Adjust sidebar width based on mode (only when switching modes, not during resize)
    useEffect(() => {
        // Don't adjust width if user is actively resizing
        if (isResizingRef.current) return;

        const modeChanged = prevModeRef.current !== sidebarMode;
        const prevMode = prevModeRef.current;
        prevModeRef.current = sidebarMode;

        if (sidebarMode === "create-agent" || sidebarMode === "agents") {
            // Before switching to create-agent/agents, save the current sources width if it's valid
            const currentWidth = currentSidebarWidthRef.current;
            if (prevMode === "sources" && currentWidth >= 200 && currentWidth <= 450) {
                savedSourcesWidthRef.current = currentWidth;
            }

            // Calculate expanded width: container width - studio width - gaps - padding
            const calculateExpandedWidth = () => {
                if (containerRef.current) {
                    const containerWidth = containerRef.current.clientWidth;
                    const gaps = 16; // gap-2 = 8px * 2 (between panels)
                    const padding = 32; // p-4 = 16px * 2 (left and right padding)
                    const studioW = isStudioCollapsed ? 48 : studioWidth;
                    return Math.max(600, containerWidth - studioW - gaps - padding);
                }
                return 1200; // Fallback width
            };
            const expandedWidth = calculateExpandedWidth();
            dispatch(setSidebarWidth(expandedWidth));
        } else if (modeChanged && sidebarMode === "sources") {
            // When switching back to sources mode, restore the saved width or use default
            // UnifiedSidebar now contains menu + action-specific content - needs more width
            const containerWidth = containerRef.current?.clientWidth || 1200;
            const isTabletSize = containerWidth >= 768 && containerWidth < 1024;
            const defaultWidth = isTabletSize ? 350 : 400; // Width for menu + content
            const minWidth = 250;
            const maxWidth = Math.floor(containerWidth * 0.6); // Allow up to 60% of screen width

            if (savedSourcesWidthRef.current !== null &&
                savedSourcesWidthRef.current >= minWidth &&
                savedSourcesWidthRef.current <= maxWidth) {
                dispatch(setSidebarWidth(savedSourcesWidthRef.current));
            } else {
                // No saved width or invalid, use default based on screen size
                dispatch(setSidebarWidth(defaultWidth));
            }
        }
    }, [dispatch, sidebarMode, isStudioCollapsed, studioWidth, containerRef]);



    // Check if we have sources
    const hasSources = documents.length > 0;
    const isUploading = uploadProgress.some(p => p.status === "uploading" || p.status === "processing");

    if (!isLoaded || !isSignedIn) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="animate-pulse">Loading...</div>
            </div>
        );
    }


    // Convert documents to source format for Sidebar
    const sourcesForSidebar = documents.map(doc => ({
        id: doc.id,
        title: doc.filename,
        chunks: doc.chunks,
        status: doc.status,
    }));

    // handleCreateNotebook is deprecated - use handleNewChat instead
    // Kept for backward compatibility but now calls handleNewChat
    const handleCreateNotebook = () => {
        handleNewChat();
    };

    // Handle agent file upload
    const handleAgentFileUpload = async (file: File) => {
        if (!selectedAgentId || !userId) {
            alert("Please select an agent first");
            return;
        }

        try {
            const result = await uploadAgentFile(file, selectedAgentId, userId, currentSessionId || undefined);
            if (result.success) {
                alert(`File uploaded: ${result.filename} (${result.file_id})`);
                // File uploaded successfully
                // The agent can now access it via read_uploaded_file tool
                console.log(`File uploaded: ${result.filename} (${result.file_id})`);
                // Optionally show a success message or update UI
            } else {
                alert(`Failed to upload file: ${result.error || "Unknown error"}`);
            }
        } catch (error: any) {
            console.error("File upload error:", error);
            alert(`Failed to upload file: ${error.message || "Unknown error"}`);
        }
    };

    if (!isLoaded || !isSignedIn) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="animate-pulse">Loading...</div>
            </div>
        );
    }

    return (
        <>
        {/* Proactive AI Suggestions - floating cards */}
        <ProactiveSuggestionsContainer
            suggestions={proactiveSuggestions}
            onAction={handleProactiveSuggestionAction}
            onDismiss={handleDismissProactiveSuggestion}
            maxVisible={3}
        />

        <div className="flex flex-col h-screen bg-[#f8fafc] overflow-hidden text-gray-900 font-sans" ref={containerRef}>
            <Header
                title={isUploading ? "Uploading..." : notebookTitle}
                onCreateNotebook={handleCreateNotebook}
                onShare={() => dispatch(openModal('showShareModal'))}
                onOpenBriefing={() => dispatch(openModal('showDailyBriefing'))}
                onMeetings={() => dispatch(openModal('showMeetingsModal'))}
                onDocumentHistory={toggleDocumentHistory}
                onMindMapHistory={toggleMindMapHistory}
                currentUserId={userId || undefined}
                recordingState={{
                    isRecording: meetingRecordingHook.isRecording,
                    duration: meetingRecordingHook.duration,
                    sessionId: meetingRecordingHook.sessionId,
                    stopRecording: meetingRecordingHook.stopRecording,
                    formatDuration: meetingRecordingHook.formatDuration,
                }}
                onMobileSidebarToggle={() => dispatch(setMobileSidebar(!showMobileSidebar))}
                onMobileStudioToggle={() => dispatch(setMobileStudio(!showMobileStudio))}
                showMobileSidebar={showMobileSidebar}
                showMobileStudio={showMobileStudio}
                onNewChat={handleNewChat}
                onViewChatHistory={() => setIsSessionPanelOpen(true)}
                currentSessionTitle={notebookTitle || "New Chat"}
                onConversationSelect={async (conversationId) => {
                    console.log(`[Studio] Conversation selected from notification: ${conversationId}`);
                    // Verify access before switching
                    if (userId) {
                        try {
                            console.log(`[Studio] 🔍 Verifying access for conversation: ${conversationId}, userId: ${userId}`);
                            const accessCheckHeaders: Record<string, string> = {};
                            if (userId) {
                                accessCheckHeaders["X-User-Id"] = userId;
                            }
                            const accessCheck = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${conversationId}`, {
                                headers: accessCheckHeaders
                            });

                            console.log(`[Studio] Access check response status: ${accessCheck.status}`);

                            if (accessCheck.ok) {
                                // Use handleSessionSwitch for Redux-first loading
                                await handleSessionSwitch(conversationId);
                                console.log(`[Studio] ✅ Conversation switch initiated for: ${conversationId}`);
                            } else {
                                const errorText = await accessCheck.text();
                                console.warn(`[Studio] ❌ Access denied for conversation ${conversationId}: ${accessCheck.status} - ${errorText}`);
                                alert(`You don't have access to this conversation. ${errorText}`);
                            }
                        } catch (err) {
                            console.error(`[Studio] ❌ Error verifying access:`, err);
                            alert(`Failed to load conversation. Please try again.`);
                        }
                    } else {
                        console.warn(`[Studio] ❌ No user ID available`);
                    }
                }}
            />

            {/* Session Management Panel - accessible from Header */}
            {userId && (
                <SessionManagementPanel
                    isOpen={isSessionPanelOpen}
                    onClose={() => setIsSessionPanelOpen(false)}
                    userId={userId}
                    currentSessionId={currentSessionId}
                    onSessionSelect={(sessionId) => {
                        handleSessionSwitch(sessionId);
                        setIsSessionPanelOpen(false);
                    }}
                    onNewSession={async () => {
                        await handleNewChat();
                        setIsSessionPanelOpen(false);
                    }}
                    onSessionDelete={handleSessionDelete}
                />
            )}

            <main className="flex-1 flex flex-col md:flex-row overflow-hidden p-2 md:p-4 gap-2 relative">
                {/* Mobile overlay for sidebar */}
                {isMobile && showMobileSidebar && (
                    <div
                        className="fixed inset-0 bg-black/50 z-40 md:hidden"
                        onClick={() => dispatch(setMobileSidebar(false))}
                    />
                )}

                {/* Left Section - Sidebar + Chat (when visible) */}
                <div className={`flex-1 flex gap-0.5 flex-col md:flex-row overflow-hidden min-w-0 ${isMobile && showMobileSidebar ? 'pointer-events-none' : ''}`}>
                    {/* Sidebar Section */}
                    {sidebarMode === "create-agent" || sidebarMode === "agents" ? (
                        // In create-agent/agents mode, sidebar takes 100% of parent width (flex: 1)
                        <motion.div
                            initial={{ flex: 0, width: sidebarWidth }}
                            animate={{
                                flex: isMobile ? (showMobileSidebar ? 1 : 0) : (isSidebarCollapsed ? 0 : 1),
                                width: isMobile
                                    ? (showMobileSidebar ? "100%" : "0")
                                    : (isSidebarCollapsed ? 48 : "100%"),
                            }}
                            transition={{
                                duration: 0.3,
                                ease: [0.4, 0, 0.2, 1],
                            }}
                            className={`flex items-stretch ${isMobile ? (showMobileSidebar ? 'fixed inset-y-0 left-0 z-50 w-full md:relative md:z-auto pointer-events-auto' : 'hidden') : ''}`}
                            style={{
                                minWidth: isMobile ? (showMobileSidebar ? "100%" : "0") : (isSidebarCollapsed ? "48px" : "0"),
                            }}
                        >
                            <div className="flex-1 flex overflow-hidden">
                                <Sidebar
                                    isCollapsed={isMobile ? false : isSidebarCollapsed}
                                    onToggle={() => {
                                        if (isMobile) {
                                            dispatch(setMobileSidebar(false));
                                        } else {
                                            dispatch(setSidebarCollapsed(!isSidebarCollapsed));
                                        }
                                    }}
                                    sources={sourcesForSidebar}
                                    isUploading={isUploading}
                                    onAddSource={() => dispatch(openModal('showUploadModal'))}
                                    uploadProgress={uploadProgress}
                                    onDeleteSource={handleDeleteDocument}
                                    onClearAll={handleClearAll}
                                    onClearKnowledgeBase={handleClearKnowledgeBase}
                                    stats={stats}
                                    mode={sidebarMode}
                                    onModeChange={(x:SidebarMode) => {
                                        dispatch(setSidebarMode(x)
                                    )}}
                                    userId={userId || "user-123"}
                                    onAgentCreated={async (agentId) => {
                                        console.log("Agent created successfully:", agentId);
                                        // Select the newly created agent
                                        await handleAgentSelect(agentId);
                                        // Switch to sources mode (main view)
                                        dispatch(setSidebarMode("sources"));
                                        // Reset studio action to show main grid
                                        setSelectedStudioAction("");
                                    }}
                                    onAgentSelect={handleAgentSelect}
                                    selectedTools={selectedTools}
                                    onToolsChange={(d) => dispatch(setSelectedTools(d))}
                                    selectedTool={selectedTool}
                                    onToolSelect={setSelectedTool}
                                    suggestedTools={suggestedTools}
                                    selectedSubagents={selectedSubagents}
                                    onSubagentsChange={(subagents) => dispatch(setSelectedSubagents(subagents))}
                                    chatMessages={sidebarMode === "create-agent" ? agentBuilderMessages : chatMessages}
                                    onSendChatMessage={async (message: string) => {
                                        const isAgentBuilder = sidebarMode === "create-agent";
                                        
                                        // Add user message using appropriate action based on mode
                                        const userMessage = {
                                            id: Date.now().toString(),
                                            role: "user" as const,
                                            content: message,
                                            timestamp: new Date().toISOString(),
                                        };
                                        
                                        if (isAgentBuilder) {
                                            // Use agent builder slice for create-agent mode (ephemeral, not saved to DB)
                                            dispatch(addAgentBuilderMessage(userMessage));
                                            dispatch(setAgentBuilderIsProcessing(true));
                                        } else {
                                            // Use global chat slice for other modes (persistent, saved to DB)
                                            if (activeSessionId) {
                                                dispatch(addGlobalChatMessage({ 
                                                    sessionId: activeSessionId,
                                                    message: userMessage 
                                                }));
                                            }
                                            dispatch(setIsProcessingChat(true));
                                        }
                                        
                                        try {
                                            // Call backend API to get suggestions
                                            const { suggestTools } = await import('@/lib/api/agent_factory');
                                            
                                            // For agent builder mode, send conversation history from local Redux
                                            // since messages aren't persisted to database
                                            const conversationHistory = isAgentBuilder 
                                                ? agentBuilderMessages.map(m => ({
                                                    role: m.role,
                                                    content: m.content,
                                                  }))
                                                : undefined;
                                            
                                            const response = await suggestTools(
                                                {
                                                    description: message,
                                                    session_id: isAgentBuilder ? undefined : (currentSessionId || undefined),
                                                    conversation_history: conversationHistory,
                                                },
                                                userId || "user-123"
                                            );

                                            // Check if this is a clarification request
                                            // Use type assertion since TypeScript might not have the latest type
                                            const responseAny = response as any;
                                            const needsClarification = responseAny.needs_clarification;
                                            const questions = responseAny.questions;
                                            
                                            // Log the response structure
                                            console.log("🔧 [AgentBuilder] API Response Structure:", {
                                                response: response,
                                                suggested_tools_count: response.suggested_tools?.length || 0,
                                                suggested_tools: response.suggested_tools,
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                needs_clarification: needsClarification,
                                                questions: questions,
                                            });

                                            if (needsClarification && questions && questions.length > 0) {
                                                console.log("🔍 [AgentBuilder] Detected clarification request:", {
                                                    needs_clarification: needsClarification,
                                                    questions: questions,
                                                    message: response.message,
                                                });
                                                
                                                // Add assistant message with clarification questions
                                                // Include the user message we just added
                                                const clarificationMessage = {
                                                    id: (Date.now() + 1).toString(),
                                                    role: "assistant" as const,
                                                    content: response.message || "I need more information to suggest the right tools for your agent.",
                                                    timestamp: new Date().toISOString(),
                                                    needsClarification: true,
                                                    clarificationQuestions: questions,
                                                };
                                                
                                                // Update chat messages: include user message + clarification message
                                                if (isAgentBuilder) {
                                                    dispatch(addAgentBuilderMessage(clarificationMessage));
                                                    dispatch(setAgentBuilderIsProcessing(false));
                                                } else {
                                                    if (activeSessionId) {
                                                        dispatch(addGlobalChatMessage({ 
                                                            sessionId: activeSessionId,
                                                            message: clarificationMessage
                                                        }));
                                                    }
                                                    dispatch(setIsProcessingChat(false));
                                                }
                                                return; // Exit early, don't process tools
                                            }

                                            // Convert suggested tools to SelectedTool format
                                            // Enrich with OAuth requirement from server metadata
                                            const suggestedToolsList: SelectedTool[] = response.suggested_tools.map((tool: any) => {
                                                // Find the server metadata to check if it requires OAuth
                                                const serverMetadata = mcpServers.find(s => s.name === tool.server);
                                                const requiresOAuth = serverMetadata?.metadata?.requires_auth || tool.requiresOAuth || false;

                                                // Get OAuth provider key from server name
                                                const oauthProvider = getNangoProviderKey(tool.server) || tool.oauthProvider;

                                                // Check actual connection status
                                                const providerKey = getNangoProviderKey(tool.server);
                                                const isConnected = providerKey ? nangoConnections.some(
                                                    (c) => c.provider === providerKey || c.provider_config_key === providerKey
                                                ) : false;

                                                return {
                                                    server: tool.server,
                                                    toolName: tool.toolName,
                                                    description: tool.description,
                                                    inputSchema: tool.inputSchema,
                                                    requiresOAuth: requiresOAuth,
                                                    oauthProvider: oauthProvider,
                                                    connected: isConnected,
                                                };
                                            });

                                            // Convert suggested sub-agents to SelectedSubagent format
                                            const suggestedSubagentsList: Array<{
                                                id: string;
                                                name: string;
                                                description: string;
                                                system_prompt: string;
                                                tools: SelectedTool[];
                                            }> = (response.suggested_subagents || []).map((subagent: any, index: number) => {
                                                // Convert sub-agent tools to SelectedTool format
                                                const subagentTools: SelectedTool[] = subagent.tools.map((tool: any) => {
                                                    const serverMetadata = mcpServers.find(s => s.name === tool.server);
                                                    const requiresOAuth = serverMetadata?.metadata?.requires_auth || tool.requiresOAuth || false;
                                                    const oauthProvider = getNangoProviderKey(tool.server) || tool.oauthProvider;
                                                    const providerKey = getNangoProviderKey(tool.server);
                                                    const isConnected = providerKey ? nangoConnections.some(
                                                        (c) => c.provider === providerKey || c.provider_config_key === providerKey
                                                    ) : false;

                                                    return {
                                                        server: tool.server,
                                                        toolName: tool.toolName,
                                                        description: tool.description,
                                                        inputSchema: tool.inputSchema,
                                                        requiresOAuth: requiresOAuth,
                                                        oauthProvider: oauthProvider,
                                                        connected: isConnected,
                                                    };
                                                });

                                                return {
                                                    id: `suggested-subagent-${index}`,
                                                    name: subagent.name,
                                                    description: subagent.description,
                                                    system_prompt: subagent.system_prompt,
                                                    tools: subagentTools,
                                                };
                                            });

                                            console.log("🔧 [AgentBuilder] Converted Suggested Tools:", {
                                                count: suggestedToolsList.length,
                                                tools: suggestedToolsList.map(t => ({
                                                    server: t.server,
                                                    toolName: t.toolName,
                                                    connected: t.connected,
                                                })),
                                            });

                                            console.log("🔧 [AgentBuilder] Converted Suggested Sub-agents:", {
                                                count: suggestedSubagentsList.length,
                                                subagents: suggestedSubagentsList.map(sa => ({
                                                    name: sa.name,
                                                    toolsCount: sa.tools.length,
                                                    tools: sa.tools.map(t => `${t.server}:${t.toolName}`),
                                                })),
                                            });

                                            // Update suggested agent config
                                            console.log("🔍 [Page] Setting suggestedAgentConfig:", {
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            });
                                            dispatch(setSuggestedAgentConfig({
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            }));

                                            // Update suggested tools
                                            dispatch(setSuggestedTools(suggestedToolsList));
                                            // Also add to selected tools (only if no sub-agents, or if main agent has tools)
                                            // If sub-agents exist, we might want to keep main tools separate
                                            if (suggestedToolsList.length > 0) {
                                                dispatch(setSelectedTools(suggestedToolsList));
                                            }

                                            // Update suggested sub-agents
                                            if (suggestedSubagentsList.length > 0) {
                                                dispatch(setSelectedSubagents(suggestedSubagentsList));
                                            }

                                            // Add assistant message
                                            const assistantMessage = {
                                                id: (Date.now() + 1).toString(),
                                                role: "assistant" as const,
                                                content: response.message,
                                                timestamp: new Date().toISOString(),
                                                suggestedTools: suggestedToolsList,
                                            };
                                            
                                            // Include assistant message using appropriate action based on mode
                                            if (isAgentBuilder) {
                                                dispatch(addAgentBuilderMessage(assistantMessage));
                                            } else {
                                                if (activeSessionId) {
                                                    dispatch(addGlobalChatMessage({ 
                                                        sessionId: activeSessionId,
                                                        message: assistantMessage
                                                    }));
                                                }
                                            }
                                        } catch (error) {
                                            console.error("Failed to get suggestions:", error);
                                            const errorMessage = {
                                                id: (Date.now() + 1).toString(),
                                                role: "assistant" as const,
                                                content: "Sorry, I couldn't generate suggestions. Please try again.",
                                                timestamp: new Date().toISOString(),
                                            };
                                            
                                            // Include error message using appropriate action based on mode
                                            if (isAgentBuilder) {
                                                dispatch(addAgentBuilderMessage(errorMessage));
                                            } else {
                                                if (activeSessionId) {
                                                    dispatch(addGlobalChatMessage({ 
                                                        sessionId: activeSessionId,
                                                        message: errorMessage
                                                    }));
                                                }
                                            }
                                        } finally {
                                            if (isAgentBuilder) {
                                                dispatch(setAgentBuilderIsProcessing(false));
                                            } else {
                                                dispatch(setIsProcessingChat(false));
                                            }
                                        }
                                    }}
                                    isProcessingChat={sidebarMode === "create-agent" ? isProcessingAgentBuilder : isProcessingChat}
                                    onConversationSelect={async (sessionId: string) => {
                                        console.log(`[Studio] Session selected from sidebar: ${sessionId}`);
                                        if (userId) {
                                            try {
                                                // Verify access first
                                                const accessCheckHeaders: Record<string, string> = {};
                                                if (userId) {
                                                    accessCheckHeaders["X-User-Id"] = userId;
                                                }
                                                const accessCheck = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${sessionId}`, {
                                                    headers: accessCheckHeaders
                                                });
                                                if (accessCheck.ok) {
                                                    // Use handleSessionSwitch for Redux-first loading
                                                    await handleSessionSwitch(sessionId);
                                                } else {
                                                    alert("You don't have access to this session.");
                                                }
                                            } catch (err) {
                                                console.error(`[Studio] Error loading session:`, err);
                                                alert("Failed to load session. Please try again.");
                                            }
                                        }
                                    }}
                                    onNewChat={handleNewChat}
                                />
                            </div>
                        </motion.div>
                    ) : (
                        // In sources mode, use UnifiedSidebar with all My Day features
                        <motion.div
                            animate={{
                                width: isMobile
                                    ? (showMobileSidebar ? "100%" : "0")
                                    : (isSidebarCollapsed ? 48 : sidebarWidth),
                            }}
                            transition={{
                                duration: 0.3,
                                ease: [0.4, 0, 0.2, 1], // Custom easing for smooth animation
                            }}
                            className={`shrink-0 flex items-stretch ${isMobile ? (showMobileSidebar ? 'fixed inset-y-0 left-0 z-50 w-full md:relative md:z-auto pointer-events-auto' : 'hidden') : ''}`}
                            style={(() => {
                                if (isMobile || isSidebarCollapsed || sidebarMode !== "sources") {
                                    return {};
                                }
                                // Only apply max-width constraint in sources mode
                                const containerWidth = containerRef.current?.clientWidth || 1200;
                                const maxWidth = Math.min(500, Math.floor(containerWidth * 0.5)); // Max 500px or 50% of container
                                return {
                                    maxWidth: `${maxWidth}px`,
                                };
                            })()}
                        >
                            <div className="flex-1 flex overflow-hidden">
                                <UnifiedSidebar
                                    isCollapsed={isMobile ? false : isSidebarCollapsed}
                                    onToggle={() => {
                                        if (isMobile) {
                                            dispatch(setMobileSidebar(false));
                                        } else {
                                            dispatch(setSidebarCollapsed(!isSidebarCollapsed));
                                        }
                                    }}
                                    sources={sourcesForSidebar}
                                    isUploading={isUploading}
                                    uploadProgress={uploadProgress}
                                    onAddSource={() => dispatch(openModal('showUploadModal'))}
                                    onDeleteSource={handleDeleteDocument}
                                    onClearAll={handleClearAll}
                                    onClearKnowledgeBase={handleClearKnowledgeBase}
                                    stats={stats}
                                    mode={sidebarMode}
                                    onModeChange={(x:SidebarMode) => {
                                        dispatch(setSidebarMode(x)
                                    )}}
                                    userId={userId || "user-123"}
                                    onAgentCreated={async (agentId) => {
                                        console.log("Agent created successfully:", agentId);
                                        // Select the newly created agent
                                        await handleAgentSelect(agentId);
                                        // Switch to sources mode (main view)
                                        dispatch(setSidebarMode("sources"));
                                        // Reset studio action to show main grid
                                        setSelectedStudioAction("");
                                    }}
                                    onAgentSelect={handleAgentSelect}
                                    selectedTools={selectedTools}
                                    onToolsChange={(tools) => dispatch(setSelectedTools(tools))}
                                    selectedTool={selectedTool}
                                    onToolSelect={(tool) => dispatch(setSelectedTool(tool))}
                                    suggestedTools={suggestedTools}
                                    selectedSubagents={selectedSubagents}
                                    onSubagentsChange={(subagents) => dispatch(setSelectedSubagents(subagents))}
                                    selectedAgentId={selectedAgentId}
                                    onAgentEdit={handleAgentEdit}
                                    onAgentDelete={handleAgentDelete}
                                    selectedAction={selectedStudioAction as any}
                                    onActionSelect={handleActionSelect}
                                    onOpenInChat={handleOpenInChat}
                                    onBackToMain={() => setSelectedStudioAction("")}
                                />
                            </div>
                        </motion.div>
                    )}

                    {/* Resize handle between sidebar and chat (only in sources mode) - centered in gap */}
                    {!isSidebarCollapsed && (sidebarMode === "sources" || sidebarMode === "conversations") && !isMobile && (
                        <div className="hidden md:flex items-center justify-center shrink-0 w-2 relative">
                            <ResizeHandle
                                onMouseDown={(e) => {
                                    console.log("[Resize] startResizingSidebar called");
                                    startResizingSidebar(e);
                                }}
                            />
                        </div>
                    )}

                    {/* Chat Section - Completely hidden when in create-agent or agents mode */}
                    <AnimatePresence>
                        {(sidebarMode === "sources" || sidebarMode === "conversations") && (
                            <motion.div
                                initial={{ width: 0, opacity: 0 }}
                                animate={{ width: "auto", opacity: 1, flex: 1 }}
                                exit={{ width: 0, opacity: 0, flex: 0 }}
                                transition={{
                                    duration: 0.3,
                                    ease: [0.4, 0, 0.2, 1],
                                }}
                                className={`flex flex-col min-w-0 ${isMobile && showMobileSidebar ? 'hidden' : ''}`}
                                style={{
                                    minWidth: isTablet ? '260px' : '300px',
                                    flex: '1 1 0%',
                                    maxWidth: isTablet ? 'none' : 'none'
                                }}
                            >
                                {/* Always show ChatPanel - action-specific content is now in the left UnifiedSidebar */}
                                <div className="flex-1 bg-white rounded-2xl shadow-sm overflow-hidden flex flex-col">
                                    {isLoadingConversation ? (
                                            <div className="flex-1 flex items-center justify-center p-8">
                                                <div className="text-center space-y-4">
                                                    <div className="w-12 h-12 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mx-auto"></div>
                                                    <div>
                                                        <p className="text-sm font-medium text-gray-700">Loading conversation...</p>
                                                        <p className="text-xs text-gray-500 mt-1">Please wait while we fetch the messages</p>
                                                    </div>
                                                </div>
                                            </div>
                                        ) : (
                                            <ChatPanel
                                            hasSources={hasSources}
                                            onUploadClick={() => dispatch(openModal('showUploadModal'))}
                                            onShareClick={() => dispatch(openModal('showShareModal'))}
                                            isUploading={isUploading}
                                            stats={stats}
                                            sessionId={currentSessionId || undefined}
                                            selectedAgentId={selectedAgentId || undefined}
                                            allowFileUpload={agentFileUploadConfig.allowFileUpload}
                                            allowedFileTypes={agentFileUploadConfig.allowedFileTypes}
                                            onFileSelect={handleAgentFileUpload}
                                            isStudio={true}
                                            userId={userId || undefined}
                                            onSessionSelect={handleSessionSwitch}
                                            onNewSession={handleNewChat}
                                            onSessionDelete={handleSessionDelete}
                                            isShared={isSharedFromState || !!shareTokenFromState}
                                            shareToken={shareTokenFromState || undefined}
                                            userRole={userConversationRole || undefined}
                                            currentUserId={effectiveUserId}
                                            readOnly={(() => {
                                                const readOnlyValue = userConversationRole === "viewer";
                                                return readOnlyValue;
                                            })()}
                                            aiContext={aiContext}
                                            onDismissAIContext={() => setAIContext(null)}
                                        />
                                        )}
                                    </div>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </div>

                {/* Resize handle between left section and studio (centered in gap) */}
                {!isStudioCollapsed && !isMobile && (
                    <div className="hidden md:flex items-center justify-center shrink-0 w-0">
                        <ResizeHandle onMouseDown={startResizingStudio} />
                    </div>
                )}

                {/* Mobile overlay for studio */}
                {isMobile && showMobileStudio && (
                    <div
                        className="fixed inset-0 bg-black/50 z-40 md:hidden"
                        onClick={() => dispatch(setMobileStudio(false))}
                    />
                )}

                {/* Studio Section - Fixed on the right, doesn't move during animation */}
                <div
                    style={{
                        width: isMobile
                            ? (showMobileStudio ? "100%" : "0")
                            : (isStudioCollapsed ? "48px" : `${Math.min(studioWidth, isTablet ? 300 : 500)}px`),
                        maxWidth: isTablet && !isStudioCollapsed ? '300px' : 'none'
                    }}
                    className={`shrink-0 flex items-stretch transition-all duration-75 ${isMobile ? (showMobileStudio ? 'fixed inset-y-0 right-0 z-50 w-full md:relative md:z-auto pointer-events-auto' : 'hidden') : ''}`}
                >
                    <div className="flex-1 flex overflow-hidden">
                        <StudioPanel
                            isCollapsed={isMobile ? false : isStudioCollapsed}
                            onToggle={() => {
                                if (isMobile) {
                                    dispatch(setMobileStudio(false));
                                } else {
                                    dispatch(setStudioCollapsed(!isStudioCollapsed));
                                }
                            }}
                            onNoteClick={(viewName: string) => {
                                if (viewName === 'Architecture') dispatch(openModal('showArchitecture'));
                                if (viewName === 'Flashcards') dispatch(openModal('showFlashcards'));
                                if (viewName === 'Report') dispatch(openModal('showReport'));
                                if (viewName === 'Quiz') dispatch(openModal('showQuiz'));
                                if (viewName === 'Audio') dispatch(openModal('showAudio'));
                                if (viewName === 'Video') dispatch(openModal('showVideo'));
                                if (viewName === 'Infographic') dispatch(openModal('showInfographic'));
                                if (viewName === 'Slide Deck') dispatch(openModal('showSlideDeck'));
                            }}
                            onItemClick={handleItemClickFromStudio}
                            pendingGenerationLabel={pendingGeneration}
                            hasSources={hasSources}
                            onMindMapNodeClick={(nodeLabel: string, nodeData: any) => {
                                // Send a contextual query to chat about the clicked node
                                const rootContext = nodeData?.rootLabel || 'the knowledge base';
                                const query = `Discuss what these sources say about ${nodeLabel}, in the larger context of ${rootContext}.`;
                                console.log('[Studio] Mind map node clicked:', nodeLabel, 'Query:', query);
                                console.log('[Studio] WebSocket connected:', wsContext?.isConnected, 'Session ID:', currentSessionId);
                                handleQuery(query);
                            }}
                            sidebarMode={sidebarMode}
                            selectedTool={selectedTool}
                            selectedTools={selectedTools}
                            selectedSubagents={selectedSubagents}
                            onSubagentsChange={(subagents) => dispatch(setSelectedSubagents(subagents))}
                            onToolSelect={setSelectedTool}
                            suggestedAgentConfig={suggestedAgentConfig}
                            onAgentCreated={async (agentId) => {
                                console.log("Agent created successfully:", agentId);
                                // Select the newly created agent
                                await handleAgentSelect(agentId);
                                // Switch to sources mode (main view)
                                dispatch(setSidebarMode("sources"));
                                // Reset studio action to show main grid
                                setSelectedStudioAction("");
                            }}
                            selectedAgentId={selectedAgentId}
                            onAgentSelect={handleAgentSelect}
                            onAgentEdit={handleAgentEdit}
                            onAgentDelete={handleAgentDelete}
                            sessionDocumentsCount={documents.length}
                            agentFeaturesOnItemClick={handleItemClickFromStudio}
                            agentFeaturesOnNoteClick={(viewName: string) => {
                                if (viewName === 'Architecture') dispatch(openModal('showArchitecture'));
                                if (viewName === 'Flashcards') dispatch(openModal('showFlashcards'));
                                if (viewName === 'Report') dispatch(openModal('showReport'));
                                if (viewName === 'Quiz') dispatch(openModal('showQuiz'));
                                if (viewName === 'Audio') dispatch(openModal('showAudio'));
                                if (viewName === 'Video') dispatch(openModal('showVideo'));
                                if (viewName === 'Infographic') dispatch(openModal('showInfographic'));
                                if (viewName === 'Slide Deck') dispatch(openModal('showSlideDeck'));
                            }}
                            agentFeaturesPendingGeneration={pendingGeneration}
                            sessionId={currentSessionId}
                            latestDocumentId={activeDocumentId}
                            activeDocumentName={activeDocumentName}
                        />
                    </div>
                </div>
            </main>

            {/* Modals */}
            <ModalsContainer
                onQuery={handleQuery}
                currentSessionId={currentSessionId}
                currentUserId={userId || undefined}
                activeDocumentId={activeDocumentId}
                activeDocumentName={activeDocumentName}
                recordingState={{
                    isRecording: meetingRecordingHook.isRecording,
                    duration: meetingRecordingHook.duration,
                    chunkCount: meetingRecordingHook.chunkCount,
                    chunksProcessed: meetingRecordingHook.chunksProcessed,
                    chunksPending: meetingRecordingHook.chunksPending,
                    liveTranscript: meetingRecordingHook.liveTranscript,
                    error: meetingRecordingHook.error,
                    sessionId: meetingRecordingHook.sessionId,
                    startRecording: meetingRecordingHook.startRecording,
                    stopRecording: meetingRecordingHook.stopRecording,
                    cancelRecording: meetingRecordingHook.cancelRecording,
                    formatDuration: meetingRecordingHook.formatDuration,
                }}
                onSessionUpdate={async () => {
                    // Trigger a reload of the current session to show the new message and documents
                    if (currentSessionId) {
                        console.log("[Studio] Session updated, reloading messages and documents");
                        // Reload session messages
                        try {
                            const headers: Record<string, string> = {};
                            if (userId) {
                                headers["X-User-Id"] = userId;
                            }
                            const res = await fetch(`${WEBSOCKET_HTTP_URL}/api/sessions/${currentSessionId}?include_messages=true`, {
                                headers
                            });
                            if (res.ok) {
                                const data = await res.json();
                                // /api/sessions/{session_id}?include_messages=true only returns global chat messages
                                // Agent-specific messages are loaded separately when agents are selected
                                const formattedMessages = (data.messages || []).map((msg: any) => {
                                    const metadata = msg.metadata || {};
                                    const feedback = metadata.feedback || {};
                                    
                                    // Safely convert timestamp to ISO string, handling all edge cases
                                    let timestamp: string;
                                    const created_at = msg.created_at as any;
                                    if (created_at && typeof created_at === 'string' && created_at.trim() !== '') {
                                        // Valid string - try to parse and convert to ISO
                                        const date = new Date(created_at);
                                        timestamp = isNaN(date.getTime()) ? new Date().toISOString() : date.toISOString();
                                    } else if (created_at && typeof created_at === 'number') {
                                        // Number - convert to ISO
                                        const date = new Date(created_at);
                                        timestamp = isNaN(date.getTime()) ? new Date().toISOString() : date.toISOString();
                                    } else if (created_at && created_at instanceof Date) {
                                        // Date object - convert to ISO
                                        timestamp = isNaN(created_at.getTime()) ? new Date().toISOString() : created_at.toISOString();
                                    } else {
                                        // null, undefined, object, or invalid - use current time
                                        timestamp = new Date().toISOString();
                                    }
                                    
                                    return {
                                        id: msg.id || msg.message_id,
                                        role: msg.role,
                                        content: msg.content,
                                        timestamp,
                                        sources: [],
                                        metadata: metadata,
                                        feedback: feedback
                                    };
                                });
                                
                                // Store global chat messages
                                dispatch(setGlobalChatMessages({ sessionId: currentSessionId, messages: formattedMessages }));
                                console.log(`[Studio] ✅ Reloaded ${formattedMessages.length} global chat messages`);
                            }
                        } catch (error) {
                            console.error("[Studio] Failed to reload session:", error);
                        }
                        // Reload documents
                        try {
                            const docs = await fetchDocuments(currentSessionId);
                            dispatch(setDocuments(docs.map((doc: any) => ({
                                id: doc.document_id,
                                filename: doc.filename,
                                chunks: doc.chunks_count || 0,
                                uploadedAt: new Date(doc.created_at || Date.now()).toDateString(),
                                status: doc.status as "processing" | "ready" | "error",
                            }))));
                        } catch (error) {
                            console.error("[Studio] Failed to reload documents:", error);
                        }
                    }
                }}
            />

            {/* Unified Documents Panel (slides in from left) */}
            {showDocumentHistory && (
                <UnifiedDocumentsPanel
                    isOpen={showDocumentHistory}
                    onClose={closeDocumentHistory}
                    activeDocumentId={activeDocumentId}
                    onDocumentSelect={(documentId, filename) => {
                        console.log("[Studio] Document selected:", documentId, filename);
                        // Set as active document
                        setActiveDocumentId(documentId);
                        setActiveDocumentName(filename);
                        // Switch to mind map view
                        setSelectedStudioAction("mindmap");
                    }}
                    onUploadClick={() => {
                        // Open upload modal
                        dispatch(openModal('showUploadModal'));
                    }}
                    sessionId={currentSessionId}
                    agentId={selectedAgentId}
                />
            )}

            {/* Mind Map History Panel (slides in from right) */}
            {showMindMapHistory && (
                <MindMapHistoryPanel
                    userId={userId || undefined}
                    onClose={closeMindMapHistory}
                    onViewSnapshot={(snapshot) => {
                        console.log("[Studio] Viewing snapshot:", snapshot.snapshot_id);
                        // Transform snapshot graph_data to ArchitectureView format
                        const graphData = {
                            success: true,
                            nodes: snapshot.graph_data?.nodes || [],
                            edges: snapshot.graph_data?.edges || [],
                            metadata: snapshot.graph_data?.metadata || {},
                            statistics: {
                                tree_size: snapshot.nodes_count || 0,
                                total_edges: snapshot.edges_count || 0,
                                entities: snapshot.entities_count || 0,
                                relationships: snapshot.relationships_count || 0,
                            },
                            source: snapshot.graph_data?.metadata?.source || "neo4j",
                        };
                        dispatch(setArchitectureGraphData(graphData));
                        dispatch(openModal('showArchitecture'));
                        closeMindMapHistory();
                    }}
                />
            )}
        </div>
        </>
    );
}

// Main component that wraps everything with WebSocketProvider
export default function KnowledgePage() {
    const dispatch = useAppDispatch();
    // Use Redux for user state - ensures each user has their own isolated UI
    const userId = useAppSelector(selectUserId);
    const isSignedIn = useAppSelector(selectIsSignedIn);
    const isLoaded = useAppSelector(selectIsLoaded);
    const currentSessionId = useAppSelector(selectCurrentSessionId);
    const isInitialized = useAppSelector(selectIsInitialized);
    const router = useRouter();

    // Check for shareToken first (before any redirects)
    const urlParams = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
    const urlShareToken = urlParams?.get('shareToken') || null;
    const hasShareToken = !!urlShareToken;
    
    // Initialize session using hook (only for signed-in users)
    useStudioSessionInit(userId || null, isLoaded, isSignedIn);
    
    // Generate anonymous user_id for anonymous users accessing via shareToken
    const [anonymousUserId, setAnonymousUserId] = useState<string | null>(null);
    useEffect(() => {
        if (urlShareToken && !userId) {
            // Generate or retrieve anonymous user_id from localStorage
            const storageKey = `anonymous_user_${urlShareToken}`;
            let anonId = localStorage.getItem(storageKey);
            if (!anonId) {
                anonId = `anonymous_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
                localStorage.setItem(storageKey, anonId);
            }
            setAnonymousUserId(anonId);
            console.log(`[Studio] Generated anonymous user_id for shareToken: ${anonId}`);
        } else {
            setAnonymousUserId(null);
        }
    }, [userId, urlShareToken]);
    
    // Use effectiveUserId: real userId if signed in, otherwise anonymousUserId for shared sessions
    const effectiveUserId = userId || anonymousUserId || undefined;

    // Redirect if not signed in (unless accessing via shareToken)
    useEffect(() => {
        // Double-check shareToken from URL in case state hasn't updated
        const currentUrlParams = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
        const currentShareToken = currentUrlParams?.get('shareToken');
        const hasToken = hasShareToken || !!currentShareToken;
        
        if (isLoaded && !isSignedIn && !hasToken) {
            console.log('[Studio] Redirecting to sign-in (no shareToken found)');
            router.push("/sign-in");
        } else if (isLoaded && !isSignedIn && hasToken) {
            console.log('[Studio] Allowing anonymous access with shareToken');
        }
    }, [isLoaded, isSignedIn, hasShareToken, router]);

    // Check if there's a shareToken in URL (for anonymous access) - used for rendering logic
    const hasShareTokenInUrl = typeof window !== 'undefined' && new URLSearchParams(window.location.search).get('shareToken') !== null;
    
    // For anonymous users with shareToken, allow rendering even without initialization
    // The KnowledgePageContent will load the shared session and set the sessionId
    // For regular users, wait for initialization
    const shouldWaitForInit = !hasShareTokenInUrl && (!currentSessionId || !isInitialized);
    
    if (shouldWaitForInit) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="animate-pulse">Loading...</div>
            </div>
        );
    }

    // For shareToken access, use currentSessionId (will be set when shared session loads)
    // For regular access, use currentSessionId
    const effectiveSessionId = currentSessionId;

    return (
        <WebSocketProvider sessionId={effectiveSessionId} userId={effectiveUserId}>
            <KnowledgePageContent
                currentSessionId={effectiveSessionId}
                onSessionChange={(id) => dispatch(setCurrentSessionId(id))}
            />
        </WebSocketProvider>
    );
}
