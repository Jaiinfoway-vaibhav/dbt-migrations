import { useCallback } from 'react';
import { useAppSelector, useAppDispatch } from '@/lib/store/hooks';
import {
  selectSelectedTools,
  selectSelectedAgentId,
  selectChatMessages,
} from '@/lib/store/selectors/studioSelectors';
import {
  setSelectedAgentId,
  setSelectedAgentMetadata,
  setSelectedTools,
  addChatMessage,
  setIsProcessingChat,
  setSuggestedAgentConfig,
  setSuggestedTools,
  setSelectedSubagents,
} from '@/lib/store/slices/studioAgentsSlice';
import { SelectedTool, SelectedSubagent } from '@/components/studio/AgentBuilderExplorer';
import { suggestTools } from '@/lib/api/agent_factory';
import { useMCPServers } from '@/lib/hooks/use-mcp';
import { useNangoConnections, getNangoProviderKey } from '@/lib/hooks/use-nango-connections';

export const useStudioAgents = (userId: string) => {
  const dispatch = useAppDispatch();
  const selectedTools = useAppSelector(selectSelectedTools);
  const selectedAgentId = useAppSelector(selectSelectedAgentId);
  const chatMessages = useAppSelector(selectChatMessages);
  const { data: mcpServers = [] } = useMCPServers();
  const { data: nangoConnections = [] } = useNangoConnections();

  const handleAgentSelect = useCallback(async (agentId: string) => {
    // If clicking on the already selected agent, deselect it (return to normal chat mode)
    if (selectedAgentId === agentId && agentId) {
      console.log("Agent deselected (clicked on already selected agent):", agentId);
      dispatch(setSelectedAgentId(null));
      dispatch(setSelectedAgentMetadata(null));
      return;
    }

    console.log("Agent selected:", agentId);
    dispatch(setSelectedAgentId(agentId || null));

    if (!agentId) {
      // Agent deselected, clear metadata
      dispatch(setSelectedAgentMetadata(null));
      return;
    }

    try {
      const { getAgentDetails } = await import('@/lib/api/agent_factory');
      const agentDetails = await getAgentDetails(agentId, userId || undefined);

      const metadata = {
        inputPlaceholder: agentDetails.metadata.input_placeholder,
        conversationStarter: agentDetails.metadata.conversation_starter,
        enableCitations: agentDetails.metadata.enable_citations,
        hasKnowledgeBase: agentDetails.metadata.has_knowledge_base,
        allowFileUploads: agentDetails.metadata.allow_file_uploads,
        allowedFileTypes: agentDetails.metadata.allowed_file_types,
      };

      dispatch(setSelectedAgentMetadata(metadata));
      console.log("Agent metadata loaded:", metadata);
    } catch (error) {
      console.error("Failed to fetch agent metadata:", error);
      dispatch(setSelectedAgentMetadata(null));
    }
  }, [dispatch, userId, selectedAgentId]);

  const handleAgentEdit = useCallback((agentId: string) => {
    // This will be handled by the component that calls it
    // The component should switch to create-agent mode
    console.log("Editing agent:", agentId);
  }, []);

  const handleAgentDelete = useCallback((agentId: string) => {
    // Clear selection if deleted agent was selected
    if (selectedAgentId === agentId) {
      dispatch(setSelectedAgentId(null));
    }
    console.log("Agent deleted:", agentId);
  }, [dispatch, selectedAgentId]);

  const handleSendChatMessage = useCallback(async (message: string) => {
    const userMessage = {
      id: Date.now().toString(),
      role: "user" as const,
      content: message,
      timestamp: new Date().toISOString(),
    };
    dispatch(addChatMessage(userMessage));
    dispatch(setIsProcessingChat(true));

    try {
      const response = await suggestTools(
        {
          description: message,
          conversation_history: chatMessages.map(m => ({
            role: m.role,
            content: m.content,
          })),
        },
        userId
      );

      // Check if this is a clarification request
      if (response.needs_clarification && response.questions && response.questions.length > 0) {
        // Add assistant message with clarification questions
        dispatch(addChatMessage({
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: response.message || "I need more information to suggest the right tools for your agent.",
          timestamp: new Date().toISOString(),
          needsClarification: true,
          clarificationQuestions: response.questions,
        }));
        dispatch(setIsProcessingChat(false));
        return; // Exit early, don't process tools
      }

      // Convert suggested tools to SelectedTool format
      const suggestedToolsList: SelectedTool[] = response.suggested_tools.map(tool => {
        const serverMetadata = mcpServers.find(s => s.name === tool.server);
        const requiresOAuth = serverMetadata?.metadata?.requires_auth || tool.requiresOAuth || false;
        const oauthProvider = getNangoProviderKey(tool.server) || tool.oauthProvider;
        const providerKey = getNangoProviderKey(tool.server);
        const isConnected = providerKey ? nangoConnections.some(
          (c) => c.provider === providerKey || c.provider_config_key === providerKey
        ) : false;

        return {
          server: tool.server,
          toolName: tool.toolName,
          description: tool.description,
          inputSchema: tool.inputSchema,
          requiresOAuth: requiresOAuth,
          oauthProvider: oauthProvider,
          connected: isConnected,
        };
      });

      // Convert suggested sub-agents to SelectedSubagent format
      const suggestedSubagentsList: SelectedSubagent[] = (response.suggested_subagents || []).map((subagent, index) => {
        const subagentTools: SelectedTool[] = subagent.tools.map(tool => {
          const serverMetadata = mcpServers.find(s => s.name === tool.server);
          const requiresOAuth = serverMetadata?.metadata?.requires_auth || tool.requiresOAuth || false;
          const oauthProvider = getNangoProviderKey(tool.server) || tool.oauthProvider;
          const providerKey = getNangoProviderKey(tool.server);
          const isConnected = providerKey ? nangoConnections.some(
            (c) => c.provider === providerKey || c.provider_config_key === providerKey
          ) : false;

          return {
            server: tool.server,
            toolName: tool.toolName,
            description: tool.description,
            inputSchema: tool.inputSchema,
            requiresOAuth: requiresOAuth,
            oauthProvider: oauthProvider,
            connected: isConnected,
          };
        });

        return {
          id: `suggested-subagent-${index}`,
          name: subagent.name,
          description: subagent.description,
          system_prompt: subagent.system_prompt,
          tools: subagentTools,
        };
      });

      dispatch(setSuggestedAgentConfig({
        agent_name: response.agent_name,
        agent_description: response.agent_description,
        system_prompt: response.system_prompt,
      }));

      if (suggestedToolsList.length > 0) {
        dispatch(setSelectedTools(suggestedToolsList));
      }

      if (suggestedSubagentsList.length > 0) {
        dispatch(setSelectedSubagents(suggestedSubagentsList));
      }

      dispatch(setSuggestedTools(suggestedToolsList));

      dispatch(addChatMessage({
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: response.message || "I've analyzed your requirements and suggest the following tools for your agent:",
        timestamp: new Date().toISOString(),
        suggestedTools: suggestedToolsList,
      }));
    } catch (error) {
      console.error("Failed to suggest tools:", error);
      dispatch(addChatMessage({
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: "Sorry, I couldn't suggest tools at this moment.",
        timestamp: new Date().toISOString(),
      }));
    } finally {
      dispatch(setIsProcessingChat(false));
    }
  }, [dispatch, chatMessages, userId, mcpServers, nangoConnections]);

  return {
    selectedTools,
    selectedAgentId,
    chatMessages,
    handleAgentSelect,
    handleAgentEdit,
    handleAgentDelete,
    handleSendChatMessage,
  };
};

