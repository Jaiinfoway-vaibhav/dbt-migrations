import { FC, useState } from "react";
import { ArrowLeft, Wrench, PanelRightClose, CheckCircle2, XCircle, RotateCw, LinkIcon } from "lucide-react";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUser } from "@clerk/nextjs";
import Nango from "@nangohq/frontend";
import { useNangoConnections, getNangoProviderKey } from "@/lib/hooks/use-nango-connections";
import { useQueryClient } from "@tanstack/react-query";

interface ToolConfigurationViewProps {
    selectedTool: SelectedTool;
    onBack: () => void;
    onToggle: () => void;
}

const ToolConfigurationView: FC<ToolConfigurationViewProps> = ({ selectedTool, onBack, onToggle }) => {
    const { user } = useUser();
    const [connecting, setConnecting] = useState(false);
    const { data: connections = [], refetch: refetchConnections } = useNangoConnections();
    const queryClient = useQueryClient();
    
    // Check connection status dynamically
    const providerKey = selectedTool.oauthProvider || getNangoProviderKey(selectedTool.server);
    const availableConnections = providerKey ? connections.filter(
        (c) => c.provider === providerKey || c.provider_config_key === providerKey
    ) : [];
    const isConnected = availableConnections.length > 0;

    return (
        <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
            <div className="flex items-center justify-between p-4 border-b border-gray-100 shrink-0">
                <div className="flex items-center gap-3">
                    <button
                        onClick={onBack}
                        className="p-1.5 text-gray-500 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
                        title="Back to Agent Configuration"
                    >
                        <ArrowLeft size={18} />
                    </button>
                    <div className="flex items-center gap-2">
                        <Wrench size={18} className="text-indigo-600" />
                        <span className="font-semibold text-gray-700 truncate">Tool Configuration</span>
                    </div>
                </div>
                <button onClick={onToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                    <PanelRightClose size={18} />
                </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 min-h-0">
                <div className="space-y-6">
                    {/* Tool Name */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">Tool Name</label>
                        <div className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm text-gray-900">
                            {selectedTool.toolName}
                        </div>
                    </div>

                    {/* Description */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                        <div className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm text-gray-600 min-h-[60px]">
                            {selectedTool.description || "No description available"}
                        </div>
                    </div>

                    {/* System Prompt / Instructions */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">
                            Instructions
                            <span className="text-xs text-gray-400 ml-2">(Optional)</span>
                        </label>
                        <textarea
                            placeholder="Add custom instructions for how this tool should be used..."
                            className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none"
                            rows={4}
                        />
                    </div>

                    {/* Input Schema */}
                    {selectedTool.inputSchema && selectedTool.inputSchema.properties && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Parameters</label>
                            <div className="space-y-2">
                                {Object.entries(selectedTool.inputSchema.properties).map(([key, value]: [string, any]) => {
                                    const isRequired = selectedTool.inputSchema.required?.includes(key);
                                    return (
                                        <div key={key} className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg">
                                            <div className="flex items-center gap-2 mb-1">
                                                <span className="text-sm font-medium text-gray-900">{key}</span>
                                                {isRequired && (
                                                    <span className="text-xs text-red-600 bg-red-50 px-1.5 py-0.5 rounded">Required</span>
                                                )}
                                                <span className="text-xs text-gray-400 ml-auto">{value.type || "any"}</span>
                                            </div>
                                            {value.description && (
                                                <p className="text-xs text-gray-500">{value.description}</p>
                                            )}
                                        </div>
                                    );
                                })}
                            </div>
                        </div>
                    )}

                    {/* OAuth Connection Status */}
                    {selectedTool.requiresOAuth && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Authentication</label>
                            <div className="px-3 py-3 bg-gray-50 border border-gray-200 rounded-lg">
                                <div className="flex items-center justify-between">
                                    <div className="flex items-center gap-2">
                                        {isConnected ? (
                                            <>
                                                <CheckCircle2 size={16} className="text-green-600" />
                                                <span className="text-sm text-gray-700">Connected</span>
                                            </>
                                        ) : (
                                            <>
                                                <XCircle size={16} className="text-gray-400" />
                                                <span className="text-sm text-gray-700">Not connected</span>
                                            </>
                                        )}
                                    </div>
                                    {!isConnected && providerKey && (
                                        <button
                                            onClick={async () => {
                                                if (!user?.id || !providerKey) return;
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
                                                    
                                                    // Check if connection already exists
                                                    if (sessionData.existing_connection) {
                                                        console.log("Connection already exists for", providerKey);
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
                                                                    console.log("Reusing existing connection");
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
                                                    
                                                    // Refresh connections after successful OAuth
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
                                            }}
                                            disabled={connecting}
                                            className="px-3 py-1.5 text-xs font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1.5"
                                        >
                                            {connecting ? (
                                                <>
                                                    <RotateCw size={12} className="animate-spin" />
                                                    Connecting...
                                                </>
                                            ) : (
                                                <>
                                                    <LinkIcon size={12} />
                                                    Connect
                                                </>
                                            )}
                                        </button>
                                    )}
                                </div>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default ToolConfigurationView;

