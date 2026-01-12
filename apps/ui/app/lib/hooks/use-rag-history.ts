import { useState, useCallback } from 'react';

export function useRAGHistory() {
    const [showDocumentHistory, setShowDocumentHistory] = useState(false);
    const [showMindMapHistory, setShowMindMapHistory] = useState(false);

    const toggleDocumentHistory = useCallback(() => {
        setShowDocumentHistory(prev => !prev);
        // Close mind map history if opening document history
        if (!showDocumentHistory && showMindMapHistory) {
            setShowMindMapHistory(false);
        }
    }, [showDocumentHistory, showMindMapHistory]);

    const toggleMindMapHistory = useCallback(() => {
        setShowMindMapHistory(prev => !prev);
        // Close document history if opening mind map history
        if (!showMindMapHistory && showDocumentHistory) {
            setShowDocumentHistory(false);
        }
    }, [showDocumentHistory, showMindMapHistory]);

    const closeAll = useCallback(() => {
        setShowDocumentHistory(false);
        setShowMindMapHistory(false);
    }, []);

    return {
        showDocumentHistory,
        showMindMapHistory,
        toggleDocumentHistory,
        toggleMindMapHistory,
        closeDocumentHistory: () => setShowDocumentHistory(false),
        closeMindMapHistory: () => setShowMindMapHistory(false),
        closeAll,
    };
}
