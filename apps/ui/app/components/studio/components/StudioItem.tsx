import { FC } from "react";
import { Pencil } from "lucide-react";

interface StudioItemProps {
    icon: React.ReactNode;
    label: string;
    bgColor: string;
    isBeta?: boolean;
    onClick?: () => void;
}

export const StudioItem: FC<StudioItemProps> = ({ icon, label, bgColor, isBeta, onClick }) => {
    const hasPencil = !['Mind Map', 'Reports'].includes(label);

    return (
        <button
            onClick={onClick}
            className={`p-1 rounded-lg border border-gray-100 flex flex-col gap-1 group transition-all hover:shadow-md hover:border-gray-200 ${bgColor} min-w-0 text-left relative overflow-hidden h-16`}
        >
            <div className="flex justify-between items-start w-full gap-1">
                <div className="p-1 bg-white rounded-md shadow-sm border border-gray-50 flex items-center justify-center shrink-0 w-6 h-6">
                    {icon}
                </div>
                {hasPencil && (
                    <div className="p-0.5 bg-gray-100/50 rounded-md group-hover:bg-white transition-colors shrink-0 border border-transparent group-hover:border-gray-100">
                        <Pencil size={8} className="text-gray-500" />
                    </div>
                )}
            </div>
            <div className="flex items-center gap-1 min-w-0 w-full overflow-hidden">
                {isBeta && (
                    <span className="bg-[#000000] text-[6px] text-white px-0.5 py-0.5 rounded font-bold uppercase tracking-widest shrink-0">
                        BETA
                    </span>
                )}
                <span className="text-[10px] font-semibold text-gray-700 truncate leading-tight">{label}</span>
            </div>
        </button>
    );
};

