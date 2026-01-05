"use client";

import { FC, useState, useEffect } from "react";
import * as Icons from "lucide-react";
import {
    FileText,
} from "lucide-react";
import { GeneratingItem } from "./components/GeneratingItem";
import { StudioItem } from "./components/StudioItem";
import { NoteItem } from "./components/NoteItem";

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

interface AgentFeaturesViewProps {
    hasSources: boolean;
    agentId?: string | null;
    onItemClick?: (label: string) => void;
    pendingGenerationLabel?: string;
    onNoteClick?: (viewName: string) => void;
}

const AgentFeaturesView: FC<AgentFeaturesViewProps> = ({
    hasSources,
    agentId,
    onItemClick,
    pendingGenerationLabel,
    onNoteClick,
}) => {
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
        console.log('[AgentFeaturesView] Item clicked:', item.label, 'hasSources:', hasSources, 'agentId:', agentId, 'onItemClick:', !!onItemClick);
        
        if (!hasSources) {
            console.log('[AgentFeaturesView] Blocked: No sources available');
            if (agentId) {
                alert('This agent has no documents. Please upload documents to the selected agent to enable this feature.');
            } else {
                alert('Please upload documents first to enable this feature. You can upload from the Sources tab.');
            }
            return;
        }

        // For Mind Map, open directly (no customization needed)
        // It auto-generates from RAG data
        if (item.label === 'Mind Map') {
            console.log('[AgentFeaturesView] Opening Mind Map directly');
            onItemClick?.('Mind Map');
            return;
        }

        console.log('[AgentFeaturesView] Calling onItemClick for:', item.label);
        onItemClick?.(item.label);
    };

    const handleNoteClick = (note: any) => {
        onNoteClick?.(note.viewType === 'architecture' ? 'Architecture' : 
                     note.viewType === 'flashcards' ? 'Flashcards' :
                     note.viewType === 'report' ? 'Report' :
                     note.viewType === 'quiz' ? 'Quiz' :
                     note.viewType === 'audio' ? 'Audio' :
                     note.viewType === 'video' ? 'Video' :
                     note.viewType === 'infographic' ? 'Infographic' :
                     note.viewType === 'slide_deck' ? 'Slide Deck' : '');
    };

    return (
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
                            {!agentId ? (
                                <div className="px-4 space-y-1">
                                    <p className="text-[11px] text-gray-500 font-medium">
                                        Select an agent first
                                    </p>
                                    <p className="text-[10px] text-gray-400">
                                        Go to the "Agents" tab, select an agent, then upload documents to enable features.
                                    </p>
                                </div>
                            ) : (
                                <p className="text-[11px] text-gray-500 font-medium px-4">
                                    Studio output will be saved here.<br />
                                    After adding sources to this agent, click to add Audio Overview, Guide, Mind Map, and more!
                                </p>
                            )}
                        </div>
                    )
                )}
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

export default AgentFeaturesView;

