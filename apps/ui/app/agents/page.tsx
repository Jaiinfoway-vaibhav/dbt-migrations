"use client";

import { useState, useEffect } from "react";
import { useUser } from "@clerk/nextjs";
import { PageLayout } from "../components/PageLayout";
import {
  Bot,
  Activity,
  Clock,
  CheckCircle2,
  Plus,
  Settings,
  MoreVertical,
  Sparkles,
  Play,
} from "lucide-react";
import { AGENT_FACTORY_URL } from "@/lib/config/api-urls";
import { useRouter } from "next/navigation";

interface CustomAgent {
  agent_id: string;
  agent_name: string;
  description: string;
  system_prompt: string;
  tools: string[];
  created_at: string;
  updated_at: string;
}

export default function AgentsPage() {
  const { user, isSignedIn, isLoaded } = useUser();
  const router = useRouter();
  const [agents, setAgents] = useState<CustomAgent[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Fetch custom agents from Agent Factory
  useEffect(() => {
    const fetchAgents = async () => {
      if (!user?.id) return;

      try {
        const response = await fetch(`${AGENT_FACTORY_URL}/api/agents?user_id=${user.id}`);
        if (response.ok) {
          const data = await response.json();
          setAgents(data.agents || []);
        }
      } catch (error) {
        console.error("Failed to fetch agents:", error);
      } finally {
        setIsLoading(false);
      }
    };

    if (isSignedIn && user?.id) {
      fetchAgents();
      // Refresh every 30 seconds
      const interval = setInterval(fetchAgents, 30000);
      return () => clearInterval(interval);
    }
  }, [isSignedIn, user?.id]);

  if (!isLoaded || !isSignedIn) {
    return null;
  }

  return (
    <PageLayout
      title="Custom Agents"
      description="Your AI agents built in Studio"
      actions={
        <button
          onClick={() => router.push("/studio")}
          className="px-4 py-2 rounded-2xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-medium flex items-center gap-2 hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20"
        >
          <Plus className="w-4 h-4" />
          Create Agent in Studio
        </button>
      }
    >
      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <StatCard
          label="Total Agents"
          value={agents.length.toString()}
          icon={<Bot className="w-5 h-5" />}
        />
        <StatCard
          label="Active"
          value={agents.length.toString()}
          icon={<Activity className="w-5 h-5" />}
          color="text-green-600"
        />
        <StatCard
          label="Avg Tools"
          value={agents.length > 0 ? Math.round(agents.reduce((sum, a) => sum + a.tools.length, 0) / agents.length).toString() : "0"}
          icon={<Sparkles className="w-5 h-5" />}
        />
        <StatCard
          label="Created Today"
          value={agents.filter(a => {
            const today = new Date().toDateString();
            const agentDate = new Date(a.created_at).toDateString();
            return today === agentDate;
          }).length.toString()}
          icon={<Clock className="w-5 h-5" />}
        />
      </div>

      {/* Empty State */}
      {!isLoading && agents.length === 0 && (
        <div className="bg-white/60 backdrop-blur-xl rounded-2xl border border-gray-200/50 p-12 text-center">
          <div className="w-16 h-16 bg-indigo-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
            <Bot className="w-8 h-8 text-indigo-600" />
          </div>
          <h3 className="text-xl font-semibold text-gray-900 mb-2">No agents yet</h3>
          <p className="text-gray-500 mb-6 max-w-md mx-auto">
            Create custom AI agents in Studio with specific tools and capabilities tailored to your needs.
          </p>
          <button
            onClick={() => router.push("/studio")}
            className="px-6 py-3 rounded-2xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-medium hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20"
          >
            Go to Studio
          </button>
        </div>
      )}

      {/* Agent Grid */}
      {agents.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {agents.map((agent) => (
            <AgentCard key={agent.agent_id} agent={agent} />
          ))}
        </div>
      )}

      {/* Loading State */}
      {isLoading && (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600"></div>
        </div>
      )}
    </PageLayout>
  );
}

function StatCard({
  label,
  value,
  icon,
  color = "text-gray-900",
}: {
  label: string;
  value: string;
  icon: React.ReactNode;
  color?: string;
}) {
  return (
    <div className="bg-white/60 backdrop-blur-xl rounded-2xl border border-gray-200/50 p-4">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 bg-gray-100 rounded-xl flex items-center justify-center text-gray-600">
          {icon}
        </div>
        <div>
          <div className={`text-2xl font-bold ${color}`}>{value}</div>
          <div className="text-sm text-gray-500">{label}</div>
        </div>
      </div>
    </div>
  );
}

function AgentCard({ agent }: { agent: CustomAgent }) {
  const router = useRouter();

  return (
    <div className="bg-white/60 backdrop-blur-xl rounded-2xl border border-gray-200/50 p-5 hover:shadow-lg transition-all">
      <div className="flex items-start justify-between mb-4">
        <div className="w-12 h-12 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-xl flex items-center justify-center text-white shadow-lg">
          <Bot className="w-6 h-6" />
        </div>
        <div className="flex items-center gap-2">
          <span className="px-2 py-1 rounded-lg text-xs font-medium bg-green-100 text-green-700">
            Active
          </span>
          <button className="p-1 hover:bg-gray-100 rounded-lg transition-colors">
            <MoreVertical className="w-4 h-4 text-gray-400" />
          </button>
        </div>
      </div>

      <h3 className="font-semibold text-gray-900 mb-1">{agent.agent_name}</h3>
      <p className="text-sm text-gray-500 mb-4 line-clamp-2">{agent.description || "No description"}</p>

      <div className="mb-4">
        <div className="text-xs text-gray-500 mb-2">Tools ({agent.tools.length})</div>
        <div className="flex flex-wrap gap-1">
          {agent.tools.slice(0, 3).map((tool, idx) => (
            <span key={idx} className="px-2 py-1 bg-indigo-50 text-indigo-700 rounded-lg text-xs">
              {tool}
            </span>
          ))}
          {agent.tools.length > 3 && (
            <span className="px-2 py-1 bg-gray-100 text-gray-600 rounded-lg text-xs">
              +{agent.tools.length - 3}
            </span>
          )}
        </div>
      </div>

      <div className="flex gap-2">
        <button
          onClick={() => router.push("/studio")}
          className="flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-sm font-medium bg-indigo-100 text-indigo-700 hover:bg-indigo-200 transition-all"
        >
          <Play className="w-4 h-4" />
          Use in Studio
        </button>
        <button className="p-2 bg-gray-100 text-gray-600 rounded-xl hover:bg-gray-200 transition-colors">
          <Settings className="w-4 h-4" />
        </button>
      </div>

      <div className="mt-3 pt-3 border-t border-gray-200 text-xs text-gray-500">
        Created {new Date(agent.created_at).toLocaleDateString()}
      </div>
    </div>
  );
}
