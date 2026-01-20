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
            sessionId: currentSessionId || undefined,
            userId: userId,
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
    // Use current session ID if available, otherwise create a new one
    let sessionId = currentSessionId;
    if (!sessionId) {
      sessionId = generateSessionId();
      try {
        await createSession("New Notebook", sessionId, userId);
        console.log('[useStudioDocuments] Created new session for upload:', sessionId);
      } catch (e) {
        console.error("Failed to create session:", e);
        return;
      }
    } else {
      console.log('[useStudioDocuments] Using existing session for upload:', sessionId);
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

        const result = await uploadDocument(file, sessionId!, undefined, userId);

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

          // Show success message with suggested follow-up questions
          const successMessage = {
            id: `upload-${result.document_id}`,
            role: "assistant" as const,
            content: `✅ **${file.name}** uploaded successfully!\n\n${result.chunks_created} chunks have been indexed and are ready for analysis. You can now ask questions about this document.`,
            timestamp: new Date(),
            metadata: {
              suggested_followups: [
                `What is the main topic of ${file.name}?`,
                `Summarize the key points from ${file.name}`,
                `What are the important details in this document?`,
              ],
            },
          };
          wsContext.addMessage(successMessage);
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

    // Use current session ID if available, otherwise create a new one
    let sessionId = currentSessionId;
    if (!sessionId) {
      sessionId = generateSessionId();
      try {
        await createSession("New Notebook", sessionId, userId);
        console.log('[useStudioDocuments] Created new session for text upload:', sessionId);
      } catch (e) {
        console.error("Failed to create session:", e);
        return;
      }
    } else {
      console.log('[useStudioDocuments] Using existing session for text upload:', sessionId);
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

      const result = await uploadDocument(file, sessionId!, undefined, userId);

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

        // Show success message with suggested follow-up questions
        const successMessage = {
          id: `upload-${result.document_id}`,
          role: "assistant" as const,
          content: `✅ **${filename}** added successfully!\n\n${result.chunks_created} chunks have been indexed and are ready for analysis. You can now ask questions about this content.`,
          timestamp: new Date(),
          metadata: {
            suggested_followups: [
              `What is the main topic of this content?`,
              `Summarize the key points`,
              `What are the important details in this content?`,
            ],
          },
        };
        wsContext.addMessage(successMessage);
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
    if (!confirm("⚠️ WARNING: This will delete ALL your documents from ALL sessions. This cannot be undone. Are you sure?")) {
      return;
    }

    try {
      const { clearKnowledgeBase } = await import('@/lib/api/rag');
      // Clear all documents for current user (not global)
      await clearKnowledgeBase(userId);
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
  }, [dispatch, queryClient, userId]);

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

