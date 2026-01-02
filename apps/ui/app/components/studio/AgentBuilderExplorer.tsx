"use client";

import { useState, useMemo, useEffect, useRef } from "react";
import {
  ChevronRight,
  ChevronDown,
  Folder,
  FolderOpen,
  Wrench,
  Plus,
  Search,
  CheckCircle2,
  Circle,
  Loader2,
  Bot,
  X,
} from "lucide-react";
import { useMCPServers, useMCPTools } from "@/lib/hooks/use-mcp";
import { useMCPConnectionsStatus, getNangoProviderKey } from "@/lib/hooks/use-nango-connections";
import { MCPServer, MCPTool } from "@/lib/api/mcp-gateway";
import MCPServerBrowser from "./MCPServerBrowser";

export interface SelectedTool {
  server: string;
  toolName: string;
  description: string;
  inputSchema: any;
  requiresOAuth: boolean;
  oauthProvider?: string;
  connected: boolean;
}

export interface SelectedSubagent {
  id: string;
  name: string;
  description: string;
  system_prompt: string;
  tools: SelectedTool[];
}

interface AgentBuilderExplorerProps {
  selectedTools: SelectedTool[];
  onToolsChange: (tools: SelectedTool[]) => void;
  onToolSelect?: (tool: SelectedTool | null) => void;
  selectedTool?: SelectedTool | null;
  suggestedTools?: SelectedTool[]; // Tools suggested by backend
  selectedSubagents?: SelectedSubagent[];
  onSubagentsChange?: (subagents: SelectedSubagent[]) => void;
}

interface ExplorerItem {
  id: string;
  type: "folder" | "server" | "tool" | "subagent";
  label: string;
  expanded?: boolean;
  children?: ExplorerItem[];
  data?: MCPServer | MCPTool | SelectedTool | SelectedSubagent;
  level: number;
}

