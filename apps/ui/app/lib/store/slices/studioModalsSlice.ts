import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface StudioModalsState {
  showArchitecture: boolean;
  showFlashcards: boolean;
  showReport: boolean;
  showQuiz: boolean;
  showUploadModal: boolean;
  showAudio: boolean;
  showVideo: boolean;
  showInfographic: boolean;
  showSlideDeck: boolean;
  showShareModal: boolean;
  showDailyBriefing: boolean;
  showMeetingsModal: boolean;
  showCustomization: boolean;
  showMigrationModal: boolean;
  customizationType: string;
  pendingGeneration: string | undefined;
  audioConfig: any | null;
  videoConfig: any | null;
  liveTranscript: string;
  architectureGraphData: any | null;
}

const initialState: StudioModalsState = {
  showArchitecture: false,
  showFlashcards: false,
  showReport: false,
  showQuiz: false,
  showUploadModal: false,
  showAudio: false,
  showVideo: false,
  showInfographic: false,
  showSlideDeck: false,
  showShareModal: false,
  showDailyBriefing: false,
  showMeetingsModal: false,
  showCustomization: false,
  showMigrationModal: false,
  customizationType: '',
  pendingGeneration: undefined,
  audioConfig: null,
  videoConfig: null,
  liveTranscript: '',
  architectureGraphData: null,
};

type ModalName = 
  | 'showArchitecture'
  | 'showFlashcards'
  | 'showReport'
  | 'showQuiz'
  | 'showUploadModal'
  | 'showAudio'
  | 'showVideo'
  | 'showInfographic'
  | 'showSlideDeck'
  | 'showShareModal'
  | 'showDailyBriefing'
  | 'showMeetingsModal'
  | 'showCustomization'
  | 'showMigrationModal';

const studioModalsSlice = createSlice({
  name: 'studioModals',
  initialState,
  reducers: {
    openModal: (state, action: PayloadAction<ModalName>) => {
      console.log("openModal", action.payload.toString());
      state[action.payload] = true;
    },
    closeModal: (state, action: PayloadAction<ModalName>) => {
      state[action.payload] = false;
    },
    toggleModal: (state, action: PayloadAction<ModalName>) => {
      state[action.payload] = !state[action.payload];
    },
    setCustomizationType: (state, action: PayloadAction<string>) => {
      state.customizationType = action.payload;
    },
    setPendingGeneration: (state, action: PayloadAction<string | undefined>) => {
      state.pendingGeneration = action.payload;
    },
    setAudioConfig: (state, action: PayloadAction<any | null>) => {
      state.audioConfig = action.payload;
    },
    setVideoConfig: (state, action: PayloadAction<any | null>) => {
      state.videoConfig = action.payload;
    },
    setLiveTranscript: (state, action: PayloadAction<string>) => {
      state.liveTranscript = action.payload;
    },
    setArchitectureGraphData: (state, action: PayloadAction<any | null>) => {
      state.architectureGraphData = action.payload;
    },
    closeAllModals: (state) => {
      state.showArchitecture = false;
      state.showFlashcards = false;
      state.showReport = false;
      state.showQuiz = false;
      state.showUploadModal = false;
      state.showAudio = false;
      state.showVideo = false;
      state.showInfographic = false;
      state.showSlideDeck = false;
      state.showShareModal = false;
      state.showDailyBriefing = false;
      state.showMeetingsModal = false;
      state.showCustomization = false;
      state.showMigrationModal = false;
      state.customizationType = '';
      state.pendingGeneration = undefined;
    },
  },
});

export const {
  openModal,
  closeModal,
  toggleModal,
  setCustomizationType,
  setPendingGeneration,
  setAudioConfig,
  setVideoConfig,
  setLiveTranscript,
  setArchitectureGraphData,
  closeAllModals,
} = studioModalsSlice.actions;

export default studioModalsSlice.reducer;

