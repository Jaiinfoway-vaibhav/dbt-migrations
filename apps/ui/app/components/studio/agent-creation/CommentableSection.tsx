"use client";

import { FC, useState, ReactNode } from "react";
import { Plus } from "lucide-react";
import { CommentDialog } from "./CommentDialog";

interface CommentableSectionProps {
    targetId: string;
    label: string;
    value: string | ReactNode;
    onComment: (targetId: string, comment: string) => void;
    comments?: Array<{ text: string; timestamp?: string }>;
    className?: string;
}

export const CommentableSection: FC<CommentableSectionProps> = ({
    targetId,
    label,
    value,
    onComment,
    comments = [],
    className = "",
}) => {
    const [isHovered, setIsHovered] = useState(false);
    const [isCommentDialogOpen, setIsCommentDialogOpen] = useState(false);
    const [isHighlighted, setIsHighlighted] = useState(comments.length > 0);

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
            className={`relative group pl-6 ${className}`}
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

            {/* Content */}
            <div
                className={`px-2 py-1.5 rounded transition-colors ${
                    isHighlighted ? "bg-blue-50" : isHovered ? "bg-gray-50" : ""
                }`}
            >
                <div className="text-[10px] md:text-xs text-gray-500 mb-1 truncate">{label}</div>
                <div className="text-xs md:text-sm text-gray-900 break-words">
                    {typeof value === "string" ? value : value}
                </div>
            </div>

            {/* Comment dialog */}
            {isCommentDialogOpen && (
                <div className="mt-2">
                    <CommentDialog
                        targetId={targetId}
                        targetLabel={label}
                        isOpen={isCommentDialogOpen}
                        onClose={() => setIsCommentDialogOpen(false)}
                        onSubmit={handleCommentSubmit}
                    />
                </div>
            )}
        </div>
    );
};

