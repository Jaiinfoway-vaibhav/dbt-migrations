import { useCallback } from 'react';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import { useQueryClient } from '@tanstack/react-query';
import {
  selectCurrentSessionId,
  selectDocuments,
  selectUploadProgress,
  selectSelectedAgentId,
  selectSidebarMode,
} from '@/lib/store/selectors/studioSelectors';
import { useUploadAgentDocument } from '@/lib/hooks/use-agent-documents';
import {
  addDocument,
  addUploadProgress,
  updateUploadProgress,
  removeUploadProgress,
  removeDocument,
  clearDocuments,
  setNotebookTitle,
} from '@/lib/store/slices/studioDocumentsSlice';
import { Document, UploadProgress } from '@/lib/store/slices/studioDocumentsSlice';
import { uploadDocument, generateSessionId, createSession } from '@/lib/api/sessions';
import { getDocumentSummary } from '@/lib/api/rag';
import { useWebSocketContext } from '@/lib/websocket';

export const useStudioDocuments = (userId: string) => {
  const dispatch = useAppDispatch();
  const queryClient = useQueryClient();
  const wsContext = useWebSocketContext();
  const currentSessionId = useAppSelector(selectCurrentSessionId);
  const documents = useAppSelector(selectDocuments);
  const uploadProgress = useAppSelector(selectUploadProgress);
  const selectedAgentId = useAppSelector(selectSelectedAgentId);
  const sidebarMode = useAppSelector(selectSidebarMode);

  const uploadAgentDocumentMutation = useUploadAgentDocument();

  const handleFileUpload = useCallback(async (files: File[]) => {
    if (!files.length) return;

    // If in agents mode and an agent is selected, upload to agent instead of session
    if (sidebarMode === "agents" && selectedAgentId) {
      console.log('[useStudioDocuments] Uploading to agent:', selectedAgentId);
      const newProgress: UploadProgress[] = files.map((f) => ({
        filename: f.name,
        progress: 0,
        status: "uploading" as const,
      }));

      newProgress.forEach(progress => {
        dispatch(addUploadProgress(progress));
      });

      const uploadPromises = files.map(async (file) => {
        try {
          dispatch(updateUploadProgress({
            filename: file.name,
            updates: { progress: 50, status: "processing" },
          }));

          const result = await uploadAgentDocumentMutation.mutateAsync({
            file,
            agentId: selectedAgentId,
          });

          if (result.success) {
            dispatch(updateUploadProgress({
              filename: file.name,
              updates: { progress: 100, status: "done", chunks: result.chunks_created },
            }));
            console.log('[useStudioDocuments] Document uploaded to agent:', result.document_id);
          }
        } catch (error: any) {
          console.error("Upload error:", error);
          dispatch(updateUploadProgress({
            filename: file.name,
            updates: { status: "error", error: error.message || "Upload failed" },
          }));
        }
      });

      await Promise.all(uploadPromises);
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
      
      setTimeout(() => {
        uploadProgress
          .filter(p => p.status === "done")
          .forEach(p => dispatch(removeUploadProgress(p.filename)));
      }, 3000);
      return;
    }

    // Otherwise, upload to session (default behavior)
    // Ensure we have a session ID
    let sessionId = currentSessionId;
    if (!sessionId) {
      sessionId = generateSessionId();
      try {
        await createSession("New Notebook", sessionId, userId);
      } catch (e) {
        console.error("Failed to create session:", e);
        return;
      }
    }

    const newProgress: UploadProgress[] = files.map((f) => ({
      filename: f.name,
      progress: 0,
      status: "uploading" as const,
    }));

    newProgress.forEach(progress => {
      dispatch(addUploadProgress(progress));
    });

    const uploadPromises = files.map(async (file) => {
      try {
        dispatch(updateUploadProgress({
          filename: file.name,
          updates: { progress: 50, status: "processing" },
        }));

        const result = await uploadDocument(file, sessionId!);

        if (result.success) {
          dispatch(updateUploadProgress({
            filename: file.name,
            updates: { progress: 100, status: "done", chunks: result.chunks_created },
          }));

          const newDocument: Document = {
            id: result.document_id,
            filename: file.name,
            chunks: result.chunks_created,
            uploadedAt: new Date().toISOString(), // Store as ISO string for Redux serialization
            status: "ready",
          };
          dispatch(addDocument(newDocument));

          // Generate and display document summary in chat via WebSocket context
          try {
            const summaryResult = await getDocumentSummary(result.document_id);

            if (summaryResult.success && summaryResult.summary) {
              const summaryMessage = {
                id: `summary-${result.document_id}`,
                role: "assistant" as const,
                content: `📄 **${file.name}** uploaded successfully!\n\n**Summary:** ${summaryResult.summary}\n\n_${result.chunks_created} chunks indexed. You can now ask questions about this document._`,
                timestamp: new Date(),
              };
              wsContext.addMessage(summaryMessage);
            } else {
              const basicMessage = {
                id: `upload-${result.document_id}`,
                role: "assistant" as const,
                content: `📄 **${file.name}** uploaded successfully! ${result.chunks_created} chunks indexed. You can now ask questions about this document.`,
                timestamp: new Date(),
              };
              wsContext.addMessage(basicMessage);
            }
          } catch (summaryError) {
            console.error("Failed to generate summary:", summaryError);
            const basicMessage = {
              id: `upload-${result.document_id}`,
              role: "assistant" as const,
              content: `📄 **${file.name}** uploaded successfully! ${result.chunks_created} chunks indexed. You can now ask questions about this document.`,
              timestamp: new Date(),
            };
            wsContext.addMessage(basicMessage);
          }
        } else {
          throw new Error(result.error || "Upload failed");
        }
      } catch (error) {
        dispatch(updateUploadProgress({
          filename: file.name,
          updates: { status: "error", error: String(error) },
        }));
      }
    });

    await Promise.all(uploadPromises);

    // Invalidate stats query to refetch
    queryClient.invalidateQueries({ queryKey: ["ragStats"] });

    // Remove done progress after 3 seconds
      setTimeout(() => {
        uploadProgress
          .filter(p => p.status === "done")
          .forEach(p => dispatch(removeUploadProgress(p.filename)));
      }, 3000);
    }, [dispatch, currentSessionId, userId, queryClient, wsContext, uploadProgress, sidebarMode, selectedAgentId, uploadAgentDocumentMutation]);

  const handleTextUpload = useCallback(async (content: string, type: 'text' | 'website' | 'youtube') => {
    const filename = type === 'text' ? 'Pasted Text' : content.substring(0, 50) + '...';

    let sessionId = currentSessionId;
    if (!sessionId) {
      sessionId = generateSessionId();
      try {
        await createSession("New Notebook", sessionId, userId);
      } catch (e) {
        console.error("Failed to create session:", e);
        return;
      }
    }

    dispatch(addUploadProgress({
      filename,
      progress: 0,
      status: "uploading",
    }));

    try {
      dispatch(updateUploadProgress({
        filename,
        updates: { progress: 50, status: "processing" },
      }));

      const blob = new Blob([content], { type: 'text/plain' });
      const file = new File([blob], `${type}_content_${Date.now()}.txt`, { type: 'text/plain' });

      const result = await uploadDocument(file, sessionId!);

      if (result.success) {
        dispatch(updateUploadProgress({
          filename,
          updates: { progress: 100, status: "done", chunks: result.chunks_created },
        }));

        const newDocument: Document = {
          id: result.document_id,
          filename: filename,
          chunks: result.chunks_created,
          uploadedAt: new Date(),
          status: "ready",
        };
        dispatch(addDocument(newDocument));

        try {
          const summaryResult = await getDocumentSummary(result.document_id);

          if (summaryResult.success && summaryResult.summary) {
            const summaryMessage = {
              id: `summary-${result.document_id}`,
              role: "assistant" as const,
              content: `📄 **${filename}** added successfully!\n\n**Summary:** ${summaryResult.summary}\n\n_${result.chunks_created} chunks indexed. You can now ask questions about this content._`,
              timestamp: new Date(),
            };
            wsContext.addMessage(summaryMessage);
          }
        } catch (summaryError) {
          console.error("Failed to generate summary:", summaryError);
          const basicMessage = {
            id: `upload-${result.document_id}`,
            role: "assistant" as const,
            content: `📄 **${filename}** added successfully! ${result.chunks_created} chunks indexed. You can now ask questions about this content.`,
            timestamp: new Date(),
          };
          wsContext.addMessage(basicMessage);
        }
      } else {
        throw new Error(result.error || "Upload failed");
      }
    } catch (error) {
      dispatch(updateUploadProgress({
        filename,
        updates: { status: "error", error: String(error) },
      }));
    }

    queryClient.invalidateQueries({ queryKey: ["ragStats"] });

    setTimeout(() => {
      dispatch(removeUploadProgress(filename));
    }, 3000);
  }, [dispatch, currentSessionId, userId, queryClient, wsContext]);

  const handleDeleteDocument = useCallback(async (documentId: string) => {
    try {
      const { deleteRAGDocument } = await import('@/lib/api/rag');
      await deleteRAGDocument(documentId);
      dispatch(removeDocument(documentId));
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
    } catch (error) {
      console.error("Failed to delete document:", error);
    }
  }, [dispatch, queryClient]);

  const handleClearAll = useCallback(async () => {
    if (!confirm("Are you sure you want to clear all documents from this session only?")) {
      return;
    }

    try {
      const { clearRAGDocuments } = await import('@/lib/api/rag');
      // Pass current session ID to clear only this session
      await clearRAGDocuments(currentSessionId || undefined);
      dispatch(clearDocuments());
      dispatch(setNotebookTitle("Knowledge Base"));
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
      queryClient.invalidateQueries({ queryKey: ["ragHistory"] });
      alert("Session documents cleared successfully!");
    } catch (error) {
      console.error("Failed to clear documents:", error);
      alert("Failed to clear session documents. Please try again.");
    }
  }, [dispatch, queryClient, currentSessionId]);

  const handleClearKnowledgeBase = useCallback(async () => {
    if (!confirm("⚠️ WARNING: This will delete ALL documents from ALL sessions. This cannot be undone. Are you sure?")) {
      return;
    }

    try {
      const { clearKnowledgeBase } = await import('@/lib/api/rag');
      // No session_id = clear everything
      await clearKnowledgeBase();
      dispatch(clearDocuments());
      dispatch(setNotebookTitle("Knowledge Base"));
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
      queryClient.invalidateQueries({ queryKey: ["ragHistory"] });
      alert("Knowledge base cleared successfully!");
    } catch (error) {
      console.error("Failed to clear knowledge base:", error);
      alert("Failed to clear knowledge base. Please try again.");
      throw error;
    }
  }, [dispatch, queryClient]);

  return {
    documents,
    uploadProgress,
    handleFileUpload,
    handleTextUpload,
    handleDeleteDocument,
    handleClearAll,
    handleClearKnowledgeBase,
  };
};

