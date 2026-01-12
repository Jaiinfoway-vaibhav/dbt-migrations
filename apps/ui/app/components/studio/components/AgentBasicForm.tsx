import { FC, useMemo, useEffect } from "react";
import { FileText, Shield, Upload } from "lucide-react";
import HILRuleBuilder, { HILCustomRule } from "./HILRuleBuilder";
import { SelectedTool } from "../AgentBuilderExplorer";

interface AgentBasicFormProps {
    agentName: string;
    agentDescription: string;
    systemPrompt: string;
    llmProvider: "openrouter" | "openai" | "anthropic";
    llmModel: string;
    inputPlaceholder?: string;
    conversationStarter?: string;
    enableCitations?: boolean;
    enableKnowledgeBase?: boolean;
    allowFileUploads?: boolean;
    allowedFileTypes?: string[];
    enableHIL?: boolean;
    criticalTools?: string[];
    hilTimeoutSeconds?: number;
    hilApprovalMode?: "smart" | "always";
    hilCustomRules?: HILCustomRule[];
    hilSmartApprovalEnabled?: boolean;
    hilSmartApprovalConfidenceThreshold?: number;
    selectedTools?: SelectedTool[];
    onAgentNameChange: (value: string) => void;
    onAgentDescriptionChange: (value: string) => void;
    onSystemPromptChange: (value: string) => void;
    onLlmProviderChange: (value: "openrouter" | "openai" | "anthropic") => void;
    onLlmModelChange: (value: string) => void;
    onInputPlaceholderChange?: (value: string) => void;
    onConversationStarterChange?: (value: string) => void;
    onEnableCitationsChange?: (value: boolean) => void;
    onEnableKnowledgeBaseChange?: (value: boolean) => void;
    onAllowFileUploadsChange?: (value: boolean) => void;
    onAllowedFileTypesChange?: (types: string[]) => void;
    onEnableHILChange?: (value: boolean) => void;
    onCriticalToolsChange?: (tools: string[]) => void;
    onHilTimeoutSecondsChange?: (seconds: number) => void;
    onHilApprovalModeChange?: (mode: "smart" | "always") => void;
    onHilCustomRulesChange?: (rules: HILCustomRule[]) => void;
    onHilSmartApprovalEnabledChange?: (enabled: boolean) => void;
    onHilSmartApprovalConfidenceThresholdChange?: (threshold: number) => void;
    modelOptions: Record<"openrouter" | "openai" | "anthropic", Array<{ value: string; label: string }>>;
}

