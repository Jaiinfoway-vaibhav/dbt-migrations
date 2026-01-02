"use client";

import { FC, useState } from "react";
import { Plus, Wrench } from "lucide-react";
import { CommentDialog } from "./CommentDialog";

interface CommentableToolItemProps {
    tool: {
        name: string;
        description: string;
        type?: string;
        server?: string | null;
        justification?: string;
    };
    onComment: (targetId: string, comment: string) => void;
    comments?: Array<{ text: string; timestamp?: string }>;
}

export const CommentableToolItem: FC<CommentableToolItemProps> = ({
    tool,
    onComment,
    comments = [],
}) => {
    const [isHovered, setIsHovered] = useState(false);
    const [isCommentDialogOpen, setIsCommentDialogOpen] = useState(false);
    const [isHighlighted, setIsHighlighted] = useState(comments.length > 0);

    const targetId = `tool:${tool.name}`;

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

            {/* Tool content */}
            <div
                className={`px-2 md:px-3 py-2 md:py-2.5 rounded-lg border transition-colors ${
                    isHighlighted
                        ? "bg-blue-50 border-blue-200"
                        : isHovered
                        ? "bg-gray-50 border-gray-200"
                        : "bg-white border-gray-100"
                }`}
            >
                <div className="flex items-start gap-1.5 md:gap-2">
                    <div className="p-0.5 md:p-1 bg-blue-100 rounded mt-0.5 shrink-0">
                        <Wrench size={12} className="md:w-[14px] md:h-[14px] text-blue-600" />
                    </div>
                    <div className="flex-1 min-w-0">
                        <div className="font-medium text-xs md:text-sm text-gray-900 truncate">{tool.name}</div>
                        <div className="text-[11px] md:text-xs text-gray-600 mt-0.5 line-clamp-2 break-words">{tool.description}</div>
                        {tool.justification && (
                            <div className="text-[10px] md:text-xs text-gray-500 mt-1 italic line-clamp-2 break-words">
                                {tool.justification}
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
                        targetLabel={tool.name}
                        isOpen={isCommentDialogOpen}
                        onClose={() => setIsCommentDialogOpen(false)}
                        onSubmit={handleCommentSubmit}
                    />
                </div>
            )}
        </div>
    );
};

