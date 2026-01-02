import { FC, useState } from "react";
import { CheckCircle2, XCircle, LinkIcon, Loader2 } from "lucide-react";
import { SelectedTool } from "../AgentBuilderExplorer";
import { useUser } from "@clerk/nextjs";
import Nango from "@nangohq/frontend";
import { useNangoConnections, getNangoProviderKey, NangoConnection } from "@/lib/hooks/use-nango-connections";
import { useQueryClient } from "@tanstack/react-query";

interface Subagent {
    id: string;
    name: string;
    description: string;
    system_prompt: string;
    tools: SelectedTool[];
}

interface OAuthConnectionsSectionProps {
    selectedTools: SelectedTool[];
    selectedSubagents: Subagent[];
    connectionMappings: Record<string, string>;
    onConnectionMappingsChange: (mappings: Record<string, string>) => void;
}

const OAuthConnectionsSection: FC<OAuthConnectionsSectionProps> = ({
    selectedTools,
    selectedSubagents,
    connectionMappings,
    onConnectionMappingsChange,
}) => {
    const { user } = useUser();
    const [connecting, setConnecting] = useState(false);
    const { data: connections = [], refetch: refetchConnections } = useNangoConnections();
    const queryClient = useQueryClient();

    // Group tools by MCP server and find which ones require OAuth
    const toolsByServer = new Map<string, SelectedTool[]>();
    selectedTools.forEach(tool => {
        if (tool.server && tool.server !== "system" && tool.requiresOAuth) {
            if (!toolsByServer.has(tool.server)) {
                toolsByServer.set(tool.server, []);
            }
            toolsByServer.get(tool.server)!.push(tool);
        }
    });
    
    // Also check subagents
    selectedSubagents.forEach(subagent => {
        subagent.tools.forEach(tool => {
            if (tool.server && tool.server !== "system" && tool.requiresOAuth) {
                if (!toolsByServer.has(tool.server)) {
                    toolsByServer.set(tool.server, []);
                }
                if (!toolsByServer.get(tool.server)!.find(t => t.toolName === tool.toolName)) {
                    toolsByServer.get(tool.server)!.push(tool);
                }
            }
        });
    });

    if (toolsByServer.size === 0) {
        return null;
    }

    const handleConnect = async (serverName: string, providerKey: string) => {
        if (!user?.id || !providerKey) {
            console.log(`[Connect] Missing user or providerKey: user=${!!user?.id}, providerKey=${providerKey}`);
            return;
        }
        console.log(`[Connect] Starting OAuth flow for ${serverName} with provider ${providerKey}`);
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
            
            // Refresh connections after successful OAuth
            await queryClient.invalidateQueries({ queryKey: ["nango", "connections", user.id] });
            const refreshedData = await refetchConnections();
            
            // Auto-select the newly connected connection
            if (refreshedData.data && refreshedData.data.length > 0) {
                const newConnection = refreshedData.data.find(
                    (c: NangoConnection) => c.provider === providerKey || c.provider_config_key === providerKey
                );
                if (newConnection) {
                    onConnectionMappingsChange({
                        ...connectionMappings,
                        [serverName]: newConnection.connectionId,
                    });
                }
            }
        } catch (err: any) {
            console.error("OAuth error:", err);
            if (err.message !== "User cancelled") {
                alert(err.message || "Failed to connect");
            }
        } finally {
            setConnecting(false);
        }
    };

    return (
        <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
                OAuth Connection Settings
            </label>
            <p className="text-xs text-gray-500 mb-3">
                Select which OAuth connection to use for each MCP service. Each agent can use a different connection for isolation.
            </p>
            <div className="space-y-3">
                {Array.from(toolsByServer.entries()).map(([serverName, tools]) => {
                    const providerKey = getNangoProviderKey(serverName);
                    if (!providerKey) return null;

                    // Find available connections for this provider
                    const availableConnections = connections.filter(
                        (c: NangoConnection) => 
                            c.provider === providerKey || 
                            c.provider_config_key === providerKey
                    );

                    // Get current selection or default to first connection
                    const currentConnectionId = connectionMappings[serverName] || availableConnections[0]?.connectionId || "";
                    const isConnected = availableConnections.length > 0;

                    return (
                        <div key={serverName} className="px-3 py-2 bg-blue-50 border border-blue-200 rounded-lg">
                            <div className="flex items-center justify-between mb-1">
                                <label className="block text-xs font-medium text-blue-900">
                                    {serverName.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, l => l.toUpperCase())}
                                    <span className="text-blue-600 ml-1">({tools.length} tool{tools.length > 1 ? "s" : ""})</span>
                                </label>
                                <div className="flex items-center gap-2">
                                    {isConnected ? (
                                        <>
                                            <CheckCircle2 size={14} className="text-green-600" />
                                            <span className="text-xs text-green-700">Connected</span>
                                        </>
                                    ) : (
                                        <>
                                            <XCircle size={14} className="text-gray-400" />
                                            <span className="text-xs text-gray-600">Not connected</span>
                                        </>
                                    )}
                                </div>
                            </div>
                            
                            {isConnected ? (
                                <select
                                    value={currentConnectionId}
                                    onChange={(e) => {
                                        onConnectionMappingsChange({
                                            ...connectionMappings,
                                            [serverName]: e.target.value,
                                        });
                                    }}
                                    className="w-full mt-1 px-2 py-1.5 text-sm border border-blue-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent bg-white"
                                >
                                    {availableConnections.map((conn: NangoConnection) => (
                                        <option key={conn.connectionId} value={conn.connectionId}>
                                            {conn.email || conn.connectionId} {conn.connectionId === currentConnectionId ? "(default)" : ""}
                                        </option>
                                    ))}
                                </select>
                            ) : (
                                <div className="mt-2">
                                    <button
                                        type="button"
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleConnect(serverName, providerKey);
                                        }}
                                        disabled={connecting}
                                        className="w-full px-4 py-2.5 text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 active:bg-indigo-800 rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-md hover:shadow-lg"
                                    >
                                        {connecting ? (
                                            <>
                                                <Loader2 size={16} className="animate-spin" />
                                                <span>Connecting...</span>
                                            </>
                                        ) : (
                                            <>
                                                <LinkIcon size={16} />
                                                <span>Connect {serverName.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, l => l.toUpperCase())}</span>
                                            </>
                                        )}
                                    </button>
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
};

export default OAuthConnectionsSection;

