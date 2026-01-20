import React, { useState, useRef, useCallback } from 'react';
import { X, Upload, FileUp } from 'lucide-react';

interface UploadModalProps {
    onClose: () => void;
    onUpload: (files: File[]) => void;
    onTextUpload?: (content: string, type: 'text' | 'website' | 'youtube') => void;
}

const UploadModal: React.FC<UploadModalProps> = ({ onClose, onUpload }) => {
    const [dragActive, setDragActive] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const handleDrag = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") {
            setDragActive(true);
        } else if (e.type === "dragleave") {
            setDragActive(false);
        }
    }, []);

    const handleDrop = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);

        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            const files = Array.from(e.dataTransfer.files);
            onUpload(files);
            onClose();
        }
    }, [onUpload, onClose]);

    const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            const files = Array.from(e.target.files);
            onUpload(files);
            onClose();
        }
    };

    const handleUploadClick = () => {
        fileInputRef.current?.click();
    };

    return (
        <div className="fixed inset-0 z-[200] flex items-center justify-center bg-black/40 backdrop-blur-sm p-4 animate-in fade-in duration-200">
            <div className="w-full max-w-[800px] bg-white rounded-[32px] overflow-hidden shadow-2xl flex flex-col animate-in zoom-in-95 duration-300">

                {/* Header */}
                <div className="flex items-center justify-between p-6 pb-2">
                    <div className="flex items-center gap-2">
                        <div className="p-1 px-2 border border-black rounded-lg">
                            <span className="font-bold text-lg">j</span>
                        </div>
                        <h2 className="text-2xl font-semibold text-gray-900">Upload Document</h2>
                    </div>
                    <button
                        onClick={onClose}
                        className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors"
                    >
                        <X size={24} />
                    </button>
                </div>

                {/* Content */}
                <div className="p-8 space-y-6">
                    <p className="text-gray-500 font-medium">
                        Upload documents to build your knowledge base. Ask questions and get AI-powered answers.
                    </p>

                    {/* Upload Area */}
                    <div
                        onClick={handleUploadClick}
                        onDragEnter={handleDrag}
                        onDragLeave={handleDrag}
                        onDragOver={handleDrag}
                        onDrop={handleDrop}
                        className={`border-2 border-dashed rounded-[28px] p-16 flex flex-col items-center justify-center gap-4 cursor-pointer transition-all group relative overflow-hidden ${
                            dragActive
                                ? 'border-purple-500 bg-purple-50'
                                : 'border-gray-200 bg-gray-50/50 hover:bg-gray-100/50 hover:border-purple-400'
                        }`}
                    >
                        <input
                            ref={fileInputRef}
                            type="file"
                            multiple
                            accept=".pdf,.docx,.doc,.txt,.md,.html,.json,.csv"
                            onChange={handleFileSelect}
                            className="hidden"
                        />
                        <div className={`w-20 h-20 rounded-full flex items-center justify-center transition-transform ${
                            dragActive ? 'bg-purple-100 text-purple-600 scale-110' : 'bg-purple-50 text-purple-500 group-hover:scale-110'
                        }`}>
                            {dragActive ? <FileUp size={40} /> : <Upload size={40} />}
                        </div>
                        <div className="text-center">
                            <h3 className="text-2xl font-semibold text-gray-900 mb-2">
                                {dragActive ? 'Drop files to upload' : 'Upload documents'}
                            </h3>
                            <p className="text-gray-500 font-medium">
                                {dragActive ? 'Release to upload your files' : (
                                    <>Drag & drop or <span className="text-purple-600 hover:underline">choose file</span> to upload</>
                                )}
                            </p>
                        </div>
                    </div>

                    <p className="text-xs text-gray-400 text-center font-medium">
                        Supported file types: PDF, .txt, Markdown, .docx, .html, .json, .csv
                    </p>
                </div>

                <div className="p-4 bg-gray-50 border-t border-gray-100 text-center">
                    <p className="text-[10px] text-gray-400 font-medium">
                        Documents are processed locally and indexed for semantic search.
                    </p>
                </div>
            </div>
        </div>
    );
};

export default UploadModal;
