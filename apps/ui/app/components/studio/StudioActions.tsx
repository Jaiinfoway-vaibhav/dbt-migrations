"use client";

import React, { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Upload,
  Calendar,
  Mail,
  CheckSquare,
  Network,
  BarChart3,
  Sparkles,
  Video,
  ChevronRight,
  ChevronDown,
  Bot,
  Users,
  FolderOpen,
  Search,
  X,
  Trash2,
  Settings2,
  Plug,
  Database,
} from "lucide-react";
import { setSidebarMode } from "@/lib/store/slices/studioLayoutSlice";
import { useAppDispatch } from "@/lib/store/hooks";

export type StudioAction =
  | "document-history"
  | "upload-source"
  | "create-agent"
  | "my-agents"
  | "rag-settings"
  | "integrations"
  | "database-migration"
  | "ai-day-planner"
  | "ai-meeting-assistant"
  | "ai-calendar-brain"
  | "ai-email-concierge"
  | "ai-task-commander"
  | "ai-knowledge-navigator"
  | "intelligence";

interface ActionItem {
  id: StudioAction;
  icon: React.ComponentType<{ className?: string; size?: number }>;
  label: string;
  description: string;
  color: string;
  category: "sources" | "agents" | "ai-assistants" | "analytics";
}

const actions: ActionItem[] = [
  {
    id: "document-history",
    icon: FolderOpen,
    label: "Documents",
    description: "Upload, view, and manage all documents",
    color: "blue",
    category: "sources",
  },
  {
    id: "rag-settings",
    icon: Settings2,
    label: "RAG Settings",
    description: "Configure chunking, search & evaluation",
    color: "indigo",
    category: "sources",
  },
  {
    id: "create-agent",
    icon: Bot,
    label: "Create Agent",
    description: "Build custom AI agents",
    color: "violet",
    category: "agents",
  },
  {
    id: "my-agents",
    icon: Users,
    label: "My Agents",
    description: "Manage your AI agents",
    color: "slate",
    category: "agents",
  },
  {
    id: "integrations",
    icon: Plug,
    label: "Integrations",
    description: "Connect MCP servers & OAuth services",
    color: "emerald",
    category: "agents",
  },
  {
    id: "database-migration",
    icon: Database,
    label: "Database Migration",
    description: "Migrate MySQL to PostgreSQL with AI assistance",
    color: "cyan",
    category: "agents",
  },
  {
    id: "ai-day-planner",
    icon: Sparkles,
    label: "AI Day Planner",
    description: "Your AI-optimized daily schedule",
    color: "purple",
    category: "ai-assistants",
  },
  {
    id: "ai-meeting-assistant",
    icon: Video,
    label: "AI Meeting Assistant",
    description: "Your AI-powered meeting coordinator",
    color: "green",
    category: "ai-assistants",
  },
  {
    id: "ai-calendar-brain",
    icon: Calendar,
    label: "AI Calendar Brain",
    description: "Your AI-powered time manager",
    color: "orange",
    category: "ai-assistants",
  },
  {
    id: "ai-email-concierge",
    icon: Mail,
    label: "AI Email Concierge",
    description: "Your AI-powered inbox manager",
    color: "pink",
    category: "ai-assistants",
  },
  {
    id: "ai-task-commander",
    icon: CheckSquare,
    label: "AI Task Commander",
    description: "Your AI-powered task strategist",
    color: "indigo",
    category: "ai-assistants",
  },
  {
    id: "ai-knowledge-navigator",
    icon: Network,
    label: "AI Knowledge Navigator",
    description: "Your AI-powered knowledge graph",
    color: "teal",
    category: "ai-assistants",
  },
  {
    id: "intelligence",
    icon: BarChart3,
    label: "Intelligence",
    description: "Full analytics dashboard",
    color: "cyan",
    category: "analytics",
  },
];

