"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAppSelector } from "@/lib/store/hooks";
import { selectUser, selectUserId, selectIsSignedIn, selectIsLoaded } from "@/lib/store/selectors";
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
import { MeetingsModal } from "@/components/chat/MeetingsModal";
import { useLiveRecording } from "@/lib/useLiveRecording";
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
import { useUploadAgentDocument } from "@/lib/hooks/use-agent-documents";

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
    // Use Redux for user state - ensures each user has their own isolated UI
    const user = useAppSelector(selectUser);
    const userId = useAppSelector(selectUserId);
    const isSignedIn = useAppSelector(selectIsSignedIn);
    const isLoaded = useAppSelector(selectIsLoaded);
    const router = useRouter();
    const queryClient = useQueryClient();
    const { data: mcpServers = [] } = useMCPServers();
    const { data: nangoConnections = [] } = useNangoConnections();

    // Mobile responsive state
    const [isMobile, setIsMobile] = useState(false);
    const [isTablet, setIsTablet] = useState(false);
    const [showMobileSidebar, setShowMobileSidebar] = useState(false);
    const [showMobileStudio, setShowMobileStudio] = useState(false);
    
    // Initialize widths based on screen size
    const getInitialWidths = () => {
        if (typeof window === 'undefined') return { sidebar: 320, studio: 384 };
        const width = window.innerWidth;
        const tablet = width >= 768 && width < 1024;
        return tablet ? { sidebar: 240, studio: 290 } : { sidebar: 320, studio: 384 };
    };
    
    // Panel state
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const [isStudioCollapsed, setIsStudioCollapsed] = useState(false);
    const [sidebarWidth, setSidebarWidth] = useState(() => getInitialWidths().sidebar);
    const [studioWidth, setStudioWidth] = useState(() => getInitialWidths().studio);
    const [sidebarMode, setSidebarMode] = useState<"sources" | "create-agent" | "agents" | "conversations">("sources");
    
    // Detect screen size on mount and resize
    useEffect(() => {
        const checkScreenSize = () => {
            const width = window.innerWidth;
            const mobile = width < 768; // md breakpoint
            const tablet = width >= 768 && width < 1024; // lg breakpoint
            setIsMobile(mobile);
            setIsTablet(tablet);
            
            // Adjust default widths for tablet sizes
            if (tablet && !isResizingRef.current) {
                // For tablet, use smaller default widths to ensure chat panel has space
                // At 878px: 878 - 32 (padding) - 16 (gaps) = 830px available
                // Target: sidebar 240px, chat 300px, studio 290px = 830px
                if (sidebarMode === "sources") {
                    if (sidebarWidth > 300) {
                        setSidebarWidth(240);
                    }
                }
                if (studioWidth > 320) {
                    setStudioWidth(290);
                }
            } else if (!tablet && !mobile && !isResizingRef.current) {
                // Reset to defaults on desktop
                if (sidebarMode === "sources" && sidebarWidth < 280) {
                    setSidebarWidth(320);
                }
                if (studioWidth < 320) {
                    setStudioWidth(384);
                }
            }
        };
        
        checkScreenSize();
        window.addEventListener('resize', checkScreenSize);
        return () => window.removeEventListener('resize', checkScreenSize);
    }, [sidebarMode, sidebarWidth, studioWidth]);
    
    // Close mobile panels when switching modes
    useEffect(() => {
        if (isMobile) {
            setShowMobileSidebar(false);
            setShowMobileStudio(false);
        }
    }, [sidebarMode, isMobile]);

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
    const [showMeetingsModal, setShowMeetingsModal] = useState(false);
    
    // Meeting recording state - managed at page level so it persists when modal closes
    const [liveTranscript, setLiveTranscript] = useState("");
    const meetingRecordingHook = useLiveRecording({
        chunkDuration: 10,
        userId: userId,
        onTranscriptUpdate: (transcript) => {
            setLiveTranscript(transcript);
        },
        onSessionStart: (sessionId) => {
            console.log("[Studio] Meeting recording started:", sessionId);
        },
        onSessionStop: async () => {
            console.log("[Studio] Meeting recording stopped");
            setLiveTranscript("");
        },
        onError: (error) => {
            console.error("[Studio] Meeting recording error:", error);
        },
    });

    // Customization Modal
    const [showCustomization, setShowCustomization] = useState(false);
    const [customizationType, setCustomizationType] = useState('');
    const [pendingGeneration, setPendingGeneration] = useState<string | undefined>(undefined);
    const [audioConfig, setAudioConfig] = useState<any>(null);
    const [videoConfig, setVideoConfig] = useState<any>(null);

    // Session State (NotebookLM-style persistence)
    const [persistenceEnabled, setPersistenceEnabled] = useState(false);

    // Use session ID from props (managed by outer component)
    const setCurrentSessionId = onSessionChange;

    // Conversation messages state (for shared conversations)
    const [conversationMessages, setConversationMessages] = useState<any[]>([]);
    const [isLoadingConversation, setIsLoadingConversation] = useState(false);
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

    // Agent  selection state for Studio panel
    const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
    
    // Agent document upload hook
    const uploadAgentDocumentMutation = useUploadAgentDocument();

    // Reset role when switching to a normal session (not UUID)
    // DO NOT clear messages here - let loadSession handle loading messages from DB
    useEffect(() => {
        if (!currentSessionId) return;
        
        const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(currentSessionId);
        if (!isUUID) {
            // Normal session - reset role only (messages will be loaded by loadSession)
            console.log(`[Session Reset] Normal session detected, resetting role`);
            setUserConversationRole(null);
            // DO NOT clear messages here - loadSession will load them from the database
        }
    }, [currentSessionId]);

    // Load session messages (works for both session-* and UUID session IDs)
    useEffect(() => {
        const loadSession = async () => {
            if (!currentSessionId || !userId) {
                console.log(`[loadSession] Skipping: currentSessionId=${currentSessionId}, userId=${userId}`);
                // Clear messages if no session ID
                if (!currentSessionId) {
                    setConversationMessages([]);
                }
                return;
            }
            
            // Load from sessions API (works for both session-* and UUID session IDs)
            console.log(`[loadSession] 🔄 Loading session: ${currentSessionId} for user: ${userId}`);
            setIsLoadingConversation(true);
            // Clear previous messages while loading
            setConversationMessages([]);
            try {
                // Use include_messages=true to ensure messages are loaded for all session types
                const res = await fetch(`http://localhost:8004/api/sessions/${currentSessionId}?include_messages=true`, {
                    headers: { "X-User-Id": userId }
                });
                
                console.log(`[loadSession] API response status: ${res.status}`);
                
                if (res.ok) {
                    const data = await res.json();
                    console.log(`[loadSession] ✅ Loaded session:`, {
                        id: data.id,
                        session_id: data.session_id,
                        title: data.title,
                        messageCount: data.messages?.length || 0,
                        messages: data.messages?.map((m: { id: string; role: string; content: string }) => ({ id: m.id, role: m.role, content: m.content.substring(0, 50) }))
                    });
                    
                    // Convert messages to the format expected by ChatPanel
                    const formattedMessages = (data.messages || []).map((msg: any) => {
                        const metadata = msg.metadata || {};
                        // Extract feedback from metadata.feedback and put it at the top level for MessageList
                        const feedback = metadata.feedback || {};
                        return {
                            id: msg.id || msg.message_id,
                        role: msg.role,
                        content: msg.content,
                        timestamp: new Date(msg.created_at),
                        sources: [],
                            metadata: metadata,
                            feedback: feedback  // Extract feedback from metadata
                        };
                    });
                    
                    console.log(`[loadSession] 📝 Formatted ${formattedMessages.length} messages:`, formattedMessages.map((m: { id: string; role: string; content: string }) => ({ id: m.id, role: m.role, content: m.content.substring(0, 30) })));
                    setConversationMessages(formattedMessages);
                    
                    // Set title if available
                    if (data.title) {
                        setNotebookTitle(data.title);
                    }
                    
                    // Check user's role in this session
                    // Owner and editor can collaborate, viewer is read-only
                    const checkRole = async () => {
                        try {
                            const roleRes = await fetch(`http://localhost:8004/api/sessions/${currentSessionId}/collaborators`, {
                                headers: { "X-User-Id": userId }
                            });
                            if (roleRes.ok) {
                                // If user is owner, they can edit
                                if (data.user_id === userId) {
                                    console.log(`[loadSession] User is owner`);
                                    setUserConversationRole("owner");
                                } else {
                                    // Check collaborator role
                                    const collaborators = await roleRes.json();
                                    const userCollab = collaborators.find((c: any) => c.user_id === userId);
                                    if (userCollab) {
                                        const role = userCollab.role === "collaborate" ? "editor" : "viewer";
                                        console.log(`[loadSession] User is ${role}`);
                                        setUserConversationRole(role);
                                    } else {
                                        console.log(`[loadSession] User is viewer (default)`);
                                        setUserConversationRole("viewer"); // Default to viewer for shared sessions
                                    }
                                }
                            }
                        } catch (err) {
                            console.error("[loadSession] Error checking role:", err);
                            // Don't set to viewer on error - let it remain null or previous value
                            // Only set viewer if explicitly determined from API
                        }
                    };
                    await checkRole();
                } else {
                    const errorText = await res.text();
                    console.error(`[loadSession] ❌ Failed to load session: ${res.status} - ${errorText}`);
                }
            } catch (err) {
                console.error("[loadSession] ❌ Error loading session:", err);
            } finally {
                setIsLoadingConversation(false);
                console.log(`[loadSession] ✅ Finished loading session`);
            }
        };
        
        loadSession();
    }, [currentSessionId, userId]);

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
        // If in agents mode and an agent is selected, upload to agent instead of session
        // If no agent is selected in agents mode, upload to session (default behavior)
        if (sidebarMode === "agents" && selectedAgentId) {
            console.log('[page.tsx] Uploading to agent:', selectedAgentId);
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

                    // Upload to agent's knowledge base
                    const result = await uploadAgentDocumentMutation.mutateAsync({
                        file,
                        agentId: selectedAgentId,
                    });

                    if (result.success) {
                        setUploadProgress((prev) =>
                            prev.map((p) =>
                                p.filename === file.name
                                    ? { ...p, progress: 100, status: "done" as const, chunks: result.chunks_created }
                                    : p
                            )
                        );
                        // Note: Documents will be refetched automatically via useAgentDocuments hook
                        console.log('[page.tsx] Document uploaded to agent:', result.document_id);
                    }
                } catch (error: any) {
                    console.error("Upload error:", error);
                    setUploadProgress((prev) =>
                        prev.map((p) =>
                            p.filename === file.name
                                ? { ...p, status: "error" as const, error: error.message || "Upload failed" }
                                : p
                        )
                    );
                }
            });

            await Promise.all(uploadPromises);
            return;
        }

        // Original session-based upload (for sources mode)
        // Ensure we have a session ID
        let sessionId = currentSessionId;
        if (!sessionId) {
            sessionId = generateSessionId();
            setCurrentSessionId(sessionId);
            try {
                await createSession("New Notebook", sessionId, userId);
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
                await createSession("New Notebook", sessionId, userId || "");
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

    // Agent selection handlers
    const handleAgentSelect = (agentId: string) => {
        setSelectedAgentId(agentId || null);
        console.log("Agent selected for chat:", agentId);
    };

    const handleAgentEdit = (agentId: string) => {
        // Switch to create-agent mode to edit the agent
        // The Sidebar component will handle loading agent data
        setSidebarMode("create-agent");
        console.log("Editing agent:", agentId);
    };

    const handleAgentDelete = (agentId: string) => {
        // Clear selection if deleted agent was selected
        if (selectedAgentId === agentId) {
            setSelectedAgentId(null);
        }
        console.log("Agent deleted:", agentId);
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
            // Adjust default based on screen size
            const containerWidth = containerRef.current?.clientWidth || 1200;
            const isTabletSize = containerWidth >= 768 && containerWidth < 1024;
            const defaultWidth = isTabletSize ? 240 : 320;
            const maxWidth = isTabletSize ? 300 : 450;
            
            if (savedSourcesWidthRef.current !== null && 
                savedSourcesWidthRef.current >= 200 && 
                savedSourcesWidthRef.current <= maxWidth) {
                setSidebarWidth(savedSourcesWidthRef.current);
            } else {
                // No saved width or invalid, use default based on screen size
                setSidebarWidth(defaultWidth);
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
                // Adjust constraints based on screen size
                const containerWidth = containerRef.current?.clientWidth || 1200;
                const isTabletSize = containerWidth >= 768 && containerWidth < 1024;
                const minWidth = isTabletSize ? 200 : 200;
                const maxWidth = isTabletSize ? 300 : 450; // Smaller max on tablet to leave room for chat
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
                // Adjust constraints based on screen size
                const isTabletSize = containerRect.width >= 768 && containerRect.width < 1024;
                const newWidth = containerRect.right - mouseMoveEvent.clientX;
                const minWidth = isTabletSize ? 250 : 250;
                const maxWidth = isTabletSize ? 320 : 500; // Smaller max on tablet to leave room for chat
                if (newWidth >= minWidth && newWidth <= maxWidth) {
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
        console.log('[page.tsx] handleItemClickFromStudio called with label:', label);
        
        if (label === 'Mind Map') {
            // For Mind Map, open directly (no customization needed)
            console.log('[page.tsx] Opening Architecture modal');
            setShowArchitecture(true);
            return;
        }
        if (label === 'Reports') {
            handleGenerateContent({}, label);
            return;
        }
        console.log('[page.tsx] Opening customization modal for:', label);
        setCustomizationType(label);
        setShowCustomization(true);
    };

    const handleGenerateContent = (config: any, label?: string) => {
        const generationLabel = label || customizationType;
        console.log('[page.tsx] Generating with config:', config, 'for:', generationLabel);
        setPendingGeneration(generationLabel);
        setShowCustomization(false);
        
        // Store config for Audio/Video and open their views
        if (generationLabel === 'Audio Overview') {
            // Convert config format from customization modal to AudioView format
            const formatMap: Record<string, string> = {
                'Deep Dive': 'deep_dive',
                'Brief': 'brief',
                'Critique': 'critique',
                'Debate': 'debate',
            };
            const languageMap: Record<string, string> = {
                'English': 'en-US',
                'Spanish': 'es-ES',
                'French': 'fr-FR',
            };
            const audioConfigFormatted = {
                format: formatMap[config.format] || config.format?.toLowerCase().replace(' ', '_') || 'deep_dive',
                language: languageMap[config.language] || config.language || 'en-US',
                length: config.length?.toLowerCase() || 'default',
                custom_topic: config.topic || undefined,
            };
            setAudioConfig(audioConfigFormatted);
            setTimeout(() => {
                console.log('[page.tsx] Opening Audio view with config:', audioConfigFormatted);
                setShowAudio(true);
            }, 300);
        } else if (generationLabel === 'Video Overview') {
            // Convert config format from customization modal to VideoView format
            const detailMap: Record<string, string> = {
                'Concise': 'concise',
                'Standard': 'standard',
                'Detailed': 'detailed',
            };
            const videoConfigFormatted = {
                orientation: config.orientation?.toLowerCase() || 'landscape',
                detail_level: detailMap[config.detail] || config.detail?.toLowerCase() || 'standard',
                custom_focus: config.topic || undefined,
            };
            setVideoConfig(videoConfigFormatted);
            setTimeout(() => {
                console.log('[page.tsx] Opening Video view with config:', videoConfigFormatted);
                setShowVideo(true);
            }, 300);
        }
        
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
                onMeetings={() => setShowMeetingsModal(true)}
                currentUserId={userId}
                recordingState={{
                    isRecording: meetingRecordingHook.isRecording,
                    duration: meetingRecordingHook.duration,
                    sessionId: meetingRecordingHook.sessionId,
                    stopRecording: meetingRecordingHook.stopRecording,
                    formatDuration: meetingRecordingHook.formatDuration,
                }}
                onMobileSidebarToggle={() => setShowMobileSidebar(!showMobileSidebar)}
                onMobileStudioToggle={() => setShowMobileStudio(!showMobileStudio)}
                showMobileSidebar={showMobileSidebar}
                showMobileStudio={showMobileStudio}
                onConversationSelect={async (conversationId) => {
                    console.log(`[Studio] Conversation selected from notification: ${conversationId}`);
                    // Verify access before switching
                    if (userId) {
                        try {
                            console.log(`[Studio] 🔍 Verifying access for conversation: ${conversationId}, userId: ${userId}`);
                            const accessCheck = await fetch(`http://localhost:8004/api/sessions/${conversationId}`, {
                                headers: { "X-User-Id": userId }
                            });
                            
                            console.log(`[Studio] Access check response status: ${accessCheck.status}`);
                            
                            if (accessCheck.ok) {
                                const conversationData = await accessCheck.json();
                                console.log(`[Studio] ✅ Access verified, conversation data:`, {
                                    id: conversationData.id,
                                    title: conversationData.title,
                                    messageCount: conversationData.messages?.length || 0
                                });
                                
                                // Clear previous conversation messages and state
                                setConversationMessages([]);
                                setUserConversationRole(null);
                                setIsLoadingConversation(true);
                                
                                // Set the new conversation ID - this will trigger loadConversation useEffect
                                console.log(`[Studio] Setting currentSessionId to: ${conversationId}`);
                                setCurrentSessionId(conversationId);
                                
                                // Call onSessionChange to ensure WebSocket connects
                                console.log(`[Studio] Calling onSessionChange with: ${conversationId}`);
                                onSessionChange(conversationId);
                                
                                // Update URL without reload to reflect the conversation
                                router.push(`/studio?conversationId=${conversationId}`, { scroll: false });
                                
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

            <main className="flex-1 flex flex-col md:flex-row overflow-hidden p-2 md:p-4 gap-2 relative">
                {/* Mobile overlay for sidebar */}
                {isMobile && showMobileSidebar && (
                    <div 
                        className="fixed inset-0 bg-black/50 z-40 md:hidden"
                        onClick={() => setShowMobileSidebar(false)}
                    />
                )}

                {/* Left Section - Sidebar + Chat (when visible) */}
                <div className={`flex-1 flex flex-col md:flex-row overflow-hidden min-w-0 ${isMobile && showMobileSidebar ? 'pointer-events-none' : ''}`}>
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
                                            setShowMobileSidebar(false);
                                        } else {
                                            setIsSidebarCollapsed(!isSidebarCollapsed);
                                        }
                                    }}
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
                                    userId={userId || "user-123"}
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
                                                userId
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

                                            // Convert suggested sub-agents to SelectedSubagent format
                                            const suggestedSubagentsList: Array<{
                                                id: string;
                                                name: string;
                                                description: string;
                                                system_prompt: string;
                                                tools: SelectedTool[];
                                            }> = (response.suggested_subagents || []).map((subagent, index) => {
                                                // Convert sub-agent tools to SelectedTool format
                                                const subagentTools: SelectedTool[] = subagent.tools.map(tool => {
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
                                            setSuggestedAgentConfig({
                                                agent_name: response.agent_name,
                                                agent_description: response.agent_description,
                                                system_prompt: response.system_prompt,
                                            });
                                            
                                            // Update suggested tools
                                            setSuggestedTools(suggestedToolsList);
                                            // Also add to selected tools (only if no sub-agents, or if main agent has tools)
                                            // If sub-agents exist, we might want to keep main tools separate
                                            if (suggestedToolsList.length > 0) {
                                                setSelectedTools(suggestedToolsList);
                                            }
                                            
                                            // Update suggested sub-agents
                                            if (suggestedSubagentsList.length > 0) {
                                                setSelectedSubagents(suggestedSubagentsList);
                                            }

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
                                    onSessionSelect={async (sessionId) => {
                                        console.log(`[Studio] Session selected from sidebar: ${sessionId}`);
                                        if (userId) {
                                            try {
                                                const accessCheck = await fetch(`http://localhost:8004/api/sessions/${sessionId}`, {
                                                    headers: { "X-User-Id": userId }
                                                });
                                                if (accessCheck.ok) {
                                                    setConversationMessages([]);
                                                    setUserConversationRole(null);
                                                    setIsLoadingConversation(true);
                                                    setCurrentSessionId(sessionId);
                                                    onSessionChange(sessionId);
                                                    router.push(`/studio?sessionId=${sessionId}`, { scroll: false });
                                                } else {
                                                    alert("You don't have access to this session.");
                                                }
                                            } catch (err) {
                                                console.error(`[Studio] Error loading session:`, err);
                                                alert("Failed to load session. Please try again.");
                                            }
                                        }
                                    }}
                                />
                            </div>
                        </motion.div>
                    ) : (
                        // In sources mode, use fixed width
                        <motion.div
                            animate={{
                                width: isMobile 
                                    ? (showMobileSidebar ? "100%" : "0") 
                                    : (isSidebarCollapsed ? 48 : Math.min(sidebarWidth, isTablet ? 300 : 450)),
                            }}
                            transition={{
                                duration: 0.3,
                                ease: [0.4, 0, 0.2, 1], // Custom easing for smooth animation
                            }}
                            className={`shrink-0 flex items-stretch ${isMobile ? (showMobileSidebar ? 'fixed inset-y-0 left-0 z-50 w-full md:relative md:z-auto pointer-events-auto' : 'hidden') : ''}`}
                            style={{ maxWidth: isTablet && !isSidebarCollapsed ? '300px' : 'none' }}
                        >
                            <div className="flex-1 flex overflow-hidden">
                                <Sidebar
                                    isCollapsed={isMobile ? false : isSidebarCollapsed}
                                    onToggle={() => {
                                        if (isMobile) {
                                            setShowMobileSidebar(false);
                                        } else {
                                            setIsSidebarCollapsed(!isSidebarCollapsed);
                                        }
                                    }}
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
                                    userId={userId || "user-123"}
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
                                                userId || "user-123"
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

                                            // Convert suggested sub-agents to SelectedSubagent format
                                            const suggestedSubagentsList: Array<{
                                                id: string;
                                                name: string;
                                                description: string;
                                                system_prompt: string;
                                                tools: SelectedTool[];
                                            }> = (response.suggested_subagents || []).map((subagent, index) => {
                                                // Convert sub-agent tools to SelectedTool format
                                                const subagentTools: SelectedTool[] = subagent.tools.map(tool => {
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

                                            setSuggestedTools(suggestedToolsList);
                                            if (suggestedToolsList.length > 0) {
                                                setSelectedTools(suggestedToolsList);
                                            }
                                            
                                            // Update suggested sub-agents
                                            if (suggestedSubagentsList.length > 0) {
                                                setSelectedSubagents(suggestedSubagentsList);
                                            }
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
                    {!isSidebarCollapsed && sidebarMode === "sources" && !isMobile && (
                        <div className="hidden md:flex items-center justify-center shrink-0 w-4">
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
                                className={`flex flex-col min-w-0 ${isMobile && showMobileSidebar ? 'hidden' : ''}`}
                                style={{ 
                                    minWidth: isTablet ? '280px' : '300px',
                                    flex: '1 1 0%',
                                    maxWidth: isTablet ? 'none' : 'none'
                                }}
                            >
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
                                            onUploadClick={() => setShowUploadModal(true)}
                                            onShareClick={() => setShowShareModal(true)}
                                            isUploading={isUploading}
                                            stats={stats}
                                            sessionId={currentSessionId || undefined}
                                            selectedAgentId={selectedAgentId || undefined}
                                            messages={
                                            // ALWAYS use conversationMessages (loaded from database) for ALL session types
                                            // Merge with WebSocket messages for real-time updates
                                            (() => {
                                                const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(currentSessionId || "");
                                                const wsMessages = wsContext?.messages || [];
                                                console.log(`[ChatPanel messages] currentSessionId=${currentSessionId}, isUUID=${isUUID}, conversationMessages.length=${conversationMessages.length}, wsMessages.length=${wsMessages.length}, isLoadingConversation=${isLoadingConversation}`);
                                                
                                                // Use Map-based deduplication to ensure DB messages (source of truth) take precedence
                                                // This prevents message jumping when messages exist in both DB and WebSocket
                                                const messageMap = new Map<string, typeof conversationMessages[0]>();
                                                
                                                // First, add all database messages (source of truth - these have correct timestamps from DB)
                                                conversationMessages.forEach((msg) => {
                                                    messageMap.set(msg.id, msg);
                                                });
                                                
                                                console.log(`[ChatPanel messages] Starting with ${conversationMessages.length} conversation messages from database`);
                                                
                                                // Then, add WebSocket messages that don't exist in database (real-time updates)
                                                // Only add if message doesn't already exist in map (DB messages take precedence)
                                                wsMessages.forEach((wsMsg) => {
                                                    // Only add if message ID doesn't exist in map
                                                    // Database messages are the source of truth, so don't overwrite them
                                                    if (!messageMap.has(wsMsg.id)) {
                                                        messageMap.set(wsMsg.id, {
                                                            id: wsMsg.id,
                                                            role: wsMsg.role,
                                                            content: wsMsg.content,
                                                            timestamp: wsMsg.timestamp,
                                                            sources: Array.isArray(wsMsg.metadata?.sources) ? wsMsg.metadata.sources : [],
                                                            metadata: {
                                                                ...wsMsg.metadata,
                                                                // Preserve user_id to identify who sent the message
                                                                userId: wsMsg.metadata?.user_id || wsMsg.metadata?.userId,
                                                            }
                                                        });
                                                        console.log(`[ChatPanel messages] Added WebSocket message from ${wsMsg.role}: ${wsMsg.content.substring(0, 50)}...`);
                                                    }
                                                });
                                                
                                                // Convert map to array
                                                const merged = Array.from(messageMap.values());
                                                
                                                // Sort by timestamp to maintain chronological order
                                                // Use stable multi-key sorting to prevent message jumping when users chat simultaneously
                                                merged.sort((a, b) => {
                                                    // Primary: Timestamp (chronological order)
                                                    const timeDiff = a.timestamp.getTime() - b.timestamp.getTime();
                                                    
                                                    // If timestamps differ significantly (>1ms), use timestamp
                                                    if (Math.abs(timeDiff) > 1) {
                                                        return timeDiff;
                                                    }
                                                    
                                                    // Secondary: Role (user before assistant) for logical conversation flow
                                                    if (a.role === "user" && b.role === "assistant") return -1;
                                                    if (a.role === "assistant" && b.role === "user") return 1;
                                                    
                                                    // Tertiary: Message ID (lexicographic) for stable ordering when timestamps/roles are identical
                                                    // This ensures consistent ordering when multiple users send messages simultaneously
                                                    if (a.id && b.id) {
                                                        return a.id.localeCompare(b.id);
                                                    }
                                                    
                                                    // Fallback to timestamp if IDs are missing
                                                    return timeDiff;
                                                });
                                                console.log(`[ChatPanel messages] ✅ Returning ${merged.length} merged messages (${conversationMessages.length} from DB + ${merged.length - conversationMessages.length} from WebSocket)`);
                                                // ALWAYS return the merged array (even if empty) - this ensures messages from database are displayed
                                                return merged;
                                            })()
                                        }
                                            readOnly={(() => {
                                                const readOnlyValue = userConversationRole === "viewer";
                                                console.log(`[ChatPanel readOnly] userConversationRole=${userConversationRole}, readOnly=${readOnlyValue}`);
                                                return readOnlyValue;
                                            })()}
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
                        onClick={() => setShowMobileStudio(false)}
                    />
                )}

                {/* Studio Section - Fixed on the right, doesn't move during animation */}
                <div
                    style={{ 
                        width: isMobile 
                            ? (showMobileStudio ? "100%" : "0") 
                            : (isStudioCollapsed ? "48px" : `${Math.min(studioWidth, isTablet ? 320 : 500)}px`),
                        maxWidth: isTablet && !isStudioCollapsed ? '320px' : 'none'
                    }}
                    className={`shrink-0 flex items-stretch transition-all duration-75 ${isMobile ? (showMobileStudio ? 'fixed inset-y-0 right-0 z-50 w-full md:relative md:z-auto pointer-events-auto' : 'hidden') : ''}`}
                >
                    <div className="flex-1 flex overflow-hidden">
                        <StudioPanel
                            isCollapsed={isMobile ? false : isStudioCollapsed}
                            onToggle={() => {
                                if (isMobile) {
                                    setShowMobileStudio(false);
                                } else {
                                    setIsStudioCollapsed(!isStudioCollapsed);
                                }
                            }}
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
                            selectedAgentId={selectedAgentId}
                            onAgentSelect={handleAgentSelect}
                            onAgentEdit={handleAgentEdit}
                            onAgentDelete={handleAgentDelete}
                            sessionDocumentsCount={documents.length}
                            agentFeaturesOnItemClick={handleItemClickFromStudio}
                            agentFeaturesOnNoteClick={(viewName: string) => {
                                if (viewName === 'Architecture') setShowArchitecture(true);
                                if (viewName === 'Flashcards') setShowFlashcards(true);
                                if (viewName === 'Report') setShowReport(true);
                                if (viewName === 'Quiz') setShowQuiz(true);
                                if (viewName === 'Audio') setShowAudio(true);
                                if (viewName === 'Video') setShowVideo(true);
                                if (viewName === 'Infographic') setShowInfographic(true);
                                if (viewName === 'Slide Deck') setShowSlideDeck(true);
                            }}
                            agentFeaturesPendingGeneration={pendingGeneration}
                        />
                    </div>
                </div>
            </main>

            {/* Modals */}
            {showArchitecture && (
                <ArchitectureView
                    onClose={() => setShowArchitecture(false)}
                    agentId={sidebarMode === "agents" ? selectedAgentId || undefined : undefined}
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
                <div className="fixed inset-0 z-[300] bg-white animate-in zoom-in-95 duration-300 overflow-y-auto">
                    <div className="absolute top-4 right-4 md:top-6 md:right-6 z-[310]">
                        <button onClick={() => setShowFlashcards(false)} className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors touch-manipulation">
                            <Icons.Minimize2 size={20} className="md:w-6 md:h-6" />
                        </button>
                    </div>
                    <div className="p-4 md:p-6">
                        <FlashcardsView isModal={true} />
                    </div>
                </div>
            )}

            {showReport && (
                <div className="fixed inset-0 z-[300] bg-white animate-in zoom-in-95 duration-300 overflow-y-auto">
                    <div className="absolute top-4 right-4 md:top-6 md:right-6 z-[310]">
                        <button onClick={() => setShowReport(false)} className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors touch-manipulation">
                            <Icons.Minimize2 size={20} className="md:w-6 md:h-6" />
                        </button>
                    </div>
                    <div className="p-4 md:p-6">
                        <ReportView isModal={true} />
                    </div>
                </div>
            )}

            {showQuiz && (
                <div className="fixed inset-0 z-[300] bg-white animate-in zoom-in-95 duration-300 overflow-y-auto">
                    <div className="absolute top-4 right-4 md:top-6 md:right-6 z-[310]">
                        <button onClick={() => setShowQuiz(false)} className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors touch-manipulation">
                            <Icons.Minimize2 size={20} className="md:w-6 md:h-6" />
                        </button>
                    </div>
                    <div className="p-4 md:p-6">
                        <QuizView isModal={true} />
                    </div>
                </div>
            )}

            {showAudio && (
                <AudioView 
                    onClose={() => {
                        setShowAudio(false);
                        setAudioConfig(null);
                    }}
                    agentId={sidebarMode === "agents" && selectedAgentId ? selectedAgentId : undefined}
                    config={audioConfig}
                />
            )}

            {showVideo && (
                <VideoView 
                    onClose={() => {
                        setShowVideo(false);
                        setVideoConfig(null);
                    }}
                    agentId={sidebarMode === "agents" && selectedAgentId ? selectedAgentId : undefined}
                    config={videoConfig}
                />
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
                    sessionId={currentSessionId || wsContext.sessionId || undefined}
                    currentUserId={userId}
                />
            )}

            {showMeetingsModal && (
                <MeetingsModal
                    isOpen={showMeetingsModal}
                    onClose={() => setShowMeetingsModal(false)}
                    currentUserId={userId}
                    currentSessionId={currentSessionId}
                    recordingState={meetingRecordingHook}
                    onSessionUpdate={async () => {
                        // Trigger a reload of the current session to show the new message and documents
                        if (currentSessionId) {
                            console.log("[Studio] Session updated, reloading messages and documents");
                            // Reload session messages
                            try {
                                const res = await fetch(`http://localhost:8004/api/sessions/${currentSessionId}?include_messages=true`, {
                                    headers: { "X-User-Id": userId || "" }
                                });
                                if (res.ok) {
                                    const data = await res.json();
                                    const formattedMessages = (data.messages || []).map((msg: any) => {
                                        const metadata = msg.metadata || {};
                                        const feedback = metadata.feedback || {};
                                        return {
                                            id: msg.id || msg.message_id,
                                            role: msg.role,
                                            content: msg.content,
                                            timestamp: new Date(msg.created_at),
                                            sources: [],
                                            metadata: metadata,
                                            feedback: feedback
                                        };
                                    });
                                    setConversationMessages(formattedMessages);
                                }
                            } catch (error) {
                                console.error("[Studio] Failed to reload session:", error);
                            }
                            // Reload documents
                            try {
                                const docs = await fetchDocuments(currentSessionId);
                                setDocuments(docs.map(doc => ({
                                    id: doc.document_id,
                                    filename: doc.filename,
                                    chunks: doc.chunks_count || 0,
                                    uploadedAt: new Date(doc.created_at || Date.now()),
                                    status: doc.status as "processing" | "ready" | "error",
                                })));
                            } catch (error) {
                                console.error("[Studio] Failed to reload documents:", error);
                            }
                        }
                    }}
                />
            )}

            {/* Daily Briefing Sidebar - COMMENTED OUT - Now available in main dashboard */}
            {/* <AnimatePresence>
                {showDailyBriefing && (
                    <DailyBriefing
                        isOpen={showDailyBriefing}
                        onClose={() => setShowDailyBriefing(false)}
                        userId={userId}
                        onStartConversation={(prompt) => {
                            // Close the briefing
                            setShowDailyBriefing(false);
                            // Send the message through WebSocket
                            if (wsContext.isConnected && currentSessionId) {
                                wsContext.sendMessage(prompt, currentSessionId);
                            }
                        }}
                    />
                )}
            </AnimatePresence> */}
        </div>
    );
}

// Main component that wraps everything with WebSocketProvider
export default function KnowledgePage() {
    const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
    const [isInitialized, setIsInitialized] = useState(false);
    // Use Redux for user state - ensures each user has their own isolated UI
    const user = useAppSelector(selectUser);
    const userId = useAppSelector(selectUserId);
    const isSignedIn = useAppSelector(selectIsSignedIn);
    const isLoaded = useAppSelector(selectIsLoaded);
    const router = useRouter();

    // Watch for URL changes (e.g., when clicking notifications)
    // Use a polling approach to detect URL changes since Next.js router doesn't trigger events
    useEffect(() => {
        if (!isLoaded || !isSignedIn || !userId) return;
        
        let lastSessionId: string | null = null;
        
        const checkUrlParams = () => {
            const urlParams = new URLSearchParams(window.location.search);
            // Support both sessionId (new) and conversationId (backward compatibility)
            const sessionId = urlParams.get('sessionId') || urlParams.get('conversationId');
            
            // Only update if sessionId changed and is different from current
            if (sessionId && sessionId !== lastSessionId && sessionId !== currentSessionId) {
                lastSessionId = sessionId;
                console.log(`[Studio] 🔄 URL sessionId detected: ${sessionId}, currentSessionId: ${currentSessionId}`);
                const loadFromUrl = async () => {
                    try {
                        console.log(`[Studio] 🔍 Checking access for session from URL: ${sessionId}, userId: ${userId}`);
                        const accessCheck = await fetch(`http://localhost:8004/api/sessions/${sessionId}`, {
                            headers: { "X-User-Id": userId }
                        });
                        if (accessCheck.ok) {
                            const sessionData = await accessCheck.json();
                            console.log(`[Studio] ✅ Access granted, loading session from URL: ${sessionId}`, {
                                id: sessionData.id,
                                session_id: sessionData.session_id,
                                title: sessionData.title,
                                messageCount: sessionData.messages?.length || 0
                            });
                            // Set the session ID - inner component will handle loading messages
                            setCurrentSessionId(sessionId);
                        } else {
                            const errorText = await accessCheck.text();
                            console.warn(`[Studio] ❌ Access denied for session ${sessionId}: ${accessCheck.status} - ${errorText}`);
                        }
                    } catch (err) {
                        console.error(`[Studio] ❌ Error checking session access:`, err);
                    }
                };
                loadFromUrl();
            } else if (!sessionId && lastSessionId) {
                // SessionId was removed from URL - reset
                lastSessionId = null;
                console.log(`[Studio] SessionId removed from URL, resetting session`);
            }
        };
        
        // Check immediately
        checkUrlParams();
        
        // Poll for URL changes every 300ms (only when on /studio page)
        const interval = setInterval(() => {
            if (window.location.pathname === '/studio') {
                checkUrlParams();
            }
        }, 300);
        
        // Also listen for popstate (back/forward) and pushstate (programmatic navigation)
        window.addEventListener('popstate', checkUrlParams);
        
        // Override pushState to detect programmatic navigation
        const originalPushState = history.pushState;
        history.pushState = function(...args) {
            originalPushState.apply(history, args);
            setTimeout(checkUrlParams, 100);
        };
        
        return () => {
            clearInterval(interval);
            window.removeEventListener('popstate', checkUrlParams);
            history.pushState = originalPushState;
        };
    }, [isLoaded, isSignedIn, user, currentSessionId]);

    // Initialize session from database or generate new one
    useEffect(() => {
        const initSession = async () => {
            if (!isLoaded || !isSignedIn || !userId || isInitialized) return;

            try {
                // Check if sessionId is in URL params (from notification click or share link)
                const urlParams = new URLSearchParams(window.location.search);
                // Support both sessionId (new) and conversationId (backward compatibility)
                const sessionId = urlParams.get('sessionId') || urlParams.get('conversationId');
                
                console.log(`[Studio] Initializing session. URL sessionId: ${sessionId}`);
                
                if (sessionId) {
                    // User clicked a notification or share link - load this session
                    try {
                        console.log(`[Studio] 🔍 Checking access for session: ${sessionId}, userId: ${userId}`);
                        const accessCheck = await fetch(`http://localhost:8004/api/sessions/${sessionId}`, {
                            headers: { "X-User-Id": userId }
                        });
                        if (accessCheck.ok) {
                            console.log(`[Studio] ✅ Access granted, loading session: ${sessionId}`);
                            setCurrentSessionId(sessionId);
                            setIsInitialized(true);
                            return;
                        } else {
                            const errorText = await accessCheck.text();
                            console.warn(`[Studio] ❌ Access denied: ${accessCheck.status} - ${errorText}`);
                            alert(`You don't have access to this session.`);
                            // Fall through to create new session
                        }
                    } catch (err) {
                        console.error(`[Studio] ❌ Error checking access:`, err);
                        alert(`Failed to load session. Please try again.`);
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
        <WebSocketProvider sessionId={currentSessionId} userId={userId || undefined}>
            <KnowledgePageContent
                currentSessionId={currentSessionId}
                onSessionChange={setCurrentSessionId}
            />
        </WebSocketProvider>
    );
}
