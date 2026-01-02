"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useUser } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import * as Icons from "lucide-react";
import Sidebar from "@/components/studio/Sidebar";
import ChatPanel from "@/components/studio/ChatPanel";
import StudioPanel from "@/components/studio/StudioPanel";
import Header from "@/components/studio/Header";
import ResizeHandle from "@/components/studio/ResizeHandle";
import ArchitectureView from "@/components/studio/ArchitectureView";
import UploadModal from "@/components/studio/UploadModal";
import FlashcardsView from "@/components/studio/FlashcardsView";
import ReportView from "@/components/studio/ReportView";
import QuizView from "@/components/studio/QuizView";
import StudioCustomizationModal from "@/components/studio/StudioCustomizationModal";
import AudioView from "@/components/studio/AudioView";
import VideoView from "@/components/studio/VideoView";
import InfographicView from "@/components/studio/InfographicView";
import SlideDeckView from "@/components/studio/SlideDeckView";
import ShareModal from "@/components/studio/ShareModal";
import DailyBriefing from "@/components/studio/DailyBriefing";
import { WebSocketProvider, useWebSocketContext } from "@/lib/websocket";
import { SelectedTool, SelectedSubagent } from "@/components/studio/AgentBuilderExplorer";
import { suggestTools, createAgentDirect } from "@/lib/api/agent-factory";
import { useMCPServers } from "@/lib/hooks/use-mcp";
import { getNangoProviderKey, useNangoConnections } from "@/lib/hooks/use-nango-connections";
import {
    listSessions,
    createSession,
    updateSessionTitle,
    uploadDocument,
    generateSessionId,
    fetchDocuments,
} from "@/lib/api/sessions";
import {
    getRAGStats,
    getDocumentSummary,
    deleteRAGDocument,
    clearRAGDocuments,
    clearKnowledgeBase,
} from "@/lib/api/rag";

// Types for RAG integration
interface Document {
    id: string;
    filename: string;
    chunks: number;
    uploadedAt: Date;
    status: "processing" | "ready" | "error";
}


interface UploadProgress {
    filename: string;
    progress: number;
    status: "uploading" | "processing" | "done" | "error";
    error?: string;
    chunks?: number;
}


