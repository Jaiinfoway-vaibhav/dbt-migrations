"use client";

import React from "react";
import { MessageCircle, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

interface FollowupSuggestionsProps {
  suggestions: string[];
  onSuggestionClick: (suggestion: string) => void;
  className?: string;
}

export const FollowupSuggestions: React.FC<FollowupSuggestionsProps> = ({
  suggestions,
  onSuggestionClick,
  className,
}) => {
  if (!suggestions || suggestions.length === 0) {
    return null;
  }

  return (
    <div className={cn("mt-4 pt-3 border-t border-gray-200", className)}>
      <div className="flex items-center gap-2 mb-2">
        <Sparkles className="w-3.5 h-3.5 text-gray-400" />
        <span className="text-xs font-medium text-gray-500">Suggested follow-ups</span>
      </div>
      <div className="flex flex-wrap gap-2">
        {suggestions.map((suggestion, index) => (
          <button
            key={index}
            onClick={() => onSuggestionClick(suggestion)}
            className={cn(
              "px-3 py-1.5 text-xs font-medium rounded-lg",
              "bg-gray-50 hover:bg-gray-100 border border-gray-200",
              "text-gray-700 hover:text-gray-900",
              "transition-colors duration-150",
              "flex items-center gap-1.5",
              "max-w-full truncate"
            )}
            title={suggestion}
          >
            <MessageCircle className="w-3 h-3 text-gray-400 shrink-0" />
            <span className="truncate">{suggestion}</span>
          </button>
        ))}
      </div>
    </div>
  );
};
