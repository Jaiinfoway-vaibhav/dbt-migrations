import React, { useState, useEffect } from 'react';
import { X, Network, Calendar, Eye, Download, Trash2, RefreshCw, Layers, ArrowRight, Clock } from 'lucide-react';
import { useUser } from '@clerk/nextjs';

interface KnowledgeGraphSnapshot {
    id: string;
    snapshot_id: string;
    session_id: string;
    session_string_id?: string;
    session_title?: string;
    user_id: string;
    title: string;
    description?: string;
    snapshot_type: string;
    nodes_count: number;
    edges_count: number;
    entities_count: number;
    relationships_count: number;
    graph_data: any;
    source_documents: string[];
    triggered_by: string;
    created_at: string;
    updated_at: string;
}

interface MindMapHistoryPanelProps {
    userId?: string;
    onClose: () => void;
    onViewSnapshot?: (snapshot: KnowledgeGraphSnapshot) => void;
}

import { RAG_SERVICE_URL } from "@/lib/config/api-urls";
const RAG_API_URL = RAG_SERVICE_URL;

const MindMapHistoryPanel: React.FC<MindMapHistoryPanelProps> = ({ userId, onClose, onViewSnapshot }) => {
    const { user } = useUser();
    const [snapshots, setSnapshots] = useState<KnowledgeGraphSnapshot[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set());

    // Use provided userId or fall back to Clerk user id
    const effectiveUserId = userId || user?.id;

    const fetchSnapshots = async () => {
        if (!effectiveUserId) {
            setSnapshots([]);
            setLoading(false);
            return;
        }

        try {
            setLoading(true);
            setError(null);

            const params = new URLSearchParams();
            // Fetch all mindmaps for the user (not filtered by session)
            params.append('user_id', effectiveUserId);

            const response = await fetch(`${RAG_API_URL}/api/rag/knowledge-graph/snapshots?${params.toString()}`);

            if (!response.ok) {
                throw new Error('Failed to fetch mind map history');
            }

            const data = await response.json();
            setSnapshots(data.snapshots || []);
        } catch (err) {
            console.error('Error fetching snapshots:', err);
            setError('Failed to load mind map history');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchSnapshots();
    }, [effectiveUserId]);

    const handleDelete = async (snapshotId: string) => {
        if (!confirm('Are you sure you want to delete this mind map snapshot?')) {
            return;
        }

        setDeletingIds(prev => new Set(prev).add(snapshotId));

        try {
            const response = await fetch(`${RAG_API_URL}/api/rag/knowledge-graph/snapshots/${snapshotId}`, {
                method: 'DELETE',
            });

            if (!response.ok) {
                throw new Error('Failed to delete snapshot');
            }

            await fetchSnapshots();
        } catch (err) {
            console.error('Error deleting snapshot:', err);
            alert('Failed to delete snapshot');
        } finally {
            setDeletingIds(prev => {
                const next = new Set(prev);
                next.delete(snapshotId);
                return next;
            });
        }
    };

    const handleDownload = (snapshot: KnowledgeGraphSnapshot) => {
        const dataStr = JSON.stringify(snapshot.graph_data, null, 2);
        const dataUri = 'data:application/json;charset=utf-8,' + encodeURIComponent(dataStr);
        const exportFileDefaultName = `mindmap_${snapshot.snapshot_id}.json`;

        const linkElement = document.createElement('a');
        linkElement.setAttribute('href', dataUri);
        linkElement.setAttribute('download', exportFileDefaultName);
        linkElement.click();
    };

    const formatDate = (dateString: string) => {
        const date = new Date(dateString);
        const now = new Date();
        const diffMs = now.getTime() - date.getTime();
        const diffMins = Math.floor(diffMs / 60000);
        const diffHours = Math.floor(diffMins / 60);
        const diffDays = Math.floor(diffHours / 24);

        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins}m ago`;
        if (diffHours < 24) return `${diffHours}h ago`;
        if (diffDays < 7) return `${diffDays}d ago`;

        return new Intl.DateTimeFormat('en-US', {
            month: 'short',
            day: 'numeric',
            year: date.getFullYear() !== now.getFullYear() ? 'numeric' : undefined,
            hour: '2-digit',
            minute: '2-digit'
        }).format(date);
    };

    const getTriggerIcon = (triggeredBy: string) => {
        switch (triggeredBy) {
            case 'document_upload':
            case 'upload':
                return '📄';
            case 'query':
                return '💬';
            case 'manual':
                return '👤';
            case 'scheduled':
                return '⏰';
            default:
                return '🔄';
        }
    };

    const getTriggerColor = (triggeredBy: string) => {
        switch (triggeredBy) {
            case 'document_upload':
            case 'upload':
                return 'bg-blue-50 text-blue-700 border-blue-200';
            case 'query':
                return 'bg-purple-50 text-purple-700 border-purple-200';
            case 'manual':
                return 'bg-green-50 text-green-700 border-green-200';
            case 'scheduled':
                return 'bg-orange-50 text-orange-700 border-orange-200';
            default:
                return 'bg-gray-50 text-gray-700 border-gray-200';
        }
    };

    return (
        <div className="fixed inset-y-0 right-0 z-[100] w-[400px] bg-white shadow-2xl border-l border-gray-200 flex flex-col animate-in slide-in-from-right duration-300">
            {/* Header */}
            <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-purple-50 to-pink-50">
                <div className="flex items-center gap-3">
                    <div className="p-2 bg-purple-500 rounded-lg">
                        <Network className="w-5 h-5 text-white" />
                    </div>
                    <div>
                        <h2 className="text-xl font-semibold text-gray-900">Mind Map History</h2>
                        <p className="text-sm text-gray-600 mt-0.5">
                            {snapshots.length} {snapshots.length === 1 ? 'version' : 'versions'}
                        </p>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    <button
                        onClick={fetchSnapshots}
                        disabled={loading}
                        className="p-2 text-gray-600 hover:bg-white rounded-lg transition-colors disabled:opacity-50"
                        title="Refresh"
                    >
                        <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
                    </button>
                    <button
                        onClick={onClose}
                        className="p-2 text-gray-600 hover:bg-white rounded-lg transition-colors"
                    >
                        <X className="w-5 h-5" />
                    </button>
                </div>
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto">
                {loading && snapshots.length === 0 ? (
                    <div className="flex items-center justify-center h-64">
                        <div className="text-center">
                            <RefreshCw className="w-8 h-8 text-gray-400 animate-spin mx-auto mb-3" />
                            <p className="text-gray-600">Loading mind maps...</p>
                        </div>
                    </div>
                ) : error ? (
                    <div className="flex items-center justify-center h-64">
                        <div className="text-center">
                            <Network className="w-12 h-12 text-red-400 mx-auto mb-3" />
                            <p className="text-red-600 font-medium mb-2">Failed to load mind maps</p>
                            <p className="text-sm text-gray-500 mb-4">{error}</p>
                            <button
                                onClick={fetchSnapshots}
                                className="px-4 py-2 bg-red-500 text-white rounded-lg hover:bg-red-600 transition-colors"
                            >
                                Try Again
                            </button>
                        </div>
                    </div>
                ) : snapshots.length === 0 ? (
                    <div className="flex items-center justify-center h-64">
                        <div className="text-center">
                            <Network className="w-12 h-12 text-gray-300 mx-auto mb-3" />
                            <p className="text-gray-600 font-medium mb-1">No mind maps yet</p>
                            <p className="text-sm text-gray-500">Mind maps will appear here after uploading documents</p>
                        </div>
                    </div>
                ) : (
                    <div className="p-4 space-y-3">
                        {snapshots.map((snapshot, index) => (
                            <div
                                key={snapshot.snapshot_id}
                                className="bg-white border border-gray-200 rounded-xl p-4 hover:shadow-md transition-all hover:border-purple-300"
                            >
                                {/* Snapshot Header */}
                                <div className="flex items-start justify-between mb-3">
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center gap-2 mb-1">
                                            <h3 className="font-medium text-gray-900 truncate" title={snapshot.title}>
                                                {snapshot.title || `Mind Map #${snapshots.length - index}`}
                                            </h3>
                                            {index === 0 && (
                                                <span className="px-2 py-0.5 bg-purple-100 text-purple-700 text-xs font-medium rounded-full">
                                                    Latest
                                                </span>
                                            )}
                                        </div>
                                        <p className="text-xs text-gray-500 flex items-center gap-1">
                                            <Clock className="w-3 h-3" />
                                            {formatDate(snapshot.created_at)}
                                        </p>
                                        {snapshot.session_title && (
                                            <p className="text-xs text-gray-400 mt-0.5 truncate" title={snapshot.session_title}>
                                                Session: {snapshot.session_title}
                                            </p>
                                        )}
                                    </div>
                                </div>

                                {/* Description */}
                                {snapshot.description && (
                                    <p className="text-sm text-gray-600 mb-3 line-clamp-2">
                                        {snapshot.description}
                                    </p>
                                )}

                                {/* Trigger Badge */}
                                <div className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-medium mb-3 ${getTriggerColor(snapshot.triggered_by)}`}>
                                    <span>{getTriggerIcon(snapshot.triggered_by)}</span>
                                    <span className="capitalize">{snapshot.triggered_by.replace('_', ' ')}</span>
                                </div>

                                {/* Stats Grid */}
                                <div className="grid grid-cols-2 gap-3 mb-3">
                                    <div className="bg-blue-50 rounded-lg p-3">
                                        <div className="flex items-center justify-between">
                                            <span className="text-xs text-blue-600 font-medium">Nodes</span>
                                            <Layers className="w-4 h-4 text-blue-500" />
                                        </div>
                                        <p className="text-xl font-bold text-blue-900 mt-1">{snapshot.nodes_count}</p>
                                    </div>
                                    <div className="bg-purple-50 rounded-lg p-3">
                                        <div className="flex items-center justify-between">
                                            <span className="text-xs text-purple-600 font-medium">Edges</span>
                                            <ArrowRight className="w-4 h-4 text-purple-500" />
                                        </div>
                                        <p className="text-xl font-bold text-purple-900 mt-1">{snapshot.edges_count}</p>
                                    </div>
                                </div>

                                {/* Source Documents */}
                                {snapshot.source_documents && snapshot.source_documents.length > 0 && (
                                    <div className="bg-gray-50 rounded-lg p-2 mb-3">
                                        <p className="text-xs text-gray-600 font-medium mb-1">
                                            From {snapshot.source_documents.length} {snapshot.source_documents.length === 1 ? 'document' : 'documents'}
                                        </p>
                                    </div>
                                )}

                                {/* Actions */}
                                <div className="flex items-center gap-2 pt-3 border-t border-gray-100">
                                    <button
                                        onClick={() => onViewSnapshot?.(snapshot)}
                                        className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-purple-500 text-white rounded-lg hover:bg-purple-600 transition-colors text-sm font-medium"
                                    >
                                        <Eye className="w-4 h-4" />
                                        View
                                    </button>
                                    <button
                                        onClick={() => handleDownload(snapshot)}
                                        className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                                        title="Download JSON"
                                    >
                                        <Download className="w-4 h-4" />
                                    </button>
                                    <button
                                        onClick={() => handleDelete(snapshot.snapshot_id)}
                                        disabled={deletingIds.has(snapshot.snapshot_id)}
                                        className="p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50"
                                        title="Delete snapshot"
                                    >
                                        <Trash2 className="w-4 h-4" />
                                    </button>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Footer Summary */}
            {snapshots.length > 0 && (
                <div className="border-t border-gray-200 p-4 bg-gray-50">
                    <div className="text-sm text-gray-600 text-center">
                        <span className="font-medium">{snapshots.reduce((sum, s) => sum + s.nodes_count, 0)}</span>
                        {' '}total nodes •
                        <span className="font-medium ml-1">{snapshots.reduce((sum, s) => sum + s.edges_count, 0)}</span>
                        {' '}total edges
                    </div>
                </div>
            )}
        </div>
    );
};

export default MindMapHistoryPanel;
