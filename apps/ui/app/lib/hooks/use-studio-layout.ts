import { useEffect, useRef, useCallback } from 'react';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import {
  selectIsMobile,
  selectIsTablet,
  selectSidebarMode,
  selectSidebarWidth,
  selectStudioWidth,
  selectIsStudioCollapsed,
  selectSavedSourcesWidth,
} from '@/lib/store/selectors/studioSelectors';
import {
  setMobile,
  setTablet,
  setSidebarWidth,
  setStudioWidth,
  saveSourcesWidth,
} from '@/lib/store/slices/studioLayoutSlice';

interface UseStudioLayoutProps {
  containerRef: React.RefObject<HTMLDivElement | null>;
}

export const useStudioLayout = ({ containerRef }: UseStudioLayoutProps) => {
  const dispatch = useAppDispatch();
  const isMobile = useAppSelector(selectIsMobile);
  const isTablet = useAppSelector(selectIsTablet);
  const sidebarMode = useAppSelector(selectSidebarMode);
  const sidebarWidth = useAppSelector(selectSidebarWidth);
  const studioWidth = useAppSelector(selectStudioWidth);
  const isStudioCollapsed = useAppSelector(selectIsStudioCollapsed);
  const savedSourcesWidth = useAppSelector(selectSavedSourcesWidth);

  const prevModeRef = useRef(sidebarMode);
  const currentSidebarWidthRef = useRef(sidebarWidth);
  const isResizingRef = useRef(false);
  const lastDispatchedWidthRef = useRef(sidebarWidth);
  const currentModeRef = useRef(sidebarMode);
  const currentStudioWidthRef = useRef(studioWidth);
  const currentIsStudioCollapsedRef = useRef(isStudioCollapsed);

  // Keep refs in sync with state for use in event handlers
  useEffect(() => {
    currentSidebarWidthRef.current = sidebarWidth;
    lastDispatchedWidthRef.current = sidebarWidth;
    currentModeRef.current = sidebarMode;
    currentStudioWidthRef.current = studioWidth;
    currentIsStudioCollapsedRef.current = isStudioCollapsed;
  }, [sidebarWidth, sidebarMode, studioWidth, isStudioCollapsed]);

  // Detect screen size on mount and resize
  useEffect(() => {
    const checkScreenSize = () => {
      const width = window.innerWidth;
      const mobile = width < 768; // md breakpoint
      const tablet = width >= 768 && width < 1024; // lg breakpoint
      dispatch(setMobile(mobile));
      dispatch(setTablet(tablet));

      // Adjust default widths for tablet sizes (only if sidebar is unreasonably sized)
      if (tablet && !isResizingRef.current) {
        if (sidebarMode === "sources") {
          // Only adjust if sidebar is too large for tablet screen
          if (sidebarWidth > width * 0.6) {
            dispatch(setSidebarWidth(350));
          }
        }
        if (studioWidth > width * 0.4) {
          dispatch(setStudioWidth(300));
        }
      } else if (!tablet && !mobile && !isResizingRef.current) {
        // Reset to reasonable defaults on desktop only if current size is too small
        if (sidebarMode === "sources" && sidebarWidth < 250) {
          dispatch(setSidebarWidth(400));
        }
        if (studioWidth < 250) {
          dispatch(setStudioWidth(384));
        }
      }
    };

    checkScreenSize();
    window.addEventListener('resize', checkScreenSize);
    return () => window.removeEventListener('resize', checkScreenSize);
  }, [dispatch, sidebarMode, sidebarWidth, studioWidth]);

  // Adjust sidebar width based on mode (only when switching modes, not during resize)
  useEffect(() => {
    // Don't adjust width if user is actively resizing
    if (isResizingRef.current) return;

    const modeChanged = prevModeRef.current !== sidebarMode;
    const prevMode = prevModeRef.current;
    prevModeRef.current = sidebarMode;

    if (sidebarMode === "create-agent" || sidebarMode === "agents") {
      // Before switching to create-agent/agents, save the current sources width if it's valid
      const currentWidth = currentSidebarWidthRef.current;
      if (prevMode === "sources" && currentWidth >= 200 && currentWidth <= 450) {
        dispatch(saveSourcesWidth(currentWidth));
      }

      // Calculate expanded width: container width - studio width - gaps - padding
      const calculateExpandedWidth = () => {
        if (containerRef.current) {
          const containerWidth = containerRef.current.clientWidth;
          const gaps = 16; // gap-2 = 8px * 2 (between panels)
          const padding = 32; // p-4 = 16px * 2 (left and right padding)
          const studioW = isStudioCollapsed ? 48 : studioWidth;
          return Math.max(600, containerWidth - studioW - gaps - padding);
        }
        return 1200; // Fallback width
      };
      const expandedWidth = calculateExpandedWidth();
      dispatch(setSidebarWidth(expandedWidth));
    } else if (modeChanged && sidebarMode === "sources") {
      // When switching back to sources mode, restore the saved width or use default
      const containerWidth = containerRef.current?.clientWidth || 1200;
      const isTabletSize = containerWidth >= 768 && containerWidth < 1024;
      const defaultWidth = isTabletSize ? 350 : 400;
      const minWidth = 250;
      const maxWidth = containerWidth - 300; // Leave minimum space for chat panel (300px)

      if (savedSourcesWidth !== null && savedSourcesWidth >= minWidth && savedSourcesWidth <= maxWidth) {
        dispatch(setSidebarWidth(savedSourcesWidth));
      } else {
        // No saved width or invalid, use default based on screen size
        dispatch(setSidebarWidth(defaultWidth));
      }
    }
  }, [dispatch, sidebarMode, isStudioCollapsed, studioWidth, savedSourcesWidth, containerRef]);

  // Panel resize handlers - optimized for immediate feedback
  const startResizingSidebar = useCallback((mouseDownEvent: React.MouseEvent) => {
    // Prevent default to avoid text selection
    mouseDownEvent.preventDefault();
    mouseDownEvent.stopPropagation();
    
    // Get current mode from ref (always up to date)
    const mode = currentModeRef.current;
    
    // Only allow resizing in appropriate modes
    if (mode !== "sources" && mode !== "conversations" && mode !== "create-agent" && mode !== "agents") {
      console.warn('[Resize] Resize not allowed in mode:', mode);
      return;
    }
    
    console.log('[Resize] Starting sidebar resize, mode:', mode, 'width:', currentSidebarWidthRef.current);
    
    isResizingRef.current = true;
    const startX = mouseDownEvent.pageX;

    // Get container ref early for use in DOM queries
    const container = containerRef.current;
    
    // Use Redux state as the source of truth for starting width
    // This is more reliable than DOM queries, especially after mode changes
    let startWidth = currentSidebarWidthRef.current;
    
    // Ensure we have a valid starting width (fallback to reasonable default)
    if (!startWidth || startWidth < 100) {
      startWidth = currentModeRef.current === "sources" ? 400 : 600;
      console.warn('[Resize] Invalid starting width, using default:', startWidth);
    }
    
    // Try to get actual DOM width as a fallback/validation, but don't rely on it
    // This helps with initial positioning but we trust the Redux state
    try {
      const resizeHandle = mouseDownEvent.currentTarget as HTMLElement;
      const wrapperDiv = resizeHandle.parentElement;
      
      // Try multiple methods to find the sidebar element
      let sidebarElement: HTMLElement | null = null;
      
      // Method 1: previousElementSibling (most common case)
      if (wrapperDiv) {
        sidebarElement = wrapperDiv.previousElementSibling as HTMLElement | null;
      }
      
      // Method 2: If that fails, try finding by class structure
      if (!sidebarElement && container) {
        // Look for the sidebar motion.div with the shrink-0 class
        const leftSection = container.querySelector('.flex-1.flex.gap-0\\.5') as HTMLElement;
        if (leftSection) {
          sidebarElement = leftSection.querySelector('.shrink-0.flex.items-stretch') as HTMLElement | null;
        }
      }
      
      // Method 3: If still not found, try finding by data attribute or specific structure
      if (!sidebarElement && container) {
        const allDivs = container.querySelectorAll('div');
        for (const div of allDivs) {
          if (div.classList.contains('shrink-0') && 
              div.classList.contains('flex') && 
              div.classList.contains('items-stretch') &&
              div !== resizeHandle && 
              div !== wrapperDiv) {
            sidebarElement = div as HTMLElement;
            break;
          }
        }
      }

      if (sidebarElement) {
        const rect = sidebarElement.getBoundingClientRect();
        // Only use DOM width if it's significantly different (more than 10px)
        // This handles cases where animation hasn't caught up yet
        if (rect.width > 0 && Math.abs(rect.width - startWidth) > 10) {
          startWidth = rect.width;
          console.log('[Resize] Using DOM width:', startWidth, 'instead of Redux width:', currentSidebarWidthRef.current);
        }
      } else {
        console.warn('[Resize] Could not find sidebar element in DOM, using Redux state width:', startWidth);
      }
    } catch (error) {
      // If DOM query fails, just use the Redux state value
      console.warn('[Resize] Failed to get sidebar width from DOM, using Redux state:', error);
    }

    // Cache values that don't change during resize
    // Use refs to get the latest values to avoid stale closures
    const currentMode = currentModeRef.current;
    const currentStudioWidth = currentStudioWidthRef.current;
    const currentIsStudioCollapsed = currentIsStudioCollapsedRef.current;
    const gapBetweenSections = 8;
    const gapBetweenSidebarChat = 2;

    const onMouseMove = (mouseMoveEvent: MouseEvent) => {
      if (!container) {
        console.warn('[Resize] Container ref is null, cannot resize');
        return;
      }
      const deltaX = mouseMoveEvent.pageX - startX;
      const newWidth = startWidth + deltaX;
      let finalWidth: number;
      
      if (currentMode === "create-agent" || currentMode === "agents") {
        const minWidth = 600;
        const containerWidth = container?.clientWidth || 1200;
        const maxWidth = containerWidth - currentStudioWidth - 64;
        
        if (newWidth >= minWidth && newWidth <= maxWidth) {
          finalWidth = newWidth;
        } else if (newWidth > maxWidth) {
          finalWidth = maxWidth;
        } else {
          finalWidth = minWidth;
        }
      } else if (currentMode === "sources" || currentMode === "conversations") {
        // In sources mode, enforce max-width for sidebar and min-width for chat panel
        const containerWidth = container?.clientWidth || 1200;
        const minWidth = 250;
        const chatMinWidth = 300;
        const studioPanelWidth = currentIsStudioCollapsed ? 48 : currentStudioWidth;
        
        // Available width for sidebar + chat (they share this space)
        const availableWidth = containerWidth - studioPanelWidth - gapBetweenSections;
        
        // Sidebar max-width: 500px or 50% of available width, whichever is smaller
        const sidebarMaxWidth = Math.min(500, Math.floor(availableWidth * 0.5));
        
        // Effective max-width ensures chat panel has at least chatMinWidth
        const effectiveMaxWidth = Math.min(sidebarMaxWidth, availableWidth - chatMinWidth - gapBetweenSidebarChat);
        
        if (newWidth >= minWidth && newWidth <= effectiveMaxWidth) {
          finalWidth = newWidth;
        } else if (newWidth > effectiveMaxWidth) {
          finalWidth = effectiveMaxWidth;
        } else {
          finalWidth = minWidth;
        }
      } else {
        return; // Unknown mode, don't update
      }
      
      // Only dispatch if width actually changed (avoid unnecessary re-renders)
      if (Math.abs(finalWidth - lastDispatchedWidthRef.current) >= 1) {
        dispatch(setSidebarWidth(finalWidth));
        lastDispatchedWidthRef.current = finalWidth;
        currentSidebarWidthRef.current = finalWidth;
      }
    };

    const onMouseUp = () => {
      isResizingRef.current = false;
      document.removeEventListener("mousemove", onMouseMove);
      document.removeEventListener("mouseup", onMouseUp);
      document.body.style.cursor = "default";
      document.body.style.userSelect = "auto";
    };

    document.addEventListener("mousemove", onMouseMove);
    document.addEventListener("mouseup", onMouseUp);
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  }, [dispatch, containerRef]);

  const lastDispatchedStudioWidthRef = useRef(studioWidth);
  
  useEffect(() => {
    lastDispatchedStudioWidthRef.current = studioWidth;
  }, [studioWidth]);

  const startResizingStudio = useCallback((mouseDownEvent: React.MouseEvent) => {
    isResizingRef.current = true;
    const startX = mouseDownEvent.pageX;
    const startStudioWidth = studioWidth;
    const startSidebarWidth = currentSidebarWidthRef.current;

    // Cache values that don't change during resize
    const currentMode = sidebarMode;
    const container = containerRef.current;
    const gaps = 16;
    const padding = 32;

    const onMouseMove = (mouseMoveEvent: MouseEvent) => {
      if (!container) return;
      const containerRect = container.getBoundingClientRect();
      const deltaX = mouseMoveEvent.clientX - startX;

      if (currentMode === "create-agent" || currentMode === "agents") {
        const newStudioWidth = startStudioWidth - deltaX;
        const newSidebarWidth = startSidebarWidth + deltaX;

        const availableWidth = containerRect.width - gaps - padding;

        const minStudioWidth = 250;
        const maxStudioWidth = 600;
        const minSidebarWidth = 600;
        const maxSidebarWidth = availableWidth - minStudioWidth;

        const totalWidth = newSidebarWidth + newStudioWidth;

        let finalStudioWidth: number;
        let finalSidebarWidth: number;

        if (
          newStudioWidth >= minStudioWidth &&
          newStudioWidth <= maxStudioWidth &&
          newSidebarWidth >= minSidebarWidth &&
          newSidebarWidth <= maxSidebarWidth &&
          totalWidth <= availableWidth
        ) {
          finalStudioWidth = newStudioWidth;
          finalSidebarWidth = newSidebarWidth;
        } else {
          finalStudioWidth = Math.max(minStudioWidth, Math.min(maxStudioWidth, newStudioWidth));
          finalSidebarWidth = availableWidth - finalStudioWidth;

          if (finalSidebarWidth < minSidebarWidth) {
            finalSidebarWidth = minSidebarWidth;
            finalStudioWidth = availableWidth - finalSidebarWidth;
          } else if (finalSidebarWidth > maxSidebarWidth) {
            finalSidebarWidth = maxSidebarWidth;
            finalStudioWidth = availableWidth - finalSidebarWidth;
          }
        }

        // Only dispatch if values actually changed (avoid unnecessary re-renders)
        const studioChanged = Math.abs(finalStudioWidth - lastDispatchedStudioWidthRef.current) >= 1;
        const sidebarChanged = Math.abs(finalSidebarWidth - lastDispatchedWidthRef.current) >= 1;
        
        if (studioChanged || sidebarChanged) {
          if (studioChanged) {
            dispatch(setStudioWidth(finalStudioWidth));
            lastDispatchedStudioWidthRef.current = finalStudioWidth;
          }
          if (sidebarChanged) {
            dispatch(setSidebarWidth(finalSidebarWidth));
            lastDispatchedWidthRef.current = finalSidebarWidth;
            currentSidebarWidthRef.current = finalSidebarWidth;
          }
        }
      } else {
        // In sources mode, normal studio resize
        const newStudioWidth = startStudioWidth - deltaX;
        const minWidth = 250;
        const containerWidth = container.clientWidth;
        const currentSidebarWidth = currentSidebarWidthRef.current;
        const maxWidth = containerWidth - currentSidebarWidth - 64;

        let finalStudioWidth: number;
        if (newStudioWidth >= minWidth && newStudioWidth <= maxWidth) {
          finalStudioWidth = newStudioWidth;
        } else if (newStudioWidth > maxWidth) {
          finalStudioWidth = maxWidth;
        } else {
          finalStudioWidth = minWidth;
        }

        // Only dispatch if width actually changed
        if (Math.abs(finalStudioWidth - lastDispatchedStudioWidthRef.current) >= 1) {
          dispatch(setStudioWidth(finalStudioWidth));
          lastDispatchedStudioWidthRef.current = finalStudioWidth;
        }
      }
    };

    const onMouseUp = () => {
      isResizingRef.current = false;
      document.removeEventListener("mousemove", onMouseMove);
      document.removeEventListener("mouseup", onMouseUp);
      document.body.style.cursor = "default";
      document.body.style.userSelect = "auto";
    };

    document.addEventListener("mousemove", onMouseMove);
    document.addEventListener("mouseup", onMouseUp);
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  }, [dispatch, studioWidth, sidebarMode, containerRef]);

  return {
    isMobile,
    isTablet,
    sidebarMode,
    sidebarWidth,
    studioWidth,
    isStudioCollapsed,
    startResizingSidebar,
    startResizingStudio,
  };
};

