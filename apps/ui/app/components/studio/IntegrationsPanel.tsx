"use client";

import { useState, useEffect, useCallback } from "react";
import { useUser } from "@clerk/nextjs";
import Nango from "@nangohq/frontend";
import {
  Check,
  Loader2,
  ExternalLink,
  Plug,
  RefreshCw,
  X,
  Database,
  MessageSquare,
  Code,
  FolderOpen,
  Brain,
  Briefcase,
  Search,
  Info,
  Zap,
  Shield,
  ChevronRight,
  LayoutGrid,
} from "lucide-react";
import { FaGoogle, FaGithub, FaMicrosoft, FaJira, FaDatabase } from "react-icons/fa";
import {
  SiZoho,
  SiSlack,
  SiNotion,
  SiZoom,
  SiClickup,
  SiGoogledrive,
  SiHuggingface,
  SiKaggle,
  SiNeo4J,
  SiPostgresql,
} from "react-icons/si";
import { VscAzureDevops } from "react-icons/vsc";

// Category definitions
type CategoryId = "all" | "communication" | "productivity" | "code" | "database" | "ml" | "storage";

interface Category {
  id: CategoryId;
  label: string;
  icon: React.ReactNode;
  description: string;
}

const CATEGORIES: Category[] = [
  { id: "all", label: "All", icon: <LayoutGrid className="w-5 h-5" />, description: "All tools and providers" },
  { id: "communication", label: "Communication", icon: <MessageSquare className="w-5 h-5" />, description: "Email, chat & meetings" },
  { id: "productivity", label: "Productivity", icon: <Briefcase className="w-5 h-5" />, description: "Project & task management" },
  { id: "code", label: "Development", icon: <Code className="w-5 h-5" />, description: "Git repositories & CI/CD" },
  { id: "database", label: "Databases", icon: <Database className="w-5 h-5" />, description: "Database connections & data" },
  { id: "ml", label: "AI & ML", icon: <Brain className="w-5 h-5" />, description: "Models, datasets & inference" },
  { id: "storage", label: "Storage", icon: <FolderOpen className="w-5 h-5" />, description: "Files & document storage" },
];

interface Integration {
  id: string;
  provider: string;
  displayName: string;
  description: string;
  icon: React.ReactNode;
  color: string;
  connected: boolean;
  connectionId?: string; // Nango connection ID for disconnect
  email?: string;
  configured: boolean;
  category: Exclude<CategoryId, "all">;
  authType: "oauth" | "apikey" | "connection-string";
  envVars?: string[];
}