const AgentBasicForm: FC<AgentBasicFormProps> = ({
    agentName,
    agentDescription,
    systemPrompt,
    llmProvider,
    llmModel,
    inputPlaceholder = "",
    conversationStarter = "",
    enableCitations = false,
    enableKnowledgeBase = false,
    allowFileUploads = false,
    allowedFileTypes = [],
    enableHIL = false,
    criticalTools = [],
    hilTimeoutSeconds = 300,
    hilApprovalMode = "smart",
    hilCustomRules = [],
    hilSmartApprovalEnabled = false,
    hilSmartApprovalConfidenceThreshold = 0.8,
    onAgentNameChange,
    onAgentDescriptionChange,
    onSystemPromptChange,
    onLlmProviderChange,
    onLlmModelChange,
    onInputPlaceholderChange,
    onConversationStarterChange,
    onEnableCitationsChange,
    onEnableKnowledgeBaseChange,
    onAllowFileUploadsChange,
    onAllowedFileTypesChange,
    onEnableHILChange,
    onCriticalToolsChange,
    onHilTimeoutSecondsChange,
    onHilApprovalModeChange,
    onHilCustomRulesChange,
    onHilSmartApprovalEnabledChange,
    onHilSmartApprovalConfidenceThresholdChange,
    modelOptions,
    selectedTools = [],
}) => {
    const FILE_TYPE_OPTIONS = [
        { value: "pdf", label: "PDF", category: "Documents" },
        { value: "docx", label: "DOCX", category: "Documents" },
        { value: "txt", label: "TXT", category: "Documents" },
        { value: "md", label: "Markdown", category: "Documents" },
        { value: "html", label: "HTML", category: "Documents" },
        { value: "jpg", label: "JPG", category: "Images" },
        { value: "jpeg", label: "JPEG", category: "Images" },
        { value: "png", label: "PNG", category: "Images" },
        { value: "gif", label: "GIF", category: "Images" },
        { value: "xlsx", label: "XLSX", category: "Spreadsheets" },
        { value: "csv", label: "CSV", category: "Spreadsheets" },
        { value: "json", label: "JSON", category: "Data" },
        { value: "xml", label: "XML", category: "Data" },
    ];

    const handleFileTypeToggle = (fileType: string) => {
        if (!onAllowedFileTypesChange) return;
        const newTypes = allowedFileTypes.includes(fileType)
            ? allowedFileTypes.filter(t => t !== fileType)
            : [...allowedFileTypes, fileType];
        onAllowedFileTypesChange(newTypes);
    };

    // Generate dynamic tool list from selectedTools
    const availableTools = useMemo(() => {
        return selectedTools.map(tool => {
            const category = tool.server === "system" 
                ? "System" 
                : tool.server.replace("-mcp", "").replace(/-/g, " ").replace(/\b\w/g, l => l.toUpperCase());
            return {
                value: tool.toolName,
                label: tool.toolName,
                description: tool.description,
                server: tool.server,
                category,
            };
        });
    }, [selectedTools]);

    // Group tools by category/server
    const groupedTools = useMemo(() => {
        const groups = new Map<string, typeof availableTools>();
        availableTools.forEach(tool => {
            if (!groups.has(tool.category)) {
                groups.set(tool.category, []);
            }
            groups.get(tool.category)!.push(tool);
        });
        return Array.from(groups.entries()).sort((a, b) => a[0].localeCompare(b[0]));
    }, [availableTools]);

    // Tool options for HILRuleBuilder
    const toolOptionsForRules = useMemo(() => {
        return availableTools.map(tool => ({
            value: tool.value,
            label: tool.label,
            description: tool.description,
            server: tool.server,
        }));
    }, [availableTools]);

    // Remove tools from criticalTools if they're no longer in selectedTools
    useEffect(() => {
        if (onCriticalToolsChange && criticalTools.length > 0) {
            const availableToolNames = new Set(availableTools.map(t => t.value));
            const invalidTools = criticalTools.filter(tool => !availableToolNames.has(tool));
            if (invalidTools.length > 0) {
                const cleanedTools = criticalTools.filter(tool => availableToolNames.has(tool));
                onCriticalToolsChange(cleanedTools);
            }
        }
    }, [availableTools, criticalTools, onCriticalToolsChange]);
    return (
        <>
            {/* Agent Name */}
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Agent Name</label>
                <input
                    type="text"
                    placeholder="My Agent"
                    value={agentName}
                    onChange={(e) => onAgentNameChange(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                />
            </div>

            {/* Description */}
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                <textarea
                    placeholder="What does this agent do?"
                    value={agentDescription}
                    onChange={(e) => onAgentDescriptionChange(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none"
                    rows={3}
                />
            </div>

            {/* System Prompt */}
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">System Prompt</label>
                <textarea
                    placeholder="You are a helpful assistant..."
                    value={systemPrompt}
                    onChange={(e) => onSystemPromptChange(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none font-mono"
                    rows={6}
                />
            </div>

            {/* Input Placeholder */}
            {onInputPlaceholderChange && (
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                        Input Placeholder
                        <span className="text-xs text-gray-500 ml-2">(Shown in the input field when empty)</span>
                    </label>
                    <input
                        type="text"
                        placeholder="e.g., Ask me anything about your emails..."
                        value={inputPlaceholder}
                        onChange={(e) => onInputPlaceholderChange(e.target.value)}
                        className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                    />
                </div>
            )}

            {/* Conversation Starter */}
            {onConversationStarterChange && (
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                        Conversation Starter
                        <span className="text-xs text-gray-500 ml-2">(Suggested first message for users)</span>
                    </label>
                    <textarea
                        placeholder="e.g., Hi! I can help you manage your emails. What would you like to do?"
                        value={conversationStarter}
                        onChange={(e) => onConversationStarterChange(e.target.value)}
                        className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none"
                        rows={2}
                    />
                </div>
            )}

            {/* LLM Configuration */}
            <div className="grid grid-cols-2 gap-4">
                {/* LLM Provider */}
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">LLM Provider</label>
                    <select
                        value={llmProvider}
                        onChange={(e) => onLlmProviderChange(e.target.value as "openrouter" | "openai" | "anthropic")}
                        className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                    >
                        <option value="openrouter">OpenRouter</option>
                        <option value="openai">OpenAI</option>
                        <option value="anthropic">Anthropic</option>
                    </select>
                </div>

                {/* Model */}
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Model</label>
                    <select
                        value={llmModel}
                        onChange={(e) => onLlmModelChange(e.target.value)}
                        className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                    >
                        {modelOptions[llmProvider].map((option) => (
                            <option key={option.value} value={option.value}>
                                {option.label}
                            </option>
                        ))}
                    </select>
                </div>
            </div>

            {/* Knowledge Base Toggle */}
            {onEnableKnowledgeBaseChange !== undefined && (
                <div className="flex items-center justify-between p-4 bg-gradient-to-r from-blue-50 to-cyan-50 rounded-xl border border-blue-100">
                    <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                            <FileText size={16} className="text-blue-600" />
                            <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                Enable Knowledge Base
                            </label>
                        </div>
                        <p className="text-xs text-gray-600">
                            Allow agent to search and use documents from knowledge base
                        </p>
                    </div>
                    <button
                        type="button"
                        onClick={() => onEnableKnowledgeBaseChange?.(!enableKnowledgeBase)}
                        className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 ${
                            enableKnowledgeBase ? "bg-blue-600" : "bg-gray-300"
                        }`}
                        role="switch"
                        aria-checked={enableKnowledgeBase}
                    >
                        <span
                            className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                enableKnowledgeBase ? "translate-x-6" : "translate-x-1"
                            }`}
                        />
                    </button>
                </div>
            )}

            {/* Citations Toggle */}
            {onEnableCitationsChange !== undefined && (
                <div className="flex items-center justify-between p-4 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-xl border border-indigo-100">
                    <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                            <FileText size={16} className="text-indigo-600" />
                            <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                Enable Citations
                            </label>
                        </div>
                        <p className="text-xs text-gray-600">
                            Show source citations in agent responses when using knowledge base
                        </p>
                    </div>
                    <button
                        type="button"
                        onClick={() => onEnableCitationsChange?.(!enableCitations)}
                        className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 ${
                            enableCitations ? "bg-indigo-600" : "bg-gray-300"
                        }`}
                        role="switch"
                        aria-checked={enableCitations}
                    >
                        <span
                            className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                enableCitations ? "translate-x-6" : "translate-x-1"
                            }`}
                        />
                    </button>
                </div>
            )}

            {/* File Upload Toggle */}
            {onAllowFileUploadsChange !== undefined && (
                <div className="space-y-3">
                    <div className="flex items-center justify-between p-4 bg-gradient-to-r from-green-50 to-emerald-50 rounded-xl border border-green-100">
                        <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                                <Upload size={16} className="text-green-600" />
                                <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                    Allow File Uploads
                                </label>
                            </div>
                            <p className="text-xs text-gray-600">
                                Allow users to upload files during chat with this agent
                            </p>
                        </div>
                        <button
                            type="button"
                            onClick={() => onAllowFileUploadsChange?.(!allowFileUploads)}
                            className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-2 ${
                                allowFileUploads ? "bg-green-600" : "bg-gray-300"
                            }`}
                            role="switch"
                            aria-checked={allowFileUploads}
                        >
                            <span
                                className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                    allowFileUploads ? "translate-x-6" : "translate-x-1"
                                }`}
                            />
                        </button>
                    </div>

                    {/* File Type Selection */}
                    {allowFileUploads && onAllowedFileTypesChange && (
                        <div className="p-4 bg-gray-50 rounded-xl border border-gray-200">
                            <label className="block text-sm font-medium text-gray-700 mb-3">
                                Allowed File Types
                            </label>
                            <div className="space-y-3">
                                {["Documents", "Images", "Spreadsheets", "Data"].map((category) => {
                                    const categoryTypes = FILE_TYPE_OPTIONS.filter(opt => opt.category === category);
                                    if (categoryTypes.length === 0) return null;
                                    
                                    return (
                                        <div key={category}>
                                            <p className="text-xs font-medium text-gray-500 mb-2">{category}</p>
                                            <div className="flex flex-wrap gap-2">
                                                {categoryTypes.map((option) => (
                                                    <button
                                                        key={option.value}
                                                        type="button"
                                                        onClick={() => handleFileTypeToggle(option.value)}
                                                        className={`px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                                                            allowedFileTypes.includes(option.value)
                                                                ? "bg-green-100 border-green-300 text-green-700"
                                                                : "bg-white border-gray-300 text-gray-700 hover:bg-gray-50"
                                                        }`}
                                                    >
                                                        {option.label}
                                                    </button>
                                                ))}
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                            {allowedFileTypes.length === 0 && (
                                <p className="text-xs text-amber-600 mt-2">
                                    ⚠️ No file types selected. Users won&apos;t be able to upload any files.
                                </p>
                            )}
                        </div>
                    )}
                </div>
            )}

            {/* Human-in-the-Loop (HIL) Toggle */}
            {onEnableHILChange !== undefined && (
                <div className="space-y-3">
                    <div className="flex items-center justify-between p-4 bg-gradient-to-r from-amber-50 to-orange-50 rounded-xl border border-amber-100">
                        <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                                <Shield size={16} className="text-amber-600" />
                                <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                    Human-in-the-Loop (HIL)
                                </label>
                            </div>
                            <p className="text-xs text-gray-600">
                                Require user approval before executing critical actions
                            </p>
                        </div>
                        <button
                            type="button"
                            onClick={() => onEnableHILChange?.(!enableHIL)}
                            className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-amber-500 focus:ring-offset-2 ${
                                enableHIL ? "bg-amber-600" : "bg-gray-300"
                            }`}
                            role="switch"
                            aria-checked={enableHIL}
                        >
                            <span
                                className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                    enableHIL ? "translate-x-6" : "translate-x-1"
                                }`}
                            />
                        </button>
                    </div>

                    {/* Critical Tools Selection */}
                    {enableHIL && onCriticalToolsChange && (
                        <div className="p-4 bg-gray-50 rounded-xl border border-gray-200">
                            <div className="flex items-center justify-between mb-3">
                                <div>
                                    <label className="block text-sm font-medium text-gray-700">
                                        Critical Tools (Require Approval)
                                    </label>
                                    <p className="text-xs text-gray-600 mt-1">
                                        Select which tools require user approval before execution
                                    </p>
                                </div>
                                {criticalTools.length > 0 && (
                                    <span className="text-xs font-medium text-amber-600 bg-amber-100 px-2 py-1 rounded">
                                        {criticalTools.length} selected
                                    </span>
                                )}
                            </div>
                            
                            {availableTools.length === 0 ? (
                                <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg text-center">
                                    <p className="text-sm text-yellow-800 mb-1">No tools available</p>
                                    <p className="text-xs text-yellow-600">
                                        Add tools to your agent first, then mark them as critical for HIL
                                    </p>
                                </div>
                            ) : (
                                <div className="space-y-4 max-h-96 overflow-y-auto">
                                    {groupedTools.map(([category, tools]) => (
                                        <div key={category} className="space-y-2">
                                            <div className="flex items-center gap-2 pb-1 border-b border-gray-200">
                                                <span className="text-xs font-semibold text-gray-600 uppercase tracking-wide">
                                                    {category}
                                                </span>
                                                <span className="text-xs text-gray-400">
                                                    ({tools.length} {tools.length === 1 ? 'tool' : 'tools'})
                                                </span>
                                            </div>
                                            <div className="space-y-1.5 pl-2">
                                                {tools.map((tool) => (
                                                    <label
                                                        key={tool.value}
                                                        className="flex items-start gap-2 cursor-pointer p-1.5 rounded hover:bg-gray-100 transition-colors group"
                                                    >
                                                        <input
                                                            type="checkbox"
                                                            checked={criticalTools.includes(tool.value)}
                                                            onChange={(e) => {
                                                                const newTools = e.target.checked
                                                                    ? [...criticalTools, tool.value]
                                                                    : criticalTools.filter(t => t !== tool.value);
                                                                onCriticalToolsChange(newTools);
                                                            }}
                                                            className="w-4 h-4 text-amber-600 border-gray-300 rounded focus:ring-amber-500 mt-0.5 shrink-0"
                                                        />
                                                        <div className="flex-1 min-w-0">
                                                            <div className="flex items-center gap-2">
                                                                <span className="text-sm font-medium text-gray-900">
                                                                    {tool.label}
                                                                </span>
                                                                {tool.server !== "system" && (
                                                                    <span className="text-xs text-gray-400 truncate">
                                                                        ({tool.server.replace("-mcp", "")})
                                                                    </span>
                                                                )}
                                                            </div>
                                                            {tool.description && (
                                                                <p className="text-xs text-gray-500 mt-0.5 line-clamp-1">
                                                                    {tool.description}
                                                                </p>
                                                            )}
                                                        </div>
                                                    </label>
                                                ))}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                            
                            {criticalTools.length === 0 && availableTools.length > 0 && (
                                <p className="text-xs text-amber-600 mt-3 pt-3 border-t border-gray-200">
                                    ⚠️ No critical tools selected. HIL will not intercept any actions.
                                </p>
                            )}
                        </div>
                    )}

                    {/* HIL Approval Mode */}
                    {enableHIL && onHilApprovalModeChange && (
                        <div className="p-4 bg-gray-50 rounded-xl border border-gray-200">
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Approval Mode
                            </label>
                            <select
                                value={hilApprovalMode}
                                onChange={(e) => onHilApprovalModeChange?.(e.target.value as "smart" | "always")}
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            >
                                <option value="smart">Smart (Analyze arguments, only approve critical operations)</option>
                                <option value="always">Always (Require approval for all critical tool calls)</option>
                            </select>
                            <p className="text-xs text-gray-600 mt-1">
                                {hilApprovalMode === "smart" 
                                    ? "✅ Smart mode: Only SQL DELETE/UPDATE/INSERT, file writes, and destructive operations require approval. SELECT queries and read operations execute automatically."
                                    : "⚠️ Always mode: All calls to critical tools require approval, even read-only operations."}
                            </p>
                        </div>
                    )}

                    {/* Custom Approval Rules */}
                    {enableHIL && onHilCustomRulesChange && criticalTools.length > 0 && (
                        <div className="p-4 bg-gray-50 rounded-xl border border-gray-200">
                            <HILRuleBuilder
                                rules={hilCustomRules}
                                criticalTools={criticalTools}
                                availableTools={toolOptionsForRules}
                                onRulesChange={onHilCustomRulesChange}
                            />
                        </div>
                    )}

                    {/* Smart Auto-Approval */}
                    {enableHIL && onHilSmartApprovalEnabledChange && (
                        <div className="p-4 bg-gray-50 rounded-xl border border-gray-200">
                            <div className="flex items-center justify-between mb-3">
                                <div>
                                    <label className="block text-sm font-medium text-gray-900">
                                        Smart Auto-Approval
                                    </label>
                                    <p className="text-xs text-gray-600 mt-1">
                                        Use AI to automatically approve safe actions without human interruption
                                    </p>
                                </div>
                                <button
                                    type="button"
                                    onClick={() => onHilSmartApprovalEnabledChange?.(!hilSmartApprovalEnabled)}
                                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-amber-500 focus:ring-offset-2 ${
                                        hilSmartApprovalEnabled ? "bg-amber-600" : "bg-gray-300"
                                    }`}
                                    role="switch"
                                    aria-checked={hilSmartApprovalEnabled}
                                >
                                    <span
                                        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                                            hilSmartApprovalEnabled ? "translate-x-6" : "translate-x-1"
                                        }`}
                                    />
                                </button>
                            </div>

                            {hilSmartApprovalEnabled && onHilSmartApprovalConfidenceThresholdChange && (
                                <div className="mt-4 pt-4 border-t border-gray-200">
                                    <label className="block text-xs font-medium text-gray-700 mb-2">
                                        Confidence Threshold: {(hilSmartApprovalConfidenceThreshold * 100).toFixed(0)}%
                                    </label>
                                    <input
                                        type="range"
                                        min="0.5"
                                        max="1.0"
                                        step="0.05"
                                        value={hilSmartApprovalConfidenceThreshold}
                                        onChange={(e) =>
                                            onHilSmartApprovalConfidenceThresholdChange?.(parseFloat(e.target.value))
                                        }
                                        className="w-full"
                                    />
                                    <p className="text-xs text-gray-600 mt-1">
                                        Higher threshold = more conservative (only very safe actions auto-approved)
                                    </p>
                                </div>
                            )}
                        </div>
                    )}

                    {/* HIL Timeout */}
                    {enableHIL && onHilTimeoutSecondsChange && (
                        <div className="p-4 bg-gray-50 rounded-xl border border-gray-200">
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Approval Timeout (seconds)
                            </label>
                            <input
                                type="number"
                                min="60"
                                max="3600"
                                step="60"
                                value={hilTimeoutSeconds}
                                onChange={(e) => onHilTimeoutSecondsChange?.(parseInt(e.target.value) || 300)}
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            />
                            <p className="text-xs text-gray-600 mt-1">
                                Actions will be auto-rejected if no response is received within this time (default: 5 minutes)
                            </p>
                        </div>
                    )}
                </div>
            )}
        </>
    );
};

export default AgentBasicForm;

