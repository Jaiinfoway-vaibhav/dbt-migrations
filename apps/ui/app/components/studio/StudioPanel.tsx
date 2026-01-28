import { FC, useState, useEffect } from "react";
import * as Icons from "lucide-react";
import FlashcardsView from "./FlashcardsView";
import ArchitectureView from "./ArchitectureView";
import ReportView from "./ReportView";
import QuizView from "./QuizView";
import {
    PanelRightClose,
    PanelRight,
    FileText,
} from "lucide-react";
import { SelectedTool, SelectedSubagent } from "./AgentBuilderExplorer";
import { GeneratingItem } from "./components/GeneratingItem";
import { StudioItem } from "./components/StudioItem";
import { NoteItem } from "./components/NoteItem";
import AgentBuilderConfigPanel from "./components/AgentBuilderConfigPanel";
import AgentStudioView from "./AgentStudioView";
import { useAppSelector, useAppDispatch } from "@/lib/store/hooks";
import {
    selectIsMobile,
    selectIsStudioCollapsed,
    selectSidebarMode,
    selectSelectedTool,
    selectSelectedTools,
    selectSelectedSubagents,
    selectSuggestedAgentConfig,
    selectSelectedAgentId,
    selectPendingGeneration,
    selectCurrentSessionId,
    selectDocuments,
} from "@/lib/store/selectors/studioSelectors";
import {
    setMobileStudio,
    setStudioCollapsed,
    setSidebarMode,
} from "@/lib/store/slices/studioLayoutSlice";
import {
    openModal,
} from "@/lib/store/slices/studioModalsSlice";
import {
    setSelectedSubagents,
    setSelectedTool,
} from "@/lib/store/slices/studioAgentsSlice";

