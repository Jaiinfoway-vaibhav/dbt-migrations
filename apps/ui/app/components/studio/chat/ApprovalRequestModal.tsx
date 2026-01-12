"use client";

import { FC, useState, useEffect } from "react";
import { Shield, CheckCircle2, XCircle, Clock, AlertCircle, X } from "lucide-react";

interface ApprovalRequestModalProps {
    approvalId: string;
    agentId: string;
    toolName: string;
    toolArguments: Record<string, any>;
    expiresAt: string;
    timeoutSeconds: number;
    metadata?: Record<string, any>;
    onApprove: (approvalId: string, reason?: string) => Promise<void>;
    onReject: (approvalId: string, reason?: string) => Promise<void>;
    onClose: () => void;
}

const ApprovalRequestModal: FC<ApprovalRequestModalProps> = ({
    approvalId,
    agentId,
    toolName,
    toolArguments,
    expiresAt,
    timeoutSeconds,
    metadata,
    onApprove,
    onReject,
    onClose,
}) => {
    const [remainingSeconds, setRemainingSeconds] = useState<number>(0);
    const [reason, setReason] = useState("");
    const [showReasonInput, setShowReasonInput] = useState(false);
    const [isProcessing, setIsProcessing] = useState(false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        // Temporarily disable expiration for testing - always show as active
        setRemainingSeconds(999999);
        
        // Original expiration logic (disabled for testing):
        // const calculateRemaining = () => {
        //     const expires = new Date(expiresAt).getTime();
        //     const now = Date.now();
        //     const remaining = Math.max(0, Math.floor((expires - now) / 1000));
        //     setRemainingSeconds(remaining);
        // };
        // calculateRemaining();
        // const interval = setInterval(calculateRemaining, 1000);
        // return () => clearInterval(interval);
    }, [expiresAt]);

    const formatTime = (seconds: number) => {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins}:${secs.toString().padStart(2, "0")}`;
    };

    const handleApprove = async () => {
        setIsProcessing(true);
        setError(null);
        try {
            await onApprove(approvalId, reason || undefined);
            onClose();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to approve action");
        } finally {
            setIsProcessing(false);
        }
    };

    const handleReject = async () => {
        if (!showReasonInput) {
            setShowReasonInput(true);
            return;
        }
        setIsProcessing(true);
        setError(null);
        try {
            await onReject(approvalId, reason || undefined);
            onClose();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to reject action");
        } finally {
            setIsProcessing(false);
        }
    };

    // Temporarily disable expiration check for testing
    const isExpired = false; // remainingSeconds === 0;

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
            <div className="bg-white rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                {/* Header */}
                <div className="sticky top-0 bg-gradient-to-r from-amber-50 to-orange-50 border-b-2 border-amber-300 px-6 py-4 flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <div className="p-2 bg-amber-100 rounded-lg">
                            <Shield className="w-6 h-6 text-amber-700" />
                        </div>
                        <div>
                            <h2 className="text-xl font-bold text-gray-900">Action Requires Approval</h2>
                            <p className="text-sm text-gray-600">Review the action before proceeding</p>
                        </div>
                    </div>
                    <button
                        onClick={onClose}
                        className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
                        aria-label="Close"
                    >
                        <X className="w-5 h-5 text-gray-600" />
                    </button>
                </div>

                {/* Content */}
                <div className="p-6 space-y-4">
                    {/* Timer */}
                    <div className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                        <div className="flex items-center gap-2">
                            <Clock className="w-5 h-5 text-gray-600" />
                            <span className="text-sm font-medium text-gray-700">Time Remaining:</span>
                        </div>
                        <span className={`text-lg font-bold ${remainingSeconds < 60 ? "text-red-600" : "text-gray-900"}`}>
                            {formatTime(remainingSeconds)}
                        </span>
                    </div>

                    {isExpired && (
                        <div className="flex items-center gap-2 p-3 bg-red-100 text-red-700 rounded-lg">
                            <AlertCircle className="w-5 h-5" />
                            <span className="text-sm font-medium">This approval request has expired</span>
                        </div>
                    )}

                    {/* Tool Name */}
                    <div>
                        <label className="block text-sm font-semibold text-gray-700 mb-2">Tool:</label>
                        <div className="bg-gray-50 px-4 py-3 rounded-lg border border-gray-200">
                            <code className="text-sm font-mono text-gray-900">{toolName}</code>
                        </div>
                    </div>

                    {/* Tool Arguments */}
                    {toolArguments && Object.keys(toolArguments).length > 0 && (
                        <div>
                            <label className="block text-sm font-semibold text-gray-700 mb-2">Arguments:</label>
                            <div className="bg-gray-50 px-4 py-3 rounded-lg border border-gray-200 max-h-60 overflow-y-auto">
                                <pre className="text-xs text-gray-800 whitespace-pre-wrap">
                                    {JSON.stringify(toolArguments, null, 2)}
                                </pre>
                            </div>
                        </div>
                    )}

                    {/* Description */}
                    {metadata?.tool_description && (
                        <div>
                            <label className="block text-sm font-semibold text-gray-700 mb-2">Description:</label>
                            <div className="bg-gray-50 px-4 py-3 rounded-lg border border-gray-200">
                                <p className="text-sm text-gray-700">{metadata.tool_description}</p>
                            </div>
                        </div>
                    )}

                    {/* Reason Input (for rejection) */}
                    {showReasonInput && (
                        <div>
                            <label className="block text-sm font-semibold text-gray-700 mb-2">
                                Reason for Rejection (optional):
                            </label>
                            <textarea
                                value={reason}
                                onChange={(e) => setReason(e.target.value)}
                                placeholder="Enter reason for rejection..."
                                className="w-full px-4 py-3 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-red-500 resize-none"
                                rows={3}
                            />
                        </div>
                    )}

                    {/* Error Message */}
                    {error && (
                        <div className="p-3 bg-red-50 border border-red-200 rounded-lg">
                            <p className="text-sm text-red-700">{error}</p>
                        </div>
                    )}

                    {/* Action Buttons */}
                    {!isExpired && (
                        <div className="flex gap-3 pt-4 border-t border-gray-200">
                            <button
                                onClick={handleApprove}
                                disabled={isProcessing}
                                className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-semibold disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                <CheckCircle2 className="w-5 h-5" />
                                {isProcessing ? "Processing..." : "Approve"}
                            </button>
                            <button
                                onClick={handleReject}
                                disabled={isProcessing}
                                className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors font-semibold disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                <XCircle className="w-5 h-5" />
                                {showReasonInput ? (isProcessing ? "Processing..." : "Confirm Reject") : "Reject"}
                            </button>
                        </div>
                    )}

                    {isExpired && (
                        <div className="pt-4 border-t border-gray-200">
                            <button
                                onClick={onClose}
                                className="w-full px-6 py-3 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors font-semibold"
                            >
                                Close
                            </button>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default ApprovalRequestModal;

