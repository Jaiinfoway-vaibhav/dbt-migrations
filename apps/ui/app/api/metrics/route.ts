import { NextRequest, NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";

const AGENT_SERVICE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";
const RAG_SERVICE_URL = process.env.NEXT_PUBLIC_RAG_API_URL || "http://localhost:8002";

interface AgentStats {
  total_agents: number;
  active_agents: number;
  tasks_processed: number;
  avg_response_time: string;
  agents: Array<{ id: string; name: string; status: string }>;
}

interface RAGStats {
  total_chunks: number;
  total_documents: number;
  status: string;
}

/**
 * GET /api/metrics - Get dashboard metrics
 */
export async function GET() {
  try {
    const { userId } = await auth();

    if (!userId) {
      return NextResponse.json(
        { error: "Unauthorized" },
        { status: 401 }
      );
    }

    // Fetch metrics from various services in parallel
    const [agentStats, ragStats] = await Promise.all([
      fetchAgentStats(),
      fetchRAGStats(),
    ]);

    // Calculate derived metrics from real data
    const metrics = {
      // Agent metrics - from agent service
      activeAgents: agentStats?.active_agents || 0,
      totalAgents: agentStats?.total_agents || 6,
      agentsByType: {},

      // RAG metrics - from RAG service
      totalDocuments: ragStats?.total_documents || 0,
      totalChunks: ragStats?.total_chunks || 0,
      ragStatus: ragStats?.status || "unknown",

      // Processing metrics - from agent service
      tasksProcessed: agentStats?.tasks_processed || 0,
      avgResponseTime: agentStats?.avg_response_time || "N/A",

      // Timestamp
      fetchedAt: new Date().toISOString(),
    };

    return NextResponse.json({ metrics });
  } catch (error) {
    console.error("Error fetching metrics:", error);
    return NextResponse.json(
      { error: "Failed to fetch metrics" },
      { status: 500 }
    );
  }
}

async function fetchAgentStats(): Promise<AgentStats | null> {
  try {
    const response = await fetch(`${AGENT_SERVICE_URL}/api/agents/stats`, {
      headers: { "Content-Type": "application/json" },
      signal: AbortSignal.timeout(5000),
    });

    if (!response.ok) {
      console.warn("Agent service not available");
      return null;
    }

    return response.json();
  } catch (error) {
    console.warn("Failed to fetch agent stats:", error);
    return null;
  }
}

async function fetchRAGStats(): Promise<RAGStats | null> {
  try {
    const response = await fetch(`${RAG_SERVICE_URL}/api/rag/stats`, {
      headers: { "Content-Type": "application/json" },
      signal: AbortSignal.timeout(5000),
    });

    if (!response.ok) {
      console.warn("RAG service not available");
      return null;
    }

    return response.json();
  } catch (error) {
    console.warn("Failed to fetch RAG stats:", error);
    return null;
  }
}
