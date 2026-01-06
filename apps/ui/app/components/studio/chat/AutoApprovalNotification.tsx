import { FC } from "react";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

export interface AutoApprovalNotificationProps {
    toolName: string;
    toolArguments: Record<string, any>;
    reason: string;
    confidence: number;
    onDismiss?: () => void;
}

const AutoApprovalNotification: FC<AutoApprovalNotificationProps> = ({
    toolName,
    toolArguments,
    reason,
    confidence,
    onDismiss,
}) => {
    const formatToolName = (name: string) => {
        return name
            .split("_")
            .map(word => word.charAt(0).toUpperCase() + word.slice(1))
            .join(" ");
    };

    return (
        <div className="mb-4 p-4 bg-green-50 border border-green-200 rounded-lg">
            <div className="flex items-start justify-between">
                <div className="flex items-start gap-3 flex-1">
                    <div className="mt-0.5">
                        <CheckCircle2 size={20} className="text-green-600" />
                    </div>
                    <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                            <h4 className="text-sm font-medium text-green-900">
                                Auto-Approved: {formatToolName(toolName)}
                            </h4>
                            <span className="px-2 py-0.5 text-xs font-medium bg-green-100 text-green-800 rounded">
                                {(confidence * 100).toFixed(0)}% confidence
                            </span>
                        </div>
                        <p className="text-xs text-green-700 mb-2">{reason}</p>
                        {Object.keys(toolArguments).length > 0 && (
                            <details className="text-xs">
                                <summary className="cursor-pointer text-green-600 hover:text-green-800 font-medium">
                                    View tool arguments
                                </summary>
                                <pre className="mt-2 p-2 bg-green-100 rounded text-xs overflow-x-auto">
                                    {JSON.stringify(toolArguments, null, 2)}
                                </pre>
                            </details>
                        )}
                    </div>
                </div>
                {onDismiss && (
                    <button
                        onClick={onDismiss}
                        className="ml-2 text-green-400 hover:text-green-600 transition-colors"
                        title="Dismiss"
                    >
                        <X size={16} />
                    </button>
                )}
            </div>
        </div>
    );
};

export default AutoApprovalNotification;

