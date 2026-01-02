import { FC, useState, useEffect, useRef } from "react";
import * as Icons from "lucide-react";
import FlashcardsView from "./FlashcardsView";
import ArchitectureView from "./ArchitectureView";
import ReportView from "./ReportView";
import QuizView from "./QuizView";
import {
    PanelRightClose,
    PanelRight,
    Pencil,
    FileText,
    MoreVertical,
    Play,
    RotateCw,
    Wrench,
    Settings,
    Link as LinkIcon,
    CheckCircle2,
    XCircle,
    ArrowLeft,
    Bot,
    Upload,
    Trash2,
    Loader2,
} from "lucide-react";
import { SelectedTool } from "./AgentBuilderExplorer";
import { useUser } from "@clerk/nextjs";
import Nango from "@nangohq/frontend";
import { createAgentDirect } from "@/lib/api/agent-factory";
import { useRouter } from "next/navigation";
import { useNangoConnections, getNangoProviderKey, type NangoConnection } from "@/lib/hooks/use-nango-connections";
import { useAgentDocuments, useUploadAgentDocument, useDeleteAgentDocument } from "@/lib/hooks/use-agent-documents";
import { useQueryClient } from "@tanstack/react-query";

interface StudioPanelProps {
    isCollapsed: boolean;
    onToggle: () => void;
    onNoteClick?: (viewName: string) => void;
    onItemClick?: (label: string) => void;
    pendingGenerationLabel?: string;
    hasSources: boolean;
    onMindMapNodeClick?: (nodeLabel: string, nodeData: any) => void;
    sidebarMode?: "sources" | "create-agent" | "agents" | "conversations";
    selectedTool?: SelectedTool | null;
    selectedTools?: SelectedTool[];
    selectedSubagents?: Array<{
        id: string;
        name: string;
        description: string;
        system_prompt: string;
        tools: SelectedTool[];
    }>;
    onToolSelect?: (tool: SelectedTool | null) => void;
    onAgentCreated?: (agentId: string) => void;
    suggestedAgentConfig?: {
        agent_name?: string;
        agent_description?: string;
        system_prompt?: string;
    } | null;
}

// Static configuration for studio items
const STUDIO_ITEMS = [
    { id: "audio", label: "Audio Overview", icon: "Volume2", color: "text-blue-500", bgColor: "bg-[#eff6ff]" },
    { id: "video", label: "Video Overview", icon: "Video", color: "text-green-600", bgColor: "bg-[#f0fdf4]" },
    { id: "mindmap", label: "Mind Map", icon: "Map", color: "text-rose-500", bgColor: "bg-[#fff1f2]" },
    { id: "reports", label: "Reports", icon: "FileText", color: "text-amber-600", bgColor: "bg-[#fffbeb]" },
    { id: "flashcards", label: "Flashcards", icon: "Layout", color: "text-orange-600", bgColor: "bg-[#fff7ed]" },
    { id: "quiz", label: "Quiz", icon: "HelpCircle", color: "text-blue-400", bgColor: "bg-[#f0f9ff]" },
    { id: "infographic", label: "Infographic", icon: "FileBarChart", color: "text-indigo-600", bgColor: "bg-[#f5f3ff]", isBeta: true },
    { id: "slidedeck", label: "Slide Deck", icon: "Presentation", color: "text-yellow-600", bgColor: "bg-[#fefce8]", isBeta: true },
];

// Supported languages for audio overview
const SUPPORTED_LANGUAGES = [
    "हिन्दी", "বাংলা", "ગુજરાતી", "ಕನ್ನಡ", "മലയാളം", "मराठी", "ਪੰਜਾਬੀ", "தமிழ்", "తెలుగు"
];

interface GeneratedNote {
    id: string;
    icon: string;
    title: string;
    subtitle: string;
    color: string;
    clickable: boolean;
    viewType: string;
}

const IconMapper = ({ name, size = 18, className = "" }: { name: string; size?: number; className?: string }) => {
    const IconComponent = (Icons as any)[name];
    if (!IconComponent) return null;
    return <IconComponent size={size} className={className} />;
};

