"use client";

/**
 * MCP Connection Manager - Drag-and-drop interface for managing MCP connections
 * 
 * Features:
 * - View available MCP servers organized by tier
 * - Connect/disconnect from servers via OAuth
 * - Drag tools to agent builder
 * - Enable/disable specific tools per connection
 */

import React, { useState, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@clerk/nextjs";
import {
  DndContext,
  DragEndEvent,
  DragOverlay,
  DragStartEvent,
  closestCenter,
  useDraggable,
  useDroppable,
} from "@dnd-kit/core";
import {
  Mail,
  MessageSquare,
  Github,
  Video,
  Calendar,
  Database,
  CheckSquare,
  Cloud,
  Plus,
  Check,
  X,
  ExternalLink,
  Settings,
  ChevronDown,
  ChevronRight,
  Grip,
  Loader2,
  AlertCircle,
  Sparkles,
} from "lucide-react";
import { MCP_GATEWAY_URL } from "@/lib/config/api-urls";

// ==================== TYPES ====================

interface MCPServer {
  name: string;
  description: string;
  tools_count: number;
  requires_auth: boolean;
  oauth_provider?: string;
  is_demo: boolean;
  tier: number | "demo";
  is_connected: boolean;
  connection?: {
    id: string;
    status: string;
    enabled_tools?: string[];
  };
}

interface MCPTool {
  name: string;
  description: string;
  server: string;
}

interface AvailableServersResponse {
  tier1: MCPServer[];
  tier2: MCPServer[];
  demo: MCPServer[];
  total: number;
}

// ==================== API FUNCTIONS ====================

async function fetchAvailableServers(userId: string): Promise<AvailableServersResponse> {
  const response = await fetch(
    `${MCP_GATEWAY_URL}/api/mcp/available-servers?user_id=${userId}`
  );
  if (!response.ok) throw new Error("Failed to fetch servers");
  return response.json();
}

async function connectServer(userId: string, serverName: string, nangoConnectionId: string, providerKey: string) {
  const response = await fetch(`${MCP_GATEWAY_URL}/api/mcp/connections?user_id=${userId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      server_name: serverName,
      provider_key: providerKey,
      nango_connection_id: nangoConnectionId,
    }),
  });
  if (!response.ok) throw new Error("Failed to connect");
  return response.json();
}

async function disconnectServer(userId: string, serverName: string) {
  const response = await fetch(
    `${MCP_GATEWAY_URL}/api/mcp/connections/${serverName}?user_id=${userId}`,
    { method: "DELETE" }
  );
  if (!response.ok) throw new Error("Failed to disconnect");
  return response.json();
}

// ==================== ICON MAPPING ====================

const serverIcons: Record<string, React.ReactNode> = {
  "gmail-mcp": <Mail className="w-5 h-5" />,
  "zoho-mail-mcp": <Mail className="w-5 h-5" />,
  "slack-mcp": <MessageSquare className="w-5 h-5" />,
  "github-mcp": <Github className="w-5 h-5" />,
  "zoom-mcp": <Video className="w-5 h-5" />,
  "google-calendar-mcp": <Calendar className="w-5 h-5" />,
  "database-mcp": <Database className="w-5 h-5" />,
  "clickup-mcp": <CheckSquare className="w-5 h-5" />,
  "drive-mcp": <Cloud className="w-5 h-5" />,
};

// ==================== DRAGGABLE TOOL COMPONENT ====================

interface DraggableToolProps {
  tool: MCPTool;
  isDragging?: boolean;
}

function DraggableTool({ tool, isDragging }: DraggableToolProps) {
  const { attributes, listeners, setNodeRef, transform } = useDraggable({
    id: `tool-${tool.server}-${tool.name}`,
    data: { tool },
  });

  const style = transform
    ? {
        transform: `translate3d(${transform.x}px, ${transform.y}px, 0)`,
      }
    : undefined;

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...listeners}
      {...attributes}
      className={`
        flex items-center gap-2 px-3 py-2 bg-zinc-800/50 rounded-lg border border-zinc-700/50
        cursor-grab active:cursor-grabbing hover:border-emerald-500/50 transition-colors
        ${isDragging ? "opacity-50" : ""}
      `}
    >
      <Grip className="w-3 h-3 text-zinc-500" />
      <span className="text-sm text-zinc-300">{tool.name}</span>
    </div>
  );
}

// ==================== SERVER CARD COMPONENT ====================

interface ServerCardProps {
  server: MCPServer;
  onConnect: () => void;
  onDisconnect: () => void;
  isExpanded: boolean;
  onToggleExpand: () => void;
  tools?: MCPTool[];
}

function ServerCard({
  server,
  onConnect,
  onDisconnect,
  isExpanded,
  onToggleExpand,
  tools = [],
}: ServerCardProps) {
  const icon = serverIcons[server.name] || <Cloud className="w-5 h-5" />;
  
  return (
    <div className="bg-zinc-900/50 rounded-xl border border-zinc-800 overflow-hidden">
      {/* Header */}
      <div className="p-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className={`p-2 rounded-lg ${server.is_connected ? "bg-emerald-500/20 text-emerald-400" : "bg-zinc-800 text-zinc-400"}`}>
            {icon}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="font-medium text-white">{server.name.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, c => c.toUpperCase())}</h3>
              {server.is_demo && (
                <span className="px-1.5 py-0.5 text-[10px] bg-amber-500/20 text-amber-400 rounded">DEMO</span>
              )}
              {server.is_connected && (
                <Check className="w-4 h-4 text-emerald-400" />
              )}
            </div>
            <p className="text-xs text-zinc-500">{server.tools_count} tools</p>
          </div>
        </div>
        
        <div className="flex items-center gap-2">
          {server.requires_auth && !server.is_demo && (
            server.is_connected ? (
              <button
                onClick={onDisconnect}
                className="px-3 py-1.5 text-xs bg-red-500/20 text-red-400 rounded-lg hover:bg-red-500/30 transition-colors"
              >
                Disconnect
              </button>
            ) : (
              <button
                onClick={onConnect}
                className="px-3 py-1.5 text-xs bg-emerald-500/20 text-emerald-400 rounded-lg hover:bg-emerald-500/30 transition-colors flex items-center gap-1"
              >
                <Plus className="w-3 h-3" />
                Connect
              </button>
            )
          )}
          
          <button
            onClick={onToggleExpand}
            className="p-1.5 text-zinc-500 hover:text-white transition-colors"
          >
            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          </button>
        </div>
      </div>
      
      {/* Expanded Tools Section */}
      {isExpanded && (
        <div className="px-4 pb-4 border-t border-zinc-800/50 pt-3">
          <p className="text-xs text-zinc-500 mb-2">Drag tools to add to your agent:</p>
          <div className="flex flex-wrap gap-2">
            {tools.length > 0 ? (
              tools.map((tool) => (
                <DraggableTool key={`${tool.server}-${tool.name}`} tool={tool} />
              ))
            ) : (
              <p className="text-xs text-zinc-600 italic">
                {server.is_connected ? "Loading tools..." : "Connect to see available tools"}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ==================== DROP ZONE COMPONENT ====================

interface DropZoneProps {
  id: string;
  selectedTools: MCPTool[];
  onRemoveTool: (tool: MCPTool) => void;
}

function DropZone({ id, selectedTools, onRemoveTool }: DropZoneProps) {
  const { isOver, setNodeRef } = useDroppable({ id });
  
  return (
    <div
      ref={setNodeRef}
      className={`
        min-h-[120px] p-4 rounded-xl border-2 border-dashed transition-colors
        ${isOver ? "border-emerald-500 bg-emerald-500/10" : "border-zinc-700 bg-zinc-900/30"}
      `}
    >
      <div className="flex items-center gap-2 mb-3">
        <Sparkles className="w-4 h-4 text-emerald-400" />
        <span className="text-sm font-medium text-white">Agent Tools</span>
        <span className="text-xs text-zinc-500">({selectedTools.length})</span>
      </div>
      
      {selectedTools.length === 0 ? (
        <p className="text-sm text-zinc-500 text-center py-4">
          Drag tools here to add them to your agent
        </p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {selectedTools.map((tool) => (
            <div
              key={`${tool.server}-${tool.name}`}
              className="flex items-center gap-2 px-3 py-2 bg-emerald-500/20 text-emerald-300 rounded-lg text-sm"
            >
              <span>{tool.name}</span>
              <button
                onClick={() => onRemoveTool(tool)}
                className="hover:text-red-400 transition-colors"
              >
                <X className="w-3 h-3" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ==================== MAIN COMPONENT ====================

interface MCPConnectionManagerProps {
  onToolsChange?: (tools: MCPTool[]) => void;
  selectedTools?: MCPTool[];
}

export default function MCPConnectionManager({
  onToolsChange,
  selectedTools: externalSelectedTools,
}: MCPConnectionManagerProps) {
  const { userId } = useAuth();
  const queryClient = useQueryClient();
  
  const [expandedServers, setExpandedServers] = useState<Set<string>>(new Set());
  const [selectedTools, setSelectedTools] = useState<MCPTool[]>(externalSelectedTools || []);
  const [activeId, setActiveId] = useState<string | null>(null);
  
  // Fetch available servers
  const { data: servers, isLoading, error } = useQuery({
    queryKey: ["mcp", "available-servers", userId],
    queryFn: () => fetchAvailableServers(userId || ""),
    enabled: !!userId,
    staleTime: 30000,
  });
  
  // Connect mutation
  const connectMutation = useMutation({
    mutationFn: ({ serverName, nangoConnectionId, providerKey }: { serverName: string; nangoConnectionId: string; providerKey: string }) =>
      connectServer(userId || "", serverName, nangoConnectionId, providerKey),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "available-servers"] });
    },
  });
  
  // Disconnect mutation
  const disconnectMutation = useMutation({
    mutationFn: (serverName: string) => disconnectServer(userId || "", serverName),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "available-servers"] });
    },
  });
  
  // Toggle server expansion
  const toggleExpand = useCallback((serverName: string) => {
    setExpandedServers((prev) => {
      const next = new Set(prev);
      if (next.has(serverName)) {
        next.delete(serverName);
      } else {
        next.add(serverName);
      }
      return next;
    });
  }, []);
  
  // Handle OAuth connection (opens Nango popup)
  const handleConnect = useCallback((server: MCPServer) => {
    if (!server.oauth_provider) return;
    
    // Open Nango OAuth popup
    const nangoPublicKey = process.env.NEXT_PUBLIC_NANGO_PUBLIC_KEY;
    const callbackUrl = `${window.location.origin}/api/nango/callback`;
    
    const popup = window.open(
      `https://api.nango.dev/oauth/connect/${server.oauth_provider}?public_key=${nangoPublicKey}&user_id=${userId}&callback_url=${callbackUrl}`,
      "nango-oauth",
      "width=600,height=700"
    );
    
    // Listen for OAuth completion
    const handleMessage = (event: MessageEvent) => {
      if (event.data?.type === "nango-oauth-success") {
        connectMutation.mutate({
          serverName: server.name,
          nangoConnectionId: event.data.connectionId,
          providerKey: server.oauth_provider || "",
        });
        window.removeEventListener("message", handleMessage);
      }
    };
    
    window.addEventListener("message", handleMessage);
  }, [userId, connectMutation]);
  
  // Handle disconnect
  const handleDisconnect = useCallback((serverName: string) => {
    if (confirm(`Disconnect from ${serverName}?`)) {
      disconnectMutation.mutate(serverName);
    }
  }, [disconnectMutation]);
  
  // Drag and drop handlers
  const handleDragStart = (event: DragStartEvent) => {
    setActiveId(event.active.id as string);
  };
  
  const handleDragEnd = (event: DragEndEvent) => {
    setActiveId(null);
    
    if (event.over?.id === "agent-tools-drop-zone") {
      const tool = event.active.data.current?.tool as MCPTool;
      if (tool && !selectedTools.some((t) => t.name === tool.name && t.server === tool.server)) {
        const newTools = [...selectedTools, tool];
        setSelectedTools(newTools);
        onToolsChange?.(newTools);
      }
    }
  };
  
  const handleRemoveTool = (tool: MCPTool) => {
    const newTools = selectedTools.filter(
      (t) => !(t.name === tool.name && t.server === tool.server)
    );
    setSelectedTools(newTools);
    onToolsChange?.(newTools);
  };
  
  // Render server section
  const renderServerSection = (title: string, serverList: MCPServer[], tier: string) => {
    if (!serverList || serverList.length === 0) return null;
    
    return (
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-zinc-400 uppercase tracking-wider flex items-center gap-2">
          {tier === "tier1" && <span className="w-2 h-2 bg-emerald-500 rounded-full" />}
          {tier === "tier2" && <span className="w-2 h-2 bg-blue-500 rounded-full" />}
          {tier === "demo" && <span className="w-2 h-2 bg-amber-500 rounded-full" />}
          {title}
        </h2>
        <div className="space-y-2">
          {serverList.map((server) => (
            <ServerCard
              key={server.name}
              server={server}
              onConnect={() => handleConnect(server)}
              onDisconnect={() => handleDisconnect(server.name)}
              isExpanded={expandedServers.has(server.name)}
              onToggleExpand={() => toggleExpand(server.name)}
              tools={[]} // TODO: Fetch tools from server
            />
          ))}
        </div>
      </div>
    );
  };
  
  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-6 h-6 animate-spin text-zinc-400" />
      </div>
    );
  }
  
  if (error) {
    return (
      <div className="flex items-center justify-center p-8 text-red-400">
        <AlertCircle className="w-5 h-5 mr-2" />
        Failed to load MCP servers
      </div>
    );
  }
  
  return (
    <DndContext
      collisionDetection={closestCenter}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
    >
      <div className="space-y-6">
        {/* Drop Zone for Agent Tools */}
        <DropZone
          id="agent-tools-drop-zone"
          selectedTools={selectedTools}
          onRemoveTool={handleRemoveTool}
        />
        
        {/* Available Servers */}
        <div className="space-y-6">
          {renderServerSection("Production Integrations", servers?.tier1 || [], "tier1")}
          {renderServerSection("Additional Integrations", servers?.tier2 || [], "tier2")}
          {renderServerSection("Demo Integrations", servers?.demo || [], "demo")}
        </div>
        
        {/* Drag Overlay */}
        <DragOverlay>
          {activeId ? (
            <div className="px-3 py-2 bg-emerald-500/30 text-emerald-300 rounded-lg text-sm border border-emerald-500">
              Dragging tool...
            </div>
          ) : null}
        </DragOverlay>
      </div>
    </DndContext>
  );
}

