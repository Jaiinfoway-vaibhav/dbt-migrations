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
  setSidebarMode,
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

  // Keep ref in sync with state
  useEffect(() => {
    currentSidebarWidthRef.current = sidebarWidth;
  }, [sidebarWidth]);

  // Detect screen size on mount and resize
  useEffect(() => {
    const checkScreenSize = () => {
      const width = window.innerWidth;
      const mobile = width < 768; // md breakpoint
      const tablet = width >= 768 && width < 1024; // lg breakpoint
      dispatch(setMobile(mobile));
      dispatch(setTablet(tablet));

      // Adjust default widths for tablet sizes
      if (tablet && !isResizingRef.current) {
        if (sidebarMode === "sources") {
          if (sidebarWidth > 300) {
            dispatch(setSidebarWidth(240));
          }
        }
        if (studioWidth > 320) {
          dispatch(setStudioWidth(290));
        }
      } else if (!tablet && !mobile && !isResizingRef.current) {
        // Reset to defaults on desktop
        if (sidebarMode === "sources" && sidebarWidth < 280) {
          dispatch(setSidebarWidth(320));
        }
        if (studioWidth < 320) {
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
      const defaultWidth = isTabletSize ? 240 : 320;
      const maxWidth = isTabletSize ? 300 : 450;

      if (savedSourcesWidth !== null && savedSourcesWidth >= 200 && savedSourcesWidth <= maxWidth) {
        dispatch(setSidebarWidth(savedSourcesWidth));
      } else {
        // No saved width or invalid, use default based on screen size
        dispatch(setSidebarWidth(defaultWidth));
      }
    }
  }, [dispatch, sidebarMode, isStudioCollapsed, studioWidth, savedSourcesWidth, containerRef]);

  // Panel resize handlers
  const startResizingSidebar = useCallback((mouseDownEvent: React.MouseEvent) => {
    isResizingRef.current = true;
    const startX = mouseDownEvent.pageX;

    // Find the sidebar element dynamically
    const resizeHandle = mouseDownEvent.currentTarget as HTMLElement;
    const wrapperDiv = resizeHandle.parentElement;
    const sidebarElement = wrapperDiv?.previousElementSibling as HTMLElement | null;

    let startWidth: number;
    if (sidebarElement) {
      const rect = sidebarElement.getBoundingClientRect();
      startWidth = rect.width;
    } else {
      if (containerRef.current) {
        const leftSection = containerRef.current.querySelector('.flex-1.flex.overflow-hidden.min-w-0') as HTMLElement;
        const found = leftSection?.querySelector('.shrink-0.flex.items-stretch') as HTMLElement;
        if (found) {
          startWidth = found.getBoundingClientRect().width;
        } else {
          startWidth = sidebarWidth;
        }
      } else {
        startWidth = sidebarWidth;
      }
    }

    const onMouseMove = (mouseMoveEvent: MouseEvent) => {
      const newWidth = startWidth + mouseMoveEvent.pageX - startX;
      if (sidebarMode === "create-agent" || sidebarMode === "agents") {
        const minWidth = 600;
        const maxWidth = containerRef.current
          ? containerRef.current.clientWidth - studioWidth - 64
          : 1600;
        if (newWidth >= minWidth && newWidth <= maxWidth) {
          dispatch(setSidebarWidth(newWidth));
        }
      } else {
        const containerWidth = containerRef.current?.clientWidth || 1200;
        const isTabletSize = containerWidth >= 768 && containerWidth < 1024;
        const minWidth = isTabletSize ? 200 : 200;
        const maxWidth = isTabletSize ? 300 : 450;
        if (newWidth >= minWidth && newWidth <= maxWidth) {
          dispatch(setSidebarWidth(newWidth));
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
  }, [dispatch, sidebarWidth, sidebarMode, studioWidth, containerRef]);

  const startResizingStudio = useCallback((mouseDownEvent: React.MouseEvent) => {
    isResizingRef.current = true;
    const startX = mouseDownEvent.pageX;
    const startStudioWidth = studioWidth;
    const startSidebarWidth = sidebarWidth;

    const onMouseMove = (mouseMoveEvent: MouseEvent) => {
      if (!containerRef.current) return;
      const containerRect = containerRef.current.getBoundingClientRect();
      const deltaX = mouseMoveEvent.clientX - startX;

      if (sidebarMode === "create-agent" || sidebarMode === "agents") {
        const newStudioWidth = startStudioWidth - deltaX;
        const newSidebarWidth = startSidebarWidth + deltaX;

        const gaps = 16;
        const padding = 32;
        const availableWidth = containerRect.width - gaps - padding;

        const minStudioWidth = 250;
        const maxStudioWidth = 600;
        const minSidebarWidth = 600;
        const maxSidebarWidth = availableWidth - minStudioWidth;

        const totalWidth = newSidebarWidth + newStudioWidth;

        if (
          newStudioWidth >= minStudioWidth &&
          newStudioWidth <= maxStudioWidth &&
          newSidebarWidth >= minSidebarWidth &&
          newSidebarWidth <= maxSidebarWidth &&
          totalWidth <= availableWidth
        ) {
          dispatch(setStudioWidth(newStudioWidth));
          dispatch(setSidebarWidth(newSidebarWidth));
        } else {
          let finalStudioWidth = Math.max(minStudioWidth, Math.min(maxStudioWidth, newStudioWidth));
          let finalSidebarWidth = availableWidth - finalStudioWidth;

          if (finalSidebarWidth < minSidebarWidth) {
            finalSidebarWidth = minSidebarWidth;
            finalStudioWidth = availableWidth - finalSidebarWidth;
          } else if (finalSidebarWidth > maxSidebarWidth) {
            finalSidebarWidth = maxSidebarWidth;
            finalStudioWidth = availableWidth - finalSidebarWidth;
          }

          dispatch(setStudioWidth(finalStudioWidth));
          dispatch(setSidebarWidth(finalSidebarWidth));
        }
      } else {
        // In sources mode, normal studio resize
        const newStudioWidth = startStudioWidth - deltaX;
        const minWidth = 250;
        const maxWidth = containerRef.current
          ? containerRef.current.clientWidth - sidebarWidth - 64
          : 600;

        if (newStudioWidth >= minWidth && newStudioWidth <= maxWidth) {
          dispatch(setStudioWidth(newStudioWidth));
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
  }, [dispatch, studioWidth, sidebarWidth, sidebarMode, containerRef]);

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

