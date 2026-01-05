import { FC } from "react";
import { FileText } from "lucide-react";

interface AgentBasicFormProps {
    agentName: string;
    agentDescription: string;
    systemPrompt: string;
    llmProvider: "openrouter" | "openai" | "anthropic";
    llmModel: string;
    inputPlaceholder?: string;
    conversationStarter?: string;
    enableCitations?: boolean;
    onAgentNameChange: (value: string) => void;
    onAgentDescriptionChange: (value: string) => void;
    onSystemPromptChange: (value: string) => void;
    onLlmProviderChange: (value: "openrouter" | "openai" | "anthropic") => void;
    onLlmModelChange: (value: string) => void;
    onInputPlaceholderChange?: (value: string) => void;
    onConversationStarterChange?: (value: string) => void;
    onEnableCitationsChange?: (value: boolean) => void;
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
    onAgentNameChange,
    onAgentDescriptionChange,
    onSystemPromptChange,
    onLlmProviderChange,
    onLlmModelChange,
    onInputPlaceholderChange,
    onConversationStarterChange,
    onEnableCitationsChange,
    modelOptions,
}) => {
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
        </>
    );
};

export default AgentBasicForm;