// All integrations organized by type
const ALL_INTEGRATIONS: Omit<Integration, "connected" | "email">[] = [
  // ============ COMMUNICATION ============
  {
    id: "google-mail",
    provider: "google-mail",
    displayName: "Gmail",
    description: "Query emails, threads & attachments",
    icon: <FaGoogle className="w-5 h-5" />,
    color: "bg-red-500",
    configured: true,
    category: "communication",
    authType: "oauth",
  },
  {
    id: "slack",
    provider: "slack",
    displayName: "Slack",
    description: "Access workspace messages, channels & files",
    icon: <SiSlack className="w-5 h-5" />,
    color: "bg-[#4A154B]",
    configured: true, // Configured in Nango
    category: "communication",
    authType: "oauth",
  },
  {
    id: "zoho-mail",
    provider: "zoho-mail",
    displayName: "Zoho Mail",
    description: "Email & contact management",
    icon: <SiZoho className="w-5 h-5" />,
    color: "bg-yellow-500",
    configured: true,
    category: "communication",
    authType: "oauth",
  },
  {
    id: "microsoft-teams",
    provider: "microsoft-teams",
    displayName: "Microsoft Teams",
    description: "Chats, channels & meeting data",
    icon: <FaMicrosoft className="w-5 h-5" />,
    color: "bg-[#6264A7]",
    configured: true, // Configured in Nango
    category: "communication",
    authType: "oauth",
  },
  {
    id: "zoom",
    provider: "zoom",
    displayName: "Zoom",
    description: "Meeting recordings & transcripts",
    icon: <SiZoom className="w-5 h-5" />,
    color: "bg-[#2D8CFF]",
    configured: true, // Configured in Nango
    category: "communication",
    authType: "oauth",
  },
  {
    id: "zoho-cliq",
    provider: "zoho-cliq",
    displayName: "Zoho Cliq",
    description: "Team messaging platform",
    icon: <SiZoho className="w-5 h-5" />,
    color: "bg-green-500",
    configured: false,
    category: "communication",
    authType: "oauth",
  },

  // ============ PRODUCTIVITY ============
  {
    id: "jira",
    provider: "jira",
    displayName: "Jira",
    description: "Issues, projects & sprint data",
    icon: <FaJira className="w-5 h-5" />,
    color: "bg-[#0052CC]",
    configured: false,
    category: "productivity",
    authType: "oauth",
  },
  {
    id: "notion",
    provider: "notion",
    displayName: "Notion",
    description: "Pages, databases & documents",
    icon: <SiNotion className="w-5 h-5" />,
    color: "bg-gray-900",
    configured: false,
    category: "productivity",
    authType: "oauth",
  },
  {
    id: "clickup",
    provider: "clickup",
    displayName: "ClickUp",
    description: "Tasks, projects & workspace management",
    icon: <SiClickup className="w-5 h-5" />,
    color: "bg-[#7B68EE]",
    configured: true, // Configured in Nango
    category: "productivity",
    authType: "oauth",
  },

  // ============ CODE & DEVOPS ============
  {
    id: "github",
    provider: "github",
    displayName: "GitHub",
    description: "Repos, issues & pull requests",
    icon: <FaGithub className="w-5 h-5" />,
    color: "bg-gray-900",
    configured: true,
    category: "code",
    authType: "oauth",
  },
  {
    id: "azure-devops",
    provider: "azure-devops",
    displayName: "Azure DevOps",
    description: "Repos, pipelines & boards",
    icon: <VscAzureDevops className="w-5 h-5" />,
    color: "bg-[#0078D7]",
    configured: false,
    category: "code",
    authType: "apikey",
    envVars: ["AZURE_DEVOPS_ORG", "AZURE_DEVOPS_PAT"],
  },

  // ============ DATABASE ============
  {
    id: "postgresql",
    provider: "postgresql",
    displayName: "PostgreSQL",
    description: "Query relational database",
    icon: <SiPostgresql className="w-5 h-5" />,
    color: "bg-[#336791]",
    configured: true,
    category: "database",
    authType: "connection-string",
    envVars: ["DATABASE_URL"],
  },
  {
    id: "pgvector",
    provider: "pgvector",
    displayName: "pgvector",
    description: "Vector similarity search",
    icon: <FaDatabase className="w-5 h-5" />,
    color: "bg-indigo-600",
    configured: true,
    category: "database",
    authType: "connection-string",
    envVars: ["DATABASE_URL"],
  },
  {
    id: "neo4j",
    provider: "neo4j",
    displayName: "Neo4j",
    description: "Graph database queries",
    icon: <SiNeo4J className="w-5 h-5" />,
    color: "bg-[#008CC1]",
    configured: true,
    category: "database",
    authType: "connection-string",
    envVars: ["NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD"],
  },
  {
    id: "chromadb",
    provider: "chromadb",
    displayName: "ChromaDB",
    description: "Vector embeddings store",
    icon: <Database className="w-5 h-5" />,
    color: "bg-orange-500",
    configured: false,
    category: "database",
    authType: "connection-string",
    envVars: ["CHROMA_HOST", "CHROMA_PORT"],
  },

  // ============ ML & DATA ============
  {
    id: "huggingface",
    provider: "huggingface",
    displayName: "Hugging Face",
    description: "Models, datasets & inference",
    icon: <SiHuggingface className="w-5 h-5" />,
    color: "bg-[#FF9D00]",
    configured: false,
    category: "ml",
    authType: "apikey",
    envVars: ["HUGGINGFACE_TOKEN"],
  },
  {
    id: "kaggle",
    provider: "kaggle",
    displayName: "Kaggle",
    description: "Datasets & competitions",
    icon: <SiKaggle className="w-5 h-5" />,
    color: "bg-[#20BEFF]",
    configured: false,
    category: "ml",
    authType: "apikey",
    envVars: ["KAGGLE_USERNAME", "KAGGLE_KEY"],
  },

  // ============ STORAGE ============
  {
    id: "google-drive",
    provider: "google-drive",
    displayName: "Google Drive",
    description: "Files, folders & documents",
    icon: <SiGoogledrive className="w-5 h-5" />,
    color: "bg-[#4285F4]",
    configured: true, // Configured in Nango
    category: "storage",
    authType: "oauth",
  },
  {
    id: "local-filesystem",
    provider: "local-filesystem",
    displayName: "Local Files",
    description: "Access local directory",
    icon: <FolderOpen className="w-5 h-5" />,
    color: "bg-gray-600",
    configured: true,
    category: "storage",
    authType: "connection-string",
    envVars: ["FS_BASE_PATH"],
  },
];

