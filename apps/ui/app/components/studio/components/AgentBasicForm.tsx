import { FC } from "react";
import { FileText, Upload } from "lucide-react";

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
    modelOptions,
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
                                    ⚠️ No file types selected. Users won't be able to upload any files.
                                </p>
                            )}
                        </div>
                    )}
                </div>
            )}
        </>
    );
};

export default AgentBasicForm;