const colorMap: Record<string, { 
  bg: string; 
  bgGradient: string;
  text: string; 
  hover: string; 
  border: string;
  shadow: string;
  iconBg: string;
}> = {
  blue: { 
    bg: "bg-blue-50", 
    bgGradient: "from-blue-50 to-blue-100/50",
    text: "text-blue-600", 
    hover: "hover:bg-blue-100", 
    border: "border-blue-200",
    shadow: "shadow-blue-100",
    iconBg: "bg-blue-500",
  },
  amber: { 
    bg: "bg-amber-50", 
    bgGradient: "from-amber-50 to-amber-100/50",
    text: "text-amber-600", 
    hover: "hover:bg-amber-100", 
    border: "border-amber-200",
    shadow: "shadow-amber-100",
    iconBg: "bg-amber-500",
  },
  violet: { 
    bg: "bg-violet-50", 
    bgGradient: "from-violet-50 to-violet-100/50",
    text: "text-violet-600", 
    hover: "hover:bg-violet-100", 
    border: "border-violet-200",
    shadow: "shadow-violet-100",
    iconBg: "bg-violet-500",
  },
  slate: { 
    bg: "bg-slate-50", 
    bgGradient: "from-slate-50 to-slate-100/50",
    text: "text-slate-600", 
    hover: "hover:bg-slate-100", 
    border: "border-slate-200",
    shadow: "shadow-slate-100",
    iconBg: "bg-slate-500",
  },
  purple: { 
    bg: "bg-purple-50", 
    bgGradient: "from-purple-50 to-purple-100/50",
    text: "text-purple-600", 
    hover: "hover:bg-purple-100", 
    border: "border-purple-200",
    shadow: "shadow-purple-100",
    iconBg: "bg-purple-500",
  },
  green: { 
    bg: "bg-green-50", 
    bgGradient: "from-green-50 to-green-100/50",
    text: "text-green-600", 
    hover: "hover:bg-green-100", 
    border: "border-green-200",
    shadow: "shadow-green-100",
    iconBg: "bg-green-500",
  },
  orange: { 
    bg: "bg-orange-50", 
    bgGradient: "from-orange-50 to-orange-100/50",
    text: "text-orange-600", 
    hover: "hover:bg-orange-100", 
    border: "border-orange-200",
    shadow: "shadow-orange-100",
    iconBg: "bg-orange-500",
  },
  pink: { 
    bg: "bg-pink-50", 
    bgGradient: "from-pink-50 to-pink-100/50",
    text: "text-pink-600", 
    hover: "hover:bg-pink-100", 
    border: "border-pink-200",
    shadow: "shadow-pink-100",
    iconBg: "bg-pink-500",
  },
  indigo: { 
    bg: "bg-indigo-50", 
    bgGradient: "from-indigo-50 to-indigo-100/50",
    text: "text-indigo-600", 
    hover: "hover:bg-indigo-100", 
    border: "border-indigo-200",
    shadow: "shadow-indigo-100",
    iconBg: "bg-indigo-500",
  },
  teal: { 
    bg: "bg-teal-50", 
    bgGradient: "from-teal-50 to-teal-100/50",
    text: "text-teal-600", 
    hover: "hover:bg-teal-100", 
    border: "border-teal-200",
    shadow: "shadow-teal-100",
    iconBg: "bg-teal-500",
  },
  cyan: {
    bg: "bg-cyan-50",
    bgGradient: "from-cyan-50 to-cyan-100/50",
    text: "text-cyan-600",
    hover: "hover:bg-cyan-100",
    border: "border-cyan-200",
    shadow: "shadow-cyan-100",
    iconBg: "bg-cyan-500",
  },
  red: {
    bg: "bg-red-50",
    bgGradient: "from-red-50 to-red-100/50",
    text: "text-red-600",
    hover: "hover:bg-red-100",
    border: "border-red-200",
    shadow: "shadow-red-100",
    iconBg: "bg-red-500",
  },
  emerald: {
    bg: "bg-emerald-50",
    bgGradient: "from-emerald-50 to-emerald-100/50",
    text: "text-emerald-600",
    hover: "hover:bg-emerald-100",
    border: "border-emerald-200",
    shadow: "shadow-emerald-100",
    iconBg: "bg-emerald-500",
  },
};

