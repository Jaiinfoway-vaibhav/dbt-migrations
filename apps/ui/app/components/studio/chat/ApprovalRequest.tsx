import { FC, useState, useEffect } from "react";
import { Shield, CheckCircle2, XCircle, Clock, AlertCircle } from "lucide-react";

interface ApprovalRequestProps {
    approvalId: string;
    agentId: string;
    toolName: string;
    toolArguments: Record<string, any>;
    expiresAt: string;
    timeoutSeconds: number;
    metadata?: Record<string, any>;
    onApprove: (approvalId: string, reason?: string) => void;
    onReject: (approvalId: string, reason?: string) => void;
}

const ApprovalRequest: FC<ApprovalRequestProps> = ({
    approvalId,
    agentId,
    toolName,
    toolArguments,
    expiresAt,
    timeoutSeconds,
    metadata,
    onApprove,
    onReject,
}) => {
    const [remainingSeconds, setRemainingSeconds] = useState<number>(0);
    const [reason, setReason] = useState("");
    const [showReasonInput, setShowReasonInput] = useState(false);

    useEffect(() => {
        const calculateRemaining = () => {
            const expires = new Date(expiresAt).getTime();
            const now = Date.now();
            const remaining = Math.max(0, Math.floor((expires - now) / 1000));
            setRemainingSeconds(remaining);
        };

        calculateRemaining();
        const interval = setInterval(calculateRemaining, 1000);

        return () => clearInterval(interval);
    }, [expiresAt]);

    const formatTime = (seconds: number) => {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins}:${secs.toString().padStart(2, "0")}`;
    };

    const handleApprove = () => {
        onApprove(approvalId, reason || undefined);
    };

    const handleReject = () => {
        if (!showReasonInput) {
            setShowReasonInput(true);
            return;
        }
        onReject(approvalId, reason || undefined);
    };

    const isExpired = remainingSeconds === 0;

    return (
        <div className="my-4 p-4 bg-gradient-to-r from-amber-50 to-orange-50 border-2 border-amber-300 rounded-xl shadow-lg">
            <div className="flex items-start gap-3">
                <div className="p-2 bg-amber-100 rounded-lg">
                    <Shield className="w-5 h-5 text-amber-700" />
                </div>
                <div className="flex-1">
                    <div className="flex items-center justify-between mb-2">
                        <h3 className="font-semibold text-gray-900 flex items-center gap-2">
                            Action Requires Approval
                            {isExpired && (
                                <span className="text-xs px-2 py-1 bg-red-100 text-red-700 rounded-full">
                                    Expired
                                </span>
                            )}
                        </h3>
                        <div className="flex items-center gap-2 text-sm text-gray-600">
                            <Clock className="w-4 h-4" />
                            <span className={remainingSeconds < 60 ? "text-red-600 font-semibold" : ""}>
                                {formatTime(remainingSeconds)}
                            </span>
                        </div>
                    </div>

                    <div className="space-y-3">
                        <div>
                            <p className="text-sm font-medium text-gray-700 mb-1">Tool:</p>
                            <p className="text-sm text-gray-900 bg-white px-3 py-2 rounded-lg border border-gray-200 font-mono">
                                {toolName}
                            </p>
                        </div>

                        {toolArguments && Object.keys(toolArguments).length > 0 && (
                            <div>
                                <p className="text-sm font-medium text-gray-700 mb-1">Arguments:</p>
                                <div className="text-sm text-gray-900 bg-white px-3 py-2 rounded-lg border border-gray-200 max-h-40 overflow-y-auto">
                                    <pre className="whitespace-pre-wrap text-xs">
                                        {JSON.stringify(toolArguments, null, 2)}
                                    </pre>
                                </div>
                            </div>
                        )}

                        {metadata?.tool_description && (
                            <div>
                                <p className="text-sm font-medium text-gray-700 mb-1">Description:</p>
                                <p className="text-sm text-gray-600 bg-white px-3 py-2 rounded-lg border border-gray-200">
                                    {metadata.tool_description}
                                </p>
                            </div>
                        )}

                        {showReasonInput && (
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">
                                    Reason (optional):
                                </label>
                                <textarea
                                    value={reason}
                                    onChange={(e) => setReason(e.target.value)}
                                    placeholder="Enter reason for rejection..."
                                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-red-500 resize-none"
                                    rows={2}
                                />
                            </div>
                        )}

                        {!isExpired && (
                            <div className="flex gap-2 pt-2">
                                <button
                                    onClick={handleApprove}
                                    className="flex-1 flex items-center justify-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-medium"
                                >
                                    <CheckCircle2 className="w-4 h-4" />
                                    Approve
                                </button>
                                <button
                                    onClick={handleReject}
                                    className="flex-1 flex items-center justify-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors font-medium"
                                >
                                    <XCircle className="w-4 h-4" />
                                    {showReasonInput ? "Confirm Reject" : "Reject"}
                                </button>
                            </div>
                        )}

                        {isExpired && (
                            <div className="flex items-center gap-2 px-3 py-2 bg-red-100 text-red-700 rounded-lg">
                                <AlertCircle className="w-4 h-4" />
                                <span className="text-sm font-medium">This approval request has expired</span>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default ApprovalRequest;

