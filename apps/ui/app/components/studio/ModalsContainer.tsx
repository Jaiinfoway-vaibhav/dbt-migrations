"use client";

import { FC } from 'react';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import {
  selectShowArchitecture,
  selectShowFlashcards,
  selectShowReport,
  selectShowQuiz,
  selectShowUploadModal,
  selectShowAudio,
  selectShowVideo,
  selectShowInfographic,
  selectShowSlideDeck,
  selectShowShareModal,
  selectShowDailyBriefing,
  selectShowMeetingsModal,
  selectShowCustomization,
  selectShowMigrationModal,
  selectCustomizationType,
  selectAudioConfig,
  selectVideoConfig,
  selectPendingGeneration,
  selectSelectedAgentId,
  selectSidebarMode,
  selectArchitectureGraphData,
} from '@/lib/store/selectors/studioSelectors';
import {
  closeModal,
  setAudioConfig,
  setVideoConfig,
  setArchitectureGraphData,
} from '@/lib/store/slices/studioModalsSlice';
import ArchitectureView from "@/components/studio/ArchitectureView";
import UploadModal from "@/components/studio/UploadModal";
import FlashcardsView from "@/components/studio/FlashcardsView";
import ReportView from "@/components/studio/ReportView";
import QuizView from "@/components/studio/QuizView";
import StudioCustomizationModal from "@/components/studio/StudioCustomizationModal";
import AudioView from "@/components/studio/AudioView";
import VideoView from "@/components/studio/VideoView";
import InfographicView from "@/components/studio/InfographicView";
import SlideDeckView from "@/components/studio/SlideDeckView";
import ShareModal from "@/components/studio/ShareModal";
import DailyBriefing from "@/components/studio/DailyBriefing";
import { MeetingsModal } from "@/components/chat/MeetingsModal";
import { createContentHandlers } from '@/lib/handlers/studio-content-handlers';
import { useStudioDocuments } from '@/lib/hooks/use-studio-documents';
import { selectUser } from '@/lib/store/selectors';
import MigrationModal from "./MigrationModal";

interface ModalsContainerProps {
  onQuery?: (query: string, documentId?: string | null) => void;
  currentSessionId?: string | null;
  currentUserId?: string;
  activeDocumentId?: string | null;
  activeDocumentName?: string | null;
  recordingState?: {
    isRecording: boolean;
    duration: number;
    chunkCount: number;
    chunksProcessed: number;
    chunksPending: number;
    liveTranscript: string;
    error: string | null;
    sessionId: string | null;
    startRecording: () => Promise<void>;
    stopRecording: () => Promise<void>;
    cancelRecording: () => void;
    formatDuration: (seconds: number) => string;
  };
  onSessionUpdate?: () => void;
}