// Inner component that uses WebSocket context
function KnowledgePageContent({
    currentSessionId,
    onSessionChange,
}: {
    currentSessionId: string | null;
    onSessionChange: (id: string) => void;
}) {
    const wsContext = useWebSocketContext();
    const { isSignedIn, isLoaded, user } = useUser();
    const router = useRouter();
    const queryClient = useQueryClient();
    const { data: mcpServers = [] } = useMCPServers();
    const { data: nangoConnections = [] } = useNangoConnections();

    // Panel state
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const [isStudioCollapsed, setIsStudioCollapsed] = useState(false);
    const [sidebarWidth, setSidebarWidth] = useState(320);
    const [studioWidth, setStudioWidth] = useState(384);
    const [sidebarMode, setSidebarMode] = useState<"sources" | "create-agent" | "agents">("sources");

    // Modal view states
    const [showArchitecture, setShowArchitecture] = useState(false);
    const [showFlashcards, setShowFlashcards] = useState(false);
    const [showReport, setShowReport] = useState(false);
    const [showQuiz, setShowQuiz] = useState(false);
    const [showUploadModal, setShowUploadModal] = useState(false);
    const [showAudio, setShowAudio] = useState(false);
    const [showVideo, setShowVideo] = useState(false);
    const [showInfographic, setShowInfographic] = useState(false);
    const [showSlideDeck, setShowSlideDeck] = useState(false);
    const [showShareModal, setShowShareModal] = useState(false);
    const [showDailyBriefing, setShowDailyBriefing] = useState(false);

    // Customization Modal
    const [showCustomization, setShowCustomization] = useState(false);
    const [customizationType, setCustomizationType] = useState('');
    const [pendingGeneration, setPendingGeneration] = useState<string | undefined>(undefined);

    // Session State (NotebookLM-style persistence)
    const [persistenceEnabled, setPersistenceEnabled] = useState(false);

    // Use session ID from props (managed by outer component)
    const setCurrentSessionId = onSessionChange;

    // Conversation messages state (for shared conversations)
    const [conversationMessages, setConversationMessages] = useState<any[]>([]);
    const [_isLoadingConversation, setIsLoadingConversation] = useState(false);
    const [userConversationRole, setUserConversationRole] = useState<"owner" | "editor" | "viewer" | null>(null);

    // RAG State
    const [documents, setDocuments] = useState<Document[]>([]);
    const [uploadProgress, setUploadProgress] = useState<UploadProgress[]>([]);
    const [notebookTitle, setNotebookTitle] = useState("Knowledge Base");

    // Agent Builder State
    const [selectedTools, setSelectedTools] = useState<SelectedTool[]>([]);
    const [selectedTool, setSelectedTool] = useState<SelectedTool | null>(null);
    const [suggestedTools, setSuggestedTools] = useState<SelectedTool[]>([]);
    const [selectedSubagents, setSelectedSubagents] = useState<Array<{
        id: string;
        name: string;
        description: string;
        system_prompt: string;
        tools: SelectedTool[];
    }>>([]);
    const [chatMessages, setChatMessages] = useState<Array<{
        id: string;
        role: "user" | "assistant";
        content: string;
        timestamp: Date;
        suggestedTools?: SelectedTool[];
    }>>([]);
    const [isProcessingChat, setIsProcessingChat] = useState(false);
    const [suggestedAgentConfig, setSuggestedAgentConfig] = useState<{
        agent_name?: string;
        agent_description?: string;
        system_prompt?: string;
    } | null>(null);

    // Reset role and messages when switching to a normal session (not UUID)
    useEffect(() => {
        if (!currentSessionId) return;
        
        const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(currentSessionId);
        if (!isUUID) {
            // Normal session - reset role and messages
            console.log(`[Session Reset] Normal session detected, resetting role and messages`);
            setUserConversationRole(null);
            setConversationMessages([]);
        }
    }, [currentSessionId]);

    // Load conversation messages if conversationId is provided (UUID)
    useEffect(() => {
        const loadConversation = async () => {
            if (!currentSessionId || !user?.id) {
                console.log(`[loadConversation] Skipping: currentSessionId=${currentSessionId}, user.id=${user?.id}`);
                return;
            }
            
            // Check if it's a UUID (conversation ID) not a session ID
            const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(currentSessionId);
            if (!isUUID) {
                console.log(`[loadConversation] Not a UUID, skipping: ${currentSessionId}`);
                return; // Not a conversation ID, skip
            }
            
            console.log(`[loadConversation] 🔄 Loading conversation: ${currentSessionId} for user: ${user.id}`);
            setIsLoadingConversation(true);
            try {
                const res = await fetch(`http://localhost:8004/api/conversations/${currentSessionId}`, {
                    headers: { "X-User-Id": user.id }
                });
                
                console.log(`[loadConversation] API response status: ${res.status}`);
                
                if (res.ok) {
                    const data = await res.json();
                    console.log(`[loadConversation] ✅ Loaded conversation:`, {
                        id: data.id,
                        title: data.title,
                        messageCount: data.messages?.length || 0,
                        messages: data.messages?.map((m: { id: string; role: string; content: string }) => ({ id: m.id, role: m.role, content: m.content.substring(0, 50) }))
                    });
                    
                    // Convert messages to the format expected by ChatPanel
                    const formattedMessages = (data.messages || []).map((msg: any) => ({
                        id: msg.id,
                        role: msg.role,
                        content: msg.content,
                        timestamp: new Date(msg.created_at),
                        sources: [],
                        metadata: msg.metadata_ || {}
                    }));
                    
                    console.log(`[loadConversation] 📝 Formatted ${formattedMessages.length} messages:`, formattedMessages.map((m: { id: string; role: string; content: string }) => ({ id: m.id, role: m.role, content: m.content.substring(0, 30) })));
                    setConversationMessages(formattedMessages);
                    
                    // Set title if available
                    if (data.title) {
                        setNotebookTitle(data.title);
                    }
                    
                    // Check user's role in this conversation
                    // Owner and editor can collaborate, viewer is read-only
                    const checkRole = async () => {
                        try {
                            const roleRes = await fetch(`http://localhost:8004/api/conversations/${currentSessionId}/collaborators`, {
                                headers: { "X-User-Id": user.id }
                            });
                            if (roleRes.ok) {
                                // If user is owner, they can edit
                                if (data.user_id === user.id) {
                                    console.log(`[loadConversation] User is owner`);
                                    setUserConversationRole("owner");
                                } else {
                                    // Check collaborator role
                                    const collaborators = await roleRes.json();
                                    const userCollab = collaborators.find((c: any) => c.user_id === user.id);
                                    if (userCollab) {
                                        const role = userCollab.role === "collaborate" ? "editor" : "viewer";
                                        console.log(`[loadConversation] User is ${role}`);
                                        setUserConversationRole(role);
                                    } else {
                                        console.log(`[loadConversation] User is viewer (default)`);
                                        setUserConversationRole("viewer"); // Default to viewer for shared conversations
                                    }
                                }
                            }
                        } catch (err) {
                            console.error("[loadConversation] Error checking role:", err);
                            // Don't set to viewer on error - let it remain null or previous value
                            // Only set viewer if explicitly determined from API
                        }
                    };
                    await checkRole();
                } else {
                    const errorText = await res.text();
                    console.error(`[loadConversation] ❌ Failed to load conversation: ${res.status} - ${errorText}`);
                }
            } catch (err) {
                console.error("[loadConversation] ❌ Error loading conversation:", err);
            } finally {
                setIsLoadingConversation(false);
                console.log(`[loadConversation] ✅ Finished loading conversation`);
            }
        };
        
        loadConversation();
    }, [currentSessionId, user?.id]);

    // Use TanStack Query for RAG stats
    const { data: stats } = useQuery({
        queryKey: ["ragStats"],
        queryFn: getRAGStats,
        refetchInterval: 30000, // Refetch every 30 seconds
        staleTime: 10000, // Consider data stale after 10 seconds
    });

    const containerRef = useRef<HTMLDivElement>(null);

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
                setPersistenceEnabled(response.persistence_enabled);

                // Find current session to get title
                const currentSession = response.sessions.find(s => s.session_id === currentSessionId);
                if (currentSession?.title) {
                    setNotebookTitle(currentSession.title);
                }

                // Load documents for this session from the database
                const docs = await fetchDocuments(currentSessionId);
                if (docs.length > 0) {
                    setDocuments(docs.map(doc => ({
                        id: doc.document_id,
                        filename: doc.filename,
                        chunks: doc.chunks_count || 0,
                        uploadedAt: new Date(doc.created_at || Date.now()),
                        status: doc.status as "processing" | "ready" | "error",
                    })));
                    console.log(`Loaded ${docs.length} documents for session ${currentSessionId}`);
                }
            } catch (error) {
                console.error("Failed to load session data:", error);
            }
        };

        if (isLoaded && isSignedIn && currentSessionId) {
            loadSessionData();
        }
    }, [isLoaded, isSignedIn, currentSessionId]);


    // Update notebook title based on first document
    useEffect(() => {
        if (documents.length > 0 && notebookTitle === "Knowledge Base") {
            const firstDoc = documents[0];
            const name = firstDoc.filename.replace(/\.[^/.]+$/, ""); // Remove extension
            setNotebookTitle(name);
            // Update title in database if we have a session
            if (currentSessionId && persistenceEnabled) {
                updateSessionTitle(currentSessionId, name).catch(console.error);
            }
        }
    }, [documents, notebookTitle, currentSessionId, persistenceEnabled]);


    // File upload handler - now includes session ID for persistence
    const handleFileUpload = async (files: File[]) => {
        // Ensure we have a session ID
        let sessionId = currentSessionId;
        if (!sessionId) {
            sessionId = generateSessionId();
            setCurrentSessionId(sessionId);
            try {
                await createSession("New Notebook", sessionId, user?.id);
            } catch (e) {
                console.error("Failed to create session:", e);
            }
        }

        const newProgress: UploadProgress[] = files.map((f) => ({
            filename: f.name,
            progress: 0,
            status: "uploading" as const,
        }));
        setUploadProgress((prev) => [...prev, ...newProgress]);

        const uploadPromises = files.map(async (file) => {
            try {
                setUploadProgress((prev) =>
                    prev.map((p) =>
                        p.filename === file.name ? { ...p, progress: 50, status: "processing" as const } : p
                    )
                );

                // Use the API client which includes session_id
                const result = await uploadDocument(file, sessionId!);

                if (result.success) {
                    setUploadProgress((prev) =>
                        prev.map((p) =>
                            p.filename === file.name
                                ? { ...p, progress: 100, status: "done" as const, chunks: result.chunks_created }
                                : p
                        )
                    );

                    setDocuments((prev) => [
                        {
                            id: result.document_id,
                            filename: file.name,
                            chunks: result.chunks_created,
                            uploadedAt: new Date(),
                            status: "ready",
                        },
                        ...prev,
                    ]);

                    // Generate and display document summary in chat via WebSocket context
                    try {
                        const summaryResult = await getDocumentSummary(result.document_id);

                        if (summaryResult.success && summaryResult.summary) {
                            const summaryMessage = {
                                id: `summary-${result.document_id}`,
                                role: "assistant" as const,
                                content: `📄 **${file.name}** uploaded successfully!\n\n**Summary:** ${summaryResult.summary}\n\n_${result.chunks_created} chunks indexed. You can now ask questions about this document._`,
                                timestamp: new Date(),
                            };
                            // Add to WebSocket context so ChatPanel sees it
                            wsContext.addMessage(summaryMessage);
                        } else {
                            // Summary failed but upload succeeded - show basic message
                            const basicMessage = {
                                id: `upload-${result.document_id}`,
                                role: "assistant" as const,
                                content: `📄 **${file.name}** uploaded successfully! ${result.chunks_created} chunks indexed. You can now ask questions about this document.`,
                                timestamp: new Date(),
                            };
                            wsContext.addMessage(basicMessage);
                        }
                    } catch (summaryError) {
                        console.error("Failed to generate summary:", summaryError);
                        // Still show a basic success message
                        const basicMessage = {
                            id: `upload-${result.document_id}`,
                            role: "assistant" as const,
                            content: `📄 **${file.name}** uploaded successfully! ${result.chunks_created} chunks indexed. You can now ask questions about this document.`,
                            timestamp: new Date(),
                        };
                        wsContext.addMessage(basicMessage);
                    }
                } else {
                    throw new Error(result.error || "Upload failed");
                }
            } catch (error) {
                setUploadProgress((prev) =>
                    prev.map((p) =>
                        p.filename === file.name
                            ? { ...p, status: "error" as const, error: String(error) }
                            : p
                    )
                );
            }
        });

        await Promise.all(uploadPromises);
        
        // Invalidate stats query to refetch
        queryClient.invalidateQueries({ queryKey: ["ragStats"] });

        setTimeout(() => {
            setUploadProgress((prev) => prev.filter((p) => p.status !== "done"));
        }, 3000);
    };

    // Text/URL upload handler
    const handleTextUpload = async (content: string, type: 'text' | 'website' | 'youtube') => {
        const filename = type === 'text' ? 'Pasted Text' : content.substring(0, 50) + '...';

        // Ensure we have a session ID
        let sessionId = currentSessionId;
        if (!sessionId) {
            sessionId = generateSessionId();
            setCurrentSessionId(sessionId);
            try {
                await createSession("New Notebook", sessionId, user?.id);
            } catch (e) {
                console.error("Failed to create session:", e);
            }
        }

        setUploadProgress((prev) => [...prev, {
            filename,
            progress: 0,
            status: "uploading" as const,
        }]);

        try {
            setUploadProgress((prev) =>
                prev.map((p) =>
                    p.filename === filename ? { ...p, progress: 50, status: "processing" as const } : p
                )
            );

            // Create a text blob and upload it
            const blob = new Blob([content], { type: 'text/plain' });
            const file = new File([blob], `${type}_content_${Date.now()}.txt`, { type: 'text/plain' });

            const result = await uploadDocument(file, sessionId!);

            if (result.success) {
                setUploadProgress((prev) =>
                    prev.map((p) =>
                        p.filename === filename
                            ? { ...p, progress: 100, status: "done" as const, chunks: result.chunks_created }
                            : p
                    )
                );

                setDocuments((prev) => [
                    {
                        id: result.document_id,
                        filename: filename,
                        chunks: result.chunks_created,
                        uploadedAt: new Date(),
                        status: "ready",
                    },
                    ...prev,
                ]);

                // Generate and display content summary in chat via WebSocket context
                try {
                    const summaryResult = await getDocumentSummary(result.document_id);

                    if (summaryResult.success && summaryResult.summary) {
                        const summaryMessage = {
                            id: `summary-${result.document_id}`,
                            role: "assistant" as const,
                            content: `📄 **${filename}** added successfully!\n\n**Summary:** ${summaryResult.summary}\n\n_${result.chunks_created} chunks indexed. You can now ask questions about this content._`,
                            timestamp: new Date(),
                        };
                        wsContext.addMessage(summaryMessage);
                    }
                } catch (summaryError) {
                    console.error("Failed to generate summary:", summaryError);
                    const basicMessage = {
                        id: `upload-${result.document_id}`,
                        role: "assistant" as const,
                        content: `📄 **${filename}** added successfully! ${result.chunks_created} chunks indexed. You can now ask questions about this content.`,
                        timestamp: new Date(),
                    };
                    wsContext.addMessage(basicMessage);
                }
            } else {
                throw new Error(result.error || "Upload failed");
            }
        } catch (error) {
            setUploadProgress((prev) =>
                prev.map((p) =>
                    p.filename === filename
                        ? { ...p, status: "error" as const, error: String(error) }
                        : p
                )
            );
        }

        // Invalidate stats query to refetch
        queryClient.invalidateQueries({ queryKey: ["ragStats"] });
        
        setTimeout(() => {
            setUploadProgress((prev) => prev.filter((p) => p.status !== "done"));
        }, 3000);
    };

    // RAG Query handler - uses WebSocket for smart handler processing
    const handleQuery = (query: string) => {
        if (!query.trim()) return;

        // Use WebSocket's sendMessage - it goes through smart handler
        // which auto-detects intent (general_chat vs knowledge_query)
        if (wsContext.isConnected && currentSessionId) {
            wsContext.sendMessage(query.trim(), currentSessionId);
        } else {
            console.warn("WebSocket not connected, cannot send query");
        }
    };

    // Delete document
    const handleDeleteDocument = async (documentId: string) => {
        try {
            await deleteRAGDocument(documentId);
            setDocuments((prev) => prev.filter((d) => d.id !== documentId));
            // Invalidate stats query to refetch
            queryClient.invalidateQueries({ queryKey: ["ragStats"] });
        } catch (error) {
            console.error("Failed to delete document:", error);
        }
    };

    // Clear session documents only
    const handleClearAll = async () => {
        if (!confirm("Are you sure you want to clear all documents from this session?")) {
            return;
        }

        try {
            await clearRAGDocuments();
            setDocuments([]);
            setNotebookTitle("Knowledge Base");
            // Invalidate stats query to refetch
            queryClient.invalidateQueries({ queryKey: ["ragStats"] });
        } catch (error) {
            console.error("Failed to clear knowledge base:", error);
        }
    };

    // Clear entire knowledge base (all ChromaDB data)
    const handleClearKnowledgeBase = async () => {
        try {
            await clearKnowledgeBase();
            // Clear local state as well
            setDocuments([]);
            setNotebookTitle("Knowledge Base");
            // Invalidate stats query to refetch
            queryClient.invalidateQueries({ queryKey: ["ragStats"] });
        } catch (error) {
            console.error("Failed to clear knowledge base:", error);
            throw error; // Re-throw so the UI can show error state
        }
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
            setSidebarWidth(expandedWidth);
        } else if (modeChanged && sidebarMode === "sources") {
            // When switching back to sources mode, restore the saved width or use default
            if (savedSourcesWidthRef.current !== null && 
                savedSourcesWidthRef.current >= 200 && 
                savedSourcesWidthRef.current <= 450) {
                setSidebarWidth(savedSourcesWidthRef.current);
            } else {
                // No saved width or invalid, use default
                setSidebarWidth(320);
            }
        }
    }, [sidebarMode, isStudioCollapsed, studioWidth]);

    // Panel resize handlers
    const startResizingSidebar = useCallback((mouseDownEvent: React.MouseEvent) => {
        const startX = mouseDownEvent.pageX;
        
        // Find the sidebar element dynamically by traversing from the resize handle
        // The resize handle is inside a wrapper div, so we need to go: handle -> parent -> previous sibling
        const resizeHandle = mouseDownEvent.currentTarget as HTMLElement;
        const wrapperDiv = resizeHandle.parentElement;
        const sidebarElement = wrapperDiv?.previousElementSibling as HTMLElement | null;
        
        // Get the actual current width from the DOM element, not from state
        // This ensures we have the correct width even after mode switches
        let startWidth: number;
        if (sidebarElement) {
            const rect = sidebarElement.getBoundingClientRect();
            startWidth = rect.width;
        } else {
            // Fallback: try to find by traversing from container or use state
            if (containerRef.current) {
                const leftSection = containerRef.current.querySelector('.flex-1.flex.overflow-hidden.min-w-0') as HTMLElement;
                const found = leftSection?.querySelector('.shrink-0.flex.items-stretch') as HTMLElement;
                if (found) {
                    startWidth = found.getBoundingClientRect().width;
                } else {
                    startWidth = sidebarWidth;
                }
            } else {
                startWidth = sidebarWidth;
            }
        }

        const onMouseMove = (mouseMoveEvent: MouseEvent) => {
            const newWidth = startWidth + mouseMoveEvent.pageX - startX;
            if (sidebarMode === "create-agent" || sidebarMode === "agents") {
                // In create-agent/agents mode, allow wider range since it takes both sidebar + chat space
                const minWidth = 600;
                const maxWidth = containerRef.current 
                    ? containerRef.current.clientWidth - studioWidth - 64 // 64px for gaps and padding
                    : 1600;
                if (newWidth >= minWidth && newWidth <= maxWidth) {
                    setSidebarWidth(newWidth);
                }
            } else {
                // In sources mode, normal sidebar constraints
                const minWidth = 200;
                const maxWidth = 450;
                if (newWidth >= minWidth && newWidth <= maxWidth) {
                    setSidebarWidth(newWidth);
                }
            }
        };

        const onMouseUp = () => {
            document.removeEventListener("mousemove", onMouseMove);
            document.removeEventListener("mouseup", onMouseUp);
            document.body.style.cursor = "default";
            document.body.style.userSelect = "auto";
        };

        document.addEventListener("mousemove", onMouseMove);
        document.addEventListener("mouseup", onMouseUp);
        document.body.style.cursor = "col-resize";
        document.body.style.userSelect = "none";
    }, [sidebarWidth, sidebarMode, studioWidth]);

    const startResizingStudio = useCallback((mouseDownEvent: React.MouseEvent) => {
        const startX = mouseDownEvent.pageX;
        const startStudioWidth = studioWidth;
        const startSidebarWidth = sidebarWidth;

        const onMouseMove = (mouseMoveEvent: MouseEvent) => {
            if (!containerRef.current) return;
            const containerRect = containerRef.current.getBoundingClientRect();
            const deltaX = mouseMoveEvent.clientX - startX;
            
            if (sidebarMode === "create-agent" || sidebarMode === "agents") {
                // In create-agent/agents mode, resize both panels: left section expands/contracts, studio adjusts
                const newStudioWidth = startStudioWidth - deltaX;
                const newSidebarWidth = startSidebarWidth + deltaX;
                
                // Calculate available space (container width - gaps - padding)
                const gaps = 16; // gap-2 = 8px * 2
                const padding = 32; // p-4 = 16px * 2
                const availableWidth = containerRect.width - gaps - padding;
                
                // Studio constraints
                const minStudioWidth = 250;
                const maxStudioWidth = 600;
                
                // Sidebar constraints
                const minSidebarWidth = 600;
                const maxSidebarWidth = availableWidth - minStudioWidth;
                
                // Ensure total width doesn't exceed available space
                const totalWidth = newSidebarWidth + newStudioWidth;
                
                // Check if both panels are within constraints and total doesn't exceed available space
                if (
                    newStudioWidth >= minStudioWidth && 
                    newStudioWidth <= maxStudioWidth &&
                    newSidebarWidth >= minSidebarWidth &&
                    newSidebarWidth <= maxSidebarWidth &&
                    totalWidth <= availableWidth
                ) {
                    setStudioWidth(newStudioWidth);
                    setSidebarWidth(newSidebarWidth);
                } else {
                    // If constraints would be violated, clamp to valid values
                    // Priority: keep studio within bounds, then adjust sidebar
                    let finalStudioWidth = Math.max(minStudioWidth, Math.min(maxStudioWidth, newStudioWidth));
                    let finalSidebarWidth = availableWidth - finalStudioWidth;
                    
                    // Ensure sidebar is also within its constraints
                    if (finalSidebarWidth < minSidebarWidth) {
                        finalSidebarWidth = minSidebarWidth;
                        finalStudioWidth = availableWidth - finalSidebarWidth;
                    } else if (finalSidebarWidth > maxSidebarWidth) {
                        finalSidebarWidth = maxSidebarWidth;
                        finalStudioWidth = availableWidth - finalSidebarWidth;
                    }
                    
                    setStudioWidth(finalStudioWidth);
                    setSidebarWidth(finalSidebarWidth);
                }
            } else {
                // In sources mode, only resize studio panel
                const newWidth = containerRect.right - mouseMoveEvent.clientX;
                if (newWidth >= 250 && newWidth <= 500) {
                    setStudioWidth(newWidth);
                }
            }
        };

        const onMouseUp = () => {
            document.removeEventListener("mousemove", onMouseMove);
            document.removeEventListener("mouseup", onMouseUp);
            document.body.style.cursor = "default";
            document.body.style.userSelect = "auto";
        };

        document.addEventListener("mousemove", onMouseMove);
        document.addEventListener("mouseup", onMouseUp);
        document.body.style.cursor = "col-resize";
        document.body.style.userSelect = "none";
    }, [sidebarMode, studioWidth, sidebarWidth]);

    // Studio item click handler
    const handleItemClickFromStudio = (label: string) => {
        if (label === 'Mind Map' || label === 'Reports') {
            handleGenerateContent({}, label);
            return;
        }
        setCustomizationType(label);
        setShowCustomization(true);
    };

    const handleGenerateContent = (config: any, label?: string) => {
        const generationLabel = label || customizationType;
        console.log('Generating with config:', config, 'for:', generationLabel);
        setPendingGeneration(generationLabel);
        setShowCustomization(false);
        setTimeout(() => setPendingGeneration(undefined), 100);
    };

    const handleCreateNotebook = () => {
        setShowUploadModal(true);
    };

    // Convert documents to source format for Sidebar
    const sourcesForSidebar = documents.map(doc => ({
        id: doc.id,
        title: doc.filename,
        chunks: doc.chunks,
        status: doc.status,
    }));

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

    return (
        <div className="flex flex-col h-screen bg-[#f8fafc] overflow-hidden text-gray-900 font-sans" ref={containerRef}>
            <Header
                title={isUploading ? "Uploading..." : notebookTitle}
                onCreateNotebook={handleCreateNotebook}
                onShare={() => setShowShareModal(true)}
                onOpenBriefing={() => setShowDailyBriefing(true)}
                currentUserId={user?.id}
                onConversationSelect={async (conversationId) => {
                    console.log(`[Studio] Conversation selected from notification: ${conversationId}`);
                    // Verify access before switching
                    if (user?.id) {
                        try {
                            const accessCheck = await fetch(`http://localhost:8004/api/conversations/${conversationId}`, {
                                headers: { "X-User-Id": user.id }
                            });
                            if (accessCheck.ok) {
                                console.log(`[Studio] Access verified, switching to conversation: ${conversationId}`);
                                setCurrentSessionId(conversationId);
                                // Update URL without reload
                                router.push(`/studio?conversationId=${conversationId}`, { scroll: false });
                            } else {
                                console.warn(`[Studio] Access denied for conversation: ${conversationId}`);
                            }
                        } catch (err) {
                            console.error(`[Studio] Error verifying access:`, err);
                        }
                    }
                }}
            />

            <main className="flex-1 flex overflow-hidden p-4 gap-2 relative">
                {/* Left Section - Sidebar + Chat (when visible) */}
                <div className="flex-1 flex overflow-hidden min-w-0">
                    {/* Sidebar Section */}
                    {sidebarMode === "create-agent" || sidebarMode === "agents" ? (
                        // In create-agent/agents mode, sidebar takes 100% of parent width (flex: 1)
                        <motion.div
                            initial={{ flex: 0, width: sidebarWidth }}
                            animate={{
                                flex: isSidebarCollapsed ? 0 : 1,
                                width: isSidebarCollapsed ? 48 : "100%",
                            }}
                            transition={{
                                duration: 0.3,
                                ease: [0.4, 0, 0.2, 1],
                            }}
                            className="flex items-stretch"
                            style={{ 
                                // flex: isSidebarCollapsed ? "0 0 48px" : "1 1 0%",
                                minWidth: isSidebarCollapsed ? "48px" : "0",
                            }}
                        >
                            <div className="flex-1 flex overflow-hidden">
                                <Sidebar
                                    isCollapsed={isSidebarCollapsed}
                                    onToggle={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
                                    sources={sourcesForSidebar}
                                    isUploading={isUploading}
                                    onAddSource={() => setShowUploadModal(true)}
                                    uploadProgress={uploadProgress}
                                    onDeleteSource={handleDeleteDocument}
                                    onClearAll={handleClearAll}
                                    onClearKnowledgeBase={handleClearKnowledgeBase}
                                    stats={stats}
                                    mode={sidebarMode}
                                    onModeChange={setSidebarMode}
                                    userId={user?.id || "user-123"}
                                    onAgentCreated={(agentId) => {
                                        console.log("Agent created:", agentId);
                                        // Keep in create-agent mode so user can configure knowledge base
                                        // User can manually switch to agents mode when done
                                        // setSidebarMode("agents");
                                    }}
                                    selectedTools={selectedTools}
                                    onToolsChange={setSelectedTools}
                                    selectedTool={selectedTool}
                                    onToolSelect={setSelectedTool}
                                    suggestedTools={suggestedTools}
                                    selectedSubagents={selectedSubagents}
                                    onSubagentsChange={setSelectedSubagents}
                                    chatMessages={chatMessages}
                                    onSendChatMessage={async (message: string) => {
                                        // Add user message
                                        const userMessage = {
                                            id: Date.now().toString(),
                                            role: "user" as const,
                                            content: message,
                                            timestamp: new Date(),
                                        };
                                        setChatMessages(prev => [...prev, userMessage]);
                                        setIsProcessingChat(true);

                                        try {
                                            // Call backend API to get suggestions
                                            const response = await suggestTools(
                                                {
                                                    description: message,
                                                    conversation_history: chatMessages.map(m => ({
                                                        role: m.role,
                                                        content: m.content,
                                                    })),
                                                },
                                                user?.id
                                            );

                                            // Log the response structure
                                            console.log("🔧 [AgentBuilder] API Response Structure:", {
                                                response: response,
                                                suggested_tools_count: response.suggested_tools?.length || 0,
                                                suggested_tools: response.suggested_tools,
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                            });

                                            // Convert suggested tools to SelectedTool format
                                            // Enrich with OAuth requirement from server metadata
                                            const suggestedToolsList: SelectedTool[] = response.suggested_tools.map(tool => {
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

                                            console.log("🔧 [AgentBuilder] Converted Suggested Tools:", {
                                                count: suggestedToolsList.length,
                                                tools: suggestedToolsList.map(t => ({
                                                    server: t.server,
                                                    toolName: t.toolName,
                                                    connected: t.connected,
                                                })),
                                            });

                                            // Update suggested agent config
                                            console.log("🔍 [Page] Setting suggestedAgentConfig:", {
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            });
                                            setSuggestedAgentConfig({
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            });
                                            
                                            // Update suggested tools
                                            setSuggestedTools(suggestedToolsList);
                                            // Also add to selected tools
                                            setSelectedTools(suggestedToolsList);

                                            // Add assistant message
                                            const assistantMessage = {
                                                id: (Date.now() + 1).toString(),
                                                role: "assistant" as const,
                                                content: response.message,
                                                timestamp: new Date(),
                                                suggestedTools: suggestedToolsList,
                                            };
                                            setChatMessages(prev => [...prev, assistantMessage]);
                                        } catch (error) {
                                            console.error("Failed to get suggestions:", error);
                                            const errorMessage = {
                                                id: (Date.now() + 1).toString(),
                                                role: "assistant" as const,
                                                content: "Sorry, I couldn't generate suggestions. Please try again.",
                                                timestamp: new Date(),
                                            };
                                            setChatMessages(prev => [...prev, errorMessage]);
                                        } finally {
                                            setIsProcessingChat(false);
                                        }
                                    }}
                                    isProcessingChat={isProcessingChat}
                                />
                            </div>
                        </motion.div>
                    ) : (
                        // In sources mode, use fixed width
                        <motion.div
                            animate={{
                                width: isSidebarCollapsed ? 48 : sidebarWidth,
                            }}
                            transition={{
                                duration: 0.3,
                                ease: [0.4, 0, 0.2, 1], // Custom easing for smooth animation
                            }}
                            className="shrink-0 flex items-stretch"
                        >
                            <div className="flex-1 flex overflow-hidden">
                                <Sidebar
                                    isCollapsed={isSidebarCollapsed}
                                    onToggle={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
                                    sources={sourcesForSidebar}
                                    isUploading={isUploading}
                                    onAddSource={() => setShowUploadModal(true)}
                                    uploadProgress={uploadProgress}
                                    onDeleteSource={handleDeleteDocument}
                                    onClearAll={handleClearAll}
                                    onClearKnowledgeBase={handleClearKnowledgeBase}
                                    stats={stats}
                                    mode={sidebarMode}
                                    onModeChange={setSidebarMode}
                                    userId={user?.id || "user-123"}
                                    onAgentCreated={(agentId) => {
                                        console.log("Agent created:", agentId);
                                        // Optionally switch back to sources mode or show agent details
                                        // setSidebarMode("sources");
                                    }}
                                    selectedTools={selectedTools}
                                    onToolsChange={setSelectedTools}
                                    selectedTool={selectedTool}
                                    onToolSelect={setSelectedTool}
                                    suggestedTools={suggestedTools}
                                    selectedSubagents={selectedSubagents}
                                    onSubagentsChange={setSelectedSubagents}
                                    chatMessages={chatMessages}
                                    onSendChatMessage={async (message: string) => {
                                        // Add user message
                                        const userMessage = {
                                            id: Date.now().toString(),
                                            role: "user" as const,
                                            content: message,
                                            timestamp: new Date(),
                                        };
                                        setChatMessages((prev) => [...prev, userMessage]);
                                        setIsProcessingChat(true);
                                        try {
                                            const response = await suggestTools(
                                                { description: message, conversation_history: chatMessages.map(m => ({ role: m.role, content: m.content })) },
                                                user?.id || "user-123"
                                            );
                                            console.log("🔍 [Page] Setting suggestedAgentConfig:", {
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            });
                                            setSuggestedAgentConfig({
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            });
                                            // Convert suggested tools to SelectedTool format
                                            // Enrich with OAuth requirement from server metadata
                                            const suggestedToolsList: SelectedTool[] = response.suggested_tools.map(tool => {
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
                                            setSuggestedTools(suggestedToolsList);
                                            setSelectedTools(suggestedToolsList);
                                            setChatMessages((prev) => [
                                                ...prev,
                                                {
                                                    id: (Date.now() + 1).toString(),
                                                    role: "assistant" as const,
                                                    content: response.message || "I've analyzed your requirements and suggest the following tools for your agent:",
                                                    timestamp: new Date(),
                                                    suggestedTools: suggestedToolsList,
                                                },
                                            ]);
                                        } catch (error) {
                                            console.error("Failed to suggest tools:", error);
                                            setChatMessages((prev) => [...prev, { id: (Date.now() + 1).toString(), role: "assistant" as const, content: "Sorry, I couldn't suggest tools at this moment.", timestamp: new Date() }]);
                                        } finally {
                                            setIsProcessingChat(false);
                                        }
                                    }}
                                    isProcessingChat={isProcessingChat}
                                />
                            </div>
                        </motion.div>
                    )}

                    {/* Resize handle between sidebar and chat (only in sources mode) - centered in gap */}
                    {!isSidebarCollapsed && sidebarMode === "sources" && (
                        <div className="flex items-center justify-center shrink-0 w-4">
                            <ResizeHandle onMouseDown={startResizingSidebar} />
                        </div>
                    )}

                    {/* Chat Section - Completely hidden when in create-agent or agents mode */}
                    <AnimatePresence>
                        {sidebarMode === "sources" && (
                            <motion.div
                                initial={{ width: 0, opacity: 0 }}
                                animate={{ width: "auto", opacity: 1, flex: 1 }}
                                exit={{ width: 0, opacity: 0, flex: 0 }}
                                transition={{
                                    duration: 0.3,
                                    ease: [0.4, 0, 0.2, 1],
                                }}
                                className="flex flex-col min-w-0"
                            >
                                <div className="flex-1 bg-white rounded-2xl shadow-sm overflow-hidden flex flex-col">
                                    <ChatPanel
                                        hasSources={hasSources}
                                        onUploadClick={() => setShowUploadModal(true)}
                                        onShareClick={() => setShowShareModal(true)}
                                        isUploading={isUploading}
                                        stats={stats}
                                        messages={
                                            // For shared conversations (UUID), merge conversation messages with WebSocket messages
                                            // For regular sessions, let WebSocket handle messages
                                            (() => {
                                                const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(currentSessionId || "");
                                                console.log(`[ChatPanel messages] isUUID=${isUUID}, conversationMessages.length=${conversationMessages.length}, wsMessages.length=${wsContext?.messages?.length || 0}`);
                                                
                                                if (isUUID && conversationMessages.length > 0) {
                                                    // Merge: use conversation messages as base, then add any new WebSocket messages
                                                    const wsMessages = wsContext?.messages || [];
                                                    const merged = [...conversationMessages];
                                                    
                                                    console.log(`[ChatPanel messages] Merging ${conversationMessages.length} conversation messages with ${wsMessages.length} WebSocket messages`);
                                                    
                                                    // Add WebSocket messages that aren't already in conversation messages
                                                    wsMessages.forEach((wsMsg) => {
                                                        if (!merged.find((m) => m.id === wsMsg.id)) {
                                                            merged.push({
                                                                id: wsMsg.id,
                                                                role: wsMsg.role,
                                                                content: wsMsg.content,
                                                                timestamp: wsMsg.timestamp,
                                                                sources: Array.isArray(wsMsg.metadata?.sources) ? wsMsg.metadata.sources : [],
                                                                metadata: wsMsg.metadata || {}
                                                            });
                                                        }
                                                    });
                                                    
                                                    // Sort by timestamp
                                                    merged.sort((a, b) => a.timestamp.getTime() - b.timestamp.getTime());
                                                    console.log(`[ChatPanel messages] ✅ Returning ${merged.length} merged messages`);
                                                    return merged;
                                                }
                                                // For regular sessions, let WebSocket handle it (undefined = use WebSocket)
                                                console.log(`[ChatPanel messages] Using WebSocket messages (undefined)`);
                                                return undefined;
                                            })()
                                        }
                                        readOnly={(() => {
                                            const readOnlyValue = userConversationRole === "viewer";
                                            console.log(`[ChatPanel readOnly] userConversationRole=${userConversationRole}, readOnly=${readOnlyValue}`);
                                            return readOnlyValue;
                                        })()}
                                    />
                                </div>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </div>

                {/* Resize handle between left section and studio (centered in gap) */}
                {!isStudioCollapsed && (
                    <div className="flex items-center justify-center shrink-0 w-0">
                        <ResizeHandle onMouseDown={startResizingStudio} />
                    </div>
                )}

                {/* Studio Section - Fixed on the right, doesn't move during animation */}
                <div
                    style={{ 
                        width: isStudioCollapsed ? "48px" : `${studioWidth}px`,
                    }}
                    className="shrink-0 flex items-stretch transition-all duration-75"
                >
                    <div className="flex-1 flex overflow-hidden">
                        <StudioPanel
                            isCollapsed={isStudioCollapsed}
                            onToggle={() => setIsStudioCollapsed(!isStudioCollapsed)}
                            onNoteClick={(viewName: string) => {
                                if (viewName === 'Architecture') setShowArchitecture(true);
                                if (viewName === 'Flashcards') setShowFlashcards(true);
                                if (viewName === 'Report') setShowReport(true);
                                if (viewName === 'Quiz') setShowQuiz(true);
                                if (viewName === 'Audio') setShowAudio(true);
                                if (viewName === 'Video') setShowVideo(true);
                                if (viewName === 'Infographic') setShowInfographic(true);
                                if (viewName === 'Slide Deck') setShowSlideDeck(true);
                            }}
                            onItemClick={handleItemClickFromStudio}
                            pendingGenerationLabel={pendingGeneration}
                            hasSources={hasSources}
                            onMindMapNodeClick={(nodeLabel: string, nodeData: any) => {
                                // Send a contextual query to chat about the clicked node
                                const rootContext = nodeData?.rootLabel || 'the knowledge base';
                                const query = `Discuss what these sources say about ${nodeLabel}, in the larger context of ${rootContext}.`;
                                handleQuery(query);
                            }}
                            sidebarMode={sidebarMode}
                            selectedTool={selectedTool}
                            selectedTools={selectedTools}
                            selectedSubagents={selectedSubagents}
                            onToolSelect={setSelectedTool}
                            suggestedAgentConfig={suggestedAgentConfig}
                            onAgentCreated={(agentId) => {
                                console.log("Agent created:", agentId);
                                // Keep in create-agent mode so user can configure knowledge base
                                // User can manually switch to agents mode when done
                                // setSidebarMode("agents");
                            }}
                        />
                    </div>
                </div>
            </main>

            {/* Modals */}
            {showArchitecture && (
                <ArchitectureView
                    onClose={() => setShowArchitecture(false)}
                    onNodeClick={(nodeId: string, nodeData: any) => {
                        // Send a contextual query to chat about the clicked node
                        const nodeLabel = nodeData?.label || nodeId;
                        const rootContext = nodeData?.rootLabel || 'the knowledge base';
                        const query = `Discuss what these sources say about ${nodeLabel}, in the larger context of ${rootContext}.`;
                        handleQuery(query);
                        setShowArchitecture(false); // Close modal after clicking
                    }}
                />
            )}

            {showFlashcards && (
                <div className="fixed inset-0 z-[300] bg-white animate-in zoom-in-95 duration-300">
                    <div className="absolute top-6 right-6 z-[310]">
                        <button onClick={() => setShowFlashcards(false)} className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors">
                            <Icons.Minimize2 size={24} />
                        </button>
                    </div>
                    <FlashcardsView isModal={true} />
                </div>
            )}

            {showReport && (
                <div className="fixed inset-0 z-[300] bg-white animate-in zoom-in-95 duration-300">
                    <div className="absolute top-6 right-6 z-[310]">
                        <button onClick={() => setShowReport(false)} className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors">
                            <Icons.Minimize2 size={24} />
                        </button>
                    </div>
                    <ReportView isModal={true} />
                </div>
            )}

            {showQuiz && (
                <div className="fixed inset-0 z-[300] bg-white animate-in zoom-in-95 duration-300">
                    <div className="absolute top-6 right-6 z-[310]">
                        <button onClick={() => setShowQuiz(false)} className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors">
                            <Icons.Minimize2 size={24} />
                        </button>
                    </div>
                    <QuizView isModal={true} />
                </div>
            )}

            {showAudio && (
                <AudioView onClose={() => setShowAudio(false)} />
            )}

            {showVideo && (
                <VideoView onClose={() => setShowVideo(false)} />
            )}

            {showInfographic && (
                <InfographicView onClose={() => setShowInfographic(false)} />
            )}

            {showSlideDeck && (
                <SlideDeckView onClose={() => setShowSlideDeck(false)} />
            )}

            {showCustomization && (
                <StudioCustomizationModal
                    type={customizationType}
                    onClose={() => setShowCustomization(false)}
                    onGenerate={handleGenerateContent}
                />
            )}

            {showUploadModal && (
                <UploadModal
                    onClose={() => setShowUploadModal(false)}
                    onUpload={handleFileUpload}
                    onTextUpload={handleTextUpload}
                />
            )}

            {showShareModal && (
                <ShareModal
                    isOpen={showShareModal}
                    onClose={() => setShowShareModal(false)}
                    conversationId={currentSessionId || wsContext.sessionId || undefined}
                    currentUserId={user?.id}
                />
            )}

            {/* Daily Briefing Modal */}
            <DailyBriefing
                isOpen={showDailyBriefing}
                onClose={() => setShowDailyBriefing(false)}
                userId={user?.id}
                onStartConversation={(prompt) => {
                    // Close the briefing modal
                    setShowDailyBriefing(false);
                    // Send the message through WebSocket
                    if (wsContext.isConnected && currentSessionId) {
                        wsContext.sendMessage(prompt, currentSessionId);
                    }
                }}
            />
        </div>
    );
}

// Main component that wraps everything with WebSocketProvider
export default function KnowledgePage() {
    const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
    const [isInitialized, setIsInitialized] = useState(false);
    const { isSignedIn, isLoaded, user } = useUser();
    const router = useRouter();

    // Watch for URL changes (e.g., when clicking notifications)
    // Use a polling approach to detect URL changes since Next.js router doesn't trigger events
    useEffect(() => {
        if (!isLoaded || !isSignedIn || !user) return;
        
        let lastUrl = window.location.href;
        
        const checkUrlParams = () => {
            const currentUrl = window.location.href;
            if (currentUrl === lastUrl) return; // No change
            lastUrl = currentUrl;
            
            const urlParams = new URLSearchParams(window.location.search);
            const conversationId = urlParams.get('conversationId');
            
            // Only update if conversationId changed and is different from current
            if (conversationId && conversationId !== currentSessionId) {
                console.log(`[Studio] 🔄 URL changed, loading conversation: ${conversationId}`);
                const loadFromUrl = async () => {
                    try {
                        const accessCheck = await fetch(`http://localhost:8004/api/conversations/${conversationId}`, {
                            headers: { "X-User-Id": user.id }
                        });
                        if (accessCheck.ok) {
                            console.log(`[Studio] ✅ Access granted, switching to conversation: ${conversationId}`);
                            setCurrentSessionId(conversationId);
                        } else {
                            console.warn(`[Studio] ❌ Access denied for conversation ${conversationId}`);
                        }
                    } catch (err) {
                        console.error(`[Studio] ❌ Error checking conversation access:`, err);
                    }
                };
                loadFromUrl();
            }
        };
        
        // Check immediately
        checkUrlParams();
        
        // Poll for URL changes every 500ms (only when on /studio page)
        const interval = setInterval(() => {
            if (window.location.pathname === '/studio') {
                checkUrlParams();
            }
        }, 500);
        
        // Also listen for popstate (back/forward)
        window.addEventListener('popstate', checkUrlParams);
        
        return () => {
            clearInterval(interval);
            window.removeEventListener('popstate', checkUrlParams);
        };
    }, [isLoaded, isSignedIn, user, currentSessionId]);

    // Initialize session from database or generate new one
    useEffect(() => {
        const initSession = async () => {
            if (!isLoaded || !isSignedIn || !user) return;

            const userId = user.id;

            try {
                // Check if conversationId is in URL params (ONLY from explicit notification click)
                // This is the ONLY way conversations should be loaded - never auto-load from WebSocket
                const urlParams = new URLSearchParams(window.location.search);
                const conversationId = urlParams.get('conversationId');
                
                console.log(`[Studio] Initializing session. URL conversationId: ${conversationId}, currentSessionId: ${currentSessionId}`);
                
                if (conversationId) {
                    // User explicitly clicked a notification - load this conversation
                    // Verify user has access before loading
                    try {
                        console.log(`[Studio] 🔍 Checking access for conversation: ${conversationId}, userId: ${userId}`);
                        const accessCheck = await fetch(`http://localhost:8004/api/conversations/${conversationId}`, {
                            headers: { "X-User-Id": userId }
                        });
                        if (accessCheck.ok) {
                            console.log(`[Studio] ✅ Access granted, setting conversation: ${conversationId}`);
                            setCurrentSessionId(conversationId);
                            setIsInitialized(true);
                            console.log(`[Studio] ✅ Session initialized with conversationId: ${conversationId}`);
                            return;
                        } else {
                            const errorText = await accessCheck.text();
                            console.warn(`[Studio] ❌ Access denied for conversation ${conversationId}: ${accessCheck.status} - ${errorText}`);
                            // Fall through to create new session
                        }
                    } catch (err) {
                        console.error(`[Studio] ❌ Error checking conversation access:`, err);
                        // Fall through to create new session
                    }
                }

                // No conversationId in URL - load user's own sessions only
                // DO NOT automatically load shared conversations - user must click notification
                // DO NOT load conversations from WebSocket messages - only from URL params
                console.log("[Studio] No conversationId in URL - loading user's own sessions");
                const response = await listSessions(userId);

                if (response.sessions.length > 0) {
                    // Use the most recent session
                    const latestSession = response.sessions[0];
                    setCurrentSessionId(latestSession.session_id);
                } else {
                    // No existing sessions - create a new one
                    const newSessionId = generateSessionId();
                    setCurrentSessionId(newSessionId);
                    await createSession("New Notebook", newSessionId, userId);
                }
            } catch (error) {
                console.error("Failed to initialize session:", error);
                // Fallback: generate a local session ID
                const newSessionId = generateSessionId();
                setCurrentSessionId(newSessionId);
            }

            setIsInitialized(true);
        };

        initSession();
    }, [isLoaded, isSignedIn, user]);
    

    // Redirect if not signed in
    useEffect(() => {
        if (isLoaded && !isSignedIn) {
            router.push("/sign-in");
        }
    }, [isLoaded, isSignedIn, router]);

    // Show loading until we have a session ID
    if (!currentSessionId || !isInitialized) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="animate-pulse">Loading...</div>
            </div>
        );
    }

    return (
        <WebSocketProvider sessionId={currentSessionId} userId={user?.id || undefined}>
            <KnowledgePageContent
                currentSessionId={currentSessionId}
                onSessionChange={setCurrentSessionId}
            />
        </WebSocketProvider>
    );
}
