import { FC } from "react";
import { RotateCw } from "lucide-react";

interface GeneratingItemProps {
    label: string;
}

export const GeneratingItem: FC<GeneratingItemProps> = ({ label }) => (
    <div className="flex items-center gap-3 p-3 rounded-xl bg-gray-50 border border-transparent animate-pulse">
        <div className="p-2.5 bg-white rounded-full border border-gray-100 shadow-sm shrink-0">
            <RotateCw size={18} className="text-blue-500 animate-spin" />
        </div>
        <div className="flex-1 min-w-0">
            <h4 className="text-xs font-semibold text-gray-800 truncate">Generating {label}...</h4>
            <p className="text-[10px] text-gray-400 font-medium mt-0.5 truncate">Come back in a few minutes</p>
        </div>
    </div>
);