interface IntegrationsPanelProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function IntegrationsPanel({ isOpen, onClose }: IntegrationsPanelProps) {
  const { user, isLoaded } = useUser();
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [connecting, setConnecting] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [_nangoStatus, setNangoStatus] = useState<"checking" | "configured" | "not_configured">("checking");
  const [activeCategory, setActiveCategory] = useState<CategoryId>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const checkStatus = useCallback(async () => {
    if (!user) return;

    setLoading(true);
    setError(null);

    try {
      const testResponse = await fetch("/api/nango/test");
      const testData = await testResponse.json();

      if (!testData.api_reachable) {
        setNangoStatus("not_configured");
      } else {
        setNangoStatus("configured");
      }

      const connectionsResponse = await fetch(`/api/nango/connections?userId=${user.id}`);
      const connectionsData = await connectionsResponse.json();
      const userConnections = connectionsData.connections || [];

      setIntegrations(
        ALL_INTEGRATIONS.map((integration) => {
          const connection = userConnections.find(
            (c: any) => c.provider === integration.provider || c.provider_config_key === integration.provider
          );
          return {
            ...integration,
            connected: !!connection,
            connectionId: connection?.connectionId, // Store the actual Nango connection ID
            email: connection?.email,
          };
        })
      );
    } catch (err) {
      console.error("Failed to check status:", err);
      setError("Failed to load integrations");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (isLoaded && user && isOpen) {
      checkStatus();
    }
  }, [isLoaded, user, isOpen, checkStatus]);

  const handleConnect = async (integration: Integration) => {
    if (!user) return;

    if (integration.authType === "apikey" || integration.authType === "connection-string") {
      setError(`Configure ${integration.displayName} in .env: ${integration.envVars?.join(", ")}`);
      return;
    }

    if (!integration.configured) {
      setError(`Add ${integration.displayName} to Nango Dashboard first`);
      return;
    }

    setConnecting(integration.id);
    setError(null);

    try {
      const sessionResponse = await fetch("/api/nango/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ 
          userId: user.id,
          provider: integration.provider 
        }),
      });

      const sessionData = await sessionResponse.json();
      
      // Check if connection already exists
      if (sessionData.existing_connection) {
        // Connection already exists, just refresh the status
        console.log("Connection already exists for", integration.provider);
        await checkStatus();
        return;
      }
      
      if (!sessionResponse.ok) {
        // Handle resource_capped error
        if (sessionData.code === "resource_capped") {
          // Check if connection exists for this provider
          const connectionsResponse = await fetch(`/api/nango/connections?userId=${user.id}`);
          if (connectionsResponse.ok) {
            const connectionsData = await connectionsResponse.json();
            const existingConnection = connectionsData.connections?.find(
              (c: any) => c.provider === integration.provider
            );
            
            if (existingConnection) {
              // Connection exists, just refresh
              console.log("Reusing existing connection");
              await checkStatus();
              return;
            }
          }
          throw new Error(sessionData.message || "Connection limit reached. Please disconnect an existing connection first.");
        }
        throw new Error(sessionData.error || "Failed to create session");
      }

