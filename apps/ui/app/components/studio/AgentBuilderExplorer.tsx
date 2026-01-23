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
  Edit2,
} from "lucide-react";
import { useMCPServers, useMCPTools } from "@/lib/hooks/use-mcp";
import { useMCPConnectionsStatus, getNangoProviderKey } from "@/lib/hooks/use-nango-connections";
import { MCPServer, MCPTool } from "@/lib/api/mcp-gateway";
import MCPServerBrowser from "./MCPServerBrowser";
import SubagentConfigurationModal from "./components/SubagentConfigurationModal";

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
  const [editingSubagent, setEditingSubagent] = useState<SelectedSubagent | null>(null);
  const [showSubagentModal, setShowSubagentModal] = useState(false);
  const [dismissedSuggestedTools, setDismissedSuggestedTools] = useState<Set<string>>(new Set());
  const browserTargetFolderRef = useRef<"tools" | "subagents" | null>(null);
  const prevSubagentsCountRef = useRef(selectedSubagents.length);
  
  // Auto-expand subagents folder when a new subagent is added
  useEffect(() => {
    if (selectedSubagents.length > prevSubagentsCountRef.current) {
      // New subagent was added - expand the subagents folder
      setExpandedFolders(prev => new Set([...prev, "subagents"]));
    }
    prevSubagentsCountRef.current = selectedSubagents.length;
  }, [selectedSubagents.length]);
  
  useEffect(() => {
    browserTargetFolderRef.current = browserTargetFolder;
  }, [browserTargetFolder]);

  const { data: servers = [], isLoading: serversLoading } = useMCPServers();
  const { data: allTools = [], isLoading: toolsLoading } = useMCPTools();

  // Combine suggested tools and selected tools (allow tools to exist in both regular tools and subagents)
  const allToolsToShow = useMemo(() => {
    const toolMap = new Map<string, SelectedTool>();
    selectedTools.forEach(tool => {
      const key = `${tool.server}-${tool.toolName}`;
      toolMap.set(key, tool);
    });
    suggestedTools.forEach(tool => {
      const key = `${tool.server}-${tool.toolName}`;
      // Only include suggested tools that haven't been dismissed and aren't already in selectedTools
      if (!toolMap.has(key) && !dismissedSuggestedTools.has(key)) {
        toolMap.set(key, tool);
      }
    });
    
    return Array.from(toolMap.values());
  }, [selectedTools, suggestedTools, dismissedSuggestedTools]);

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

          tools.forEach((tool) => {
            systemFolder.children!.push({
              id: `tool-system-${tool.toolName}`,
              type: "tool",
              label: tool.toolName,
              data: tool,
              level: 2,
            });
          });

          toolsFolder.children!.push(systemFolder);
          return;
        }

        if (!server) {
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

    // Subagents folder - show selected subagents (only add if there are subagents)
    if (selectedSubagents.length > 0) {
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
    }

    // Filter by search query if provided
    if (searchQuery) {
      const filterItems = (items: ExplorerItem[]): ExplorerItem[] => {
        return items
          .map((item) => {
            const matchesSearch =
              item.label.toLowerCase().includes(searchQuery.toLowerCase()) ||
              (item.type === "tool" && item.data && (item.data as MCPTool).description?.toLowerCase().includes(searchQuery.toLowerCase()));

            // Always keep Tools and Subagents folders visible so users can add tools
            const isRootFolder = item.id === "tools" || item.id === "subagents";

            if (item.type === "folder" && item.children) {
              const filteredChildren = filterItems(item.children);
              if (filteredChildren.length > 0 || matchesSearch || isRootFolder) {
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

    // Check if tool is in selectedTools (not just suggestedTools)
    const isInSelectedTools = selectedTools.some(
      (st) => st.server === toolToToggle.server && st.toolName === toolToToggle.toolName
    );

    if (isInSelectedTools) {
      // Remove tool from selectedTools
      onToolsChange(selectedTools.filter((st) => !(st.server === toolToToggle.server && st.toolName === toolToToggle.toolName)));
      // Clear selection if this was the selected tool
      if (selectedTool && selectedTool.server === toolToToggle.server && selectedTool.toolName === toolToToggle.toolName) {
        onToolSelect?.(null);
      }
    } else {
      // Add tool to selectedTools (this will "accept" a suggested tool)
      onToolsChange([...selectedTools, toolToToggle]);
      // If this was a dismissed suggested tool, remove it from dismissed set
      const toolKey = `${toolToToggle.server}-${toolToToggle.toolName}`;
      if (dismissedSuggestedTools.has(toolKey)) {
        setDismissedSuggestedTools(prev => {
          const next = new Set(prev);
          next.delete(toolKey);
          return next;
        });
      }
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
                    if (isSubagentsFolder) {
                      // Open subagent configuration modal for creating new subagent
                      setEditingSubagent(null);
                      setShowSubagentModal(true);
                    } else {
                      // Open MCP server browser for tools
                      const targetFolder = item.id as "tools" | "subagents";
                      setBrowserTargetFolder(targetFolder);
                      browserTargetFolderRef.current = targetFolder;
                      setShowServerBrowser(true);
                    }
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

      if (!isSystemTool && !server) {
        return null;
      }

      // Determine context: is this tool in a subagent folder or tools folder?
      const isInSubagentContext = item.id.startsWith('subagent-') && item.id.includes('-tool-');
      
      // Check if tool is in selectedTools
      const isInSelectedTools = selectedTools.some(
        (st) => st.server === (isSystemTool ? "system" : server!.name) && st.toolName === toolName
      );
      
      // Check if tool is in suggestedTools
      const isInSuggestedTools = suggestedTools.some(
        (st) => st.server === (isSystemTool ? "system" : server!.name) && st.toolName === toolName
      );
      
      // Check if tool is in the current subagent's tools (if in subagent context)
      let isInCurrentSubagent = false;
      if (isInSubagentContext) {
        // Extract subagent ID from item.id (format: subagent-{id}-tool-{server}-{toolName})
        const subagentIdMatch = item.id.match(/^subagent-([^-]+(?:-[^-]+)*?)-tool-/);
        if (subagentIdMatch) {
          const subagentId = subagentIdMatch[1];
          const currentSubagent = selectedSubagents.find(sa => sa.id === subagentId);
          if (currentSubagent) {
            isInCurrentSubagent = currentSubagent.tools.some(
              (st) => st.server === (isSystemTool ? "system" : server?.name) && st.toolName === toolName
            );
          }
        }
      }
      
      // Tool is selected based on context:
      // - In Tools folder: if it's in selectedTools OR suggestedTools
      // - In Subagent folder: if it's in that subagent's tools
      const isSelected = isInSubagentContext 
        ? isInCurrentSubagent 
        : (isInSelectedTools || isInSuggestedTools);
      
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

      // Handle toggle for system tools and subagent context
      const handleToggle = (e: React.MouseEvent) => {
        e.stopPropagation();
        
        if (isInSubagentContext) {
          // Toggle in subagent context
          const subagentIdMatch = item.id.match(/^subagent-([^-]+(?:-[^-]+)*?)-tool-/);
          if (subagentIdMatch && onSubagentsChange) {
            const subagentId = subagentIdMatch[1];
            const currentSubagent = selectedSubagents.find(sa => sa.id === subagentId);
            if (currentSubagent) {
              let toolToToggle: SelectedTool;
              if ('toolName' in toolData) {
                toolToToggle = toolData as SelectedTool;
              } else if (server) {
                const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
                const providerKey = getNangoProviderKey(server.name);
                toolToToggle = {
                  server: isSystemTool ? "system" : server.name,
                  toolName: toolName,
                  description: (toolData as MCPTool).description || "",
                  inputSchema: (toolData as MCPTool).inputSchema || {},
                  requiresOAuth: server.metadata?.requires_auth || false,
                  oauthProvider: providerKey || undefined,
                  connected: connectionStatus.connected,
                };
              } else {
                return;
              }

              const hasTool = currentSubagent.tools.some(
                (st) => st.server === toolToToggle.server && st.toolName === toolToToggle.toolName
              );

              const updatedSubagents = selectedSubagents.map(subagent => {
                if (subagent.id === subagentId) {
                  if (hasTool) {
                    return {
                      ...subagent,
                      tools: subagent.tools.filter(
                        (st) => !(st.server === toolToToggle.server && st.toolName === toolToToggle.toolName)
                      ),
                    };
                  } else {
                    return {
                      ...subagent,
                      tools: [...subagent.tools, toolToToggle],
                    };
                  }
                }
                return subagent;
              });
              onSubagentsChange(updatedSubagents);
            }
          }
        } else if (isSystemTool && 'toolName' in toolData) {
          // Toggle selection for system tools in Tools folder context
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
            // If this was a dismissed suggested tool, remove it from dismissed set
            const toolKey = `${toolToToggle.server}-${toolToToggle.toolName}`;
            if (dismissedSuggestedTools.has(toolKey)) {
              setDismissedSuggestedTools(prev => {
                const next = new Set(prev);
                next.delete(toolKey);
                return next;
              });
            }
          }
        } else if (server) {
          // Regular MCP tools in Tools folder context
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
            onClick={(e) => handleToggle(e)}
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
                
                // Determine the tool to remove
                let toolToRemove: SelectedTool;
                if ('toolName' in toolData) {
                  toolToRemove = toolData as SelectedTool;
                } else if (server) {
                  // For MCPTool, convert to SelectedTool
                  const connectionStatus = connectionsStatus[server.name] || { connected: false, providerKey: null };
                  const providerKey = getNangoProviderKey(server.name);
                  toolToRemove = {
                    server: isSystemTool ? "system" : server.name,
                    toolName: toolName,
                    description: (toolData as MCPTool).description || "",
                    inputSchema: (toolData as MCPTool).inputSchema || {},
                    requiresOAuth: server.metadata?.requires_auth || false,
                    oauthProvider: providerKey || undefined,
                    connected: connectionStatus.connected,
                  };
                } else {
                  return; // Can't determine tool, exit early
                }

                const toolServer = toolToRemove.server;
                const toolNameToRemove = toolToRemove.toolName;
                const toolKey = `${toolServer}-${toolNameToRemove}`;

                if (isInSubagentContext) {
                  // Remove from the specific subagent's tools only
                  const subagentIdMatch = item.id.match(/^subagent-([^-]+(?:-[^-]+)*?)-tool-/);
                  if (subagentIdMatch && onSubagentsChange) {
                    const subagentId = subagentIdMatch[1];
                    const updatedSubagents = selectedSubagents.map(subagent => {
                      if (subagent.id === subagentId) {
                        return {
                          ...subagent,
                          tools: subagent.tools.filter(
                            (st) => !(st.server === toolServer && st.toolName === toolNameToRemove)
                          ),
                        };
                      }
                      return subagent;
                    });
                    onSubagentsChange(updatedSubagents);
                  }
                } else {
                  // Remove from selectedTools (Tools folder context)
                  const isInSelectedTools = selectedTools.some(
                    (st) => st.server === toolServer && st.toolName === toolNameToRemove
                  );
                  if (isInSelectedTools) {
                    onToolsChange(selectedTools.filter(
                      (st) => !(st.server === toolServer && st.toolName === toolNameToRemove)
                    ));
                  }

                  // If tool is only in suggestedTools (not in selectedTools), dismiss it
                  const isInSuggestedTools = suggestedTools.some(
                    (st) => st.server === toolServer && st.toolName === toolNameToRemove
                  );
                  if (isInSuggestedTools && !isInSelectedTools) {
                    setDismissedSuggestedTools(prev => new Set([...prev, toolKey]));
                  }
                }

                // Clear selection if this was the selected tool
                if (selectedTool && selectedTool.server === toolServer && selectedTool.toolName === toolNameToRemove) {
                  onToolSelect?.(null);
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
                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setEditingSubagent(subagent);
                    }}
                    className="p-1 hover:bg-blue-100 rounded transition-colors"
                    title="Edit subagent"
                  >
                    <Edit2 size={12} className="text-blue-600" />
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onSubagentsChange(selectedSubagents.filter(sa => sa.id !== subagent.id));
                    }}
                    className="p-1 hover:bg-red-100 rounded transition-colors"
                    title="Remove subagent"
                  >
                    <X size={12} className="text-red-600" />
                  </button>
                </div>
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
        {serversLoading || toolsLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 size={20} className="text-gray-400 animate-spin" />
          </div>
        ) : explorerItems.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <Bot size={32} className="text-gray-300 mb-2" />
            <p className="text-sm text-gray-500">No tools available</p>
          </div>
        ) : (
          <div className="space-y-0.5">
            {explorerItems.map((item) => renderItem(item))}
            {allToolsToShow.length === 0 && suggestedTools.length === 0 && selectedSubagents.length === 0 && (
              <div className="flex flex-col items-center justify-center py-6 text-center px-4 mt-4">
                <p className="text-xs text-gray-400">Describe your agent in the chat to get tool suggestions, or click the + button above to add tools</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Server Browser Modal */}
      {showServerBrowser && (
        <MCPServerBrowser
          isOpen={showServerBrowser}
          onClose={() => {
            setShowServerBrowser(false);
            setBrowserTargetFolder(null);
          }}
          selectedTools={browserTargetFolder === "subagents" ? [] : (Array.isArray(selectedTools) ? selectedTools : [])}
          selectedSubagents={selectedSubagents}
          onToolsChange={(newTools) => {
            const currentTargetFolder = browserTargetFolderRef.current || browserTargetFolder;
            
            if (currentTargetFolder === "tools") {
              // Ensure we always pass an array
              const toolsArray = Array.isArray(newTools) ? newTools : [];
              onToolsChange(toolsArray);

              setExpandedFolders(prev => new Set([...prev, "tools"]));
            } else if (currentTargetFolder === "subagents" && onSubagentsChange) {
              const allExistingTools = new Set<string>();
              selectedSubagents.forEach(sa => {
                sa.tools.forEach(t => allExistingTools.add(`${t.server}-${t.toolName}`));
              });

              const newlyAddedTools = newTools.filter(
                (tool) => !allExistingTools.has(`${tool.server}-${tool.toolName}`)
              );
              
              if (newlyAddedTools.length > 0) {
                const toolsByServer = new Map<string, SelectedTool[]>();
                newlyAddedTools.forEach((tool) => {
                  if (!toolsByServer.has(tool.server)) {
                    toolsByServer.set(tool.server, []);
                  }
                  toolsByServer.get(tool.server)!.push(tool);
                });

                const existingSubagentsByServer = new Map<string, SelectedSubagent>();
                selectedSubagents.forEach((subagent) => {
                  if (subagent.tools.length > 0) {
                    const primaryServer = subagent.tools[0].server;
                    if (!existingSubagentsByServer.has(primaryServer)) {
                      existingSubagentsByServer.set(primaryServer, subagent);
                    }
                  }
                });

                const updatedSubagents = [...selectedSubagents];
                toolsByServer.forEach((tools, serverName) => {
                  const existingSubagent = existingSubagentsByServer.get(serverName);
                  
                  if (existingSubagent) {
                    const existingToolKeys = new Set(
                      existingSubagent.tools.map(t => `${t.server}-${t.toolName}`)
                    );
                    
                    const toolsToAdd = tools.filter(
                      tool => !existingToolKeys.has(`${tool.server}-${tool.toolName}`)
                    );
                    
                    if (toolsToAdd.length > 0) {
                      const index = updatedSubagents.findIndex(sa => sa.id === existingSubagent.id);
                      if (index !== -1) {
                        updatedSubagents[index] = {
                          ...updatedSubagents[index],
                          tools: [...updatedSubagents[index].tools, ...toolsToAdd],
                        };
                      }
                    }
                  } else {
                    const serverDisplayName = serverName.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());
                    const newSubagent: SelectedSubagent = {
                      id: `subagent-${Date.now()}-${serverName}`,
                      name: `${serverDisplayName} Subagent`,
                      description: `Subagent for managing ${serverDisplayName} operations`,
                      system_prompt: `You are a specialized subagent for ${serverDisplayName}. Handle all ${serverDisplayName}-related tasks efficiently.`,
                      tools: tools,
                    };
                    updatedSubagents.push(newSubagent);
                  }
                });

                onSubagentsChange(updatedSubagents);
                setExpandedFolders(prev => new Set([...prev, "subagents"]));
              }
            } else {
              setBrowserTargetFolder("tools");
              browserTargetFolderRef.current = "tools";
              onToolsChange(newTools);
            }
          }}
        />
      )}

      {/* Subagent Configuration Modal - for both creating new and editing existing */}
      {onSubagentsChange && (editingSubagent || showSubagentModal) && (
        <SubagentConfigurationModal
          isOpen={!!editingSubagent || showSubagentModal}
          onClose={() => {
            setEditingSubagent(null);
            setShowSubagentModal(false);
          }}
          subagent={editingSubagent}
          onSave={(updatedSubagent) => {
            const index = selectedSubagents.findIndex(sa => sa.id === updatedSubagent.id);
            if (index !== -1) {
              // Update existing subagent
              const updated = [...selectedSubagents];
              updated[index] = updatedSubagent;
              onSubagentsChange(updated);
            } else {
              // Add new subagent
              onSubagentsChange([...selectedSubagents, updatedSubagent]);
              // Auto-expand subagents folder when adding a new subagent
              setExpandedFolders(prev => new Set([...prev, "subagents"]));
            }
            setEditingSubagent(null);
            setShowSubagentModal(false);
          }}
          existingSubagents={selectedSubagents}
        />
      )}
    </div>
  );
}

