/**
 * Hook for managing available tools (MCP, custom, filesystem) in Redux store.
 */

import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useDispatch, useSelector } from 'react-redux';
import { useUser } from '@clerk/nextjs';
import { getAvailableTools, type AvailableTool } from '@/lib/api/agent_factory';
import { setAllTools, setToolsLoading, setToolsError } from '@/lib/store/slices/studioToolsSlice';
import { RootState } from '@/lib/store/store';

/**
 * Fetches and caches available tools in Redux store.
 * Automatically syncs with Redux when tools are loaded.
 */
export function useAvailableTools() {
  const { user } = useUser();
  const dispatch = useDispatch();

  // Get tools from Redux store
  const toolsState = useSelector((state: RootState) => state.studioTools);

  // Fetch tools with React Query
  const query = useQuery<AvailableTool[]>({
    queryKey: ['availableTools', user?.id],
    queryFn: () => getAvailableTools(user?.id),
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchInterval: 10 * 60 * 1000, // Refetch every 10 minutes
    retry: 2,
  });

  // Sync React Query state with Redux
  useEffect(() => {
    if (query.isLoading) {
      dispatch(setToolsLoading(true));
    } else if (query.error) {
      dispatch(setToolsError(query.error instanceof Error ? query.error.message : 'Failed to fetch tools'));
    } else if (query.data) {
      dispatch(setAllTools(query.data));
    }
  }, [query.isLoading, query.error, query.data, dispatch]);

  return {
    ...query,
    // Also expose tools from Redux store for components that prefer it
    allTools: toolsState.allTools,
    mcpTools: toolsState.mcpTools,
    customTools: toolsState.customTools,
    filesystemTools: toolsState.filesystemTools,
    isLoading: query.isLoading || toolsState.isLoading,
    error: query.error || toolsState.error,
  };
}

/**
 * Hook to get custom tools names for SubagentToolSelector.
 * Returns array of custom tool names.
 */
export function useCustomToolNames(): string[] {
  const customTools = useSelector((state: RootState) => state.studioTools.customTools);
  return customTools.map(tool => tool.name);
}

/**
 * Hook to get filesystem tools names.
 * Returns array of filesystem tool names.
 */
export function useFilesystemToolNames(): string[] {
  const filesystemTools = useSelector((state: RootState) => state.studioTools.filesystemTools);
  return filesystemTools.map(tool => tool.name);
}

/**
 * Hook to get MCP tools.
 * Returns array of MCP tools.
 */
export function useMCPToolsFromRedux(): AvailableTool[] {
  return useSelector((state: RootState) => state.studioTools.mcpTools);
}
