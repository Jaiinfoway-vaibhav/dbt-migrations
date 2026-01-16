"use client";

import React from "react";
import { motion } from "framer-motion";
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
  Bot,
  Users,
  FolderOpen,
} from "lucide-react";
import { setSidebarMode } from "@/lib/store/slices/studioLayoutSlice";
import { useAppDispatch } from "@/lib/store/hooks";

export type StudioAction =
  | "upload-source"
  | "document-history"
  | "create-agent"
  | "my-agents"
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
}

const actions: ActionItem[] = [
  {
    id: "upload-source",
    icon: Upload,
    label: "Upload a Source",
    description: "Add documents for RAG processing",
    color: "blue",
  },
  {
    id: "document-history",
    icon: FolderOpen,
    label: "Document History",
    description: "View all processed documents",
    color: "amber",
  },
  {
    id: "create-agent",
    icon: Bot,
    label: "Create Agent",
    description: "Build custom AI agents",
    color: "violet",
  },
  {
    id: "my-agents",
    icon: Users,
    label: "My Agents",
    description: "Manage your AI agents",
    color: "slate",
  },
  {
    id: "ai-day-planner",
    icon: Sparkles,
    label: "AI Day Planner",
    description: "Your AI-optimized daily schedule",
    color: "purple",
  },
  {
    id: "ai-meeting-assistant",
    icon: Video,
    label: "AI Meeting Assistant",
    description: "Your AI-powered meeting coordinator",
    color: "green",
  },
  {
    id: "ai-calendar-brain",
    icon: Calendar,
    label: "AI Calendar Brain",
    description: "Your AI-powered time manager",
    color: "orange",
  },
  {
    id: "ai-email-concierge",
    icon: Mail,
    label: "AI Email Concierge",
    description: "Your AI-powered inbox manager",
    color: "pink",
  },
  {
    id: "ai-task-commander",
    icon: CheckSquare,
    label: "AI Task Commander",
    description: "Your AI-powered task strategist",
    color: "indigo",
  },
  {
    id: "ai-knowledge-navigator",
    icon: Network,
    label: "AI Knowledge Navigator",
    description: "Your AI-powered knowledge graph",
    color: "teal",
  },
  {
    id: "intelligence",
    icon: BarChart3,
    label: "Intelligence",
    description: "Full analytics dashboard",
    color: "cyan",
  },
];

const colorMap: Record<string, { bg: string; text: string; hover: string; border: string }> = {
  blue: { bg: "bg-blue-50", text: "text-blue-600", hover: "hover:bg-blue-100", border: "border-blue-200" },
  amber: { bg: "bg-amber-50", text: "text-amber-600", hover: "hover:bg-amber-100", border: "border-amber-200" },
  violet: { bg: "bg-violet-50", text: "text-violet-600", hover: "hover:bg-violet-100", border: "border-violet-200" },
  slate: { bg: "bg-slate-50", text: "text-slate-600", hover: "hover:bg-slate-100", border: "border-slate-200" },
  purple: { bg: "bg-purple-50", text: "text-purple-600", hover: "hover:bg-purple-100", border: "border-purple-200" },
  green: { bg: "bg-green-50", text: "text-green-600", hover: "hover:bg-green-100", border: "border-green-200" },
  orange: { bg: "bg-orange-50", text: "text-orange-600", hover: "hover:bg-orange-100", border: "border-orange-200" },
  pink: { bg: "bg-pink-50", text: "text-pink-600", hover: "hover:bg-pink-100", border: "border-pink-200" },
  indigo: { bg: "bg-indigo-50", text: "text-indigo-600", hover: "hover:bg-indigo-100", border: "border-indigo-200" },
  teal: { bg: "bg-teal-50", text: "text-teal-600", hover: "hover:bg-teal-100", border: "border-teal-200" },
  cyan: { bg: "bg-cyan-50", text: "text-cyan-600", hover: "hover:bg-cyan-100", border: "border-cyan-200" },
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
  return (
    <div className={`${className}`}>
      {/* Compact grid layout for actions */}
      <div className="grid grid-cols-2 gap-2">
        {actions.map((action) => {
          const Icon = action.icon;
          const colors = colorMap[action.color];
          const isSelected = selectedAction === action.id;

          return (
            <motion.button
              key={action.id}
              onClick={() => {
                console.log("[StudioActions] Button clicked:", action.id);
                if(action.id === "create-agent"){
                  dispatch(setSidebarMode("create-agent"));
                }
                onActionSelect(action.id);
              }}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className={`flex flex-col items-center gap-2 px-2 py-3 rounded-lg transition-all ${
                isSelected
                  ? `${colors.bg} ${colors.text} border-2 ${colors.border} shadow-sm`
                  : `bg-white hover:bg-gray-50 text-gray-700 border border-gray-200 ${colors.hover}`
              }`}
              title={action.description}
            >
              <div
                className={`p-2 rounded-lg ${
                  isSelected ? `bg-white/70` : `${colors.bg}`
                }`}
              >
                <Icon
                  size={18}
                  className={isSelected ? colors.text : `${colors.text}`}
                />
              </div>

              <div className="text-center">
                <p
                  className={`text-xs font-semibold ${
                    isSelected ? colors.text : "text-gray-900"
                  } line-clamp-2`}
                >
                  {action.label}
                </p>
              </div>
            </motion.button>
          );
        })}
      </div>
    </div>
  );
}
