"use client";

import { FC, useState } from "react";
import { Plus, Users } from "lucide-react";
import { CommentDialog } from "./CommentDialog";

interface CommentableSubAgentItemProps {
    subAgent: {
        name: string;
        description: string;
        system_prompt?: string;
        tools?: string[];
        justification?: string;
    };
    onComment: (targetId: string, comment: string) => void;
    comments?: Array<{ text: string; timestamp?: string }>;
}

export const CommentableSubAgentItem: FC<CommentableSubAgentItemProps> = ({
    subAgent,
    onComment,
    comments = [],
}) => {
    const [isHovered, setIsHovered] = useState(false);
    const [isCommentDialogOpen, setIsCommentDialogOpen] = useState(false);
    const [isHighlighted, setIsHighlighted] = useState(comments.length > 0);

    const targetId = `subagent:${subAgent.name}`;

    const handlePlusClick = () => {
        setIsCommentDialogOpen(true);
        setIsHighlighted(true);
    };

    const handleCommentSubmit = (comment: string) => {
        onComment(targetId, comment);
        setIsHighlighted(true);
    };

    return (
        <div
            className="relative group pl-6"
            onMouseEnter={() => setIsHovered(true)}
            onMouseLeave={() => setIsHovered(false)}
        >
            {/* Plus icon - appears on hover */}
            {isHovered && (
                <button
                    onClick={handlePlusClick}
                    className="absolute left-0 top-0 w-5 h-5 flex items-center justify-center text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded transition-colors z-10"
                    aria-label="Add comment"
                >
                    <Plus size={14} />
                </button>
            )}

            {/* Comment count badge */}
            {comments.length > 0 && !isHovered && (
                <div className="absolute left-0 top-0 w-5 h-5 flex items-center justify-center text-xs text-blue-600 bg-blue-50 rounded">
                    {comments.length}
                </div>
            )}

            {/* Sub-agent content */}
            <div
                className={`px-3 py-2.5 rounded-lg border transition-colors ${
                    isHighlighted
                        ? "bg-blue-50 border-blue-200"
                        : isHovered
                        ? "bg-gray-50 border-gray-200"
                        : "bg-white border-gray-100"
                }`}
            >
                <div className="flex items-start gap-2">
                    <div className="p-1 bg-purple-100 rounded mt-0.5">
                        <Users size={14} className="text-purple-600" />
                    </div>
                    <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm text-gray-900">{subAgent.name}</div>
                        <div className="text-xs text-gray-600 mt-0.5">{subAgent.description}</div>
                        {subAgent.justification && (
                            <div className="text-xs text-gray-500 mt-1 italic">
                                {subAgent.justification}
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Comment dialog */}
            {isCommentDialogOpen && (
                <div className="mt-2">
                    <CommentDialog
                        targetId={targetId}
                        targetLabel={subAgent.name}
                        isOpen={isCommentDialogOpen}
                        onClose={() => setIsCommentDialogOpen(false)}
                        onSubmit={handleCommentSubmit}
                    />
                </div>
            )}
        </div>
    );
};