export default function AgentBuilderExplorer({
  selectedTools,
  onToolsChange,
  onToolSelect,
  selectedTool,
  suggestedTools = [],
  selectedSubagents = [],
  onSubagentsChange,
}: AgentBuilderExplorerProps) {
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set(["tools"]));
  const [searchQuery, setSearchQuery] = useState("");
  const [showServerBrowser, setShowServerBrowser] = useState(false);
  const [browserTargetFolder, setBrowserTargetFolder] = useState<"tools" | "subagents" | null>(null);
  // Use ref to ensure we always have the latest browserTargetFolder in callbacks
  const browserTargetFolderRef = useRef<"tools" | "subagents" | null>(null);
  
  // Keep ref in sync with state
  useEffect(() => {
    browserTargetFolderRef.current = browserTargetFolder;
    console.log("🔍 [Explorer] browserTargetFolder state updated:", browserTargetFolder);
  }, [browserTargetFolder]);

  // Log props on mount/update to debug
  useEffect(() => {
    console.log("🔍 [Explorer] Component props updated:", {
      hasOnSubagentsChange: !!onSubagentsChange,
      onSubagentsChangeType: typeof onSubagentsChange,
      selectedSubagentsCount: selectedSubagents.length,
      selectedToolsCount: selectedTools.length,
      browserTargetFolder,
    });
  }, [onSubagentsChange, selectedSubagents, selectedTools, browserTargetFolder]);

  const { data: servers = [], isLoading: serversLoading } = useMCPServers();
  const { data: allTools = [], isLoading: toolsLoading } = useMCPTools();

  // Log the structure of suggested tools for debugging
  useEffect(() => {
    if (suggestedTools.length > 0) {
      console.log("🔧 [AgentBuilderExplorer] Suggested Tools Structure:", {
        count: suggestedTools.length,
        tools: suggestedTools.map(t => ({
          server: t.server,
          toolName: t.toolName,
          description: t.description,
          requiresOAuth: t.requiresOAuth,
          connected: t.connected,
        })),
        groupedByServer: suggestedTools.reduce((acc, tool) => {
          if (!acc[tool.server]) acc[tool.server] = [];
          acc[tool.server].push(tool.toolName);
          return acc;
        }, {} as Record<string, string[]>),
      });
    }
  }, [suggestedTools]);

  // Combine suggested tools and selected tools, but exclude tools that are in subagents
  // The explorer will show selectedTools (which includes both suggested and manually added)
  // but NOT tools that belong to subagents
  const allToolsToShow = useMemo(() => {
    // Get all tools that are in subagents (to exclude them from Tools folder)
    const toolsInSubagents = new Set<string>();
    selectedSubagents.forEach(sa => {
      sa.tools.forEach(tool => {
        toolsInSubagents.add(`${tool.server}-${tool.toolName}`);
      });
    });

    console.log("🔍 [allToolsToShow] Computing tools to show:", {
      selectedToolsCount: selectedTools.length,
      selectedTools: selectedTools.map(t => `${t.server}-${t.toolName}`),
      suggestedToolsCount: suggestedTools.length,
      suggestedTools: suggestedTools.map(t => `${t.server}-${t.toolName}`),
      selectedSubagentsCount: selectedSubagents.length,
      toolsInSubagents: Array.from(toolsInSubagents),
      subagentsDetails: selectedSubagents.map(sa => ({
        id: sa.id,
        name: sa.name,
        tools: sa.tools.map(t => `${t.server}-${t.toolName}`),
      })),
    });

    // Start with selected tools (includes manually added)
    const toolMap = new Map<string, SelectedTool>();
    selectedTools.forEach(tool => {
      const key = `${tool.server}-${tool.toolName}`;
      // Only include if not in a subagent
      if (!toolsInSubagents.has(key)) {
        toolMap.set(key, tool);
        console.log(`✅ [allToolsToShow] Including tool in Tools folder: ${key}`);
      } else {
        console.log(`❌ [allToolsToShow] Excluding tool (in subagent): ${key}`);
      }
    });
    // Add suggested tools that aren't already in selectedTools and not in subagents
    suggestedTools.forEach(tool => {
      const key = `${tool.server}-${tool.toolName}`;
      if (!toolMap.has(key) && !toolsInSubagents.has(key)) {
        toolMap.set(key, tool);
        console.log(`✅ [allToolsToShow] Including suggested tool: ${key}`);
      } else {
        console.log(`❌ [allToolsToShow] Excluding suggested tool: ${key} (already in map: ${toolMap.has(key)}, in subagent: ${toolsInSubagents.has(key)})`);
      }
    });
    
    const result = Array.from(toolMap.values());
    console.log("🔍 [allToolsToShow] Final result:", {
      count: result.length,
      tools: result.map(t => `${t.server}-${t.toolName}`),
    });
    return result;
  }, [selectedTools, suggestedTools, selectedSubagents]);

  // Get connection status for all servers
  const serverNames = useMemo(() => servers.map((s) => s.name), [servers]);
  const connectionsStatus = useMCPConnectionsStatus(serverNames);

  // Build explorer tree structure
  const explorerItems = useMemo<ExplorerItem[]>(() => {
    const items: ExplorerItem[] = [];

    // Tools folder - show all selected tools (both suggested and manually added)
    const toolsFolder: ExplorerItem = {
      id: "tools",
      type: "folder",
      label: "Tools",
      expanded: expandedFolders.has("tools"),
      children: [],
      level: 0,
    };

    // Group all selected tools by server (includes both suggested and manually added)
    if (allToolsToShow.length > 0) {
      const toolsByServer = new Map<string, SelectedTool[]>();
      allToolsToShow.forEach((tool) => {
        if (!toolsByServer.has(tool.server)) {
          toolsByServer.set(tool.server, []);
        }
        toolsByServer.get(tool.server)!.push(tool);
      });

      // Add servers as subfolders under Tools
      toolsByServer.forEach((tools, serverName) => {
        const server = servers.find((s) => s.name === serverName);
        
        // Handle system tools (custom/filesystem) that don't have MCP servers
        if (serverName === "system") {
          const systemFolderId = "system-tools";
          const systemFolder: ExplorerItem = {
            id: systemFolderId,
            type: "folder",
            label: "System Tools",
            expanded: expandedFolders.has(systemFolderId),
            level: 1,
            children: [],
          };

          // Add tools directly under system folder
          tools.forEach((tool) => {
            systemFolder.children!.push({
              id: `tool-system-${tool.toolName}`,
              type: "tool",
              label: tool.toolName,
              data: tool,
              level: 2,
            });
          });

          console.log(`🔧 [AgentBuilderExplorer] Created System Tools folder with ${tools.length} tools:`, {
            folderId: systemFolderId,
            toolCount: tools.length,
            toolNames: tools.map(t => t.toolName),
            childrenCount: systemFolder.children!.length,
          });

          toolsFolder.children!.push(systemFolder);
          return;
        }

        // For MCP servers, require a matching server
        if (!server) {
          console.warn(`Server ${serverName} not found in MCP servers list`);
          return;
        }

        const serverFolder: ExplorerItem = {
          id: `server-${serverName}`,
          type: "server",
          label: server.name.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, (l) => l.toUpperCase()),
          expanded: expandedFolders.has(`server-${serverName}`),
          data: server,
          level: 1,
          children: [],
        };

        // Add tools under server
        tools.forEach((tool) => {
          serverFolder.children!.push({
            id: `tool-${serverName}-${tool.toolName}`,
            type: "tool",
            label: tool.toolName,
            data: tool,
            level: 2,
          });
        });

        toolsFolder.children!.push(serverFolder);
      });
    }

    items.push(toolsFolder);

    // Subagents folder - show selected subagents
    const subagentsFolder: ExplorerItem = {
      id: "subagents",
      type: "folder",
      label: "Subagents",
      expanded: expandedFolders.has("subagents"),
      children: [],
      level: 0,
    };

    // Add subagents as children
    selectedSubagents.forEach((subagent) => {
      subagentsFolder.children!.push({
        id: `subagent-${subagent.id}`,
        type: "subagent",
        label: subagent.name,
        expanded: expandedFolders.has(`subagent-${subagent.id}`),
        data: subagent,
        level: 1,
        children: subagent.tools.map((tool) => ({
          id: `subagent-${subagent.id}-tool-${tool.server}-${tool.toolName}`,
          type: "tool",
          label: tool.toolName,
          data: tool,
          level: 2,
        })),
      });
    });

    items.push(subagentsFolder);

    // Filter by search query if provided
    if (searchQuery) {
      const filterItems = (items: ExplorerItem[]): ExplorerItem[] => {
        return items
          .map((item) => {
            const matchesSearch =
              item.label.toLowerCase().includes(searchQuery.toLowerCase()) ||
              (item.type === "tool" && item.data && (item.data as MCPTool).description?.toLowerCase().includes(searchQuery.toLowerCase()));

            if (item.type === "folder" && item.children) {
              const filteredChildren = filterItems(item.children);
              if (filteredChildren.length > 0 || matchesSearch) {
                return {
                  ...item,
                  children: filteredChildren,
                  expanded: true, // Auto-expand when searching
                };
              }
              return null;
            }

            return matchesSearch ? item : null;
          })
          .filter((item): item is ExplorerItem => item !== null);
      };

      return filterItems(items);
    }

    // Log the final explorer structure for debugging
    const toolsFolderItem = items.find(i => i.id === "tools");
    const subagentsFolderItem = items.find(i => i.id === "subagents");
    console.log("🔧 [AgentBuilderExplorer] Explorer Items Structure:", {
      totalItems: items.length,
      toolsFolder: toolsFolderItem ? {
        id: "tools",
        label: toolsFolderItem.label,
        childrenCount: toolsFolderItem.children?.length || 0,
        children: toolsFolderItem.children?.map(c => ({
          id: c.id,
          type: c.type,
          label: c.label,
          childrenCount: c.children?.length || 0,
          toolNames: c.type === "server" ? c.children?.map(t => t.label) : undefined,
        })),
      } : null,
      subagentsFolder: subagentsFolderItem ? {
        id: "subagents",
        label: subagentsFolderItem.label,
        childrenCount: subagentsFolderItem.children?.length || 0,
        children: subagentsFolderItem.children?.map(c => ({
          id: c.id,
          type: c.type,
          label: c.label,
          childrenCount: c.children?.length || 0,
          toolNames: c.type === "subagent" ? c.children?.map(t => t.label) : undefined,
        })),
      } : null,
    });

    return items;
  }, [servers, allTools, expandedFolders, searchQuery, selectedTools, connectionsStatus, suggestedTools, allToolsToShow, selectedSubagents]);

  const toggleFolder = (id: string) => {
    setExpandedFolders((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleToolClick = (toolData: MCPTool | SelectedTool, server: MCPServer) => {
    let selectedTool: SelectedTool;

    if ('toolName' in toolData) {
      // It's already a SelectedTool
      selectedTool = toolData;
    } else {
      // It's an MCPTool, convert it
      const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
      const providerKey = getNangoProviderKey(server.name);

      selectedTool = {
        server: server.name,
        toolName: toolData.name,
        description: toolData.description || "",
        inputSchema: toolData.inputSchema || {},
        requiresOAuth: server.metadata?.requires_auth || false,
        oauthProvider: providerKey || undefined,
        connected: connectionStatus.connected,
      };
    }

    onToolSelect?.(selectedTool);
  };

  const handleToolToggle = (toolData: MCPTool | SelectedTool, server: MCPServer, event: React.MouseEvent) => {
    event.stopPropagation();

    let toolToToggle: SelectedTool;

    if ('toolName' in toolData) {
      // It's already a SelectedTool
      toolToToggle = toolData;
    } else {
      // It's an MCPTool, convert it
      const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
      const providerKey = getNangoProviderKey(server.name);

      toolToToggle = {
        server: server.name,
        toolName: toolData.name,
        description: toolData.description || "",
        inputSchema: toolData.inputSchema || {},
        requiresOAuth: server.metadata?.requires_auth || false,
        oauthProvider: providerKey || undefined,
        connected: connectionStatus.connected,
      };
    }

    const isSelected = selectedTools.some(
      (st) => st.server === toolToToggle.server && st.toolName === toolToToggle.toolName
    );

    if (isSelected) {
      // Remove tool
      onToolsChange(selectedTools.filter((st) => !(st.server === toolToToggle.server && st.toolName === toolToToggle.toolName)));
      // Clear selection if this was the selected tool
      if (selectedTool && selectedTool.server === toolToToggle.server && selectedTool.toolName === toolToToggle.toolName) {
        onToolSelect?.(null);
      }
    } else {
      // Add tool
      onToolsChange([...selectedTools, toolToToggle]);
      // Auto-select the tool when adding
      onToolSelect?.(toolToToggle);
    }
  };

  const renderItem = (item: ExplorerItem) => {
    // Check expansion state from state, not from item.expanded (which is static)
    const isExpanded = expandedFolders.has(item.id);
    const hasChildren = item.children && item.children.length > 0;

    if (item.type === "folder") {
      const isToolsFolder = item.id === "tools";
      const isSubagentsFolder = item.id === "subagents";
      const showAddButton = isToolsFolder || isSubagentsFolder;

      return (
        <div key={item.id}>
          <div
            className="flex items-center gap-1.5 px-2 py-1.5 hover:bg-gray-50 rounded cursor-pointer select-none group"
            style={{ paddingLeft: `${item.level * 12 + 8}px` }}
            onClick={() => toggleFolder(item.id)}
          >
            {hasChildren ? (
              isExpanded ? (
                <ChevronDown size={14} className="text-gray-400 shrink-0" />
              ) : (
                <ChevronRight size={14} className="text-gray-400 shrink-0" />
              )
            ) : (
              <div className="w-[14px] shrink-0" />
            )}
            {isExpanded ? (
              <FolderOpen size={16} className="text-blue-500 shrink-0" />
            ) : (
              <Folder size={16} className="text-blue-500 shrink-0" />
            )}
            <span className="text-sm font-medium text-gray-700 truncate flex-1">{item.label}</span>
            <div className="flex items-center gap-1.5 shrink-0">
              {hasChildren && (
                <span className="text-xs text-gray-400">
                  {item.children!.length}
                </span>
              )}
              {showAddButton && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    const targetFolder = item.id as "tools" | "subagents";
                    console.log(`🔍 [Explorer] + button clicked on folder: ${targetFolder} (${item.label})`);
                    console.log(`🔍 [Explorer] Setting browserTargetFolder to: ${targetFolder}, onSubagentsChange exists: ${!!onSubagentsChange}`);
                    setBrowserTargetFolder(targetFolder);
                    browserTargetFolderRef.current = targetFolder;
                    setShowServerBrowser(true);
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 hover:bg-gray-200 rounded transition-opacity"
                  title={`Add to ${item.label}`}
                >
                  <Plus size={14} className="text-gray-600" />
                </button>
              )}
            </div>
          </div>
          {isExpanded && hasChildren && (
            <div>{item.children!.map((child) => renderItem(child))}</div>
          )}
        </div>
      );
    }

    if (item.type === "server") {
      const server = item.data as MCPServer;
      const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
      const isExpanded = expandedFolders.has(item.id);

      return (
        <div key={item.id}>
          <div
            className="flex items-center gap-1.5 px-2 py-1.5 hover:bg-gray-50 rounded cursor-pointer select-none"
            style={{ paddingLeft: `${item.level * 12 + 8}px` }}
            onClick={() => toggleFolder(item.id)}
          >
            {item.children && item.children.length > 0 ? (
              isExpanded ? (
                <ChevronDown size={14} className="text-gray-400 shrink-0" />
              ) : (
                <ChevronRight size={14} className="text-gray-400 shrink-0" />
              )
            ) : (
              <div className="w-[14px] shrink-0" />
            )}
            <Wrench size={14} className="text-indigo-500 shrink-0" />
            <span className="text-sm text-gray-700 truncate flex-1">{item.label}</span>
            <div className="flex items-center gap-1.5 shrink-0">
              {connectionStatus.connected ? (
                <div className="w-2 h-2 rounded-full bg-green-500" title="Connected" />
              ) : connectionStatus.providerKey ? (
                <div className="w-2 h-2 rounded-full bg-gray-300" title="Not connected" />
              ) : null}
              {item.children && (
                <span className="text-xs text-gray-400">{item.children.length}</span>
              )}
            </div>
          </div>
          {isExpanded && item.children && (
            <div>{item.children.map((child) => renderItem(child))}</div>
          )}
        </div>
      );
    }

    if (item.type === "tool") {
      const toolData = item.data as MCPTool | SelectedTool;
      let server: MCPServer | undefined;
      let toolName: string;
      let isSystemTool = false;

      if ('toolName' in toolData) {
        // It's a SelectedTool
        toolName = toolData.toolName;
        // Check if it's a system tool (server === "system")
        if (toolData.server === "system") {
          isSystemTool = true;
        } else {
          server = servers.find((s) => s.name === toolData.server);
        }
      } else {
        // It's an MCPTool
        server = servers.find((s) => s.name === toolData.server || toolData.serverName);
        toolName = toolData.name;
      }

      // For system tools, we don't need a server object
      if (!isSystemTool && !server) {
        console.warn(`Tool ${toolName} has no matching server, skipping render`);
        return null;
      }

      // Check if tool is in selectedTools
      const isInSelectedTools = selectedTools.some(
        (st) => st.server === (isSystemTool ? "system" : server!.name) && st.toolName === toolName
      );
      
      // Check if tool is in any subagent's tools
      const isInSubagents = selectedSubagents.some((subagent) =>
        subagent.tools.some(
          (st) => st.server === (isSystemTool ? "system" : server?.name) && st.toolName === toolName
        )
      );
      
      // Tool is selected if it's in selectedTools OR in any subagent
      const isSelected = isInSelectedTools || isInSubagents;
      
      const isCurrentlySelected = selectedTool?.server === (isSystemTool ? "system" : server?.name) && selectedTool?.toolName === toolName;

      // Handle click for system tools
      const handleClick = () => {
        if (isSystemTool && 'toolName' in toolData) {
          // For system tools, directly select the tool
          onToolSelect?.(toolData as SelectedTool);
        } else if (server) {
          handleToolClick(toolData, server);
        }
      };

      // Handle toggle for system tools
      const handleToggle = (e: React.MouseEvent) => {
        e.stopPropagation();
        if (isSystemTool && 'toolName' in toolData) {
          // Toggle selection for system tools
          const toolToToggle = toolData as SelectedTool;
          const isCurrentlyInSelected = selectedTools.some(
            (st) => st.server === toolToToggle.server && st.toolName === toolToToggle.toolName
          );
          if (isCurrentlyInSelected) {
            onToolsChange(selectedTools.filter(
              (st) => !(st.server === toolToToggle.server && st.toolName === toolToToggle.toolName)
            ));
          } else {
            onToolsChange([...selectedTools, toolToToggle]);
          }
        } else if (server) {
          handleToolToggle(toolData, server, e);
        }
      };

      return (
        <div
          key={item.id}
          className={`flex items-center gap-1.5 px-2 py-1.5 rounded cursor-pointer select-none group ${
            isCurrentlySelected ? "bg-indigo-50" : "hover:bg-gray-50"
          }`}
          style={{ paddingLeft: `${item.level * 12 + 8}px` }}
          onClick={handleClick}
        >
          <div className="w-[14px] shrink-0" />
          <button
            onClick={handleToggle}
            className="shrink-0"
            title={isSelected ? "Remove tool" : "Add tool"}
          >
            {isSelected ? (
              <CheckCircle2 size={14} className="text-indigo-600" />
            ) : (
              <Circle size={14} className="text-gray-300" />
            )}
          </button>
          <span className={`text-sm text-gray-700 truncate flex-1 ${isCurrentlySelected ? "font-medium" : ""}`}>
            {item.label}
          </span>
          {isSelected && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                const toolToRemove = 'toolName' in toolData ? toolData as SelectedTool : null;
                if (toolToRemove) {
                  onToolsChange(selectedTools.filter(
                    (st) => !(st.server === toolToRemove.server && st.toolName === toolToRemove.toolName)
                  ));
                  if (selectedTool && selectedTool.server === toolToRemove.server && selectedTool.toolName === toolToRemove.toolName) {
                    onToolSelect?.(null);
                  }
                } else if (server) {
                  // For MCPTool, convert and remove
                  const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
                  const providerKey = getNangoProviderKey(server.name);
                  const toolToRemove: SelectedTool = {
                    server: server.name,
                    toolName: toolName,
                    description: 'toolName' in toolData ? (toolData as SelectedTool).description : (toolData as MCPTool).description || "",
                    inputSchema: 'toolName' in toolData ? (toolData as SelectedTool).inputSchema : (toolData as MCPTool).inputSchema || {},
                    requiresOAuth: server.metadata?.requires_auth || false,
                    oauthProvider: providerKey || undefined,
                    connected: connectionStatus.connected,
                  };
                  onToolsChange(selectedTools.filter(
                    (st) => !(st.server === toolToRemove.server && st.toolName === toolToRemove.toolName)
                  ));
                  if (selectedTool && selectedTool.server === toolToRemove.server && selectedTool.toolName === toolToRemove.toolName) {
                    onToolSelect?.(null);
                  }
                }
              }}
              className="opacity-0 group-hover:opacity-100 p-0.5 hover:bg-red-100 rounded transition-opacity shrink-0"
              title="Remove tool"
            >
              <X size={12} className="text-red-600" />
            </button>
          )}
        </div>
      );
    }

    if (item.type === "subagent") {
      const subagent = item.data as SelectedSubagent;
      const isExpanded = expandedFolders.has(item.id);

      return (
        <div key={item.id}>
          <div
            className="flex items-center gap-1.5 px-2 py-1.5 hover:bg-gray-50 rounded cursor-pointer select-none group"
            style={{ paddingLeft: `${item.level * 12 + 8}px` }}
            onClick={() => toggleFolder(item.id)}
          >
            {item.children && item.children.length > 0 ? (
              isExpanded ? (
                <ChevronDown size={14} className="text-gray-400 shrink-0" />
              ) : (
                <ChevronRight size={14} className="text-gray-400 shrink-0" />
              )
            ) : (
              <div className="w-[14px] shrink-0" />
            )}
            <Bot size={14} className="text-purple-500 shrink-0" />
            <span className="text-sm text-gray-700 truncate flex-1">{item.label}</span>
            <div className="flex items-center gap-1.5 shrink-0">
              {item.children && (
                <span className="text-xs text-gray-400">{item.children.length}</span>
              )}
              {onSubagentsChange && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onSubagentsChange(selectedSubagents.filter(sa => sa.id !== subagent.id));
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 hover:bg-red-100 rounded transition-opacity"
                  title="Remove subagent"
                >
                  <X size={12} className="text-red-600" />
                </button>
              )}
            </div>
          </div>
          {isExpanded && item.children && (
            <div>{item.children.map((child) => renderItem(child))}</div>
          )}
        </div>
      );
    }

    return null;
  };

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Search bar */}
      <div className="p-3 border-b border-gray-100 shrink-0">
        <div className="relative">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            placeholder="Search tools..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-8 pr-3 py-1.5 text-sm bg-gray-50 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
          />
        </div>
      </div>

      {/* Explorer content */}
      <div className="flex-1 overflow-y-auto p-2 min-h-0">
        {allToolsToShow.length === 0 && suggestedTools.length === 0 && !serversLoading && !toolsLoading ? (
          <div className="flex flex-col items-center justify-center py-8 text-center px-4">
            <Bot size={32} className="text-gray-300 mb-2" />
            <p className="text-sm text-gray-500 mb-1">No tools added yet</p>
            <p className="text-xs text-gray-400">Describe your agent in the chat to get tool suggestions, or click the + button to add tools</p>
          </div>
        ) : serversLoading || toolsLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 size={20} className="text-gray-400 animate-spin" />
          </div>
        ) : explorerItems.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <Bot size={32} className="text-gray-300 mb-2" />
            <p className="text-sm text-gray-500">No tools available</p>
          </div>
        ) : (
          <div className="space-y-0.5">{explorerItems.map((item) => renderItem(item))}</div>
        )}
      </div>

      {/* Server Browser Modal */}
      {showServerBrowser && (
        <MCPServerBrowser
          isOpen={showServerBrowser}
          onClose={() => {
            console.log("🔍 [Explorer] MCPServerBrowser closed, resetting browserTargetFolder");
            setShowServerBrowser(false);
            setBrowserTargetFolder(null);
          }}
          selectedTools={browserTargetFolder === "subagents" ? [] : selectedTools}
          selectedSubagents={selectedSubagents}
          onToolsChange={(newTools) => {
            // Use ref to get the latest value (avoid closure issues)
            const currentTargetFolder = browserTargetFolderRef.current;
            console.log("🔍 [Explorer] MCPServerBrowser onToolsChange called:", {
              browserTargetFolderState: browserTargetFolder,
              browserTargetFolderRef: currentTargetFolder,
              browserTargetFolderType: typeof browserTargetFolder,
              browserTargetFolderEqualsSubagents: browserTargetFolder === "subagents",
              refEqualsSubagents: currentTargetFolder === "subagents",
              onSubagentsChangeExists: !!onSubagentsChange,
              onSubagentsChangeType: typeof onSubagentsChange,
              conditionCheckState: browserTargetFolder === "subagents" && onSubagentsChange,
              conditionCheckRef: currentTargetFolder === "subagents" && onSubagentsChange,
              newToolsCount: newTools.length,
              newTools: newTools.map(t => `${t.server}-${t.toolName}`),
              currentSelectedToolsCount: selectedTools.length,
              currentSelectedTools: selectedTools.map(t => `${t.server}-${t.toolName}`),
              currentSelectedSubagentsCount: selectedSubagents.length,
            });

            // Use ref value for condition check to avoid closure issues
            const targetFolder = currentTargetFolder || browserTargetFolder;
            
            if (targetFolder === "tools") {
              console.log("✅ [Explorer] Adding tools to Tools folder");
              // Add to tools
              onToolsChange(newTools);
              setExpandedFolders(prev => new Set([...prev, "tools"]));
            } else if (targetFolder === "subagents" && onSubagentsChange) {
              console.log("🔍 [Explorer] Processing subagents addition");
              // Create a new subagent with the selected tools
              // Find tools that are newly selected (not already in any subagent)
              const allExistingTools = new Set<string>();
              selectedSubagents.forEach(sa => {
                sa.tools.forEach(t => allExistingTools.add(`${t.server}-${t.toolName}`));
              });

              console.log("🔍 [Explorer] Existing tools in subagents:", Array.from(allExistingTools));

              const newlyAddedTools = newTools.filter(
                (tool) => !allExistingTools.has(`${tool.server}-${tool.toolName}`)
              );
              
              console.log("🔍 [Explorer] Newly added tools for subagents:", {
                count: newlyAddedTools.length,
                tools: newlyAddedTools.map(t => `${t.server}-${t.toolName}`),
              });
              
              if (newlyAddedTools.length > 0) {
                // Group new tools by server
                const toolsByServer = new Map<string, SelectedTool[]>();
                newlyAddedTools.forEach((tool) => {
                  if (!toolsByServer.has(tool.server)) {
                    toolsByServer.set(tool.server, []);
                  }
                  toolsByServer.get(tool.server)!.push(tool);
                });

                // Create a map of existing subagents by their primary server
                // We identify a subagent's server by checking the server of its first tool
                const existingSubagentsByServer = new Map<string, SelectedSubagent>();
                selectedSubagents.forEach((subagent) => {
                  if (subagent.tools.length > 0) {
                    const primaryServer = subagent.tools[0].server;
                    if (!existingSubagentsByServer.has(primaryServer)) {
                      existingSubagentsByServer.set(primaryServer, subagent);
                    }
                  }
                });

                console.log("🔍 [Explorer] Existing subagents by server:", Array.from(existingSubagentsByServer.keys()));

                // Update existing subagents or create new ones
                const updatedSubagents = [...selectedSubagents];
                toolsByServer.forEach((newTools, serverName) => {
                  const existingSubagent = existingSubagentsByServer.get(serverName);
                  
                  if (existingSubagent) {
                    // Merge tools into existing subagent (avoid duplicates)
                    console.log(`✅ [Explorer] Found existing subagent for ${serverName}, merging ${newTools.length} tools`);
                    const existingToolKeys = new Set(
                      existingSubagent.tools.map(t => `${t.server}-${t.toolName}`)
                    );
                    
                    const toolsToAdd = newTools.filter(
                      tool => !existingToolKeys.has(`${tool.server}-${tool.toolName}`)
                    );
                    
                    if (toolsToAdd.length > 0) {
                      const index = updatedSubagents.findIndex(sa => sa.id === existingSubagent.id);
                      if (index !== -1) {
                        updatedSubagents[index] = {
                          ...updatedSubagents[index],
                          tools: [...updatedSubagents[index].tools, ...toolsToAdd],
                        };
                        console.log(`✅ [Explorer] Added ${toolsToAdd.length} tools to existing subagent: ${existingSubagent.name}`);
                      }
                    } else {
                      console.log(`⚠️ [Explorer] All tools already exist in subagent: ${existingSubagent.name}`);
                    }
                  } else {
                    // Create a new subagent for this server
                    const serverDisplayName = serverName.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());
                    const newSubagent: SelectedSubagent = {
                      id: `subagent-${Date.now()}-${serverName}`,
                      name: `${serverDisplayName} Subagent`,
                      description: `Subagent for managing ${serverDisplayName} operations`,
                      system_prompt: `You are a specialized subagent for ${serverDisplayName}. Handle all ${serverDisplayName}-related tasks efficiently.`,
                      tools: newTools,
                    };
                    updatedSubagents.push(newSubagent);
                    console.log(`✅ [Explorer] Created new subagent: ${newSubagent.name} with ${newTools.length} tools:`, newTools.map(t => t.toolName));
                  }
                });

                console.log("🔍 [Explorer] Updating subagents:", {
                  oldCount: selectedSubagents.length,
                  newCount: updatedSubagents.length,
                });

                onSubagentsChange(updatedSubagents);
                setExpandedFolders(prev => new Set([...prev, "subagents"]));
                console.log("✅ [Explorer] Subagents updated, NOT adding to selectedTools");
                // IMPORTANT: Don't add to selectedTools - these tools belong to subagents only
                // We pass empty array to selectedTools prop so MCPServerBrowser doesn't think they're already selected
              } else {
                console.log("⚠️ [Explorer] No new tools to add to subagents (all already exist)");
              }
            } else {
              console.log("⚠️ [Explorer] Falling back to tools - condition check failed:", {
                targetFolder,
                targetFolderEqualsSubagents: targetFolder === "subagents",
                hasOnSubagentsChange: !!onSubagentsChange,
                browserTargetFolderState: browserTargetFolder,
                browserTargetFolderRef: currentTargetFolder,
              });
              // Default: add to tools (when no target folder specified, like from "Add Tool" button)
              setBrowserTargetFolder("tools");
              browserTargetFolderRef.current = "tools";
              onToolsChange(newTools);
            }
          }}
        />
      )}
    </div>
  );
}

