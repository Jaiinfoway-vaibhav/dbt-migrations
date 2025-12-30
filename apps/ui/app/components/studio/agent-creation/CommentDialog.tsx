"use client";

import { FC, useState } from "react";
import { X } from "lucide-react";

interface CommentDialogProps {
    targetId: string;
    targetLabel: string;
    isOpen: boolean;
    onClose: () => void;
    onSubmit: (comment: string) => void;
}

export const CommentDialog: FC<CommentDialogProps> = ({
    targetId,
    targetLabel,
    isOpen,
    onClose,
    onSubmit,
}) => {
    const [comment, setComment] = useState("");

    if (!isOpen) return null;

    const handleSubmit = () => {
        if (comment.trim()) {
            onSubmit(comment.trim());
            setComment("");
            onClose();
        }
    };

    const handleCancel = () => {
        setComment("");
        onClose();
    };

    return (
        <div className="mt-2 border border-gray-200 rounded-lg bg-white shadow-sm">
            <div className="p-3">
                <div className="text-xs text-gray-500 mb-2">
                    Leave a comment on: <span className="font-medium">{targetLabel}</span>
                </div>
                <textarea
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    placeholder="Add your feedback or request changes..."
                    className="w-full h-20 px-3 py-2 text-sm border border-gray-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
                    autoFocus
                    onKeyDown={(e) => {
                        if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                            handleSubmit();
                        } else if (e.key === "Escape") {
                            handleCancel();
                        }
                    }}
                />
                <div className="flex items-center justify-end gap-2 mt-2">
                    <button
                        onClick={handleCancel}
                        className="px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-100 rounded-md transition-colors"
                    >
                        Cancel
                    </button>
                    <button
                        onClick={handleSubmit}
                        disabled={!comment.trim()}
                        className="px-3 py-1.5 text-sm bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                    >
                        Add Comment
                    </button>
                </div>
            </div>
        </div>
    );
};