      const { token } = sessionData;
      if (!token) throw new Error("No session token received");

      const nango = new Nango({ connectSessionToken: token });
      await nango.auth(integration.provider);
      await checkStatus();
    } catch (err: any) {
      console.error("OAuth error:", err);
      if (err.message !== "User cancelled") {
        setError(err.message || "Failed to connect");
      }
    } finally {
      setConnecting(null);
    }
  };

  const handleDisconnect = async (integration: Integration) => {
    if (!user || !integration.connectionId) {
      setError("Cannot disconnect: missing connection ID");
      return;
    }

    try {
      const response = await fetch(
        `/api/nango/connections/${integration.provider}?connectionId=${encodeURIComponent(integration.connectionId)}`,
        { method: "DELETE" }
      );

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.error || "Failed to disconnect");
      }

      await checkStatus();
    } catch (err: any) {
      console.error("Failed to disconnect:", err);
      setError(err.message || "Failed to disconnect");
    }
  };

  const filteredIntegrations = integrations.filter((i) => {
    const matchesCategory = activeCategory === "all" || i.category === activeCategory;
    const matchesSearch = searchQuery === "" ||
      i.displayName.toLowerCase().includes(searchQuery.toLowerCase()) ||
      i.description.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesCategory && matchesSearch;
  });

  const categoryCount = (cat: CategoryId) =>
    cat === "all" ? integrations.length : integrations.filter(i => i.category === cat).length;

  const currentCategory = CATEGORIES.find(c => c.id === activeCategory);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-5xl overflow-hidden max-h-[85vh] flex">
        {/* Left Sidebar - Categories */}
        <div className="w-64 bg-gray-50 border-r border-gray-200 flex flex-col flex-shrink-0">
          {/* Sidebar Header */}
          <div className="p-4 border-b border-gray-200">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-blue-100 rounded-xl">
                <Plug className="w-5 h-5 text-blue-600" />
              </div>
              <div>
                <h2 className="font-semibold text-gray-900">Integrations</h2>
                <p className="text-xs text-gray-500">Connect your tools</p>
              </div>
            </div>
          </div>

          {/* Category Label */}
          <div className="px-4 pt-4 pb-2">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">
              Categories
            </span>
          </div>

          {/* Category List */}
          <nav className="flex-1 px-2 pb-4 overflow-y-auto">
            {CATEGORIES.map((category) => (
              <button
                key={category.id}
                onClick={() => setActiveCategory(category.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition-all mb-1 ${
                  activeCategory === category.id
                    ? "bg-white shadow-sm border border-gray-200 text-gray-900"
                    : "text-gray-600 hover:bg-white hover:text-gray-900"
                }`}
              >
                <div className={`p-2 rounded-lg ${
                  activeCategory === category.id
                    ? "bg-blue-100 text-blue-600"
                    : "bg-gray-100 text-gray-500"
                }`}>
                  {category.icon}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="font-medium text-sm">{category.label}</div>
                  <div className="text-xs text-gray-400 truncate">{category.description}</div>
                </div>
                {categoryCount(category.id) > 0 && (
                  <span className="text-xs text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full">
                    {categoryCount(category.id)}
                  </span>
                )}
              </button>
            ))}
          </nav>

          {/* Sidebar Footer */}
          <div className="p-3 border-t border-gray-200">
            <a
              href="https://app.nango.dev"
              target="_blank"
              rel="noopener"
              className="flex items-center justify-center gap-2 w-full py-2 text-sm text-gray-600 hover:text-gray-900 hover:bg-white rounded-lg transition-colors"
            >
              Nango Dashboard
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>

        {/* Right Content Area */}
        <div className="flex-1 flex flex-col min-w-0">
          {/* Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
            <div>
              <h3 className="text-lg font-semibold text-gray-900">
                {currentCategory?.label === "All" ? "All Integrations" : currentCategory?.label}
              </h3>
              <p className="text-sm text-gray-500">{currentCategory?.description}</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={checkStatus}
                disabled={loading}
                className="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
                title="Refresh"
              >
                <RefreshCw className={`w-5 h-5 ${loading ? "animate-spin" : ""}`} />
              </button>
              <button
                onClick={onClose}
                className="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Search Bar */}
          <div className="px-6 py-3 border-b border-gray-100">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
              <input
                type="text"
                placeholder={`Search ${currentCategory?.label === "All" ? "all integrations" : `in ${currentCategory?.label}`}...`}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
            </div>
          </div>

          {/* Error Banner */}
          {error && (
            <div className="mx-6 mt-4 p-3 bg-red-50 border border-red-100 rounded-xl flex items-center gap-3">
              <Info className="w-4 h-4 text-red-500 flex-shrink-0" />
              <p className="text-sm text-red-700 flex-1">{error}</p>
              <button onClick={() => setError(null)} className="text-red-400 hover:text-red-600">
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* Integration Grid */}
          <div className="flex-1 overflow-y-auto p-6">
            {loading ? (
              <div className="flex flex-col items-center justify-center py-16">
                <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
                <p className="mt-3 text-sm text-gray-500">Loading integrations...</p>
              </div>
            ) : filteredIntegrations.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-gray-400">
                <Search className="w-10 h-10 mb-3" />
                <p className="font-medium text-gray-600">No integrations found</p>
                <p className="text-sm">Try a different search term</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                {filteredIntegrations.map((integration) => (
                  <div
                    key={integration.id}
                    className={`flex items-center gap-4 p-4 rounded-xl border transition-all hover:shadow-md ${
                      integration.connected
                        ? "bg-green-50/50 border-green-200"
                        : "bg-white border-gray-200 hover:border-gray-300"
                    }`}
                  >
                    {/* Icon */}
                    <div className={`${integration.color} p-3 rounded-xl text-white flex-shrink-0`}>
                      {integration.icon}
                    </div>

                    {/* Info */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <h4 className="font-medium text-gray-900">{integration.displayName}</h4>
                        {integration.connected && (
                          <span className="flex items-center gap-1 text-xs text-green-600 bg-green-100 px-2 py-0.5 rounded-full">
                            <Check className="w-3 h-3" />
                            Connected
                          </span>
                        )}
                      </div>
                      <p className="text-sm text-gray-500 truncate">{integration.description}</p>
                    </div>

                    {/* Action */}
                    <div className="flex-shrink-0">
                      {integration.connected && integration.authType === "oauth" ? (
                        <button
                          onClick={() => handleDisconnect(integration)}
                          className="px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                        >
                          Disconnect
                        </button>
                      ) : integration.authType === "oauth" && integration.configured ? (
                        <button
                          onClick={() => handleConnect(integration)}
                          disabled={connecting === integration.id}
                          className="flex items-center gap-1.5 px-4 py-2 bg-blue-500 text-white text-sm font-medium rounded-lg hover:bg-blue-600 disabled:opacity-50 transition-colors"
                        >
                          {connecting === integration.id ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                          ) : (
                            <Zap className="w-4 h-4" />
                          )}
                          Connect
                        </button>
                      ) : integration.authType === "oauth" ? (
                        <a
                          href="https://app.nango.dev/integrations"
                          target="_blank"
                          rel="noopener"
                          className="flex items-center gap-1 px-3 py-1.5 text-sm text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
                        >
                          Setup
                          <ChevronRight className="w-4 h-4" />
                        </a>
                      ) : integration.configured ? (
                        <span className="flex items-center gap-1 px-3 py-1.5 text-sm text-green-600">
                          <Shield className="w-4 h-4" />
                          Ready
                        </span>
                      ) : (
                        <span className="px-3 py-1.5 text-sm text-gray-400">
                          .env
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