const ModalsContainer: FC<ModalsContainerProps> = ({
  onQuery,
  currentSessionId,
  currentUserId,
  activeDocumentId,
  activeDocumentName,
  recordingState,
  onSessionUpdate,
}) => {
  const dispatch = useAppDispatch();
  const user = useAppSelector(selectUser);
  const showArchitecture = useAppSelector(selectShowArchitecture);
  const showFlashcards = useAppSelector(selectShowFlashcards);
  const showReport = useAppSelector(selectShowReport);
  const showQuiz = useAppSelector(selectShowQuiz);
  const showUploadModal = useAppSelector(selectShowUploadModal);
  const showAudio = useAppSelector(selectShowAudio);
  const showVideo = useAppSelector(selectShowVideo);
  const showInfographic = useAppSelector(selectShowInfographic);
  const showSlideDeck = useAppSelector(selectShowSlideDeck);
  const showShareModal = useAppSelector(selectShowShareModal);
  const showDailyBriefing = useAppSelector(selectShowDailyBriefing);
  const showMeetingsModal = useAppSelector(selectShowMeetingsModal);
  const showCustomization = useAppSelector(selectShowCustomization);
  const showMigrationModal = useAppSelector(selectShowMigrationModal);
  const customizationType = useAppSelector(selectCustomizationType);
  const audioConfig = useAppSelector(selectAudioConfig);
  const videoConfig = useAppSelector(selectVideoConfig);
  // const pendingGeneration = useAppSelector(selectPendingGeneration);
  const selectedAgentId = useAppSelector(selectSelectedAgentId);
  const sidebarMode = useAppSelector(selectSidebarMode);
  const architectureGraphData = useAppSelector(selectArchitectureGraphData);
  const {documents, handleFileUpload, handleTextUpload} = useStudioDocuments(user?.id || "")
  console.log("uploaded documents:", documents);
  const { handleGenerateContent } = createContentHandlers(dispatch);

  const agentId = sidebarMode === "agents" && selectedAgentId ? selectedAgentId : undefined;

  return (
    <>
      {showArchitecture && (
        <ArchitectureView
          onClose={() => {
            dispatch(closeModal('showArchitecture'));
            dispatch(setArchitectureGraphData(null));
          }}
          agentId={agentId}
          sessionId={currentSessionId}
          documentId={activeDocumentId}
          documentName={activeDocumentName}
          graphData={architectureGraphData}
          onNodeClick={(nodeId: string, nodeData: any) => {
            if (onQuery) {
              const nodeLabel = nodeData?.label || nodeId;
              const rootContext = nodeData?.rootLabel || 'the knowledge base';
              const query = `Discuss what these sources say about ${nodeLabel}, in the larger context of ${rootContext}.`;
              // Pass documentId to query handler for document-specific context
              onQuery(query, activeDocumentId);
            }
          }}
        />
      )}

      {showFlashcards && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-4xl w-full max-h-[90vh] overflow-hidden">
            <FlashcardsView isModal={true} />
          </div>
        </div>
      )}

      {showReport && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-4xl w-full max-h-[90vh] overflow-hidden">
            <ReportView isModal={true} />
          </div>
        </div>
      )}

      {showQuiz && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-4xl w-full max-h-[90vh] overflow-hidden">
            <QuizView isModal={true} />
          </div>
        </div>
      )}

      {showAudio && (
        <AudioView
          onClose={() => {
            dispatch(closeModal('showAudio'));
            dispatch(setAudioConfig(null));
          }}
          agentId={agentId}
          config={audioConfig}
        />
      )}

      {showVideo && (
        <VideoView
          onClose={() => {
            dispatch(closeModal('showVideo'));
            dispatch(setVideoConfig(null));
          }}
          agentId={agentId}
          config={videoConfig}
        />
      )}

      {showInfographic && (
        <InfographicView onClose={() => dispatch(closeModal('showInfographic'))} />
      )}

      {showSlideDeck && (
        <SlideDeckView onClose={() => dispatch(closeModal('showSlideDeck'))} />
      )}

      {showCustomization && (
        <StudioCustomizationModal
          type={customizationType}
          onClose={() => dispatch(closeModal('showCustomization'))}
          onGenerate={(config) => handleGenerateContent(config, customizationType)}
        />
      )}

      {showUploadModal && (
        <UploadModal
          onClose={() => dispatch(closeModal('showUploadModal'))}
          onUpload={handleFileUpload}
          onTextUpload={(content, type) => {
            // This will be handled by the parent component via useStudioDocuments
            console.log('Text upload requested:', type);
            handleTextUpload(content, type);
          }}
        />
      )}

      {showShareModal && (
        <ShareModal
          isOpen={showShareModal}
          onClose={() => dispatch(closeModal('showShareModal'))}
          sessionId={currentSessionId || undefined}
          currentUserId={currentUserId}
        />
      )}

      {showDailyBriefing && (
        <DailyBriefing
          isOpen={showDailyBriefing}
          onClose={() => dispatch(closeModal('showDailyBriefing'))}
        />
      )}

      {showMeetingsModal && (
        <MeetingsModal
          isOpen={showMeetingsModal}
          onClose={() => dispatch(closeModal('showMeetingsModal'))}
          currentUserId={currentUserId}
          currentSessionId={currentSessionId}
          onSessionUpdate={onSessionUpdate}
          recordingState={recordingState}
        />
      )}

      {showMigrationModal && (
        <MigrationModal
          isOpen={showMigrationModal}
          onClose={() => dispatch(closeModal('showMigrationModal'))}
          userId={currentUserId}
          sessionId={currentSessionId || undefined}
        />
      )}
    </>
  );
};

export default ModalsContainer;

