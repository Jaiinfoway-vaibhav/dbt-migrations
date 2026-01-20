"use client";

import { useState, useMemo } from "react";
import {
  X,
  Search,
  CheckCircle2,
  Circle,
  Loader2,
  ExternalLink,
  Wrench,
  MessageSquare,
  Briefcase,
  Code,
  Database,
  Brain,
  FolderOpen,
  LayoutGrid,
} from "lucide-react";
import { useMCPServers, useMCPServerTools } from "@/lib/hooks/use-mcp";
import { useMCPConnectionsStatus, getNangoProviderKey } from "@/lib/hooks/use-nango-connections";
import { MCPServer, MCPTool } from "@/lib/api/mcp-gateway";
import { SelectedTool } from "./AgentBuilderExplorer";

interface SelectedSubagent {
  id: string;
  name: string;
  description: string;
  system_prompt: string;
  tools: SelectedTool[];
}

interface MCPServerBrowserProps {
  isOpen: boolean;
  onClose: () => void;
  selectedTools: SelectedTool[];
  selectedSubagents?: SelectedSubagent[];
  onToolsChange: (tools: SelectedTool[]) => void;
}

type CategoryId = "all" | "communication" | "productivity" | "code" | "database" | "ml" | "storage";

interface Category {
  id: CategoryId;
  label: string;
  icon: React.ReactNode;
}

const CATEGORIES: Category[] = [
  { id: "all", label: "All", icon: <LayoutGrid className="w-4 h-4" /> },
  { id: "communication", label: "Communication", icon: <MessageSquare className="w-4 h-4" /> },
  { id: "productivity", label: "Productivity", icon: <Briefcase className="w-4 h-4" /> },
  { id: "code", label: "Development", icon: <Code className="w-4 h-4" /> },
  { id: "database", label: "Databases", icon: <Database className="w-4 h-4" /> },
  { id: "ml", label: "AI & ML", icon: <Brain className="w-4 h-4" /> },
  { id: "storage", label: "Storage", icon: <FolderOpen className="w-4 h-4" /> },
];

