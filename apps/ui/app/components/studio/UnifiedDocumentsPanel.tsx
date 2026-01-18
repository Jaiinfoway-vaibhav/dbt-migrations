import React, { useState, useEffect } from 'react';
import { X, FileText, Upload, Trash2, RefreshCw, Database, CheckCircle, Clock, XCircle, Eye, AlertTriangle } from 'lucide-react';
import { useUser } from '@clerk/nextjs';
import { RAG_SERVICE_URL } from "@/lib/config/api-urls";
import { clearKnowledgeBase } from "@/lib/api/rag";
import { motion, AnimatePresence } from "framer-motion";

const RAG_API_URL = RAG_SERVICE_URL;

interface Document {
    id: string;
    document_id: string;
    filename: string;
    file_type: string;
    file_size_bytes?: number;
    chunks_count: number;
    total_chars: number;
    status: 'processing' | 'ready' | 'error';
    error_message?: string;
    created_at: string;
    processed_at?: string;
}

interface UnifiedDocumentsPanelProps {
    isOpen: boolean;
    onClose: () => void;
    onDocumentSelect: (documentId: string, filename: string) => void;
    activeDocumentId: string | null;
    onUploadClick: () => void;
    sessionId?: string | null;
    agentId?: string | null;
}

const UnifiedDocumentsPanel: React.FC<UnifiedDocumentsPanelProps> = ({
    isOpen,
    onClose,
    onDocumentSelect,
    activeDocumentId,
    onUploadClick,
    sessionId,
    agentId
}) => {
    const { user } = useUser();
    const [documents, setDocuments] = useState<Document[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set());
    const [isClearing, setIsClearing] = useState(false);

    const fetchDocuments = async () => {
        try {
            setLoading(true);
            setError(null);

            const params = new URLSearchParams();
            if (user?.id) {
                params.append('user_id', user.id);
            }
            // Add session_id and agent_id for proper isolation
            if (sessionId) {
                params.append('session_id', sessionId);
            }
            if (agentId) {
                params.append('agent_id', agentId);
            }

            const url = `${RAG_API_URL}/api/rag/documents?${params.toString()}`;
            const response = await fetch(url);

            if (!response.ok) {
                throw new Error('Failed to fetch documents');
            }

            const data = await response.json();
            setDocuments(data.documents || []);
        } catch (err) {
            console.error('[UnifiedDocuments] Error fetching:', err);
            setError('Failed to load documents');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchDocuments();
        // Auto-refresh every 5 seconds while panel is open
        const interval = setInterval(fetchDocuments, 5000);
        return () => clearInterval(interval);
    }, [user?.id, sessionId, agentId]);

    const handleDelete = async (documentId: string, e: React.MouseEvent) => {
        e.stopPropagation(); // Prevent document selection

        if (!confirm('Delete this document from knowledge base?')) {
            return;
        }

        setDeletingIds(prev => new Set(prev).add(documentId));

        try {
            const response = await fetch(`${RAG_API_URL}/api/rag/documents/${documentId}`, {
                method: 'DELETE',
            });

            if (!response.ok) {
                throw new Error('Failed to delete');
            }

            await fetchDocuments();
        } catch (err) {
            console.error('Delete error:', err);
            alert('Failed to delete document');
        } finally {
            setDeletingIds(prev => {
                const next = new Set(prev);
                next.delete(documentId);
                return next;
            });
        }
    };

    const handleClearAll = async () => {
        if (!user?.id) {
            alert('Please sign in to clear knowledge base');
            return;
        }

        const totalChunks = documents.reduce((sum, doc) => sum + doc.chunks_count, 0);

        if (!confirm(`⚠️ WARNING: This will permanently delete ALL ${documents.length} documents (${totalChunks} chunks) from your knowledge base. This cannot be undone. Are you absolutely sure?`)) {
            return;
        }

        setIsClearing(true);
        try {
            await clearKnowledgeBase(user.id);
            await fetchDocuments();
            alert('✅ Knowledge base cleared successfully!');
        } catch (err) {
            console.error('[UnifiedDocuments] Clear failed:', err);
            alert('❌ Failed to clear knowledge base. Please try again.');
        } finally {
            setIsClearing(false);
        }
    };

    const formatFileSize = (bytes?: number) => {
        if (!bytes) return 'Unknown';
        const kb = bytes / 1024;
        if (kb < 1024) return `${kb.toFixed(1)} KB`;
        return `${(kb / 1024).toFixed(1)} MB`;
    };

    const formatDate = (dateString: string) => {
        const date = new Date(dateString);
        const now = new Date();
        const diffMs = now.getTime() - date.getTime();
        const diffMins = Math.floor(diffMs / 60000);

        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins}m ago`;
        if (diffMins < 1440) return `${Math.floor(diffMins / 60)}h ago`;

        return new Intl.DateTimeFormat('en-US', {
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        }).format(date);
    };

    const getStatusIcon = (status: string) => {
        switch (status) {
            case 'ready':
                return <CheckCircle className="w-4 h-4 text-green-500" />;
            case 'processing':
                return <Clock className="w-4 h-4 text-yellow-500 animate-spin" />;
            case 'error':
                return <XCircle className="w-4 h-4 text-red-500" />;
            default:
                return <Clock className="w-4 h-4 text-gray-400" />;
        }
    };

    return (
        <AnimatePresence>
            {isOpen && (
                <>
                    {/* Backdrop */}
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        onClick={onClose}
                        className="fixed inset-0 bg-black/20 z-[90] backdrop-blur-sm"
                    />
                    
                    {/* Panel */}
                    <motion.div
                        initial={{ x: "-100%" }}
                        animate={{ x: 0 }}
                        exit={{ x: "-100%" }}
                        transition={{ type: "spring", damping: 25, stiffness: 200 }}
                        className="fixed inset-y-0 left-0 z-[100] w-[380px] bg-white shadow-2xl border-r border-gray-200 flex flex-col"
                    >
                        {/* Header */}
                        <div className="flex items-center justify-between p-4 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-indigo-50">
                            <div className="flex items-center gap-2">
                                <Database className="w-5 h-5 text-blue-600" />
                                <h2 className="text-lg font-semibold text-gray-900">Documents</h2>
                                <span className="text-sm text-gray-600">({documents.length})</span>
                            </div>
                            <div className="flex items-center gap-1">
                                <button
                                    onClick={fetchDocuments}
                                    disabled={loading}
                                    className="p-2 text-gray-600 hover:bg-white rounded-lg transition-colors disabled:opacity-50"
                                    title="Refresh"
                                >
                                    <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                                </button>
                                <button
                                    onClick={onClose}
                                    className="p-2 text-gray-600 hover:bg-white rounded-lg transition-colors"
                                >
                                    <X className="w-4 h-4" />
                                </button>
                            </div>
                        </div>

                        {/* Upload Button */}
                        <div className="p-3 border-b border-gray-200 bg-gray-50">
                            <button
                                onClick={onUploadClick}
                                className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium"
                            >
                                <Upload className="w-4 h-4" />
                                Upload New Document
                            </button>
                        </div>

                        {/* Documents List */}
                        <div className="flex-1 overflow-y-auto">
                            {loading && documents.length === 0 ? (
                                <div className="flex items-center justify-center h-64">
                                    <div className="text-center">
                                        <RefreshCw className="w-8 h-8 text-gray-400 animate-spin mx-auto mb-3" />
                                        <p className="text-gray-600">Loading documents...</p>
                                    </div>
                                </div>
                            ) : error ? (
                                <div className="flex items-center justify-center h-64">
                                    <div className="text-center">
                                        <XCircle className="w-12 h-12 text-red-400 mx-auto mb-3" />
                                        <p className="text-red-600 font-medium mb-2">Failed to load</p>
                                        <button
                                            onClick={fetchDocuments}
                                            className="px-4 py-2 bg-red-500 text-white rounded-lg hover:bg-red-600"
                                        >
                                            Try Again
                                        </button>
                                    </div>
                                </div>
                            ) : documents.length === 0 ? (
                                <div className="flex items-center justify-center h-64">
                                    <div className="text-center px-6">
                                        <Database className="w-12 h-12 text-gray-300 mx-auto mb-3" />
                                        <p className="text-gray-600 font-medium mb-1">No documents yet</p>
                                        <p className="text-sm text-gray-500">Click "Upload New Document" to get started</p>
                                    </div>
                                </div>
                            ) : (
                                <div className="p-3 space-y-2">
                                    {documents.map((doc) => {
                                        const isActive = doc.document_id === activeDocumentId;
                                        const isReady = doc.status === 'ready';

                                        return (
                                            <div
                                                key={doc.document_id}
                                                onClick={() => {
                                                    if (isReady) {
                                                        onDocumentSelect(doc.document_id, doc.filename);
                                                    }
                                                }}
                                                className={`
                                                    relative border-2 rounded-lg p-3 transition-all
                                                    ${isActive
                                                        ? 'bg-blue-50 border-blue-500 shadow-md'
                                                        : 'bg-white border-gray-200 hover:border-gray-300'
                                                    }
                                                    ${isReady ? 'cursor-pointer hover:shadow-md' : 'cursor-default opacity-75'}
                                                `}
                                            >
                                                {/* Active Indicator */}
                                                {isActive && (
                                                    <div className="absolute top-2 right-2 flex items-center gap-1 bg-blue-600 text-white text-xs px-2 py-1 rounded-full">
                                                        <Eye className="w-3 h-3" />
                                                        Active
                                                    </div>
                                                )}

                                                {/* Document Info */}
                                                <div className="flex items-start gap-2 mb-2">
                                                    <div className={`p-1.5 rounded-lg flex-shrink-0 ${isActive ? 'bg-blue-100' : 'bg-gray-100'}`}>
                                                        <FileText className={`w-4 h-4 ${isActive ? 'text-blue-600' : 'text-gray-600'}`} />
                                                    </div>
                                                    <div className="flex-1 min-w-0 pr-16">
                                                        <h3 className="font-medium text-sm text-gray-900 truncate" title={doc.filename}>
                                                            {doc.filename}
                                                        </h3>
                                                        <p className="text-xs text-gray-500 mt-0.5">
                                                            {doc.file_type.toUpperCase()} • {formatFileSize(doc.file_size_bytes)}
                                                        </p>
                                                    </div>
                                                </div>

                                                {/* Status & Stats */}
                                                <div className="flex items-center justify-between text-xs">
                                                    <div className="flex items-center gap-1.5">
                                                        {getStatusIcon(doc.status)}
                                                        <span className="text-gray-600 capitalize">{doc.status}</span>
                                                    </div>
                                                    <div className="flex items-center gap-3 text-gray-500">
                                                        <span>{doc.chunks_count} chunks</span>
                                                        <span>{formatDate(doc.created_at)}</span>
                                                    </div>
                                                </div>

                                                {/* Delete Button */}
                                                {!isActive && (
                                                    <button
                                                        onClick={(e) => handleDelete(doc.document_id, e)}
                                                        disabled={deletingIds.has(doc.document_id)}
                                                        className="absolute bottom-2 right-2 p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
                                                        title="Delete document"
                                                    >
                                                        <Trash2 className="w-3.5 h-3.5" />
                                                    </button>
                                                )}

                                                {/* Error Message */}
                                                {doc.status === 'error' && doc.error_message && (
                                                    <div className="mt-2 text-xs text-red-600 bg-red-50 rounded px-2 py-1">
                                                        {doc.error_message}
                                                    </div>
                                                )}
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>

                        {/* Footer Stats & Actions */}
                        {documents.length > 0 && (
                            <div className="border-t border-gray-200 bg-gray-50">
                                <div className="p-3">
                                    <div className="flex items-center justify-between text-xs text-gray-600 mb-2">
                                        <div>
                                            <span className="font-semibold">{documents.filter(d => d.status === 'ready').length}</span> ready
                                            {documents.some(d => d.status === 'processing') && (
                                                <> • <span className="font-semibold">{documents.filter(d => d.status === 'processing').length}</span> processing</>
                                            )}
                                        </div>
                                        <div>
                                            Total: <span className="font-semibold">{documents.reduce((sum, doc) => sum + doc.chunks_count, 0)}</span> chunks
                                        </div>
                                    </div>
                                    <button
                                        onClick={handleClearAll}
                                        disabled={isClearing}
                                        className="w-full flex items-center justify-center gap-2 px-3 py-2 bg-red-50 text-red-600 rounded-lg hover:bg-red-100 transition-colors text-xs font-medium disabled:opacity-50"
                                    >
                                        <AlertTriangle className="w-3.5 h-3.5" />
                                        {isClearing ? 'Clearing...' : 'Clear All Knowledge Base'}
                                    </button>
                                </div>
                            </div>
                        )}
                    </motion.div>
                </>
            )}
        </AnimatePresence>
    );
};

export default UnifiedDocumentsPanel;
