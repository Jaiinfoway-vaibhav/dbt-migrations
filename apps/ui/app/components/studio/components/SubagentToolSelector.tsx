"use client";

import { FC, useState, useMemo } from "react";
import { X, Search, Wrench, Database, FileText, CheckCircle2, Circle } from "lucide-react";
import { SelectedTool } from "../AgentBuilderExplorer";
import MCPServerBrowser from "../MCPServerBrowser";
import { useSelector } from "react-redux";
import { RootState } from "@/lib/store/store";

interface SubagentToolSelectorProps {
  selectedTools: SelectedTool[];
  onToolsChange: (tools: SelectedTool[]) => void;
}

type ToolType = "mcp" | "custom" | "filesystem";

const SubagentToolSelector: FC<SubagentToolSelectorProps> = ({
  selectedTools,
  onToolsChange,
}) => {
  const [activeTab, setActiveTab] = useState<ToolType>("mcp");
  const [searchQuery, setSearchQuery] = useState("");
  const [showMCPBrowser, setShowMCPBrowser] = useState(false);

  // Get tools from Redux store
  const customToolsFromStore = useSelector((state: RootState) => state.studioTools.customTools);
  const filesystemToolsFromStore = useSelector((state: RootState) => state.studioTools.filesystemTools);

  const customTools = useMemo(() => {
    return customToolsFromStore.map(tool => ({
      name: tool.name,
      description: tool.description,
    }));
  }, [customToolsFromStore]);

  const filesystemTools = useMemo(() => {
    return filesystemToolsFromStore.map(tool => ({
      name: tool.name,
      description: tool.description,
    }));
  }, [filesystemToolsFromStore]);

  const filteredTools = useMemo(() => {
    const query = searchQuery.toLowerCase();
    switch (activeTab) {
      case "custom":
        return customTools.filter(tool => tool.name.toLowerCase().includes(query));
      case "filesystem":
        return filesystemTools.filter(tool => 
          tool.name.toLowerCase().includes(query) || 
          tool.description.toLowerCase().includes(query)
        );
      default:
        return [];
    }
  }, [activeTab, searchQuery, customTools, filesystemTools]);

  const isToolSelected = (toolName: string, server: string = "system"): boolean => {
    return selectedTools.some(t => t.toolName === toolName && t.server === server);
  };

  const handleToolToggle = (toolName: string, server: string = "system", description: string = "") => {
    if (isToolSelected(toolName, server)) {
      onToolsChange(selectedTools.filter(t => !(t.toolName === toolName && t.server === server)));
    } else {
      onToolsChange([
        ...selectedTools,
        {
          toolName,
          server,
          description,
          inputSchema: {},
          requiresOAuth: false,
          connected: false,
        },
      ]);
    }
  };

  const handleRemoveTool = (toolToRemove: SelectedTool) => {
    onToolsChange(selectedTools.filter(t => 
      !(t.toolName === toolToRemove.toolName && t.server === toolToRemove.server)
    ));
  };

  return (
    <div className="space-y-4">
      {/* Tabs */}
      <div className="flex gap-2 border-b border-gray-200">
        <button
          onClick={() => setActiveTab("mcp")}
          className={`px-4 py-2 text-sm font-medium transition-colors border-b-2 ${
            activeTab === "mcp"
              ? "text-indigo-600 border-indigo-600"
              : "text-gray-500 border-transparent hover:text-gray-700"
          }`}
        >
          MCP Tools
        </button>
        <button
          onClick={() => setActiveTab("custom")}
          className={`px-4 py-2 text-sm font-medium transition-colors border-b-2 ${
            activeTab === "custom"
              ? "text-indigo-600 border-indigo-600"
              : "text-gray-500 border-transparent hover:text-gray-700"
          }`}
        >
          Custom Tools
        </button>
        <button
          onClick={() => setActiveTab("filesystem")}
          className={`px-4 py-2 text-sm font-medium transition-colors border-b-2 ${
            activeTab === "filesystem"
              ? "text-indigo-600 border-indigo-600"
              : "text-gray-500 border-transparent hover:text-gray-700"
          }`}
        >
          Filesystem
        </button>
      </div>

      {/* Selected Tools */}
      {selectedTools.length > 0 && (
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-700">Selected Tools ({selectedTools.length})</label>
          <div className="space-y-1 max-h-32 overflow-y-auto border border-gray-200 rounded-lg p-2">
            {selectedTools.map((tool, index) => (
              <div
                key={`${tool.server}-${tool.toolName}-${index}`}
                className="flex items-center justify-between px-2 py-1.5 bg-gray-50 rounded text-sm group"
              >
                <div className="flex items-center gap-2 flex-1 min-w-0">
                  {tool.server === "system" && tool.toolName.startsWith("read_file") && <FileText size={14} className="text-blue-500 shrink-0" />}
                  {tool.server === "system" && tool.toolName.startsWith("write_file") && <FileText size={14} className="text-green-500 shrink-0" />}
                  {tool.server === "system" && !tool.toolName.includes("_file") && <Database size={14} className="text-purple-500 shrink-0" />}
                  {tool.server !== "system" && <Wrench size={14} className="text-indigo-500 shrink-0" />}
                  <span className="font-medium text-gray-900 truncate">{tool.toolName}</span>
                  {tool.server !== "system" && (
                    <span className="text-xs text-gray-500 truncate">{tool.server.replace("-mcp", "")}</span>
                  )}
                </div>
                <button
                  onClick={() => handleRemoveTool(tool)}
                  className="opacity-0 group-hover:opacity-100 p-1 hover:bg-red-100 rounded transition-opacity shrink-0"
                  title="Remove tool"
                >
                  <X size={14} className="text-red-600" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tool Selection Content */}
      <div className="space-y-3">
        {activeTab === "mcp" && (
          <div>
            <button
              onClick={() => setShowMCPBrowser(true)}
              className="w-full px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors flex items-center justify-center gap-2"
            >
              <Wrench size={16} />
              Browse MCP Tools
            </button>
          </div>
        )}

        {(activeTab === "custom" || activeTab === "filesystem") && (
          <>
            {/* Search */}
            <div className="relative">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                type="text"
                placeholder={`Search ${activeTab} tools...`}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>

            {/* Tools List */}
            {filteredTools.length === 0 ? (
              <div className="text-center py-8 text-gray-500 text-sm">
                No {activeTab} tools available
              </div>
            ) : (
              <div className="space-y-1 max-h-48 overflow-y-auto border border-gray-200 rounded-lg p-2">
                {filteredTools.map((tool) => {
                  const isSelected = isToolSelected(tool.name, "system");
                  return (
                    <button
                      key={tool.name}
                      onClick={() => handleToolToggle(tool.name, "system", tool.description)}
                      className="w-full flex items-center justify-between px-3 py-2 hover:bg-gray-50 rounded text-sm transition-colors group"
                    >
                      <div className="flex items-center gap-2 flex-1 min-w-0">
                        {activeTab === "filesystem" ? (
                          <FileText size={16} className="text-blue-500 shrink-0" />
                        ) : (
                          <Database size={16} className="text-purple-500 shrink-0" />
                        )}
                        <div className="flex-1 min-w-0 text-left">
                          <div className="font-medium text-gray-900 truncate">{tool.name}</div>
                          {tool.description && (
                            <div className="text-xs text-gray-500 truncate">{tool.description}</div>
                          )}
                        </div>
                      </div>
                      {isSelected ? (
                        <CheckCircle2 size={18} className="text-indigo-600 shrink-0" />
                      ) : (
                        <Circle size={18} className="text-gray-300 group-hover:text-gray-400 shrink-0" />
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </>
        )}
      </div>

      {/* MCP Browser Modal */}
      {showMCPBrowser && (
        <MCPServerBrowser
          isOpen={showMCPBrowser}
          onClose={() => setShowMCPBrowser(false)}
          selectedTools={selectedTools}
          onToolsChange={(newTools) => {
            onToolsChange(newTools);
            setShowMCPBrowser(false);
          }}
        />
      )}
    </div>
  );
};

export default SubagentToolSelector;

