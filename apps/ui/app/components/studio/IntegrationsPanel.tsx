"use client";

import { useState, useEffect, useCallback } from "react";
import { useUser } from "@clerk/nextjs";
import Nango from "@nangohq/frontend";
import {
  Mail,
  Check,
  Loader2,
  ExternalLink,
  Settings,
  Plug,
  RefreshCw,
  X,
} from "lucide-react";
import { FaGoogle, FaGithub } from "react-icons/fa";
import { SiZoho } from "react-icons/si";

interface Integration {
  id: string;
  provider: string;
  displayName: string;
  description: string;
  icon: React.ReactNode;
  color: string;
  connected: boolean;
  email?: string;
  setupDifficulty: "easy" | "medium" | "advanced";
  setupNote?: string;
}

const INTEGRATIONS: Omit<Integration, "connected" | "email">[] = [
  {
    id: "github",
    provider: "github",
    displayName: "GitHub",
    description: "Repositories, Issues, PRs",
    icon: <FaGithub className="w-5 h-5" />,
    color: "bg-gray-800",
    setupDifficulty: "easy",
    setupNote: "Configured",
  },
  {
    id: "google-mail",
    provider: "google-mail",
    displayName: "Gmail",
    description: "Email & Attachments",
    icon: <FaGoogle className="w-5 h-5" />,
    color: "bg-red-500",
    setupDifficulty: "easy",
    setupNote: "Configured",
  },
  {
    id: "zoho-mail",
    provider: "zoho-mail",
    displayName: "Zoho Mail",
    description: "Email & Contacts",
    icon: <SiZoho className="w-5 h-5" />,
    color: "bg-yellow-500",
    setupDifficulty: "easy",
    setupNote: "Configured",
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
  const [nangoStatus, setNangoStatus] = useState<"checking" | "configured" | "not_configured">("checking");
  const [activeTab, setActiveTab] = useState<"connect" | "setup">("connect");

  // Check Nango status and fetch connections
  const checkStatus = useCallback(async () => {
    if (!user) return;

    setLoading(true);
    setError(null);

    try {
      // Check Nango test endpoint
      const testResponse = await fetch("/api/nango/test");
      const testData = await testResponse.json();

      if (!testData.api_reachable) {
        setNangoStatus("not_configured");
        setError("Nango API not reachable. Check your secret key.");
        setLoading(false);
        return;
      }

      setNangoStatus("configured");

      // Fetch user's connections
      const connectionsResponse = await fetch(`/api/nango/connections?userId=${user.id}`);
      const connectionsData = await connectionsResponse.json();
      const userConnections = connectionsData.connections || [];

      // Map integrations with connection status
      setIntegrations(
        INTEGRATIONS.map((integration) => {
          const connection = userConnections.find(
            (c: any) => c.provider === integration.provider
          );
          return {
            ...integration,
            connected: !!connection,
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

  const handleConnect = async (providerId: string) => {
    if (!user) return;

    setConnecting(providerId);
    setError(null);

    try {
      // Get session token from backend
      const sessionResponse = await fetch("/api/nango/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ userId: user.id }),
      });

      if (!sessionResponse.ok) {
        throw new Error("Failed to create session");
      }

      const { token } = await sessionResponse.json();

      if (!token) {
        throw new Error("No session token received");
      }

      // Initialize Nango with session token
      const nango = new Nango({ connectSessionToken: token });

      // Start OAuth flow
      await nango.auth(providerId);

      // Refresh connections after successful auth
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

  const handleDisconnect = async (providerId: string) => {
    if (!user) return;

    try {
      await fetch(`/api/nango/connections/${providerId}?userId=${user.id}`, {
        method: "DELETE",
      });
      await checkStatus();
    } catch (err) {
      console.error("Failed to disconnect:", err);
      setError("Failed to disconnect");
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg mx-4 overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-100 rounded-lg">
              <Plug className="w-5 h-5 text-blue-600" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-gray-900">Integrations</h2>
              <p className="text-sm text-gray-500">Connect your accounts</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-gray-200">
          <button
            onClick={() => setActiveTab("connect")}
            className={`flex-1 py-3 text-sm font-medium transition-colors ${
              activeTab === "connect"
                ? "text-blue-600 border-b-2 border-blue-600"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Connect Accounts
          </button>
          <button
            onClick={() => setActiveTab("setup")}
            className={`flex-1 py-3 text-sm font-medium transition-colors ${
              activeTab === "setup"
                ? "text-blue-600 border-b-2 border-blue-600"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Setup Guide
          </button>
        </div>

        {/* Content */}
        <div className="p-6">
          {activeTab === "setup" ? (
            <div className="space-y-4">
              <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
                <h3 className="font-semibold text-blue-900 mb-2">Quick Setup (5 minutes)</h3>
                <ol className="text-sm text-blue-800 space-y-2 list-decimal list-inside">
                  <li>Go to <a href="https://app.nango.dev" target="_blank" rel="noopener" className="underline font-medium">app.nango.dev</a> and sign in</li>
                  <li>Click <span className="font-semibold">Integrations</span> in the sidebar</li>
                  <li>Click <span className="font-semibold">+ New Integration</span></li>
                  <li>Search for the service (e.g., "GitHub", "Slack")</li>
                  <li>Follow the setup wizard - for "Easy Setup" integrations, you can often use Nango's pre-configured OAuth</li>
                  <li>Come back here and click <span className="font-semibold">Connect</span></li>
                </ol>
              </div>

              <div className="border border-gray-200 rounded-xl p-4">
                <h3 className="font-semibold text-gray-900 mb-2">Integration Setup Notes</h3>
                <div className="space-y-3 text-sm">
                  <div className="flex gap-3">
                    <span className="text-xs text-blue-600 bg-blue-50 px-2 py-0.5 rounded-full h-fit">Easy</span>
                    <div>
                      <p className="font-medium text-gray-800">GitHub, Slack, Notion</p>
                      <p className="text-gray-500">Quick setup with minimal configuration. Some may have Nango-managed OAuth.</p>
                    </div>
                  </div>
                  <div className="flex gap-3">
                    <span className="text-xs text-yellow-600 bg-yellow-50 px-2 py-0.5 rounded-full h-fit">Medium</span>
                    <div>
                      <p className="font-medium text-gray-800">Gmail, Microsoft Teams, Zoho</p>
                      <p className="text-gray-500">Requires setting up OAuth app in the provider's developer console.</p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="bg-gray-50 border border-gray-200 rounded-xl p-4">
                <h3 className="font-semibold text-gray-900 mb-2">Already configured?</h3>
                <p className="text-sm text-gray-600 mb-3">
                  If you've already set up integrations in Nango, go to the "Connect Accounts" tab and click Connect on any integration.
                </p>
                <button
                  onClick={() => setActiveTab("connect")}
                  className="text-sm text-blue-600 hover:text-blue-700 font-medium"
                >
                  Go to Connect Accounts →
                </button>
              </div>
            </div>
          ) : (
            <>
          {/* Status Banner */}
          {nangoStatus === "not_configured" && (
            <div className="mb-4 p-4 bg-yellow-50 border border-yellow-200 rounded-xl">
              <div className="flex items-start gap-3">
                <Settings className="w-5 h-5 text-yellow-600 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-yellow-800">Setup Required</p>
                  <p className="text-sm text-yellow-700 mt-1">
                    Configure integrations in{" "}
                    <a
                      href="https://app.nango.dev/integrations"
                      target="_blank"
                      rel="noopener"
                      className="underline hover:text-yellow-900"
                    >
                      Nango Dashboard
                    </a>
                  </p>
                </div>
              </div>
            </div>
          )}

          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg">
              <p className="text-sm text-red-700">{error}</p>
            </div>
          )}

          {/* Loading State */}
          {loading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="w-8 h-8 text-gray-400 animate-spin" />
            </div>
          ) : (
            /* Integrations List */
            <div className="space-y-3 max-h-[400px] overflow-y-auto pr-1">
              {integrations.map((integration) => (
                <div
                  key={integration.id}
                  className={`flex items-center justify-between p-4 rounded-xl border transition-all ${
                    integration.connected
                      ? "border-green-200 bg-green-50/50"
                      : "border-gray-200 hover:border-gray-300"
                  }`}
                >
                  <div className="flex items-center gap-4">
                    <div className={`${integration.color} p-2.5 rounded-lg text-white`}>
                      {integration.icon}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-gray-900">
                          {integration.displayName}
                        </span>
                        {integration.connected && (
                          <span className="flex items-center gap-1 text-xs text-green-600 bg-green-100 px-2 py-0.5 rounded-full">
                            <Check className="w-3 h-3" />
                            Connected
                          </span>
                        )}
                        {!integration.connected && integration.setupDifficulty === "easy" && (
                          <span className="text-xs text-blue-600 bg-blue-50 px-2 py-0.5 rounded-full">
                            Easy Setup
                          </span>
                        )}
                      </div>
                      <p className="text-sm text-gray-500">{integration.description}</p>
                      {integration.email && (
                        <p className="text-xs text-gray-400 mt-0.5">{integration.email}</p>
                      )}
                      {!integration.connected && integration.setupNote && (
                        <p className="text-xs text-gray-400 mt-0.5">{integration.setupNote}</p>
                      )}
                    </div>
                  </div>

                  <div>
                    {integration.connected ? (
                      <button
                        onClick={() => handleDisconnect(integration.id)}
                        className="px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                      >
                        Disconnect
                      </button>
                    ) : (
                      <button
                        onClick={() => handleConnect(integration.id)}
                        disabled={connecting === integration.id || nangoStatus === "not_configured"}
                        className="flex items-center gap-2 px-4 py-2 bg-blue-500 text-white text-sm font-medium rounded-lg hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                      >
                        {connecting === integration.id ? (
                          <>
                            <Loader2 className="w-4 h-4 animate-spin" />
                            Connecting...
                          </>
                        ) : (
                          "Connect"
                        )}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Help Text */}
          <div className="mt-6 pt-4 border-t border-gray-100">
            <div className="flex items-start gap-3 text-sm text-gray-500">
              <Mail className="w-4 h-4 mt-0.5 flex-shrink-0" />
              <p>
                Connect your accounts to ask questions about your emails, calendar, and files directly in the chat.
              </p>
            </div>
          </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 bg-gray-50 border-t border-gray-100 flex justify-between items-center">
          <button
            onClick={checkStatus}
            disabled={loading}
            className="flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <a
            href="https://app.nango.dev"
            target="_blank"
            rel="noopener"
            className="flex items-center gap-1 text-sm text-blue-600 hover:text-blue-700"
          >
            Nango Dashboard
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>
      </div>
    </div>
  );
}
