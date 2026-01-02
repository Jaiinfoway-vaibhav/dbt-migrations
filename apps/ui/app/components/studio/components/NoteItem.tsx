import { FC, useState } from "react";
import { Play, MoreVertical, Pencil } from "lucide-react";
import * as Icons from "lucide-react";

interface NoteItemProps {
    icon: React.ReactNode;
    title: string;
    subtitle: string;
    onClick?: () => void;
}

export const NoteItem: FC<NoteItemProps> = ({ icon, title, subtitle, onClick }) => {
    const [showMenu, setShowMenu] = useState(false);

    return (
        <div className="relative group min-w-0">
            <div
                className="flex items-center gap-3 py-2 px-1 hover:bg-gray-50 rounded-xl transition-colors cursor-pointer group min-w-0 border-b border-gray-50 last:border-0"
                onClick={onClick}
            >
                <div className="w-8 h-8 flex items-center justify-center shrink-0">
                    {icon}
                </div>
                <div className="flex-1 min-w-0">
                    <h4 className="text-xs font-semibold text-gray-800 truncate leading-tight">{title}</h4>
                    <p className="text-[10px] text-gray-400 font-medium mt-0.5 truncate uppercase tracking-tight">{subtitle}</p>
                </div>
                <div className="flex items-center gap-1 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button className="p-1 px-2.5 bg-blue-50 text-blue-600 rounded-full flex items-center justify-center hover:bg-blue-100 transition-colors shrink-0">
                        <Play size={10} fill="currentColor" />
                    </button>
                    <button
                        onClick={(e) => {
                            e.stopPropagation();
                            setShowMenu(!showMenu);
                        }}
                        className="p-1 text-gray-400 hover:text-gray-900 transition-colors shrink-0"
                    >
                        <MoreVertical size={16} />
                    </button>
                </div>
            </div>

            {showMenu && (
                <>
                    <div className="fixed inset-0 z-[60]" onClick={() => setShowMenu(false)} />
                    <div className="absolute right-0 top-full mt-1 bg-white border border-gray-100 rounded-2xl shadow-2xl py-2 w-48 z-[70] animate-in slide-in-from-top-2 duration-200">
                        {[
                            { label: 'Rename', icon: Pencil },
                            { label: 'Download', icon: Icons.Download },
                            { label: 'Share', icon: Icons.Share2 },
                            { label: 'Delete', icon: Icons.Trash2, color: 'text-rose-500' }
                        ].map((item: any, i) => (
                            <button
                                key={i}
                                className={`w-full flex items-center gap-3 px-4 py-2.5 text-xs font-bold hover:bg-gray-50 transition-colors ${item.color || 'text-gray-700'}`}
                            >
                                <item.icon size={14} />
                                {item.label}
                            </button>
                        ))}
                    </div>
                </>
            )}
        </div>
    );
};

