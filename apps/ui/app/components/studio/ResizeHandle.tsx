import { FC } from "react";

interface ResizeHandleProps {
    onMouseDown: (e: React.MouseEvent) => void;
    className?: string;
}

const ResizeHandle: FC<ResizeHandleProps> = ({ onMouseDown, className = "" }) => {
    return (
        <div
            onMouseDown={onMouseDown}
            className={`w-2 h-full cursor-col-resize hover:bg-blue-400/30 active:bg-blue-500/50 transition-colors z-10 flex items-center justify-center group ${className}`}
            title="Drag to resize"
        >
            <div className="w-1 h-12 bg-gray-300 group-hover:bg-blue-500 group-active:bg-blue-600 rounded-full transition-colors shadow-sm" />
        </div>
    );
};

export default ResizeHandle;
