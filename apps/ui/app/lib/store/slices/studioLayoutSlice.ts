import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export type SidebarMode = "sources" | "create-agent" | "agents" | "conversations";

export interface StudioLayoutState {
  isMobile: boolean;
  isTablet: boolean;
  showMobileSidebar: boolean;
  showMobileStudio: boolean;
  isSidebarCollapsed: boolean;
  isStudioCollapsed: boolean;
  sidebarWidth: number;
  studioWidth: number;
  sidebarMode: SidebarMode;
  savedSourcesWidth: number | null;
}

const getInitialWidths = () => {
  if (typeof window === 'undefined') return { sidebar: 320, studio: 384 };
  const width = window.innerWidth;
  const tablet = width >= 768 && width < 1024;
  return tablet ? { sidebar: 240, studio: 290 } : { sidebar: 320, studio: 384 };
};

const initialState: StudioLayoutState = {
  isMobile: false,
  isTablet: false,
  showMobileSidebar: false,
  showMobileStudio: false,
  isSidebarCollapsed: false,
  isStudioCollapsed: false,
  sidebarWidth: getInitialWidths().sidebar,
  studioWidth: getInitialWidths().studio,
  sidebarMode: "sources",
  savedSourcesWidth: null,
};

const studioLayoutSlice = createSlice({
  name: 'studioLayout',
  initialState,
  reducers: {
    setMobile: (state, action: PayloadAction<boolean>) => {
      state.isMobile = action.payload;
    },
    setTablet: (state, action: PayloadAction<boolean>) => {
      state.isTablet = action.payload;
    },
    toggleMobileSidebar: (state) => {
      state.showMobileSidebar = !state.showMobileSidebar;
    },
    setMobileSidebar: (state, action: PayloadAction<boolean>) => {
      state.showMobileSidebar = action.payload;
    },
    toggleMobileStudio: (state) => {
      state.showMobileStudio = !state.showMobileStudio;
    },
    setMobileStudio: (state, action: PayloadAction<boolean>) => {
      state.showMobileStudio = action.payload;
    },
    toggleSidebarCollapsed: (state) => {
      state.isSidebarCollapsed = !state.isSidebarCollapsed;
    },
    setSidebarCollapsed: (state, action: PayloadAction<boolean>) => {
      state.isSidebarCollapsed = action.payload;
    },
    toggleStudioCollapsed: (state) => {
      state.isStudioCollapsed = !state.isStudioCollapsed;
    },
    setStudioCollapsed: (state, action: PayloadAction<boolean>) => {
      state.isStudioCollapsed = action.payload;
    },
    setSidebarWidth: (state, action: PayloadAction<number>) => {
      state.sidebarWidth = action.payload;
    },
    setStudioWidth: (state, action: PayloadAction<number>) => {
      state.studioWidth = action.payload;
    },
    setSidebarMode: (state, action: PayloadAction<SidebarMode>) => {
      console.log("Setting sidebar mode to:", action.payload);
      state.sidebarMode = action.payload;
    },
    saveSourcesWidth: (state, action: PayloadAction<number>) => {
      state.savedSourcesWidth = action.payload;
    },
    restoreSourcesWidth: (state) => {
      if (state.savedSourcesWidth !== null) {
        state.sidebarWidth = state.savedSourcesWidth;
        state.savedSourcesWidth = null;
      }
    },
    resetLayout: (state) => {
      const widths = getInitialWidths();
      state.sidebarWidth = widths.sidebar;
      state.studioWidth = widths.studio;
      state.isSidebarCollapsed = false;
      state.isStudioCollapsed = false;
      state.showMobileSidebar = false;
      state.showMobileStudio = false;
      state.savedSourcesWidth = null;
    },
  },
});

export const {
  setMobile,
  setTablet,
  toggleMobileSidebar,
  setMobileSidebar,
  toggleMobileStudio,
  setMobileStudio,
  toggleSidebarCollapsed,
  setSidebarCollapsed,
  toggleStudioCollapsed,
  setStudioCollapsed,
  setSidebarWidth,
  setStudioWidth,
  setSidebarMode,
  saveSourcesWidth,
  restoreSourcesWidth,
  resetLayout,
} = studioLayoutSlice.actions;

export default studioLayoutSlice.reducer;