export default function MCPServerBrowser({
  isOpen,
  onClose,
  selectedTools,
  selectedSubagents = [],
  onToolsChange,
}: MCPServerBrowserProps) {
  const [activeCategory, setActiveCategory] = useState<CategoryId>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedServers, setExpandedServers] = useState<Set<string>>(new Set());
  const [selectedServer, setSelectedServer] = useState<string | null>(null);

  const { data: servers = [], isLoading: serversLoading } = useMCPServers();
  const { data: tools = [], isLoading: toolsLoading } = useMCPServerTools(selectedServer);

  // Get connection status for all servers
  const serverNames = useMemo(() => servers.map((s) => s.name), [servers]);
  const connectionsStatus = useMCPConnectionsStatus(serverNames);

  // Filter servers by category and search
  const filteredServers = useMemo(() => {
    let filtered = servers;

    // Filter by category
    if (activeCategory !== "all") {
      filtered = filtered.filter((server) => {
        const category = server.metadata?.category;
        return category === activeCategory;
      });
    }

    // Filter by search query
    if (searchQuery) {
      const lowerQuery = searchQuery.toLowerCase();
      filtered = filtered.filter(
        (server) =>
          server.name.toLowerCase().includes(lowerQuery) ||
          server.description?.toLowerCase().includes(lowerQuery)
      );
    }

    return filtered;
  }, [servers, activeCategory, searchQuery]);

  const toggleServer = (serverName: string) => {
    setExpandedServers((prev) => {
      const next = new Set(prev);
      if (next.has(serverName)) {
        next.delete(serverName);
        setSelectedServer(null);
      } else {
        next.add(serverName);
        setSelectedServer(serverName);
      }
      return next;
    });
  };

  // Check if a tool is selected (either in selectedTools or in any subagent)
  const isToolSelected = (toolName: string, serverName: string): boolean => {
    // Ensure selectedTools is always an array
    const currentSelectedTools = Array.isArray(selectedTools) ? selectedTools : [];
    
    // Check in selectedTools
    const inSelectedTools = currentSelectedTools.some(
      (st) => st.server === serverName && st.toolName === toolName
    );
    
    // Check in selectedSubagents
    const currentSubagents = Array.isArray(selectedSubagents) ? selectedSubagents : [];
    const inSubagents = currentSubagents.some((subagent) =>
      subagent.tools.some((t) => t.server === serverName && t.toolName === toolName)
    );
    
    return inSelectedTools || inSubagents;
  };

  const handleToolToggle = (tool: MCPTool, server: MCPServer) => {
    const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
    const providerKey = getNangoProviderKey(server.name);

    const toolToToggle: SelectedTool = {
      server: server.name,
      toolName: tool.name,
      description: tool.description || "",
      inputSchema: tool.inputSchema || {},
      requiresOAuth: server.metadata?.requires_auth || false,
      oauthProvider: providerKey || undefined,
      connected: connectionStatus.connected,
    };

    // Ensure selectedTools is always an array
    const currentSelectedTools = Array.isArray(selectedTools) ? selectedTools : [];

    const isSelected = isToolSelected(tool.name, server.name);

    if (isSelected) {
      // Remove tool (only from selectedTools, not from subagents - subagents are managed separately)
      const updatedTools = currentSelectedTools.filter((st) => !(st.server === server.name && st.toolName === tool.name));
      onToolsChange(updatedTools);
    } else {
      // Add tool - ensure we're working with a proper array
      const updatedTools = [...currentSelectedTools, toolToToggle];
      onToolsChange(updatedTools);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={onClose}>
      <div
        className="bg-white rounded-2xl shadow-xl w-full max-w-4xl max-h-[90vh] flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 shrink-0">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">Add MCP Tools</h2>
            <p className="text-sm text-gray-500 mt-1">Select tools from MCP servers to add to your agent</p>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X size={20} className="text-gray-400" />
          </button>
        </div>

        <div className="flex-1 flex overflow-hidden min-h-0">
          {/* Sidebar - Categories and Servers */}
          <div className="w-80 border-r border-gray-200 flex flex-col overflow-hidden">
            {/* Search */}
            <div className="p-4 border-b border-gray-200 shrink-0">
              <div className="relative">
                <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search servers..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 text-sm bg-gray-50 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                />
              </div>
            </div>

            {/* Categories */}
            <div className="p-2 border-b border-gray-200 shrink-0">
              <div className="flex gap-1 overflow-x-auto">
                {CATEGORIES.map((category) => (
                  <button
                    key={category.id}
                    onClick={() => setActiveCategory(category.id)}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors whitespace-nowrap ${
                      activeCategory === category.id
                        ? "bg-indigo-100 text-indigo-700"
                        : "bg-gray-50 text-gray-600 hover:bg-gray-100"
                    }`}
                  >
                    {category.icon}
                    {category.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Servers List */}
            <div className="flex-1 overflow-y-auto p-2 min-h-0">
              {serversLoading ? (
                <div className="flex items-center justify-center py-8">
                  <Loader2 size={20} className="text-gray-400 animate-spin" />
                </div>
              ) : filteredServers.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-8 text-center">
                  <Wrench size={32} className="text-gray-300 mb-2" />
                  <p className="text-sm text-gray-500">No servers found</p>
                </div>
              ) : (
                <div className="space-y-1">
                  {filteredServers.map((server) => {
                    const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
                    const isExpanded = expandedServers.has(server.name);
                    const isSelected = selectedServer === server.name;

                    return (
                      <div key={server.name}>
                        <button
                          onClick={() => toggleServer(server.name)}
                          className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg text-left transition-colors ${
                            isSelected ? "bg-indigo-50" : "hover:bg-gray-50"
                          }`}
                        >
                          <Wrench size={16} className="text-indigo-500 shrink-0" />
                          <div className="flex-1 min-w-0">
                            <div className="text-sm font-medium text-gray-900 truncate">
                              {server.name.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())}
                            </div>
                            <div className="text-xs text-gray-500 truncate">{server.description}</div>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            {connectionStatus.connected ? (
                              <div className="w-2 h-2 rounded-full bg-green-500" title="Connected" />
                            ) : connectionStatus.providerKey ? (
                              <div className="w-2 h-2 rounded-full bg-gray-300" title="Not connected" />
                            ) : null}
                            {server.tools_count !== undefined && (
                              <span className="text-xs text-gray-400">{server.tools_count}</span>
                            )}
                          </div>
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* Main Content - Tools for selected server */}
          <div className="flex-1 flex flex-col overflow-hidden">
            {selectedServer ? (
              <>
                <div className="p-4 border-b border-gray-200 shrink-0">
                  <h3 className="text-lg font-semibold text-gray-900">
                    {servers.find((s) => s.name === selectedServer)?.name
                      .replace("-mcp", "")
                      .replace(/-/g, " ")
                      .replace(/\b\w/g, (l) => l.toUpperCase())}
                  </h3>
                  <p className="text-sm text-gray-500 mt-1">
                    {servers.find((s) => s.name === selectedServer)?.description}
                  </p>
                </div>

                <div className="flex-1 overflow-y-auto p-4 min-h-0">
                  {toolsLoading ? (
                    <div className="flex items-center justify-center py-8">
                      <Loader2 size={20} className="text-gray-400 animate-spin" />
                    </div>
                  ) : tools.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-8 text-center">
                      <Wrench size={32} className="text-gray-300 mb-2" />
                      <p className="text-sm text-gray-500">No tools available</p>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {tools.map((tool) => {
                        const server = servers.find((s) => s.name === selectedServer);
                        if (!server) return null;

                        const isSelected = isToolSelected(tool.name, server.name);

                        return (
                          <div
                            key={tool.name}
                            onClick={() => handleToolToggle(tool, server)}
                            className="flex items-start gap-3 p-3 border border-gray-200 rounded-lg hover:border-indigo-300 transition-colors cursor-pointer"
                          >
                            <div className="shrink-0 mt-0.5">
                              {isSelected ? (
                                <CheckCircle2 size={20} className="text-indigo-600" />
                              ) : (
                                <Circle size={20} className="text-gray-300" />
                              )}
                            </div>
                            <div className="flex-1 min-w-0">
                              <div className="flex items-center gap-2">
                                <h4 className="text-sm font-medium text-gray-900">{tool.name}</h4>
                                {isSelected && (
                                  <span className="text-xs bg-indigo-100 text-indigo-700 px-2 py-0.5 rounded">
                                    Selected
                                  </span>
                                )}
                              </div>
                              <p className="text-xs text-gray-500 mt-1">{tool.description}</p>
                              {tool.inputSchema?.properties && (
                                <div className="mt-2 text-xs text-gray-400">
                                  Parameters: {Object.keys(tool.inputSchema.properties).join(", ")}
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </>
            ) : (
              <div className="flex-1 flex items-center justify-center">
                <div className="text-center">
                  <Wrench size={48} className="text-gray-300 mx-auto mb-4" />
                  <p className="text-sm text-gray-500">Select a server to view its tools</p>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-4 border-t border-gray-200 shrink-0">
          <div className="text-sm text-gray-500">
            {Array.isArray(selectedTools) ? selectedTools.length : 0} tool{(Array.isArray(selectedTools) ? selectedTools.length : 0) !== 1 ? "s" : ""} selected
          </div>
          <div className="flex gap-2">
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg transition-colors"
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

