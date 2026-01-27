/**
 * API client for Agent Factory service.
 * Handles all interactions with the agent creation workflow.
 */

import axios, { AxiosInstance } from "axios";
import { AGENT_FACTORY_URL } from "../config/api-urls";

// Create axios instance for Agent Factory API
export const agentFactoryClient: AxiosInstance = axios.create({
  baseURL: AGENT_FACTORY_URL,
  timeout: 60000, // 60 seconds for agent operations
  headers: {
    "Content-Type": "application/json",
  },
});


export interface AgentPlan {
    name: string;
    description: string;
    tools: Array<{
        name: string;
        type: string;
        server?: string | null;
        description: string;
        justification: string;
    }>;
    sub_agents: Array<{
        name: string;
        description: string;
        system_prompt: string;
        tools: string[];
        justification: string;
    }>;
    capabilities: string[];
    trust_level: string;
    estimated_credentials: Array<{
        name: string;
        type: string;
        label: string;
        description: string;
        required: boolean;
        input_type: string;
    }>;
}

export interface WorkflowResponse {
    workflow_id: string;
    state: string;
    plan?: AgentPlan;
    existing_agent?: any;
    message?: string;
    questions?: string[];
    context_summary?: string;
}

export interface CredentialRequirement {
    name: string;
    type: string;
    label: string;
    description: string;
    required: boolean;
    input_type: string;
}

export interface CredentialsRequest {
    smtp: Record<string, any>;
    oauth: Record<string, any>;
    custom: Record<string, any>;
    api_key: Record<string, string>;
}

export interface AgentInfo {
    agent_id: string;
    name: string;
    description: string;
    status: string;
    created_at: string;
    created_by: string;
    is_owner: boolean;
    is_reused: boolean;
    tools_count: number;
    sub_agents_count: number;
    execution_count: number;
    metadata?: {
        input_placeholder?: string;
        conversation_starter?: string;
        [key: string]: any;
    };
    // Full agent details (from getAgentDetails)
    llm_config?: {
        provider: string;
        model: string;
        temperature: number;
        max_tokens: number;
    };
    tools?: any[];
    sub_agents?: any[];
    memory?: {
        enable_memory: boolean;
        backend_type?: string;
    };
    knowledge_base_config?: any;
}

export interface CreateAgentResponse {
    agent_id: string;
    workflow_id: string;
    state: string;
    status: string;
    reused_existing: boolean;
    original_agent_id?: string;
    agent: AgentInfo;
    message: string;
}

/**
 * Create a new workflow and generate initial plan
 */