interface StudioActionsProps {
  selectedAction: StudioAction;
  onActionSelect: (action: StudioAction) => void;
  className?: string;
}

export function StudioActions({
  selectedAction,
  onActionSelect,
  className = "",
}: StudioActionsProps) {
  const dispatch = useAppDispatch();
  const [searchQuery, setSearchQuery] = useState("");
  const [openAccordion, setOpenAccordion] = useState<string | null>(null);

  // Filter actions based on search query
  const filteredActions = useMemo(() => {
    if (!searchQuery.trim()) return actions;
    const query = searchQuery.toLowerCase();
    return actions.filter(
      (action) =>
        action.label.toLowerCase().includes(query) ||
        action.description.toLowerCase().includes(query)
    );
  }, [searchQuery]);

  // Group actions by category
  const groupedActions = useMemo(() => {
    const groups: Record<string, ActionItem[]> = {
      sources: [],
      agents: [],
      "ai-assistants": [],
      analytics: [],
    };
    filteredActions.forEach((action) => {
      groups[action.category].push(action);
    });
    return groups;
  }, [filteredActions]);

  // Category metadata
  const categoryMetadata: Record<string, { label: string; icon: React.ComponentType<{ className?: string; size?: number }> }> = {
    sources: { label: "Sources & Documents", icon: FolderOpen },
    agents: { label: "AI Agents", icon: Bot },
    "ai-assistants": { label: "AI Assistants", icon: Sparkles },
    analytics: { label: "Analytics", icon: BarChart3 },
  };

  // Handle accordion toggle - only one open at a time
  const handleAccordionToggle = (category: string) => {
    setOpenAccordion(openAccordion === category ? null : category);
  };

  // If searching, show all actions without accordions
  const showAccordions = !searchQuery.trim();

  return (
    <div className={`${className}`}>
      {/* Search Bar */}
      <div className="relative mb-4">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={16} />
        <input
          type="text"
          placeholder="Search actions..."
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            // Close accordions when searching
            if (e.target.value.trim()) {
              setOpenAccordion(null);
            }
          }}
          className="w-full pl-9 pr-9 py-2.5 text-sm bg-gray-50 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all"
        />
        {searchQuery && (
          <button
            onClick={() => setSearchQuery("")}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 transition-colors"
          >
            <X size={16} />
          </button>
        )}
      </div>

      {/* Accordions or Direct Grid */}
      <div className="space-y-2">
        {Object.entries(groupedActions).map(([category, categoryActions]) => {
          if (categoryActions.length === 0) return null;

          const metadata = categoryMetadata[category];
          const CategoryIcon = metadata.icon;
          const isOpen = openAccordion === category;

          // If searching, show actions directly without accordion
          if (!showAccordions) {
            return (
              <div key={category} className="space-y-3">
                <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider px-1 flex items-center gap-2">
                  <CategoryIcon size={14} />
                  {metadata.label}
                </h3>
                <div className="grid grid-cols-2 gap-3">
                  <AnimatePresence mode="popLayout">
                    {categoryActions.map((action, index) => {
                      const Icon = action.icon;
                      const colors = colorMap[action.color] || colorMap.blue; // Fallback to blue if color not found
                      const isSelected = selectedAction === action.id;

                      return (
                        <motion.button
                          key={action.id}
                          initial={{ opacity: 0, scale: 0.9 }}
                          animate={{ opacity: 1, scale: 1 }}
                          exit={{ opacity: 0, scale: 0.9 }}
                          transition={{ duration: 0.2, delay: index * 0.03 }}
                          onClick={() => {
                            console.log("[StudioActions] Button clicked:", action.id);
                            if (action.id === "create-agent") {
                              dispatch(setSidebarMode("create-agent"));
                            }
                            onActionSelect(action.id);
                          }}
                          whileHover={{ 
                            scale: 1.03,
                            y: -2,
                          }}
                          whileTap={{ scale: 0.97 }}
                          className={`group relative flex flex-col items-start gap-3 p-4 rounded-xl transition-all duration-200 ${
                            isSelected
                              ? `bg-gradient-to-br ${colors.bgGradient} ${colors.text} border-2 ${colors.border} shadow-lg ${colors.shadow}`
                              : `bg-white hover:bg-gray-50 text-gray-700 border border-gray-200 hover:border-gray-300 hover:shadow-md`
                          }`}
                          title={action.description}
                        >
                          <div
                            className={`relative p-3 rounded-xl transition-all duration-200 ${
                              isSelected
                                ? `${colors.iconBg} text-white shadow-lg`
                                : `${colors.bg} ${colors.text} group-hover:scale-110`
                            }`}
                          >
                            <Icon
                              size={22}
                              className={isSelected ? "text-white" : colors.text}
                            />
                            {isSelected && (
                              <motion.div
                                className={`absolute inset-0 rounded-xl ${colors.iconBg} opacity-20 blur-xl`}
                                animate={{ opacity: [0.2, 0.3, 0.2] }}
                                transition={{ duration: 2, repeat: Infinity }}
                              />
                            )}
                          </div>
                          <div className="flex-1 w-full text-left space-y-1">
                            <p
                              className={`text-sm font-semibold leading-tight ${
                                isSelected ? colors.text : "text-gray-900"
                              }`}
                            >
                              {action.label}
                            </p>
                            <p
                              className={`text-xs leading-tight line-clamp-2 ${
                                isSelected ? `${colors.text} opacity-80` : "text-gray-500"
                              }`}
                            >
                              {action.description}
                            </p>
                          </div>
                          {isSelected && (
                            <motion.div
                              initial={{ scale: 0 }}
                              animate={{ scale: 1 }}
                              className={`absolute top-2 right-2 w-2 h-2 rounded-full ${colors.iconBg} shadow-sm`}
                            />
                          )}
                          <motion.div
                            initial={{ opacity: 0, x: -4 }}
                            whileHover={{ opacity: 1, x: 0 }}
                            className={`absolute bottom-3 right-3 ${colors.text} opacity-0 group-hover:opacity-100 transition-opacity`}
                          >
                            <ChevronRight size={16} />
                          </motion.div>
                        </motion.button>
                      );
                    })}
                  </AnimatePresence>
                </div>
              </div>
            );
          }

          // Accordion view (when not searching)
          return (
            <div key={category} className="border border-gray-200 rounded-lg overflow-hidden bg-white">
              {/* Accordion Header */}
              <button
                onClick={() => handleAccordionToggle(category)}
                className="w-full flex items-center justify-between px-4 py-3 hover:bg-gray-50 transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-lg bg-gray-100">
                    <CategoryIcon size={18} className="text-gray-600" />
                  </div>
                  <div className="text-left">
                    <h3 className="text-sm font-semibold text-gray-900">{metadata.label}</h3>
                    <p className="text-xs text-gray-500">{categoryActions.length} {categoryActions.length === 1 ? 'action' : 'actions'}</p>
                  </div>
                </div>
                <motion.div
                  animate={{ rotate: isOpen ? 180 : 0 }}
                  transition={{ duration: 0.2 }}
                >
                  <ChevronDown className="text-gray-400" size={20} />
                </motion.div>
              </button>

              {/* Accordion Content */}
              <AnimatePresence>
                {isOpen && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.3, ease: "easeInOut" }}
                    className="overflow-hidden"
                  >
                    <div className="p-4 pt-3 border-t border-gray-100">
                      <div className="grid grid-cols-2 gap-3">
                        {categoryActions.map((action, index) => {
                          const Icon = action.icon;
                          const colors = colorMap[action.color] || colorMap.blue; // Fallback to blue if color not found
                          const isSelected = selectedAction === action.id;

                          return (
                            <motion.button
                              key={action.id}
                              initial={{ opacity: 0, scale: 0.9 }}
                              animate={{ opacity: 1, scale: 1 }}
                              transition={{ duration: 0.2, delay: index * 0.03 }}
                              onClick={() => {
                                console.log("[StudioActions] Button clicked:", action.id);
                                if (action.id === "create-agent") {
                                  dispatch(setSidebarMode("create-agent"));
                                }
                                onActionSelect(action.id);
                              }}
                              whileHover={{ 
                                scale: 1.03,
                                y: -2,
                              }}
                              whileTap={{ scale: 0.97 }}
                              className={`group relative flex flex-col items-start gap-3 p-4 rounded-xl transition-all duration-200 ${
                                isSelected
                                  ? `bg-gradient-to-br ${colors.bgGradient} ${colors.text} border-2 ${colors.border} shadow-lg ${colors.shadow}`
                                  : `bg-white hover:bg-gray-50 text-gray-700 border border-gray-200 hover:border-gray-300 hover:shadow-md`
                              }`}
                              title={action.description}
                            >
                              {/* Icon Container */}
                              <div
                                className={`relative p-3 rounded-xl transition-all duration-200 ${
                                  isSelected
                                    ? `${colors.iconBg} text-white shadow-lg`
                                    : `${colors.bg} ${colors.text} group-hover:scale-110`
                                }`}
                              >
                                <Icon
                                  size={22}
                                  className={isSelected ? "text-white" : colors.text}
                                />
                                {isSelected && (
                                  <motion.div
                                    className={`absolute inset-0 rounded-xl ${colors.iconBg} opacity-20 blur-xl`}
                                    animate={{ opacity: [0.2, 0.3, 0.2] }}
                                    transition={{ duration: 2, repeat: Infinity }}
                                  />
                                )}
                              </div>

                              {/* Label and Description */}
                              <div className="flex-1 w-full text-left space-y-1">
                                <p
                                  className={`text-sm font-semibold leading-tight ${
                                    isSelected ? colors.text : "text-gray-900"
                                  }`}
                                >
                                  {action.label}
                                </p>
                                <p
                                  className={`text-xs leading-tight line-clamp-2 ${
                                    isSelected ? `${colors.text} opacity-80` : "text-gray-500"
                                  }`}
                                >
                                  {action.description}
                                </p>
                              </div>

                              {/* Selection Indicator */}
                              {isSelected && (
                                <motion.div
                                  initial={{ scale: 0 }}
                                  animate={{ scale: 1 }}
                                  className={`absolute top-2 right-2 w-2 h-2 rounded-full ${colors.iconBg} shadow-sm`}
                                />
                              )}

                              {/* Hover Arrow */}
                              <motion.div
                                initial={{ opacity: 0, x: -4 }}
                                whileHover={{ opacity: 1, x: 0 }}
                                className={`absolute bottom-3 right-3 ${colors.text} opacity-0 group-hover:opacity-100 transition-opacity`}
                              >
                                <ChevronRight size={16} />
                              </motion.div>
                            </motion.button>
                          );
                        })}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          );
        })}

        {/* No Results */}
        {filteredActions.length === 0 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="text-center py-12"
          >
            <Search className="w-12 h-12 mx-auto mb-3 text-gray-300" />
            <p className="text-sm font-medium text-gray-600 mb-1">No actions found</p>
            <p className="text-xs text-gray-500">Try a different search term</p>
          </motion.div>
        )}
      </div>
    </div>
  );
}
