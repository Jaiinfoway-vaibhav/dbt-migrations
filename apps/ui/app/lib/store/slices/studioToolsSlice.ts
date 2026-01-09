import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface AvailableTool {
  name: string;
  description: string;
  type: 'mcp' | 'custom' | 'filesystem';
  server: string | null;
  inputSchema?: Record<string, any>;
}

export interface StudioToolsState {
  allTools: AvailableTool[];
  mcpTools: AvailableTool[];
  customTools: AvailableTool[];
  filesystemTools: AvailableTool[];
  isLoading: boolean;
  error: string | null;
  lastFetched: number | null;
}

const initialState: StudioToolsState = {
  allTools: [],
  mcpTools: [],
  customTools: [],
  filesystemTools: [],
  isLoading: false,
  error: null,
  lastFetched: null,
};

const studioToolsSlice = createSlice({
  name: 'studioTools',
  initialState,
  reducers: {
    setToolsLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setToolsError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
      state.isLoading = false;
    },
    setAllTools: (state, action: PayloadAction<AvailableTool[]>) => {
      state.allTools = action.payload;
      state.mcpTools = action.payload.filter(t => t.type === 'mcp');
      state.customTools = action.payload.filter(t => t.type === 'custom');
      state.filesystemTools = action.payload.filter(t => t.type === 'filesystem');
      state.isLoading = false;
      state.error = null;
      state.lastFetched = Date.now();
    },
    clearTools: (state) => {
      state.allTools = [];
      state.mcpTools = [];
      state.customTools = [];
      state.filesystemTools = [];
      state.error = null;
      state.lastFetched = null;
    },
  },
});

export const {
  setToolsLoading,
  setToolsError,
  setAllTools,
  clearTools,
} = studioToolsSlice.actions;

export default studioToolsSlice.reducer;