export async function createWorkflow(
    prompt: string, 
    userId?: string,
    sessionId?: string
): Promise<WorkflowResponse> {
    const config = userId ? {
        params: { user_id: userId },
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(
        "/api/workflows/create", 
        { prompt, session_id: sessionId }, 
        config
    );
    return response.data;
}

/**
 * Get the proposed plan for a workflow
 */
export async function getWorkflowPlan(workflowId: string): Promise<WorkflowResponse> {
    const response = await agentFactoryClient.get(`/api/workflows/${workflowId}/plan`);
    return response.data;
}

/**
 * Modify the plan (structured)
 */
export async function modifyPlan(
    workflowId: string,
    modifications: {
        description?: string;
        tools?: any[];
        sub_agents?: any[];
        capabilities?: string[];
    },
    userId?: string
): Promise<WorkflowResponse> {
    const config = userId ? {
        params: { user_id: userId },
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(`/api/workflows/${workflowId}/modify`, { modifications }, config);
    return response.data;
}

/**
 * Process comments on plan elements and regenerate plan
 */
export async function processComments(
    workflowId: string,
    comments: Array<{ targetId: string; text: string; timestamp?: string }>,
    userId?: string
): Promise<{
    workflow_id: string;
    state: string;
    plan: AgentPlan;
    original_plan: AgentPlan;
    diff: {
        added: any[];
        removed: any[];
        modified: Array<{ field: string; old: any; new: any }>;
    };
}> {
    const config = userId ? {
        params: { user_id: userId },
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(
        `/api/workflows/${workflowId}/process-comments`,
        { comments },
        config
    );
    return response.data;
}

/**
 * Approve the plan and get credential requirements
 */
export async function approvePlan(workflowId: string, userId?: string): Promise<{
    workflow_id: string;
    state: string;
    credential_requirements: CredentialRequirement[];
    oauth_providers_needed: string[];
    has_existing_oauth: Record<string, boolean>;
}> {
    const config = userId ? {
        params: { user_id: userId },
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(`/api/workflows/${workflowId}/approve`, {}, config);
    return response.data;
}

/**
 * Provide credentials
 */
export async function provideCredentials(
    workflowId: string,
    credentials: CredentialsRequest,
    userId?: string
): Promise<{
    workflow_id: string;
    state: string;
    missing_requirements: string[];
    ready_to_create: boolean;
}> {
    const config = userId ? {
        params: { user_id: userId },
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(`/api/workflows/${workflowId}/credentials`, { credentials }, config);
    return response.data;
}

/**
 * Create the agent from workflow
 */
export async function createAgentFromWorkflow(
    workflowId: string,
    enableCitations?: boolean,
    userId?: string
): Promise<CreateAgentResponse> {
    const config: any = {
        headers: {
            "Content-Type": "application/json",
        },
    };
    
    if (userId) {
        config.params = { user_id: userId };
        config.headers["X-User-ID"] = userId;
    }
    
    const requestBody = enableCitations !== undefined ? { enable_citations: enableCitations } : {};
    const response = await agentFactoryClient.post(`/api/workflows/${workflowId}/create-agent`, requestBody, config);
    return response.data;
}

/**
 * Get workflow status
 */
export async function getWorkflowStatus(workflowId: string): Promise<any> {
    const response = await agentFactoryClient.get(`/api/workflows/${workflowId}/status`);
    return response.data;
}

/**
 * List all agents for a user
 */
export async function listUserAgents(userId?: string): Promise<{ agents: AgentInfo[] }> {
    const params = userId ? { user_id: userId } : {};
    const config = userId ? {
        params,
        headers: { "X-User-ID": userId }
    } : { params };
    const response = await agentFactoryClient.get("/api/agents", config);
    console.log("listUserAgents response:", response.data);
    return response.data;
}

/**
 * Suggest tools for an agent based on description
 */
export interface SuggestToolsRequest {
    description: string;
    session_id?: string;
    conversation_history?: Array<{
        role: string;
        content: string;
    }>;
}

export interface SuggestedTool {
    server: string;
    toolName: string;
    description: string;
    inputSchema: any;
    requiresOAuth: boolean;
    oauthProvider?: string;
    connected: boolean;
    justification?: string;
}

export interface SuggestedSubagent {
    name: string;
    description: string;
    system_prompt: string;
    tools: SuggestedTool[];
    justification?: string;
}

export interface SuggestToolsResponse {
    suggested_tools: SuggestedTool[];
    suggested_subagents?: SuggestedSubagent[];
    agent_name?: string;
    agent_description?: string;
    system_prompt?: string;
    message: string;
    needs_clarification?: boolean;
    questions?: string[];
    context_summary?: string;
}

export async function suggestTools(
    request: SuggestToolsRequest,
    userId?: string,
): Promise<SuggestToolsResponse> {
    const config: any = {
        timeout: 300000, // 5 minutes for tool suggestion operations
        headers: {
            "Content-Type": "application/json",
        },
    };

    if (userId) {
        config.headers["X-User-ID"] = userId;
    }

    const response = await agentFactoryClient.post("/api/agents/suggest-tools", request, config);
    return response.data;
}

/**
 * Get all available tools (MCP, custom, filesystem)
 */
export interface AvailableTool {
    name: string;
    description: string;
    type: 'mcp' | 'custom' | 'filesystem';
    server: string | null;
    inputSchema?: Record<string, any>;
}

export async function getAvailableTools(userId?: string): Promise<AvailableTool[]> {
    const config: any = {
        headers: {} as Record<string, string>,
    };

    if (userId) {
        config.headers["X-User-ID"] = userId;
    }

    const response = await agentFactoryClient.get("/api/tools", config);
    return response.data.tools || [];
}

/**
 * Get agent details including metadata
 */
export interface AgentMetadata {
    tools_count?: number;
    sub_agents_count?: number;
    input_placeholder?: string;
    conversation_starter?: string;
    enable_citations?: boolean;
    has_knowledge_base?: boolean;
    allow_file_uploads?: boolean;
    allowed_file_types?: string[];
}

export interface AgentDetails {
    agent_id: string;
    name: string;
    description: string;
    system_prompt: string;
    metadata: AgentMetadata;
    created_by: string;
    created_at: string;
    status: string;
}

export async function getAgentDetails(agentId: string, userId?: string): Promise<AgentDetails> {
    const config: any = {
        headers: {} as Record<string, string>,
    };

    if (userId) {
        config.headers["X-User-ID"] = userId;
    }

    const response = await agentFactoryClient.get(`/api/agents/${agentId}`, config);
    return response.data;
}

/**
 * Create agent directly from configuration
 */
export interface PolicyConfigRequest {
    enable_compliance: boolean;
    strict_mode: boolean;
    log_violations: boolean;
    enable_audit_logging: boolean;
    compliance_level: "basic" | "standard" | "strict" | "custom";
    custom_policies?: Array<{
        name: string;
        description: string;
        enabled: boolean;
    }>;
}

export interface CreateDirectAgentRequest {
    name: string;
    description: string;
    system_prompt: string;
    input_placeholder?: string;
    conversation_starter?: string;
    enable_citations?: boolean;
    allow_file_uploads?: boolean;
    allowed_file_types?: string[];
    enable_hil?: boolean;
    critical_tools?: string[];
    hil_timeout_seconds?: number;
    hil_approval_mode?: "smart" | "always";
    hil_custom_rules?: Array<{
        id: string;
        tool_name: string;
        field: string;
        condition: "<" | ">" | "==" | "!=" | "contains" | "regex";
        value: string | number;
        action: "auto_approve" | "require_approval";
    }>;
    hil_smart_approval_enabled?: boolean;
    hil_smart_approval_confidence_threshold?: number;
    policy_config?: PolicyConfigRequest;
    llm_config: {
        provider: "openrouter" | "openai" | "anthropic";
        model: string;
        temperature: number;
        max_tokens: number;
    };
    selected_tools: Array<{
        server: string;
        tools: string[];
    }>;
    custom_tools?: string[];
    memory?: {
        enable_memory: boolean;
        backend_type?: string;
    };
    sub_agents?: Array<{
        name: string;
        description: string;
        system_prompt: string;
        tools: string[];
    }>;
    connection_mappings?: Array<{
        mcp_server_name: string;
        nango_provider_key: string;
        nango_connection_id: string;
    }>;
}

export async function createAgentDirect(
    request: CreateDirectAgentRequest,
    userId?: string,
): Promise<CreateAgentResponse> {
    const config: any = {
        headers: {
            "Content-Type": "application/json",
        },
    };
    
    if (userId) {
        config.headers["X-User-ID"] = userId;
    }
    
    const response = await agentFactoryClient.post("/api/agents/create-direct", request, config);
    return response.data;
}

/**
 * Execute an agent
 */
export async function executeAgent(
    agentId: string,
    task: string,
    context?: Record<string, any>,
    userId?: string,
    useStaleData?: boolean,
): Promise<{
    agent_id: string;
    task: string;
    success: boolean;
    result?: string;
    error?: string;
    tools_used: string[];
    execution_time_ms: number;
    trace_id: string;
}> {
    const config = userId ? {
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(
        `/api/agents/${agentId}/execute`,
        { task, context, use_stale_data: useStaleData },
        config
    );
    return response.data;
}

/**
 * Update an existing agent
 */
export async function updateAgent(
    agentId: string,
    request: CreateDirectAgentRequest,
    userId?: string,
): Promise<CreateAgentResponse> {
    const config: any = {
        headers: {
            "Content-Type": "application/json",
        },
    };
    
    if (userId) {
        config.headers["X-User-ID"] = userId;
    }
    
    const response = await agentFactoryClient.put(`/api/agents/${agentId}`, request, config);
    return response.data;
}

/**
 * Delete an agent
 */
/**
 * Seed insurance claims for testing
 */
export async function seedClaims(
  count: number = 20,
  clearExisting: boolean = true,
  userId?: string
): Promise<{
  success: boolean;
  message: string;
  deleted: number;
  inserted: number;
  total: number;
}> {
  const config: any = {};
  if (userId) {
    config.headers = { "X-User-ID": userId };
  }
  const response = await agentFactoryClient.post(
    `/api/claims/seed?count=${count}&clear_existing=${clearExisting}`,
    {},
    config
  );
  return response.data;
}

/**
 * Clear all seeded claims
 */
export async function clearSeededClaims(userId?: string): Promise<{
  success: boolean;
  message: string;
  deleted: number;
}> {
  const config: any = {};
  if (userId) {
    config.headers = { "X-User-ID": userId };
  }
  const response = await agentFactoryClient.delete(`/api/claims/seed`, config);
  return response.data;
}

/**
 * Get seeded claims statistics
 */
export async function getSeededClaimsStats(userId?: string): Promise<{
  status: string;
  total_seeded: number;
  total_amount: number;
  by_status: Record<string, number>;
}> {
  const config: any = {};
  if (userId) {
    config.headers = { "X-User-ID": userId };
  }
  const response = await agentFactoryClient.get(`/api/claims/seed/stats`, config);
  return response.data;
}

export async function deleteAgent(
    agentId: string,
    userId?: string,
): Promise<{ success: boolean; message: string }> {
    const config: any = {};
    
    if (userId) {
        config.headers = { "X-User-ID": userId };
    }
    
    const response = await agentFactoryClient.delete(`/api/agents/${agentId}`, config);
    return response.data;
}