interface StudioPanelProps {
    onItemClick?: (label: string) => void;
    onMindMapNodeClick?: (nodeLabel: string, nodeData: any) => void;
    onAgentCreated?: (agentId: string) => void;
    onAgentSelect?: (agentId: string) => void;
    onAgentEdit?: (agentId: string) => void;
    onAgentDelete?: (agentId: string) => void;
    agentFeaturesOnItemClick?: (label: string) => void;
    latestDocumentId?: string | null; // Active document ID for mind map
    activeDocumentName?: string | null; // Active document name to display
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
// Temporarily disabled - will be enabled in future release
// const SUPPORTED_LANGUAGES = [
//     "हिन्दी", "বাংলা", "ગુજરાતી", "ಕನ್ನಡ", "മലയാളം", "मराठी", "ਪੰਜਾਬੀ", "தமிழ்", "తెలుగు"
// ];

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
    onItemClick,
    onMindMapNodeClick,
    onAgentCreated,
    onAgentSelect,
    onAgentEdit,
    onAgentDelete,
    agentFeaturesOnItemClick,
    latestDocumentId,
    activeDocumentName,
}) => {
    const dispatch = useAppDispatch();
    
    // Redux selectors
    const isMobile = useAppSelector(selectIsMobile);
    const isStudioCollapsed = useAppSelector(selectIsStudioCollapsed);
    const isCollapsed = isMobile ? false : isStudioCollapsed;
    const sidebarMode = useAppSelector(selectSidebarMode);
    const selectedTool = useAppSelector(selectSelectedTool);
    const selectedTools = useAppSelector(selectSelectedTools);
    const selectedSubagents = useAppSelector(selectSelectedSubagents);
    const suggestedAgentConfig = useAppSelector(selectSuggestedAgentConfig);
    const selectedAgentId = useAppSelector(selectSelectedAgentId);
    const pendingGeneration = useAppSelector(selectPendingGeneration);
    const sessionId = useAppSelector(selectCurrentSessionId);
    const documents = useAppSelector(selectDocuments);
    
    // Computed values
    const hasSources = documents.length > 0;
    const sessionDocumentsCount = documents.length;
    const pendingGenerationLabel = pendingGeneration || undefined;
    const agentFeaturesPendingGeneration = pendingGeneration || undefined;

    // Handlers that dispatch Redux actions directly
    const handleToggle = () => {
        if (isMobile) {
            dispatch(setMobileStudio(false));
        } else {
            dispatch(setStudioCollapsed(!isStudioCollapsed));
        }
    };

    const handleNoteViewClick = (viewName: string) => {
        if (viewName === 'Architecture') dispatch(openModal('showArchitecture'));
        if (viewName === 'Flashcards') dispatch(openModal('showFlashcards'));
        if (viewName === 'Report') dispatch(openModal('showReport'));
        if (viewName === 'Quiz') dispatch(openModal('showQuiz'));
        if (viewName === 'Audio') dispatch(openModal('showAudio'));
        if (viewName === 'Video') dispatch(openModal('showVideo'));
        if (viewName === 'Infographic') dispatch(openModal('showInfographic'));
        if (viewName === 'Slide Deck') dispatch(openModal('showSlideDeck'));
    };

    const handleSubagentsChange = (subagents: SelectedSubagent[]) => {
        dispatch(setSelectedSubagents(subagents));
    };

    const handleToolSelect = (tool: SelectedTool | null) => {
        dispatch(setSelectedTool(tool));
    };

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
        else if (note.viewType === 'audio') handleNoteViewClick('Audio');
        else if (note.viewType === 'video') handleNoteViewClick('Video');
        else if (note.viewType === 'infographic') handleNoteViewClick('Infographic');
        else if (note.viewType === 'slide_deck') handleNoteViewClick('Slide Deck');
    };

    // Show agent builder configuration when in create-agent mode
    if (sidebarMode === "create-agent") {
        return (
            <AgentBuilderConfigPanel
                isCollapsed={isCollapsed}
                onToggle={handleToggle}
                onBack={() => dispatch(setSidebarMode("sources"))}
                selectedTool={selectedTool}
                selectedTools={selectedTools}
                selectedSubagents={selectedSubagents}
                onSubagentsChange={handleSubagentsChange}
                onAgentCreated={onAgentCreated}
                onToolSelect={handleToolSelect}
                suggestedAgentConfig={suggestedAgentConfig}
            />
        );
    }

    // Show agents view when in sources mode (default) or agents mode
    if (sidebarMode === "sources" || sidebarMode === "agents") {
        if (isCollapsed) {
            return (
                <div className="w-12 bg-white border-l border-gray-200 flex flex-col items-center py-2 gap-2 transition-all duration-300 shrink-0 relative overflow-visible">
                    <button onClick={handleToggle} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg mb-1 shrink-0">
                        <PanelRight size={20} />
                    </button>
                    <div className="flex-1 overflow-y-auto overflow-x-visible w-full flex flex-col items-center gap-2 px-1 pt-1">
                        <AgentStudioView
                            selectedAgentId={selectedAgentId}
                            onAgentSelect={onAgentSelect}
                            onAgentEdit={onAgentEdit}
                            onAgentDelete={onAgentDelete}
                            isCollapsed={true}
                            sessionDocumentsCount={sessionDocumentsCount}
                            onItemClick={agentFeaturesOnItemClick}
                            onNoteClick={handleNoteViewClick}
                            pendingGenerationLabel={agentFeaturesPendingGeneration}
                        />
                    </div>
                </div>
            );
        }
        return (
            <div className="w-full h-full bg-white border border-gray-200 rounded-2xl flex flex-col transition-all duration-300 overflow-hidden shadow-sm">
                <div className="flex items-center justify-between p-4 border-b border-gray-100 shrink-0">
                    <span className="font-semibold text-gray-700 truncate mr-2">Studio</span>
                    <button onClick={handleToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                        <PanelRightClose size={18} />
                    </button>
                </div>
                <div className="flex-1 overflow-hidden">
                    <AgentStudioView
                        selectedAgentId={selectedAgentId}
                        onAgentSelect={onAgentSelect}
                        onAgentEdit={onAgentEdit}
                        onAgentDelete={onAgentDelete}
                        sessionDocumentsCount={sessionDocumentsCount}
                        onItemClick={agentFeaturesOnItemClick}
                        onNoteClick={handleNoteClick}
                        pendingGenerationLabel={agentFeaturesPendingGeneration}
                    />
                </div>
            </div>
        );
    }

    if (isCollapsed) {
        return (
            <div className="w-12 bg-white border-l border-gray-200 flex flex-col items-center py-4 gap-4 transition-all duration-300 shrink-0">
                <button onClick={handleToggle} className="p-2 text-gray-400 hover:bg-gray-100 rounded-lg">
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
                    <button onClick={handleToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                        <PanelRightClose size={18} />
                    </button>
                </div>
                <div className="flex-1 overflow-y-auto">
                    {currentView === 'flashcards' && <FlashcardsView onExpand={() => handleNoteViewClick('Flashcards')} />}
                    {currentView === 'architecture' && (
                        <ArchitectureView
                            isModal={false}
                            onExpand={() => handleNoteViewClick('Architecture')}
                            onNodeClick={(nodeId, nodeData) => {
                                if (onMindMapNodeClick && nodeData?.label) {
                                    onMindMapNodeClick(nodeData.label, nodeData);
                                }
                            }}
                            documentId={latestDocumentId}
                            documentName={activeDocumentName}
                            sessionId={sessionId}
                        />
                    )}
                    {currentView === 'report' && <ReportView isModal={false} onExpand={() => handleNoteViewClick('Report')} />}
                    {currentView === 'quiz' && <QuizView isModal={false} onExpand={() => handleNoteViewClick('Quiz')} />}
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
                <button onClick={handleToggle} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg transition-colors shrink-0">
                    <PanelRightClose size={18} />
                </button>
            </div>

            <div className={`flex-1 overflow-y-auto p-3 space-y-3 min-h-0 overflow-x-hidden transition-all duration-500 ${!hasSources ? 'opacity-60 grayscale scale-[0.98]' : 'opacity-100 grayscale-0 scale-100'}`}>
                {/* Language Overview Banner - Temporarily disabled */}
                {/* <div className="bg-[#f0fdf4] border border-[#dcfce7] p-3 rounded-xl shrink-0">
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
                </div> */}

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



export default StudioPanel;