const StudioPanel: FC<StudioPanelProps> = ({ 
    isCollapsed, 
    onToggle, 
    onNoteClick, 
    onItemClick, 
    pendingGenerationLabel, 
    hasSources, 
    onMindMapNodeClick,
    sidebarMode = "sources",
    selectedTool,
    selectedTools = [],
    selectedSubagents = [],
    onAgentCreated,
    onToolSelect,
    suggestedAgentConfig,
}) => {
    const [currentView, setCurrentView] = useState<'grid' | 'flashcards' | 'architecture' | 'report' | 'quiz'>('grid');
    const [generatingItems, setGeneratingItems] = useState<string[]>([]);
    const [notes, setNotes] = useState<GeneratedNote[]>([]);
    // This would be called by the parent after customization
    const startGeneration = (label: string) => {
        if (generatingItems.includes(label)) return;
        setGeneratingItems([...generatingItems, label]);

        setTimeout(() => {
            setGeneratingItems(prev => prev.filter(i => i !== label));

            const lowerLabel = label.toLowerCase();
            let viewType = 'architecture';
            if (lowerLabel.includes('flashcard')) viewType = 'flashcards';
            else if (lowerLabel.includes('report')) viewType = 'report';
            else if (lowerLabel.includes('quiz')) viewType = 'quiz';
            else if (lowerLabel.includes('audio')) viewType = 'audio';
            else if (lowerLabel.includes('video')) viewType = 'video';
            else if (lowerLabel.includes('infographic')) viewType = 'infographic';
            else if (lowerLabel.includes('slide deck')) viewType = 'slide_deck';

            const studioItem = STUDIO_ITEMS.find(i => i.label === label);
            const newNote: GeneratedNote = {
                id: Date.now().toString(),
                icon: studioItem?.icon || 'FileText',
                title: `${label} Output`,
                subtitle: "1 source · just now",
                color: studioItem?.color || 'text-blue-500',
                clickable: true,
                viewType: viewType
            };
            setNotes(prev => [newNote, ...prev]);
        }, 10000);
    };

    useEffect(() => {
        if (pendingGenerationLabel) {
            queueMicrotask(() => {
                startGeneration(pendingGenerationLabel);
            });
        }
    }, [pendingGenerationLabel]);

    const handleItemClick = (item: any) => {
        if (!hasSources) return;

        // For Mind Map, directly show the view without generation delay
        // It auto-generates from RAG data
        if (item.label === 'Mind Map') {
            setCurrentView('architecture');
            return;
        }

        onItemClick?.(item.label);
    };

   
    const handleNoteClick = (note: any) => {
        if (note.viewType === 'flashcards') setCurrentView('flashcards');
        else if (note.viewType === 'architecture') setCurrentView('architecture');
        else if (note.viewType === 'report') setCurrentView('report');
        else if (note.viewType === 'quiz') setCurrentView('quiz');
        else if (note.viewType === 'audio') onNoteClick?.('Audio');
        else if (note.viewType === 'video') onNoteClick?.('Video');
        else if (note.viewType === 'infographic') onNoteClick?.('Infographic');
        else if (note.viewType === 'slide_deck') onNoteClick?.('Slide Deck');
    };

    // Show agent builder configuration when in create-agent mode
    if (sidebarMode === "create-agent") {
        return (
            <AgentBuilderConfigPanel
                isCollapsed={isCollapsed}
                onToggle={onToggle}
                selectedTool={selectedTool}
                selectedTools={selectedTools}
                selectedSubagents={selectedSubagents}
                onAgentCreated={onAgentCreated}
                onToolSelect={onToolSelect}
                suggestedAgentConfig={suggestedAgentConfig}
            />
        );
    }

    if (isCollapsed) {
        return (
            <div className="w-12 bg-white border-l border-gray-200 flex flex-col items-center py-4 gap-4 transition-all duration-300 shrink-0">
                <button onClick={onToggle} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg">
                    <PanelRight size={20} />
                </button>
            </div>
        );
    }

    if (currentView !== 'grid') {
        return (
            <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
                <div className="flex items-center justify-between p-4 border-b border-gray-100 shrink-0">
                    <span className="font-semibold text-gray-700 truncate mr-2">Studio</span>
                    <button onClick={onToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                        <PanelRightClose size={18} />
                    </button>
                </div>
                <div className="flex-1 overflow-y-auto">
                    {currentView === 'flashcards' && <FlashcardsView onExpand={() => onNoteClick?.('Flashcards')} />}
                    {currentView === 'architecture' && (
                        <ArchitectureView
                            isModal={false}
                            onExpand={() => onNoteClick?.('Architecture')}
                            onNodeClick={(nodeId, nodeData) => {
                                if (onMindMapNodeClick && nodeData?.label) {
                                    onMindMapNodeClick(nodeData.label, nodeData);
                                }
                            }}
                        />
                    )}
                    {currentView === 'report' && <ReportView isModal={false} onExpand={() => onNoteClick?.('Report')} />}
                    {currentView === 'quiz' && <QuizView isModal={false} onExpand={() => onNoteClick?.('Quiz')} />}
                </div>
                <div
                    onClick={() => setCurrentView('grid')}
                    className="p-4 flex justify-center sticky bottom-0 bg-white border-t border-gray-50 flex-none z-10"
                >
                    <button className="bg-white border border-gray-200 text-gray-700 px-6 py-2 rounded-full font-medium flex items-center gap-2 shadow-sm hover:bg-gray-50 transition-all truncate max-w-full">
                        <Icons.ArrowLeft size={18} className="shrink-0" />
                        <span className="truncate">Back to Studio</span>
                    </button>
                </div>
            </div>
        );
    }

    return (
        <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-gray-100 shrink-0">
                <span className="font-semibold text-gray-700 truncate mr-2">Studio</span>
                <button onClick={onToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                    <PanelRightClose size={18} />
                </button>
            </div>

            <div className={`flex-1 overflow-y-auto p-3 space-y-3 min-h-0 overflow-x-hidden transition-all duration-500 ${!hasSources ? 'opacity-60 grayscale scale-[0.98]' : 'opacity-100 grayscale-0 scale-100'}`}>
                {/* Language Overview Banner */}
                <div className="bg-[#f0fdf4] border border-[#dcfce7] p-3 rounded-xl shrink-0">
                    <p className="text-xs text-[#166534] leading-relaxed break-words">
                        Create an <span className="font-semibold whitespace-nowrap">Audio Overview</span> in:
                        <span className="whitespace-normal">
                            {SUPPORTED_LANGUAGES.map((lang, i) => (
                                <span key={lang} className="text-blue-600 cursor-pointer hover:underline ml-1">
                                    {lang}{i < SUPPORTED_LANGUAGES.length - 1 ? "," : ""}
                                </span>
                            ))}
                        </span>
                    </p>
                </div>

                {/* Grid Area */}
                <div className="grid grid-cols-2 gap-2 shrink-0">
                    {STUDIO_ITEMS.map((item) => (
                        <StudioItem
                            key={item.id}
                            icon={<IconMapper name={item.icon} className={item.color} />}
                            label={item.label}
                            bgColor={item.bgColor}
                            isBeta={item.isBeta}
                            onClick={() => handleItemClick(item)}
                        />
                    ))}
                </div>

                {/* Notes/Feed items */}
                <div className="mt-4 space-y-3 min-h-0">
                    {hasSources ? (
                        <>
                            {generatingItems.map((itemLabel) => (
                                <GeneratingItem key={itemLabel} label={itemLabel} />
                            ))}
                            {notes.map((note: any) => (
                                <NoteItem
                                    key={note.id}
                                    icon={<IconMapper name={note.icon} className={note.color} />}
                                    title={note.title}
                                    subtitle={note.subtitle}
                                    onClick={() => handleNoteClick(note)}
                                />
                            ))}
                        </>
                    ) : (
                        notes.length === 0 && (
                            <div className="flex flex-col items-center justify-center py-8 text-center space-y-2 opacity-50">
                                <Icons.Zap size={32} className="text-gray-400" />
                                <p className="text-[11px] text-gray-500 font-medium px-4">
                                    Studio output will be saved here.<br />
                                    After adding sources, click to add Audio Overview, Guide, Mind Map, and more!
                                </p>
                            </div>
                        )
                    )}
                </div>
            </div>

            {/* Bottom Add Note Button */}
            <div className="p-4 flex justify-center sticky bottom-0 bg-white border-t border-gray-50 flex-none z-10">
                <button className="bg-black text-white px-6 py-2 rounded-full font-medium flex items-center gap-2 shadow-lg hover:bg-gray-800 transition-all truncate max-w-full">
                    <FileText size={18} className="shrink-0" />
                    <span className="truncate">Add note</span>
                </button>
            </div>
        </div>
    );
};

const GeneratingItem: FC<{ label: string }> = ({ label }) => (
    <div className="flex items-center gap-3 p-3 rounded-xl bg-gray-50 border border-transparent animate-pulse">
        <div className="p-2.5 bg-white rounded-full border border-gray-100 shadow-sm shrink-0">
            <RotateCw size={18} className="text-blue-500 animate-spin" />
        </div>
        <div className="flex-1 min-w-0">
            <h4 className="text-xs font-semibold text-gray-800 truncate">Generating {label}...</h4>
            <p className="text-[10px] text-gray-400 font-medium mt-0.5 truncate">Come back in a few minutes</p>
        </div>
    </div>
);

const StudioItem: FC<{ icon: React.ReactNode; label: string; bgColor: string; isBeta?: boolean; onClick?: () => void }> = ({ icon, label, bgColor, isBeta, onClick }) => {
    const hasPencil = !['Mind Map', 'Reports'].includes(label);

    return (
        <button
            onClick={onClick}
            className={`p-1 rounded-lg border border-gray-100 flex flex-col gap-1 group transition-all hover:shadow-md hover:border-gray-200 ${bgColor} min-w-0 text-left relative overflow-hidden h-16`}
        >
            <div className="flex justify-between items-start w-full gap-1">
                <div className="p-1 bg-white rounded-md shadow-sm border border-gray-50 flex items-center justify-center shrink-0 w-6 h-6">
                    {icon}
                </div>
                {hasPencil && (
                    <div className="p-0.5 bg-gray-100/50 rounded-md group-hover:bg-white transition-colors shrink-0 border border-transparent group-hover:border-gray-100">
                        <Pencil size={8} className="text-gray-500" />
                    </div>
                )}
            </div>
            <div className="flex items-center gap-1 min-w-0 w-full overflow-hidden">
                {isBeta && (
                    <span className="bg-[#000000] text-[6px] text-white px-0.5 py-0.5 rounded font-bold uppercase tracking-widest shrink-0">
                        BETA
                    </span>
                )}
                <span className="text-[10px] font-semibold text-gray-700 truncate leading-tight">{label}</span>
            </div>
        </button>
    );
};

const NoteItem: FC<{ icon: React.ReactNode; title: string; subtitle: string; onClick?: () => void }> = ({ icon, title, subtitle, onClick }) => {
    const [showMenu, setShowMenu] = useState(false);

    return (
        <div className="relative group min-w-0">
            <div
                className="flex items-center gap-3 py-2 px-1 hover:bg-gray-50 rounded-xl transition-colors cursor-pointer group min-w-0 border-b border-gray-50 last:border-0"
                onClick={onClick}
            >
                <div className="w-8 h-8 flex items-center justify-center shrink-0">
                    {icon}
                </div>
                <div className="flex-1 min-w-0">
                    <h4 className="text-xs font-semibold text-gray-800 truncate leading-tight">{title}</h4>
                    <p className="text-[10px] text-gray-400 font-medium mt-0.5 truncate uppercase tracking-tight">{subtitle}</p>
                </div>
                <div className="flex items-center gap-1 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button className="p-1 px-2.5 bg-blue-50 text-blue-600 rounded-full flex items-center justify-center hover:bg-blue-100 transition-colors shrink-0">
                        <Play size={10} fill="currentColor" />
                    </button>
                    <button
                        onClick={(e) => {
                            e.stopPropagation();
                            setShowMenu(!showMenu);
                        }}
                        className="p-1 text-gray-400 hover:text-gray-900 transition-colors shrink-0"
                    >
                        <MoreVertical size={16} />
                    </button>
                </div>
            </div>

            {showMenu && (
                <>
                    <div className="fixed inset-0 z-[60]" onClick={() => setShowMenu(false)} />
                    <div className="absolute right-0 top-full mt-1 bg-white border border-gray-100 rounded-2xl shadow-2xl py-2 w-48 z-[70] animate-in slide-in-from-top-2 duration-200">
                        {[
                            { label: 'Rename', icon: Pencil },
                            { label: 'Download', icon: Icons.Download },
                            { label: 'Share', icon: Icons.Share2 },
                            { label: 'Delete', icon: Icons.Trash2, color: 'text-rose-500' }
                        ].map((item: any, i) => (
                            <button
                                key={i}
                                className={`w-full flex items-center gap-3 px-4 py-2.5 text-xs font-bold hover:bg-gray-50 transition-colors ${item.color || 'text-gray-700'}`}
                            >
                                <item.icon size={14} />
                                {item.label}
                            </button>
                        ))}
                    </div>
                </>
            )}
        </div>
    );
};

// Agent Builder Configuration Panel
interface AgentBuilderConfigPanelProps {
    isCollapsed: boolean;
    onToggle: () => void;
    selectedTool?: SelectedTool | null;
    selectedTools?: SelectedTool[];
    selectedSubagents?: Array<{
        id: string;
        name: string;
        description: string;
        system_prompt: string;
        tools: SelectedTool[];
    }>;
    onAgentCreated?: (agentId: string) => void;
    onToolSelect?: (tool: SelectedTool | null) => void;
    suggestedAgentConfig?: {
        agent_name?: string;
        agent_description?: string;
        system_prompt?: string;
    } | null;
}

// Model options for each provider
const MODEL_OPTIONS: Record<"openrouter" | "openai" | "anthropic", Array<{ value: string; label: string }>> = {
    openrouter: [
        { value: "anthropic/claude-sonnet-4", label: "Claude Sonnet 4 (via OpenRouter)" },
        { value: "anthropic/claude-opus-4", label: "Claude Opus 4 (via OpenRouter)" },
        { value: "openai/gpt-4o", label: "GPT-4o (via OpenRouter)" },
        { value: "openai/gpt-4-turbo", label: "GPT-4 Turbo (via OpenRouter)" },
        { value: "openai/gpt-3.5-turbo", label: "GPT-3.5 Turbo (via OpenRouter)" },
        { value: "google/gemini-pro-1.5", label: "Gemini Pro 1.5 (via OpenRouter)" },
        { value: "meta-llama/llama-3.1-405b-instruct", label: "Llama 3.1 405B (via OpenRouter)" },
    ],
    openai: [
        { value: "gpt-4o", label: "GPT-4o" },
        { value: "gpt-4-turbo", label: "GPT-4 Turbo" },
        { value: "gpt-4", label: "GPT-4" },
        { value: "gpt-3.5-turbo", label: "GPT-3.5 Turbo" },
    ],
    anthropic: [
        { value: "claude-sonnet-4-20250514", label: "Claude Sonnet 4" },
        { value: "claude-opus-4-20250514", label: "Claude Opus 4" },
        { value: "claude-3-5-sonnet-20241022", label: "Claude 3.5 Sonnet" },
        { value: "claude-3-opus-20240229", label: "Claude 3 Opus" },
        { value: "claude-3-sonnet-20240229", label: "Claude 3 Sonnet" },
    ],
};

const AgentBuilderConfigPanel: FC<AgentBuilderConfigPanelProps> = ({
    isCollapsed,
    onToggle,
    selectedTool,
    selectedTools = [],
    selectedSubagents = [],
    onAgentCreated,
    onToolSelect,
    suggestedAgentConfig,
}) => {
    const { user } = useUser();
    const router = useRouter();
    const [connecting, setConnecting] = useState(false);
    const [agentName, setAgentName] = useState("");
    const [agentDescription, setAgentDescription] = useState("");
    const [systemPrompt, setSystemPrompt] = useState("");
    const [llmProvider, setLlmProvider] = useState<"openrouter" | "openai" | "anthropic">("openrouter");
    const [llmModel, setLlmModel] = useState("anthropic/claude-sonnet-4");
    const [isCreating, setIsCreating] = useState(false);
    
    // Connection mappings: maps MCP server name to selected connection ID
    const [connectionMappings, setConnectionMappings] = useState<Record<string, string>>({});
    
    // Agent ID for knowledge base (set after agent creation)
    const [createdAgentId, setCreatedAgentId] = useState<string | null>(null);
    
    // File upload state
    const [dragActive, setDragActive] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);
    
    // Knowledge base source type: "upload" or "mcp"
    const [knowledgeBaseSource, setKnowledgeBaseSource] = useState<"upload" | "mcp" | null>(null);
    
    // Fetch user's Nango connections
    const { data: connections = [], refetch: refetchConnections } = useNangoConnections();
    const queryClient = useQueryClient();
    
    // Fetch agent documents if agent is created
    const { data: agentDocuments = [], isLoading: isLoadingDocuments } = useAgentDocuments(createdAgentId);
    const uploadMutation = useUploadAgentDocument();
    const deleteMutation = useDeleteAgentDocument();

    // Update model when provider changes
    useEffect(() => {
        const defaultModels: Record<"openrouter" | "openai" | "anthropic", string> = {
            openrouter: "anthropic/claude-sonnet-4",
            openai: "gpt-4o",
            anthropic: "claude-sonnet-4-20250514",
        };
        
        // Only update if current model is not in the new provider's options
        const currentModelExists = MODEL_OPTIONS[llmProvider].some(opt => opt.value === llmModel);
        if (!currentModelExists) {
            setLlmModel(defaultModels[llmProvider]);
        }
    }, [llmProvider, llmModel]);

    // Log when component receives props
    useEffect(() => {
        console.log("🔍 [AgentConfig] Component received suggestedAgentConfig:", suggestedAgentConfig);
        console.log("🔍 [AgentConfig] Current form state:", { agentName, agentDescription, systemPrompt });
    }, [suggestedAgentConfig, agentName, agentDescription, systemPrompt]);

    // Autofill form when suggested agent config is available
    useEffect(() => {
        console.log("🔍 [AgentConfig] useEffect triggered, suggestedAgentConfig:", suggestedAgentConfig);
        if (suggestedAgentConfig) {
            console.log("🔍 [AgentConfig] Autofilling form with:", suggestedAgentConfig);
            
            // Force update - always set if we have a suggestion (user can still edit)
            if (suggestedAgentConfig.agent_name) {
                console.log("✅ [AgentConfig] Setting agent name:", suggestedAgentConfig.agent_name);
                setAgentName(suggestedAgentConfig.agent_name);
            }
            
            if (suggestedAgentConfig.agent_description) {
                console.log("✅ [AgentConfig] Setting agent description:", suggestedAgentConfig.agent_description);
                setAgentDescription(suggestedAgentConfig.agent_description);
            }
            
            if (suggestedAgentConfig.system_prompt) {
                console.log("✅ [AgentConfig] Setting system prompt:", suggestedAgentConfig.system_prompt);
                setSystemPrompt(suggestedAgentConfig.system_prompt);
            }
        } else {
            console.log("⚠️ [AgentConfig] No suggestedAgentConfig provided");
        }
    }, [suggestedAgentConfig]);

    if (isCollapsed) {
        return (
            <div className="w-12 bg-white border-l border-gray-200 flex flex-col items-center py-4 gap-4 transition-all duration-300 shrink-0">
                <button onClick={onToggle} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg">
                    <PanelRight size={20} />
                </button>
            </div>
        );
    }

    // Show tool configuration if a tool is selected
    if (selectedTool) {
        return (
            <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
                <div className="flex items-center justify-between p-4 border-b border-gray-100 shrink-0">
                    <div className="flex items-center gap-3">
                        <button
                            onClick={() => onToolSelect?.(null)}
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
                                            {selectedTool.connected ? (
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
                                        {!selectedTool.connected && selectedTool.oauthProvider && (
                                            <button
                                                onClick={async () => {
                                                    if (!user?.id) return;
                                                    setConnecting(true);
                                                    try {
                                                        const sessionResponse = await fetch("/api/nango/session", {
                                                            method: "POST",
                                                            headers: { "Content-Type": "application/json" },
                                                            body: JSON.stringify({ 
                                                                userId: user.id,
                                                                provider: selectedTool.oauthProvider 
                                                            }),
                                                        });
                                                        
                                                        const sessionData = await sessionResponse.json();
                                                        
                                                        // Check if connection already exists
                                                        if (sessionData.existing_connection) {
                                                            // Connection already exists, just refresh the status
                                                            console.log("Connection already exists for", selectedTool.oauthProvider);
                                                            // Trigger a refresh of connection status
                                                            window.location.reload(); // Simple refresh, or use query invalidation
                                                            return;
                                                        }
                                                        
                                                        if (!sessionResponse.ok) {
                                                            // Handle resource_capped error
                                                            if (sessionData.code === "resource_capped") {
                                                                // Check if connection exists for this provider
                                                                const connectionsResponse = await fetch(`/api/nango/connections?userId=${user.id}`);
                                                                if (connectionsResponse.ok) {
                                                                    const connectionsData = await connectionsResponse.json();
                                                                    const existingConnection = connectionsData.connections?.find(
                                                                        (c: any) => c.provider === selectedTool.oauthProvider
                                                                    );
                                                                    
                                                                    if (existingConnection) {
                                                                        // Connection exists, just refresh
                                                                        console.log("Reusing existing connection");
                                                                        window.location.reload();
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
                                                        await nango.auth(selectedTool.oauthProvider!);
                                                        // Refresh will happen via query invalidation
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
    }

    // Show agent configuration (default view)
    return (
        <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
            <div className="flex items-center justify-between p-4 border-b border-gray-100 shrink-0">
                <div className="flex items-center gap-2">
                    <Settings size={18} className="text-indigo-600" />
                    <span className="font-semibold text-gray-700 truncate">Agent Configuration</span>
                </div>
                <button onClick={onToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                    <PanelRightClose size={18} />
                </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 min-h-0">
                <div className="space-y-6">
                    {/* Agent Name */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">Agent Name</label>
                        <input
                            type="text"
                            placeholder="My Agent"
                            value={agentName}
                            onChange={(e) => setAgentName(e.target.value)}
                            className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                        />
                    </div>

                    {/* Description */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                        <textarea
                            placeholder="What does this agent do?"
                            value={agentDescription}
                            onChange={(e) => setAgentDescription(e.target.value)}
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
                            onChange={(e) => setSystemPrompt(e.target.value)}
                            className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none font-mono"
                            rows={6}
                        />
                    </div>

                    {/* LLM Configuration */}
                    <div className="grid grid-cols-2 gap-4">
                        {/* LLM Provider */}
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">LLM Provider</label>
                            <select
                                value={llmProvider}
                                onChange={(e) => setLlmProvider(e.target.value as "openrouter" | "openai" | "anthropic")}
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
                                onChange={(e) => setLlmModel(e.target.value)}
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                            >
                                {MODEL_OPTIONS[llmProvider].map((option) => (
                                    <option key={option.value} value={option.value}>
                                        {option.label}
                                    </option>
                                ))}
                            </select>
                        </div>
                    </div>

                    {/* Selected Tools Summary */}
                    {selectedTools.length > 0 && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Selected Tools ({selectedTools.length})
                            </label>
                            <div className="space-y-2">
                                {selectedTools.map((tool, index) => (
                                    <div key={index} className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm">
                                        <div className="flex items-center gap-2">
                                            <Wrench size={14} className="text-indigo-500" />
                                            <span className="font-medium text-gray-900">{tool.toolName}</span>
                                            <span className="text-xs text-gray-400">from {tool.server.replace("-mcp", "")}</span>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Selected Subagents Summary */}
                    {selectedSubagents.length > 0 && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Selected Subagents ({selectedSubagents.length})
                            </label>
                            <div className="space-y-2">
                                {selectedSubagents.map((subagent) => (
                                    <div key={subagent.id} className="px-3 py-2 bg-purple-50 border border-purple-200 rounded-lg text-sm">
                                        <div className="flex items-center gap-2 mb-1">
                                            <Bot size={14} className="text-purple-600" />
                                            <span className="font-medium text-purple-900">{subagent.name}</span>
                                            <span className="text-xs text-gray-500 ml-auto">{subagent.tools.length} tools</span>
                                        </div>
                                        {subagent.description && (
                                            <p className="text-xs text-purple-700 mt-1">{subagent.description}</p>
                                        )}
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Connection Mappings for MCP Tools */}
                    {(() => {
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
                            console.log("[OAuth Connections] No OAuth tools found, section hidden");
                            return null;
                        }

                        console.log("[OAuth Connections] Rendering section with servers:", Array.from(toolsByServer.keys()));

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
                                        
                                        // Debug logging
                                        console.log(`[Connection Mapping] ${serverName}:`, {
                                            providerKey,
                                            availableConnections: availableConnections.length,
                                            isConnected,
                                            connections: connections.length,
                                            allConnections: connections.map(c => ({
                                                connectionId: c.connectionId,
                                                provider: c.provider,
                                                provider_config_key: c.provider_config_key,
                                                email: c.email
                                            }))
                                        });

                                        // Handle OAuth connection
                                        const handleConnect = async () => {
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
                                                    // Connection already exists, just refresh
                                                    await queryClient.invalidateQueries({ queryKey: ["nango", "connections", user.id] });
                                                    await refetchConnections();
                                                    return;
                                                }
                                                
                                                if (!sessionResponse.ok) {
                                                    // Handle resource_capped error
                                                    if (sessionData.code === "resource_capped") {
                                                        // Check if connection exists for this provider
                                                        const connectionsResponse = await fetch(`/api/nango/connections?userId=${user.id}`);
                                                        if (connectionsResponse.ok) {
                                                            const connectionsData = await connectionsResponse.json();
                                                            const existingConnection = connectionsData.connections?.find(
                                                                (c: any) => c.provider === providerKey || c.provider_config_key === providerKey
                                                            );
                                                            
                                                            if (existingConnection) {
                                                                // Connection exists, just refresh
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
                                                        setConnectionMappings(prev => ({
                                                            ...prev,
                                                            [serverName]: newConnection.connectionId,
                                                        }));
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
                                                            setConnectionMappings(prev => ({
                                                                ...prev,
                                                                [serverName]: e.target.value,
                                                            }));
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
                                                                console.log(`[Click] Connect button clicked for ${serverName}`);
                                                                handleConnect();
                                                            }}
                                                            disabled={connecting}
                                                            className="w-full px-4 py-2.5 text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 active:bg-indigo-800 rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-md hover:shadow-lg"
                                                            style={{ display: 'block' }}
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
                    })()}

                    {/* Knowledge Base Section */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">
                            Knowledge Base
                        </label>
                        <p className="text-xs text-gray-500 mb-3">
                            Choose how to provide knowledge for this agent. The agent will only access knowledge from the source you configure here.
                        </p>

                        {createdAgentId ? (
                            <>
                                {/* Knowledge Base Source Selection */}
                                <div className="mb-4 space-y-2">
                                    <button
                                        type="button"
                                        onClick={() => setKnowledgeBaseSource("upload")}
                                        className={`w-full px-4 py-3 text-left border-2 rounded-lg transition-all ${
                                            knowledgeBaseSource === "upload"
                                                ? "border-indigo-500 bg-indigo-50"
                                                : "border-gray-200 bg-white hover:border-indigo-300 hover:bg-gray-50"
                                        }`}
                                    >
                                        <div className="flex items-center gap-3">
                                            <div className={`p-2 rounded-lg ${
                                                knowledgeBaseSource === "upload"
                                                    ? "bg-indigo-100"
                                                    : "bg-gray-100"
                                            }`}>
                                                <Upload size={18} className={knowledgeBaseSource === "upload" ? "text-indigo-600" : "text-gray-600"} />
                                            </div>
                                            <div className="flex-1">
                                                <p className="text-sm font-medium text-gray-900">
                                                    Upload Documents
                                                </p>
                                                <p className="text-xs text-gray-500 mt-0.5">
                                                    Upload files (PDF, DOCX, TXT, etc.) to build the knowledge base
                                                </p>
                                            </div>
                                            {knowledgeBaseSource === "upload" && (
                                                <CheckCircle2 size={18} className="text-indigo-600 shrink-0" />
                                            )}
                                        </div>
                                    </button>

                                    <button
                                        type="button"
                                        onClick={() => setKnowledgeBaseSource("mcp")}
                                        className={`w-full px-4 py-3 text-left border-2 rounded-lg transition-all ${
                                            knowledgeBaseSource === "mcp"
                                                ? "border-indigo-500 bg-indigo-50"
                                                : "border-gray-200 bg-white hover:border-indigo-300 hover:bg-gray-50"
                                        }`}
                                    >
                                        <div className="flex items-center gap-3">
                                            <div className={`p-2 rounded-lg ${
                                                knowledgeBaseSource === "mcp"
                                                    ? "bg-indigo-100"
                                                    : "bg-gray-100"
                                            }`}>
                                                <Wrench size={18} className={knowledgeBaseSource === "mcp" ? "text-indigo-600" : "text-gray-600"} />
                                            </div>
                                            <div className="flex-1">
                                                <p className="text-sm font-medium text-gray-900">
                                                    Select MCP Knowledge Source
                                                </p>
                                                <p className="text-xs text-gray-500 mt-0.5">
                                                    Connect databases, filesystems, or vector stores as knowledge sources
                                                </p>
                                            </div>
                                            {knowledgeBaseSource === "mcp" && (
                                                <CheckCircle2 size={18} className="text-indigo-600 shrink-0" />
                                            )}
                                        </div>
                                    </button>
                                </div>

                                {/* Upload Documents Option */}
                                {knowledgeBaseSource === "upload" && (
                                    <div className="mb-4">
                                        <div
                                        onClick={() => fileInputRef.current?.click()}
                                        onDragEnter={(e) => {
                                            e.preventDefault();
                                            e.stopPropagation();
                                            setDragActive(true);
                                        }}
                                        onDragLeave={(e) => {
                                            e.preventDefault();
                                            e.stopPropagation();
                                            setDragActive(false);
                                        }}
                                        onDragOver={(e) => {
                                            e.preventDefault();
                                            e.stopPropagation();
                                        }}
                                        onDrop={(e) => {
                                            e.preventDefault();
                                            e.stopPropagation();
                                            setDragActive(false);
                                            if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                                                const file = e.dataTransfer.files[0];
                                                uploadMutation.mutate({ file, agentId: createdAgentId });
                                            }
                                        }}
                                        className={`border-2 border-dashed rounded-lg p-4 flex flex-col items-center justify-center gap-2 cursor-pointer transition-all ${
                                            dragActive
                                                ? "border-indigo-500 bg-indigo-50"
                                                : "border-gray-200 bg-gray-50 hover:bg-gray-100 hover:border-indigo-300"
                                        }`}
                                    >
                                        <input
                                            ref={fileInputRef}
                                            type="file"
                                            accept="*/*"
                                            onChange={(e) => {
                                                if (e.target.files && e.target.files.length > 0) {
                                                    const file = e.target.files[0];
                                                    uploadMutation.mutate({ file, agentId: createdAgentId });
                                                    e.target.value = ""; // Reset input
                                                }
                                            }}
                                            className="hidden"
                                        />
                                        <Upload size={20} className={`${dragActive ? "text-indigo-600" : "text-gray-400"}`} />
                                        <div className="text-center">
                                            <p className="text-xs font-medium text-gray-700">
                                                {dragActive ? "Drop file to upload" : "Click or drag to upload"}
                                            </p>
                                            <p className="text-xs text-gray-500 mt-0.5">
                                                Any file type supported
                                            </p>
                                        </div>
                                    </div>
                                    </div>
                                )}

                                {/* MCP Knowledge Source Option */}
                                {knowledgeBaseSource === "mcp" && (
                                    <div className="mb-4 px-4 py-4 bg-blue-50 border border-blue-200 rounded-lg">
                                        <p className="text-xs font-medium text-blue-900 mb-2">
                                            How to add MCP knowledge sources:
                                        </p>
                                        <ol className="text-xs text-blue-800 space-y-1.5 list-decimal list-inside">
                                            <li>Click the <strong>+</strong> icon in the left panel&apos;s Tools section</li>
                                            <li>Browse and select MCP knowledge sources (databases, filesystems, vector stores)</li>
                                            <li>Selected tools will be added to this agent and isolated for knowledge retrieval</li>
                                        </ol>
                                    </div>
                                )}

                                {/* Upload Progress */}
                                {uploadMutation.isPending && (
                                    <div className="mt-3 px-3 py-2 bg-blue-50 border border-blue-200 rounded-lg flex items-center gap-2">
                                        <Loader2 size={14} className="animate-spin text-blue-600" />
                                        <span className="text-xs text-blue-800">Uploading document...</span>
                                    </div>
                                )}

                                {/* Upload Error */}
                                {uploadMutation.isError && (
                                    <div className="mt-3 px-3 py-2 bg-red-50 border border-red-200 rounded-lg">
                                        <p className="text-xs text-red-800">
                                            Upload failed: {uploadMutation.error instanceof Error ? uploadMutation.error.message : "Unknown error"}
                                        </p>
                                    </div>
                                )}

                                {/* Upload Success */}
                                {uploadMutation.isSuccess && (
                                    <div className="mt-3 px-3 py-2 bg-green-50 border border-green-200 rounded-lg">
                                        <p className="text-xs text-green-800">
                                            Document uploaded! {uploadMutation.data.chunks_created} chunks indexed.
                                        </p>
                                    </div>
                                )}

                                {/* Documents List */}
                                {isLoadingDocuments ? (
                                    <div className="mt-4 flex items-center justify-center py-4">
                                        <Loader2 size={16} className="animate-spin text-gray-400" />
                                    </div>
                                ) : agentDocuments.length > 0 ? (
                                    <div className="mt-4 space-y-2">
                                        <p className="text-xs font-medium text-gray-600 mb-2">
                                            Uploaded Documents ({agentDocuments.length})
                                        </p>
                                        {agentDocuments.map((doc) => (
                                            <div
                                                key={doc.document_id}
                                                className="flex items-center justify-between px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg"
                                            >
                                                <div className="flex items-center gap-2 flex-1 min-w-0">
                                                    <FileText size={14} className="text-gray-400 shrink-0" />
                                                    <div className="flex-1 min-w-0">
                                                        <p className="text-xs font-medium text-gray-900 truncate">
                                                            {doc.filename}
                                                        </p>
                                                        <p className="text-xs text-gray-500">
                                                            {doc.chunks_count} chunks • {doc.status}
                                                        </p>
                                                    </div>
                                                </div>
                                                <button
                                                    onClick={() => {
                                                        if (confirm(`Delete ${doc.filename}?`)) {
                                                            deleteMutation.mutate({
                                                                documentId: doc.document_id,
                                                                agentId: createdAgentId,
                                                            });
                                                        }
                                                    }}
                                                    disabled={deleteMutation.isPending}
                                                    className="p-1.5 text-red-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
                                                    title="Delete document"
                                                >
                                                    {deleteMutation.isPending ? (
                                                        <Loader2 size={14} className="animate-spin" />
                                                    ) : (
                                                        <Trash2 size={14} />
                                                    )}
                                                </button>
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <div className="mt-4 px-3 py-4 bg-gray-50 border border-gray-200 rounded-lg text-center">
                                        <p className="text-xs text-gray-500">No documents uploaded yet</p>
                                    </div>
                                )}
                            </>
                        ) : (
                            <div className="px-3 py-4 bg-blue-50 border border-blue-200 rounded-lg">
                                <p className="text-xs text-blue-800 mb-2">
                                    <strong>Note:</strong> Create the agent first to configure its knowledge base. After creation, you can:
                                </p>
                                <ul className="text-xs text-blue-700 space-y-1 list-disc list-inside">
                                    <li>Upload documents of any file type</li>
                                    <li>Connect MCP knowledge sources (databases, filesystems, etc.) as tools</li>
                                </ul>
                            </div>
                        )}
                    </div>

                    {/* Create Agent Button */}
                    <div className="pt-4 border-t border-gray-200">
                        <button
                            onClick={async () => {
                                if (!agentName.trim() || !agentDescription.trim() || selectedTools.length === 0) {
                                    alert("Please fill in agent name, description, and select at least one tool");
                                    return;
                                }

                                setIsCreating(true);
                                try {
                                    // Group selected tools by server
                                    const toolsByServer = new Map<string, string[]>();
                                    selectedTools.forEach(tool => {
                                        if (!toolsByServer.has(tool.server)) {
                                            toolsByServer.set(tool.server, []);
                                        }
                                        toolsByServer.get(tool.server)!.push(tool.toolName);
                                    });

                                    const selectedToolsFormat = Array.from(toolsByServer.entries()).map(([server, tools]) => ({
                                        server,
                                        tools,
                                    }));

                                    // Format subagents for backend
                                    // Backend expects tools as array of tool names (strings)
                                    // The backend will resolve MCP tools from the tool names
                                    const subAgentsFormat = selectedSubagents.map(sa => ({
                                        name: sa.name,
                                        description: sa.description,
                                        system_prompt: sa.system_prompt,
                                        tools: sa.tools.map(t => t.toolName), // Just tool names as strings
                                    }));

                                    // Format connection mappings for backend
                                    const connectionMappingsFormat = Object.entries(connectionMappings)
                                        .filter(([serverName]) => {
                                            // Only include if there are tools from this server
                                            const hasTools = selectedTools.some(t => t.server === serverName) ||
                                                selectedSubagents.some(sa => sa.tools.some(t => t.server === serverName));
                                            return hasTools;
                                        })
                                        .map(([serverName, connectionId]) => {
                                            const providerKey = getNangoProviderKey(serverName);
                                            if (!providerKey) return null;
                                            return {
                                                mcp_server_name: serverName,
                                                nango_provider_key: providerKey,
                                                nango_connection_id: connectionId,
                                            };
                                        })
                                        .filter(Boolean) as Array<{
                                            mcp_server_name: string;
                                            nango_provider_key: string;
                                            nango_connection_id: string;
                                        }>;

                                    const response = await createAgentDirect(
                                        {
                                            name: agentName,
                                            description: agentDescription,
                                            system_prompt: systemPrompt || `You are ${agentName}. ${agentDescription}`,
                                            llm_config: {
                                                provider: llmProvider,
                                                model: llmModel,
                                                temperature: 0.7,
                                                max_tokens: 4096,
                                            },
                                            selected_tools: selectedToolsFormat,
                                            custom_tools: [],
                                            memory: { enable_memory: false },
                                            sub_agents: subAgentsFormat,
                                            connection_mappings: connectionMappingsFormat.length > 0 ? connectionMappingsFormat : undefined,
                                        },
                                        user?.id
                                    );

                                    // Store agent_id for knowledge base
                                    setCreatedAgentId(response.agent_id);
                                    
                                    alert(`Agent "${agentName}" created successfully!`);
                                    onAgentCreated?.(response.agent_id);
                                    // Optionally switch to agents mode
                                    // router.push(`/studio?agentId=${response.agent_id}`);
                                } catch (error: any) {
                                    console.error("Failed to create agent:", error);
                                    alert(`Failed to create agent: ${error.response?.data?.detail || error.message}`);
                                } finally {
                                    setIsCreating(false);
                                }
                            }}
                            disabled={isCreating || !agentName.trim() || !agentDescription.trim() || selectedTools.length === 0}
                            className="w-full px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {isCreating ? (
                                <>
                                    <RotateCw size={16} className="animate-spin" />
                                    <span>Creating...</span>
                                </>
                            ) : (
                                <>
                                    <FileText size={16} />
                                    <span>Create Agent</span>
                                </>
                            )}
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default StudioPanel;
