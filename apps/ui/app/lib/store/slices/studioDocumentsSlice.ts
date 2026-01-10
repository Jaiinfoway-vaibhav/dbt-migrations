import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface Document {
  id: string;
  filename: string;
  chunks: number;
  uploadedAt: string; // ISO string for Redux serialization
  status: "processing" | "ready" | "error";
}

export interface UploadProgress {
  filename: string;
  progress: number;
  status: "uploading" | "processing" | "done" | "error";
  error?: string;
  chunks?: number;
}

export interface StudioDocumentsState {
  documents: Document[];
  uploadProgress: UploadProgress[];
  notebookTitle: string;
}

const initialState: StudioDocumentsState = {
  documents: [],
  uploadProgress: [],
  notebookTitle: "Knowledge Base",
};

const studioDocumentsSlice = createSlice({
  name: 'studioDocuments',
  initialState,
  reducers: {
    addDocument: (state, action: PayloadAction<Document>) => {
      state.documents.unshift(action.payload);
    },
    removeDocument: (state, action: PayloadAction<string>) => {
      state.documents = state.documents.filter(doc => doc.id !== action.payload);
    },
    updateDocument: (state, action: PayloadAction<{ id: string; updates: Partial<Document> }>) => {
      const index = state.documents.findIndex(doc => doc.id === action.payload.id);
      if (index !== -1) {
        state.documents[index] = { ...state.documents[index], ...action.payload.updates };
      }
    },
    setDocuments: (state, action: PayloadAction<Document[]>) => {
      state.documents = action.payload;
    },
    addUploadProgress: (state, action: PayloadAction<UploadProgress>) => {
      state.uploadProgress.push(action.payload);
    },
    updateUploadProgress: (state, action: PayloadAction<{ filename: string; updates: Partial<UploadProgress> }>) => {
      const index = state.uploadProgress.findIndex(p => p.filename === action.payload.filename);
      if (index !== -1) {
        state.uploadProgress[index] = { ...state.uploadProgress[index], ...action.payload.updates };
      }
    },
    removeUploadProgress: (state, action: PayloadAction<string>) => {
      state.uploadProgress = state.uploadProgress.filter(p => p.filename !== action.payload);
    },
    clearUploadProgress: (state) => {
      state.uploadProgress = [];
    },
    setNotebookTitle: (state, action: PayloadAction<string>) => {
      state.notebookTitle = action.payload;
    },
    clearDocuments: (state) => {
      state.documents = [];
      state.notebookTitle = "Knowledge Base";
    },
  },
});

export const {
  addDocument,
  removeDocument,
  updateDocument,
  setDocuments,
  addUploadProgress,
  updateUploadProgress,
  removeUploadProgress,
  clearUploadProgress,
  setNotebookTitle,
  clearDocuments,
} = studioDocumentsSlice.actions;

export default studioDocumentsSlice.reducer;

