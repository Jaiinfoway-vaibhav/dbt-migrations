"use client";

import { FC } from "react";
import { Plus, Minus, Edit } from "lucide-react";

interface DiffViewProps {
    diff: {
        added: any[];
        removed: any[];
        modified: Array<{ field: string; old: any; new: any }>;
    };
}

export const DiffView: FC<DiffViewProps> = ({ diff }) => {
    if (!diff || (diff.added.length === 0 && diff.removed.length === 0 && diff.modified.length === 0)) {
        return null;
    }

    return (
        <div className="mt-4 p-4 bg-gray-50 rounded-lg border border-gray-200">
            <div className="text-sm font-medium text-gray-900 mb-3">Changes Made</div>
            
            <div className="space-y-2">
                {/* Added items */}
                {diff.added.length > 0 && (
                    <div>
                        <div className="text-xs font-medium text-green-700 mb-1 flex items-center gap-1">
                            <Plus size={12} />
                            Added ({diff.added.length})
                        </div>
                        <div className="space-y-1 ml-4">
                            {diff.added.map((item, idx) => (
                                <div key={idx} className="text-xs text-gray-700 bg-green-50 px-2 py-1 rounded">
                                    {item.name || item.field || JSON.stringify(item)}
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Removed items */}
                {diff.removed.length > 0 && (
                    <div>
                        <div className="text-xs font-medium text-red-700 mb-1 flex items-center gap-1">
                            <Minus size={12} />
                            Removed ({diff.removed.length})
                        </div>
                        <div className="space-y-1 ml-4">
                            {diff.removed.map((item, idx) => (
                                <div key={idx} className="text-xs text-gray-700 bg-red-50 px-2 py-1 rounded line-through">
                                    {item.name || item.field || JSON.stringify(item)}
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Modified items */}
                {diff.modified.length > 0 && (
                    <div>
                        <div className="text-xs font-medium text-yellow-700 mb-1 flex items-center gap-1">
                            <Edit size={12} />
                            Modified ({diff.modified.length})
                        </div>
                        <div className="space-y-1 ml-4">
                            {diff.modified.map((item, idx) => (
                                <div key={idx} className="text-xs text-gray-700 bg-yellow-50 px-2 py-1 rounded">
                                    <span className="font-medium">{item.field}:</span>{" "}
                                    <span className="line-through text-gray-500">{String(item.old)}</span>{" "}
                                    → <span className="font-medium">{String(item.new)}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};

