"use client";

import { FC, useState } from "react";
import { Bot, Edit2, Trash2, ChevronDown, ChevronRight } from "lucide-react";
import { SelectedSubagent } from "../AgentBuilderExplorer";
import SubagentConfigurationModal from "./SubagentConfigurationModal";

interface SelectedSubagentsSummaryProps {
    selectedSubagents: SelectedSubagent[];
    onSubagentsChange?: (subagents: SelectedSubagent[]) => void;
}

const SelectedSubagentsSummary: FC<SelectedSubagentsSummaryProps> = ({
    selectedSubagents,
    onSubagentsChange,
}) => {
    const [editingSubagent, setEditingSubagent] = useState<SelectedSubagent | null>(null);
    const [expandedSubagents, setExpandedSubagents] = useState<Set<string>>(new Set());
    const [deletingSubagentId, setDeletingSubagentId] = useState<string | null>(null);

    if (selectedSubagents.length === 0) return null;

    const toggleExpanded = (id: string) => {
        setExpandedSubagents(prev => {
            const next = new Set(prev);
            if (next.has(id)) {
                next.delete(id);
            } else {
                next.add(id);
            }
            return next;
        });
    };

    const handleEdit = (subagent: SelectedSubagent) => {
        setEditingSubagent(subagent);
    };

    const handleDelete = (id: string) => {
        setDeletingSubagentId(id);
    };

    const confirmDelete = () => {
        if (deletingSubagentId && onSubagentsChange) {
            onSubagentsChange(selectedSubagents.filter(sa => sa.id !== deletingSubagentId));
        }
        setDeletingSubagentId(null);
    };

    const handleSave = (updatedSubagent: SelectedSubagent) => {
        if (onSubagentsChange) {
            const index = selectedSubagents.findIndex(sa => sa.id === updatedSubagent.id);
            if (index !== -1) {
                const updated = [...selectedSubagents];
                updated[index] = updatedSubagent;
                onSubagentsChange(updated);
            } else {
                onSubagentsChange([...selectedSubagents, updatedSubagent]);
            }
        }
        setEditingSubagent(null);
    };

    return (
        <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
                Selected Subagents ({selectedSubagents.length})
            </label>
            <div className="space-y-2">
                {selectedSubagents.map((subagent) => {
                    const isExpanded = expandedSubagents.has(subagent.id);
                    const isDeleting = deletingSubagentId === subagent.id;

                    return (
                        <div key={subagent.id} className="bg-purple-50 border border-purple-200 rounded-lg text-sm">
                            <div className="px-3 py-2">
                                <div className="flex items-center gap-2 mb-1">
                                    <button
                                        onClick={() => toggleExpanded(subagent.id)}
                                        className="p-0.5 hover:bg-purple-100 rounded transition-colors shrink-0"
                                    >
                                        {isExpanded ? (
                                            <ChevronDown size={14} className="text-purple-600" />
                                        ) : (
                                            <ChevronRight size={14} className="text-purple-600" />
                                        )}
                                    </button>
                                    <Bot size={14} className="text-purple-600 shrink-0" />
                                    <span className="font-medium text-purple-900 flex-1">{subagent.name}</span>
                                    <span className="text-xs text-gray-500">{subagent.tools.length} tools</span>
                                    {onSubagentsChange && (
                                        <div className="flex items-center gap-1 ml-2">
                                            <button
                                                onClick={() => handleEdit(subagent)}
                                                className="p-1 text-purple-600 hover:bg-purple-100 rounded transition-colors"
                                                title="Edit subagent"
                                            >
                                                <Edit2 size={14} />
                                            </button>
                                            <button
                                                onClick={() => handleDelete(subagent.id)}
                                                className="p-1 text-red-600 hover:bg-red-100 rounded transition-colors"
                                                title="Delete subagent"
                                            >
                                                <Trash2 size={14} />
                                            </button>
                                        </div>
                                    )}
                                </div>
                                {subagent.description && (
                                    <p className="text-xs text-purple-700 mt-1 ml-6">{subagent.description}</p>
                                )}
                                {isDeleting && (
                                    <div className="mt-2 ml-6 p-2 bg-red-50 border border-red-200 rounded text-xs">
                                        <p className="text-red-800 mb-2">Are you sure you want to delete this subagent?</p>
                                        <div className="flex gap-2">
                                            <button
                                                onClick={confirmDelete}
                                                className="px-3 py-1 bg-red-600 text-white rounded hover:bg-red-700 transition-colors"
                                            >
                                                Delete
                                            </button>
                                            <button
                                                onClick={() => setDeletingSubagentId(null)}
                                                className="px-3 py-1 bg-gray-200 text-gray-700 rounded hover:bg-gray-300 transition-colors"
                                            >
                                                Cancel
                                            </button>
                                        </div>
                                    </div>
                                )}
                            </div>
                            {isExpanded && (
                                <div className="px-3 pb-2 ml-6 border-t border-purple-200 pt-2">
                                    <div className="text-xs text-purple-700 font-medium mb-1">Tools:</div>
                                    <div className="space-y-1">
                                        {subagent.tools.map((tool, index) => (
                                            <div
                                                key={`${tool.server}-${tool.toolName}-${index}`}
                                                className="text-xs text-purple-600 flex items-center gap-2"
                                            >
                                                <span className="w-1.5 h-1.5 bg-purple-400 rounded-full shrink-0" />
                                                <span className="truncate">{tool.toolName}</span>
                                                {tool.server !== "system" && (
                                                    <span className="text-purple-400 truncate">({tool.server.replace("-mcp", "")})</span>
                                                )}
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>

            {/* Edit Modal */}
            {editingSubagent && (
                <SubagentConfigurationModal
                    isOpen={!!editingSubagent}
                    onClose={() => setEditingSubagent(null)}
                    subagent={editingSubagent}
                    onSave={handleSave}
                    existingSubagents={selectedSubagents}
                />
            )}
        </div>
    );
};

export default SelectedSubagentsSummary;

