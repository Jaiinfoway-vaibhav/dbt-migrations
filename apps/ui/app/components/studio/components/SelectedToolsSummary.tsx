import { FC } from "react";
import { Wrench } from "lucide-react";
import { SelectedTool } from "../AgentBuilderExplorer";

interface SelectedToolsSummaryProps {
    selectedTools: SelectedTool[];
}

const SelectedToolsSummary: FC<SelectedToolsSummaryProps> = ({ selectedTools }) => {
    if (selectedTools.length === 0) return null;

    return (
        <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
                Selected Tools ({selectedTools.length})
            </label>
            <div className="space-y-2">
                {selectedTools.map((tool, index) => (
                    <div key={index} className="px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm">
                        <div className="flex items-center gap-2">
                            <Wrench size={14} className="text-indigo-500" />
                            <span className="font-medium text-gray-900">{tool.toolName}</span>
                            <span className="text-xs text-gray-400">from {tool.server.replace("-mcp", "")}</span>
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
};

export default SelectedToolsSummary;

