import { FC } from "react";
import { Bot } from "lucide-react";
import { SelectedTool } from "../AgentBuilderExplorer";

interface Subagent {
    id: string;
    name: string;
    description: string;
    system_prompt: string;
    tools: SelectedTool[];
}

interface SelectedSubagentsSummaryProps {
    selectedSubagents: Subagent[];
}

const SelectedSubagentsSummary: FC<SelectedSubagentsSummaryProps> = ({ selectedSubagents }) => {
    if (selectedSubagents.length === 0) return null;

    return (
        <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
                Selected Subagents ({selectedSubagents.length})
            </label>
            <div className="space-y-2">
                {selectedSubagents.map((subagent) => (
                    <div key={subagent.id} className="px-3 py-2 bg-purple-50 border border-purple-200 rounded-lg text-sm">
                        <div className="flex items-center gap-2 mb-1">
                            <Bot size={14} className="text-purple-600" />
                            <span className="font-medium text-purple-900">{subagent.name}</span>
                            <span className="text-xs text-gray-500 ml-auto">{subagent.tools.length} tools</span>
                        </div>
                        {subagent.description && (
                            <p className="text-xs text-purple-700 mt-1">{subagent.description}</p>
                        )}
                    </div>
                ))}
            </div>
        </div>
    );
};

export default SelectedSubagentsSummary;

