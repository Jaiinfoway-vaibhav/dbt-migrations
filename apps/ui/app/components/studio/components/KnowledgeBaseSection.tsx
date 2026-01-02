import { FC, useState, useRef } from "react";
import { Upload, Wrench, CheckCircle2, XCircle, LinkIcon, Loader2, FileText, Trash2, X } from "lucide-react";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUser } from "@clerk/nextjs";
import Nango from "@nangohq/frontend";
import { useNangoConnections, getNangoProviderKey, NangoConnection } from "@/lib/hooks/use-nango-connections";
import { useAgentDocuments, useUploadAgentDocument, useDeleteAgentDocument } from "@/lib/hooks/use-agent-documents";
import { useQueryClient } from "@tanstack/react-query";
import MCPServerBrowser from "../MCPServerBrowser";

interface KnowledgeBaseSectionProps {
    createdAgentId: string | null;
    selectedKnowledgeSourceTools: SelectedTool[];
    onSelectedKnowledgeSourceToolsChange: (tools: SelectedTool[]) => void;
    pendingFiles: File[];
    onPendingFilesChange: (files: File[]) => void;
}

const KnowledgeBaseSection: FC<KnowledgeBaseSectionProps> = ({
    createdAgentId,
    selectedKnowledgeSourceTools,
    onSelectedKnowledgeSourceToolsChange,
    pendingFiles,
    onPendingFilesChange,
}) => {
    const { user } = useUser();
    const [knowledgeBaseSource, setKnowledgeBaseSource] = useState<"upload" | "mcp" | null>(null);
    const [showKnowledgeSourceModal, setShowKnowledgeSourceModal] = useState(false);
    const [dragActive, setDragActive] = useState(false);
    const [connecting, setConnecting] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);
    
    const { data: connections = [], refetch: refetchConnections } = useNangoConnections();
    const queryClient = useQueryClient();
    const { data: agentDocuments = [], isLoading: isLoadingDocuments } = useAgentDocuments(createdAgentId);
    const uploadMutation = useUploadAgentDocument();
    const deleteMutation = useDeleteAgentDocument();

    const handleConnect = async (serverName: string, providerKey: string) => {
        if (!user?.id || !providerKey) {
            console.log(`[Knowledge Source Connect] Missing user or providerKey: user=${!!user?.id}, providerKey=${providerKey}`);
            return;
        }
        console.log(`[Knowledge Source Connect] Starting OAuth flow for ${serverName} with provider ${providerKey}`);
        setConnecting(true);
        try {
            const sessionResponse = await fetch("/api/nango/session", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ 
                    userId: user.id,
                    provider: providerKey 
                }),
            });
            
            const sessionData = await sessionResponse.json();
            
            if (sessionData.existing_connection) {
                await queryClient.invalidateQueries({ queryKey: ["nango", "connections", user.id] });
                await refetchConnections();
                return;
            }
            
            if (!sessionResponse.ok) {
                if (sessionData.code === "resource_capped") {
                    const connectionsResponse = await fetch(`/api/nango/connections?userId=${user.id}`);
                    if (connectionsResponse.ok) {
                        const connectionsData = await connectionsResponse.json();
                        const existingConnection = connectionsData.connections?.find(
                            (c: any) => c.provider === providerKey || c.provider_config_key === providerKey
                        );
                        
                        if (existingConnection) {
                            await queryClient.invalidateQueries({ queryKey: ["nango", "connections", user.id] });
                            await refetchConnections();
                            return;
                        }
                    }
                    throw new Error(sessionData.message || "Connection limit reached. Please disconnect an existing connection first.");
                }
                throw new Error(sessionData.error || "Failed to create session");
            }
            
            const { token } = sessionData;
            if (!token) throw new Error("No session token received");
            
            const nango = new Nango({ connectSessionToken: token });
            await nango.auth(providerKey);
            
            await queryClient.invalidateQueries({ queryKey: ["nango", "connections", user.id] });
            await refetchConnections();
        } catch (err: any) {
            console.error("OAuth error:", err);
            if (err.message !== "User cancelled") {
                alert(err.message || "Failed to connect");
            }
        } finally {
            setConnecting(false);
        }
    };

    // Group tools by server
    const toolsByServer = new Map<string, SelectedTool[]>();
    selectedKnowledgeSourceTools.forEach(tool => {
        if (!toolsByServer.has(tool.server)) {
            toolsByServer.set(tool.server, []);
        }
        toolsByServer.get(tool.server)!.push(tool);
    });

    return (
        <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
                Knowledge Base
            </label>
            <p className="text-xs text-gray-500 mb-3">
                Choose how to provide knowledge for this agent. The agent will only access knowledge from the source you configure here.
            </p>

            {/* Knowledge Base Source Selection */}
            <div className="mb-4 space-y-2">
                <button
                    type="button"
                    onClick={() => setKnowledgeBaseSource("upload")}
                    className={`w-full px-4 py-3 text-left border-2 rounded-lg transition-all ${
                        knowledgeBaseSource === "upload"
                            ? "border-indigo-500 bg-indigo-50"
                            : "border-gray-200 bg-white hover:border-indigo-300 hover:bg-gray-50"
                    }`}
                >
                    <div className="flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${
                            knowledgeBaseSource === "upload"
                                ? "bg-indigo-100"
                                : "bg-gray-100"
                        }`}>
                            <Upload size={18} className={knowledgeBaseSource === "upload" ? "text-indigo-600" : "text-gray-600"} />
                        </div>
                        <div className="flex-1">
                            <p className="text-sm font-medium text-gray-900">
                                Upload Documents
                            </p>
                            <p className="text-xs text-gray-500 mt-0.5">
                                Upload files (PDF, DOCX, TXT, etc.) to build the knowledge base
                            </p>
                        </div>
                        {knowledgeBaseSource === "upload" && (
                            <CheckCircle2 size={18} className="text-indigo-600 shrink-0" />
                        )}
                    </div>
                </button>

                <button
                    type="button"
                    onClick={() => setKnowledgeBaseSource("mcp")}
                    className={`w-full px-4 py-3 text-left border-2 rounded-lg transition-all ${
                        knowledgeBaseSource === "mcp"
                            ? "border-indigo-500 bg-indigo-50"
                            : "border-gray-200 bg-white hover:border-indigo-300 hover:bg-gray-50"
                    }`}
                >
                    <div className="flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${
                            knowledgeBaseSource === "mcp"
                                ? "bg-indigo-100"
                                : "bg-gray-100"
                        }`}>
                            <Wrench size={18} className={knowledgeBaseSource === "mcp" ? "text-indigo-600" : "text-gray-600"} />
                        </div>
                        <div className="flex-1">
                            <p className="text-sm font-medium text-gray-900">
                                Select MCP Knowledge Source
                            </p>
                            <p className="text-xs text-gray-500 mt-0.5">
                                Connect databases, filesystems, or vector stores as knowledge sources
                            </p>
                        </div>
                        {knowledgeBaseSource === "mcp" && (
                            <CheckCircle2 size={18} className="text-indigo-600 shrink-0" />
                        )}
                    </div>
                </button>
            </div>

            {/* Upload Documents Option */}
            {knowledgeBaseSource === "upload" && (
                <div className="mb-4">
                    <div
                        onClick={() => fileInputRef.current?.click()}
                        onDragEnter={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                            setDragActive(true);
                        }}
                        onDragLeave={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                            setDragActive(false);
                        }}
                        onDragOver={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                        }}
                        onDrop={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                            setDragActive(false);
                            if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                                const file = e.dataTransfer.files[0];
                                if (createdAgentId) {
                                    uploadMutation.mutate({ file, agentId: createdAgentId });
                                } else {
                                    // Store file for later upload
                                    onPendingFilesChange([...pendingFiles, file]);
                                }
                            }
                        }}
                        className={`border-2 border-dashed rounded-lg p-4 flex flex-col items-center justify-center gap-2 cursor-pointer transition-all ${
                            dragActive
                                ? "border-indigo-500 bg-indigo-50"
                                : "border-gray-200 bg-gray-50 hover:bg-gray-100 hover:border-indigo-300"
                        }`}
                    >
                        <input
                            ref={fileInputRef}
                            type="file"
                            accept="*/*"
                            onChange={(e) => {
                                if (e.target.files && e.target.files.length > 0) {
                                    const file = e.target.files[0];
                                    if (createdAgentId) {
                                        uploadMutation.mutate({ file, agentId: createdAgentId });
                                    } else {
                                        // Store file for later upload
                                        onPendingFilesChange([...pendingFiles, file]);
                                    }
                                    e.target.value = "";
                                }
                            }}
                            className="hidden"
                        />
                        <Upload size={20} className={`${dragActive ? "text-indigo-600" : "text-gray-400"}`} />
                        <div className="text-center">
                            <p className="text-xs font-medium text-gray-700">
                                {dragActive ? "Drop file to upload" : "Click or drag to upload"}
                            </p>
                            <p className="text-xs text-gray-500 mt-0.5">
                                Any file type supported
                            </p>
                        </div>
                    </div>
                </div>
            )}

            {/* Pending Files List (before agent creation) */}
            {!createdAgentId && pendingFiles.length > 0 && (
                <div className="mb-4 space-y-2">
                    <p className="text-xs font-medium text-gray-600">
                        Files to Upload ({pendingFiles.length})
                    </p>
                    {pendingFiles.map((file, index) => (
                        <div
                            key={index}
                            className="flex items-center justify-between px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg"
                        >
                            <div className="flex items-center gap-2 flex-1 min-w-0">
                                <FileText size={14} className="text-gray-400 shrink-0" />
                                <p className="text-xs font-medium text-gray-900 truncate">
                                    {file.name}
                                </p>
                            </div>
                            <button
                                onClick={() => {
                                    onPendingFilesChange(pendingFiles.filter((_, i) => i !== index));
                                }}
                                className="p-1.5 text-red-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors"
                                title="Remove file"
                            >
                                <X size={14} />
                            </button>
                        </div>
                    ))}
                </div>
            )}

            {/* MCP Knowledge Source Option */}
            {knowledgeBaseSource === "mcp" && (
                        <div className="mb-4 space-y-3">
                            <button
                                type="button"
                                onClick={() => setShowKnowledgeSourceModal(true)}
                                className="w-full px-4 py-3 border-2 border-dashed border-indigo-300 rounded-lg bg-indigo-50 hover:bg-indigo-100 hover:border-indigo-400 transition-all flex items-center justify-center gap-2"
                            >
                                <Wrench size={18} className="text-indigo-600" />
                                <span className="text-sm font-medium text-indigo-700">
                                    Select Knowledge Sources
                                </span>
                            </button>

                            {/* Selected Knowledge Sources */}
                            {selectedKnowledgeSourceTools.length > 0 && (
                                <div className="space-y-3">
                                    <p className="text-xs font-medium text-gray-600">
                                        Selected Knowledge Sources ({selectedKnowledgeSourceTools.length})
                                    </p>
                                    {Array.from(toolsByServer.entries()).map(([serverName, tools]) => {
                                        const providerKey = getNangoProviderKey(serverName);
                                        const requiresOAuth = tools.some(t => t.requiresOAuth);
                                        
                                        const availableConnections = providerKey ? connections.filter(
                                            (c: NangoConnection) => 
                                                c.provider === providerKey || 
                                                c.provider_config_key === providerKey
                                        ) : [];
                                        
                                        const isConnected = availableConnections.length > 0;

                                        return (
                                            <div key={serverName} className="px-3 py-2 bg-white border border-gray-200 rounded-lg">
                                                <div className="flex items-center justify-between mb-2">
                                                    <div className="flex items-center gap-2">
                                                        <CheckCircle2 size={14} className="text-green-600 shrink-0" />
                                                        <p className="text-xs font-medium text-gray-900">
                                                            {serverName.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())}
                                                        </p>
                                                        <span className="text-xs text-gray-500">
                                                            ({tools.length} tool{tools.length > 1 ? "s" : ""})
                                                        </span>
                                                    </div>
                                                    {requiresOAuth && (
                                                        <div className="flex items-center gap-2">
                                                            {isConnected ? (
                                                                <>
                                                                    <CheckCircle2 size={14} className="text-green-600" />
                                                                    <span className="text-xs text-green-700">Connected</span>
                                                                </>
                                                            ) : (
                                                                <>
                                                                    <XCircle size={14} className="text-orange-500" />
                                                                    <span className="text-xs text-orange-600">Not connected</span>
                                                                </>
                                                            )}
                                                        </div>
                                                    )}
                                                </div>

                                                {/* Tools list */}
                                                <div className="space-y-1 mb-2">
                                                    {tools.map((tool) => (
                                                        <div key={tool.toolName} className="text-[10px] text-gray-500 pl-5">
                                                            • {tool.toolName}
                                                        </div>
                                                    ))}
                                                </div>

                                                {/* OAuth Connect Button */}
                                                {requiresOAuth && !isConnected && (
                                                    <button
                                                        type="button"
                                                        onClick={() => handleConnect(serverName, providerKey!)}
                                                        disabled={connecting}
                                                        className="w-full px-3 py-1.5 text-xs font-medium text-white bg-indigo-600 hover:bg-indigo-700 active:bg-indigo-800 rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                                                    >
                                                        {connecting ? (
                                                            <>
                                                                <Loader2 size={12} className="animate-spin" />
                                                                <span>Connecting...</span>
                                                            </>
                                                        ) : (
                                                            <>
                                                                <LinkIcon size={12} />
                                                                <span>Connect {serverName.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())}</span>
                                                            </>
                                                        )}
                                                    </button>
                                                )}

                                                {/* Remove button */}
                                                <button
                                                    type="button"
                                                    onClick={() => {
                                                        onSelectedKnowledgeSourceToolsChange(
                                                            selectedKnowledgeSourceTools.filter(
                                                                (t) => t.server !== serverName
                                                            )
                                                        );
                                                    }}
                                                    className="mt-2 w-full px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 rounded-lg transition-colors flex items-center justify-center gap-1"
                                                >
                                                    <X size={12} />
                                                    <span>Remove</span>
                                                </button>
                                            </div>
                                        );
                                    })}
                                </div>
                            )}

                            {selectedKnowledgeSourceTools.length === 0 && (
                                <p className="text-xs text-gray-500 text-center py-2">
                                    No knowledge sources selected yet. Click above to browse and select.
                                </p>
                            )}
                        </div>
                    )}

            {/* Upload Progress */}
            {uploadMutation.isPending && (
                <div className="mt-3 px-3 py-2 bg-blue-50 border border-blue-200 rounded-lg flex items-center gap-2">
                    <Loader2 size={14} className="animate-spin text-blue-600" />
                    <span className="text-xs text-blue-800">Uploading document...</span>
                </div>
            )}

            {/* Upload Error */}
            {uploadMutation.isError && (
                <div className="mt-3 px-3 py-2 bg-red-50 border border-red-200 rounded-lg">
                    <p className="text-xs text-red-800">
                        Upload failed: {uploadMutation.error instanceof Error ? uploadMutation.error.message : "Unknown error"}
                    </p>
                </div>
            )}

            {/* Upload Success */}
            {uploadMutation.isSuccess && (
                <div className="mt-3 px-3 py-2 bg-green-50 border border-green-200 rounded-lg">
                    <p className="text-xs text-green-800">
                        Document uploaded! {uploadMutation.data.chunks_created} chunks indexed.
                    </p>
                </div>
            )}

            {/* Documents List (only show after agent creation) */}
            {createdAgentId && (
                <>
                    {isLoadingDocuments ? (
                        <div className="mt-4 flex items-center justify-center py-4">
                            <Loader2 size={16} className="animate-spin text-gray-400" />
                        </div>
                    ) : agentDocuments.length > 0 ? (
                        <div className="mt-4 space-y-2">
                            <p className="text-xs font-medium text-gray-600 mb-2">
                                Uploaded Documents ({agentDocuments.length})
                            </p>
                            {agentDocuments.map((doc) => (
                                <div
                                    key={doc.document_id}
                                    className="flex items-center justify-between px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg"
                                >
                                    <div className="flex items-center gap-2 flex-1 min-w-0">
                                        <FileText size={14} className="text-gray-400 shrink-0" />
                                        <div className="flex-1 min-w-0">
                                            <p className="text-xs font-medium text-gray-900 truncate">
                                                {doc.filename}
                                            </p>
                                            <p className="text-xs text-gray-500">
                                                {doc.chunks_count} chunks • {doc.status}
                                            </p>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => {
                                            if (confirm(`Delete ${doc.filename}?`)) {
                                                deleteMutation.mutate({
                                                    documentId: doc.document_id,
                                                    agentId: createdAgentId,
                                                });
                                            }
                                        }}
                                        disabled={deleteMutation.isPending}
                                        className="p-1.5 text-red-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
                                        title="Delete document"
                                    >
                                        {deleteMutation.isPending ? (
                                            <Loader2 size={14} className="animate-spin" />
                                        ) : (
                                            <Trash2 size={14} />
                                        )}
                                    </button>
                                </div>
                            ))}
                        </div>
                    ) : (
                        <div className="mt-4 px-3 py-4 bg-gray-50 border border-gray-200 rounded-lg text-center">
                            <p className="text-xs text-gray-500">No documents uploaded yet</p>
                        </div>
                    )}
                </>
            )}

            {/* MCP Knowledge Source Selection Modal */}
            {showKnowledgeSourceModal && (
                <MCPServerBrowser
                    isOpen={showKnowledgeSourceModal}
                    onClose={() => setShowKnowledgeSourceModal(false)}
                    selectedTools={selectedKnowledgeSourceTools}
                    onToolsChange={(tools) => {
                        onSelectedKnowledgeSourceToolsChange(tools);
                    }}
                />
            )}
        </div>
    );
};

export default KnowledgeBaseSection;

