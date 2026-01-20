import React, { useState, useEffect } from 'react';
import { X, FileText, CheckCircle, Clock, XCircle, Trash2, RefreshCw, Download, Calendar, Database } from 'lucide-react';
import { useUser } from '@clerk/nextjs';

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

interface DocumentHistoryPanelProps {
    sessionId?: string;
    onClose: () => void;
    onRefresh?: () => void;
    onDocumentSelect?: (documentId: string) => void;
}

import { RAG_SERVICE_URL } from "@/lib/config/api-urls";
const RAG_API_URL = RAG_SERVICE_URL;

const DocumentHistoryPanel: React.FC<DocumentHistoryPanelProps> = ({ sessionId, onClose, onRefresh, onDocumentSelect }) => {
    const { user } = useUser();
    const [documents, setDocuments] = useState<Document[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set());

    const fetchDocuments = async () => {
        try {
            setLoading(true);
            setError(null);

            console.log('[DocumentHistory] 📄 Fetching documents...');
            console.log('[DocumentHistory] 📋 Session ID:', sessionId);
            console.log('[DocumentHistory] 👤 User ID:', user?.id);

            // Fetch ALL user's documents across all sessions for persistence
            // This ensures documents are always visible even after switching sessions
            const params = new URLSearchParams();
            if (user?.id) {
                params.append('user_id', user.id);
                console.log('[DocumentHistory] ✅ Fetching documents for user:', user.id);
            } else {
                console.log('[DocumentHistory] ⚠️ No user ID - fetching all documents');
            }

            const url = `${RAG_API_URL}/api/rag/documents?${params.toString()}`;
            console.log('[DocumentHistory] 🌐 API URL:', url);

            const response = await fetch(url);

            if (!response.ok) {
                throw new Error('Failed to fetch documents');
            }

            const data = await response.json();
            console.log('[DocumentHistory] 📦 Response:', data);
            console.log('[DocumentHistory] 📄 Documents count:', data.documents?.length || 0);
            console.log('[DocumentHistory] 📄 Documents:', data.documents);

            setDocuments(data.documents || []);
        } catch (err) {
            console.error('[DocumentHistory] ❌ Error fetching documents:', err);
            setError('Failed to load document history');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchDocuments();
    }, [user?.id]); // Re-fetch when user changes, not session

    const handleDelete = async (documentId: string) => {
        if (!confirm('Are you sure you want to delete this document? This will remove it from the knowledge base.')) {
            return;
        }

        setDeletingIds(prev => new Set(prev).add(documentId));

        try {
            const response = await fetch(`${RAG_API_URL}/api/rag/documents/${documentId}`, {
                method: 'DELETE',
            });

            if (!response.ok) {
                throw new Error('Failed to delete document');
            }

            // Refresh the list
            await fetchDocuments();
            onRefresh?.();
        } catch (err) {
            console.error('Error deleting document:', err);
            alert('Failed to delete document');
        } finally {
            setDeletingIds(prev => {
                const next = new Set(prev);
                next.delete(documentId);
                return next;
            });
        }
    };

    const formatFileSize = (bytes?: number) => {
        if (!bytes) return 'Unknown';
        const kb = bytes / 1024;
        if (kb < 1024) return `${kb.toFixed(1)} KB`;
        const mb = kb / 1024;
        return `${mb.toFixed(1)} MB`;
    };

    const formatDate = (dateString: string) => {
        const date = new Date(dateString);
        return new Intl.DateTimeFormat('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        }).format(date);
    };

    const getStatusIcon = (status: string) => {
        switch (status) {
            case 'ready':
                return <CheckCircle className="w-5 h-5 text-green-500" />;
            case 'processing':
                return <Clock className="w-5 h-5 text-yellow-500 animate-spin" />;
            case 'error':
                return <XCircle className="w-5 h-5 text-red-500" />;
            default:
                return <Clock className="w-5 h-5 text-gray-400" />;
        }
    };

    const getStatusColor = (status: string) => {
        switch (status) {
            case 'ready':
                return 'bg-green-50 text-green-700 border-green-200';
            case 'processing':
                return 'bg-yellow-50 text-yellow-700 border-yellow-200';
            case 'error':
                return 'bg-red-50 text-red-700 border-red-200';
            default:
                return 'bg-gray-50 text-gray-700 border-gray-200';
        }
    };

    return (
        <div className="fixed inset-y-0 left-0 z-[100] w-[400px] bg-white shadow-2xl border-r border-gray-200 flex flex-col animate-in slide-in-from-left duration-300">
            {/* Header */}
            <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-indigo-50">
                <div className="flex items-center gap-3">
                    <div className="p-2 bg-blue-500 rounded-lg">
                        <FileText className="w-5 h-5 text-white" />
                    </div>
                    <div>
                        <h2 className="text-xl font-semibold text-gray-900">Document History</h2>
                        <p className="text-sm text-gray-600 mt-0.5">
                            {documents.length} {documents.length === 1 ? 'document' : 'documents'}
                        </p>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    <button
                        onClick={() => { fetchDocuments(); onRefresh?.(); }}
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
                            <p className="text-red-600 font-medium mb-2">Failed to load documents</p>
                            <p className="text-sm text-gray-500 mb-4">{error}</p>
                            <button
                                onClick={fetchDocuments}
                                className="px-4 py-2 bg-red-500 text-white rounded-lg hover:bg-red-600 transition-colors"
                            >
                                Try Again
                            </button>
                        </div>
                    </div>
                ) : documents.length === 0 ? (
                    <div className="flex items-center justify-center h-64">
                        <div className="text-center">
                            <Database className="w-12 h-12 text-gray-300 mx-auto mb-3" />
                            <p className="text-gray-600 font-medium mb-1">No documents yet</p>
                            <p className="text-sm text-gray-500">Upload a document to get started</p>
                        </div>
                    </div>
                ) : (
                    <div className="p-4 space-y-3">
                        {documents.map((doc) => (
                            <div
                                key={doc.document_id}
                                onClick={() => {
                                    if (doc.status === 'ready' && onDocumentSelect) {
                                        onDocumentSelect(doc.document_id);
                                    }
                                }}
                                className={`bg-white border border-gray-200 rounded-xl p-4 transition-all ${
                                    doc.status === 'ready' ? 'hover:shadow-md hover:border-blue-300 cursor-pointer' : ''
                                }`}
                            >
                                {/* Document Header */}
                                <div className="flex items-start justify-between mb-3">
                                    <div className="flex items-start gap-3 flex-1 min-w-0">
                                        <div className="p-2 bg-blue-50 rounded-lg flex-shrink-0">
                                            <FileText className="w-5 h-5 text-blue-600" />
                                        </div>
                                        <div className="flex-1 min-w-0">
                                            <h3 className="font-medium text-gray-900 truncate" title={doc.filename}>
                                                {doc.filename}
                                            </h3>
                                            <p className="text-xs text-gray-500 mt-0.5">
                                                {doc.file_type.toUpperCase()} • {formatFileSize(doc.file_size_bytes)}
                                            </p>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => handleDelete(doc.document_id)}
                                        disabled={deletingIds.has(doc.document_id)}
                                        className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50 flex-shrink-0"
                                        title="Delete document"
                                    >
                                        <Trash2 className="w-4 h-4" />
                                    </button>
                                </div>

                                {/* Status Badge */}
                                <div className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-medium mb-3 ${getStatusColor(doc.status)}`}>
                                    {getStatusIcon(doc.status)}
                                    <span className="capitalize">{doc.status}</span>
                                </div>

                                {/* Error Message */}
                                {doc.status === 'error' && doc.error_message && (
                                    <div className="bg-red-50 border border-red-200 rounded-lg p-3 mb-3">
                                        <p className="text-xs text-red-700">{doc.error_message}</p>
                                    </div>
                                )}

                                {/* Stats */}
                                <div className="grid grid-cols-2 gap-3 text-xs">
                                    <div className="flex items-center gap-2 text-gray-600">
                                        <Database className="w-4 h-4" />
                                        <span>{doc.chunks_count} chunks</span>
                                    </div>
                                    <div className="flex items-center gap-2 text-gray-600">
                                        <FileText className="w-4 h-4" />
                                        <span>{doc.total_chars.toLocaleString()} chars</span>
                                    </div>
                                </div>

                                {/* Timestamps */}
                                <div className="mt-3 pt-3 border-t border-gray-100 space-y-1 text-xs text-gray-500">
                                    <div className="flex items-center gap-2">
                                        <Calendar className="w-3.5 h-3.5" />
                                        <span>Uploaded: {formatDate(doc.created_at)}</span>
                                    </div>
                                    {doc.processed_at && (
                                        <div className="flex items-center gap-2">
                                            <CheckCircle className="w-3.5 h-3.5" />
                                            <span>Processed: {formatDate(doc.processed_at)}</span>
                                        </div>
                                    )}
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Footer */}
            {documents.length > 0 && (
                <div className="border-t border-gray-200 p-4 bg-gray-50">
                    <div className="flex items-center justify-between text-sm">
                        <div className="text-gray-600">
                            <span className="font-medium">{documents.filter(d => d.status === 'ready').length}</span>
                            {' '}ready •
                            <span className="font-medium ml-1">{documents.filter(d => d.status === 'processing').length}</span>
                            {' '}processing
                        </div>
                        <div className="text-gray-500 text-xs">
                            Total: {documents.reduce((sum, doc) => sum + doc.chunks_count, 0)} chunks
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default DocumentHistoryPanel;
