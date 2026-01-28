"use client";

import { FC, useState, useEffect, useCallback } from "react";
import { X, ArrowLeft } from "lucide-react";
import MigrationWizard from "./MigrationWizard";
import MigrationProgress from "./MigrationProgress";
import MigrationPlanReview from "./MigrationPlanReview";
import {
  startMigration,
  MigrationStatus,
  StartMigrationRequest,
  MigrationResponse,
  getMigrationStatus,
  MigrationStatusResponse,
} from "@/lib/api/migration";
import { useWebSocketContext } from "@/lib/websocket/WebSocketContext";
import { useUser } from "@clerk/nextjs";

interface MigrationPanelProps {
  onClose: () => void;
  initialMigrationId?: string;
}

type PanelView = "wizard" | "plan_review" | "progress";

const MigrationPanel: FC<MigrationPanelProps> = ({
  onClose,
  initialMigrationId,
}) => {
  const [view, setView] = useState<PanelView>(
    initialMigrationId ? "progress" : "wizard"
  );
  const [migrationId, setMigrationId] = useState<string | null>(
    initialMigrationId || null
  );
  const [migrationStatus, setMigrationStatus] =
    useState<MigrationStatusResponse | null>(null);
  const { user } = useUser();
  const userId = user?.id;
  const wsContext = useWebSocketContext();
  const sessionId = wsContext?.sessionId || undefined;

  // Poll for migration status to detect plan generation
  useEffect(() => {
    if (!migrationId) return;

    const checkStatus = async () => {
      try {
        const status = await getMigrationStatus(migrationId);
        setMigrationStatus(status);

        // If plan is generated, show plan review
        if (status.status === MigrationStatus.PLAN_GENERATED && view === "wizard") {
          setView("plan_review");
        }
        // If plan is approved or migration started, show progress
        else if (
          (status.status === MigrationStatus.PLAN_APPROVED ||
            status.status === MigrationStatus.IN_PROGRESS) &&
          view === "plan_review"
        ) {
          setView("progress");
        }
        // If migration is in progress and we're still in wizard, go to progress
        else if (
          status.status === MigrationStatus.IN_PROGRESS &&
          view === "wizard"
        ) {
          setView("progress");
        }
        // If migration completed/failed and we're still in wizard, go to progress
        else if (
          (status.status === MigrationStatus.COMPLETED ||
            status.status === MigrationStatus.FAILED) &&
          (view === "wizard" || view === "plan_review")
        ) {
          setView("progress");
        }
      } catch (error) {
        console.error("Failed to fetch migration status:", error);
      }
    };

    // Initial check
    checkStatus();

    // Poll every 2 seconds if we're waiting for plan
    const interval = setInterval(checkStatus, 2000);

    return () => clearInterval(interval);
  }, [migrationId, view]);

  // Listen for WebSocket migration progress updates
  useEffect(() => {
    if (!migrationId) return;

    const handleWebSocketMessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);
        if (
          data.type === "migration_progress" &&
          data.migration_id === migrationId
        ) {
          // WebSocket updates are handled by MigrationProgress component
          // This is just for logging/debugging
          console.log("Migration progress update:", data);
        }
      } catch (error) {
        // Not a JSON message or not a migration update
      }
    };

    // Note: WebSocket connection is managed by WebSocketContext
    // We rely on the context to handle messages
    // MigrationProgress component will poll for updates

    return () => {
      // Cleanup if needed
    };
  }, [migrationId]);

  const handleStartMigration = useCallback(
    async (request: StartMigrationRequest) => {
      try {
        const response: MigrationResponse = await startMigration(
          request,
          userId
        );
        setMigrationId(response.migration_id);
        // Immediately switch to progress view to show the migration
        setView("progress");
      } catch (error: any) {
        console.error("Failed to start migration:", error);
        alert(
          `Failed to start migration: ${error.message || "Unknown error"}`
        );
        throw error;
      }
    },
    [userId]
  );

  const handlePlanApproved = () => {
    // Plan approved, switch to progress view
    setView("progress");
  };

  const handlePlanRejected = () => {
    // Plan rejected, go back to wizard
    setView("wizard");
    setMigrationId(null);
    setMigrationStatus(null);
  };

  const handleCancel = () => {
    if (view === "progress" && migrationId) {
      // Optionally cancel the migration
      // For now, just go back to wizard
      setView("wizard");
      setMigrationId(null);
    } else {
      onClose();
    }
  };

  const handleProgressComplete = () => {
    // Migration completed, could show success message or close
    // For now, keep showing progress
  };

  return (
    <div className="fixed inset-0 z-50 bg-black bg-opacity-50 flex items-center justify-center">
      <div className="bg-white rounded-lg shadow-xl w-full h-full max-w-6xl max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="border-b border-gray-200 px-6 py-4 flex items-center justify-between">
          <div className="flex items-center">
            {(view === "progress" || view === "plan_review") && (
              <button
                onClick={() => {
                  if (view === "plan_review") {
                    handlePlanRejected();
                  } else {
                    setView("wizard");
                    setMigrationId(null);
                    setMigrationStatus(null);
                  }
                }}
                className="mr-3 p-1 hover:bg-gray-100 rounded"
              >
                <ArrowLeft className="w-5 h-5 text-gray-600" />
              </button>
            )}
            <h1 className="text-xl font-semibold text-gray-900">
              Database Migration
            </h1>
          </div>
          <button
            onClick={onClose}
            className="p-1 hover:bg-gray-100 rounded"
          >
            <X className="w-5 h-5 text-gray-600" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-hidden">
          {view === "wizard" && (
            <MigrationWizard
              onStartMigration={handleStartMigration}
              onCancel={handleCancel}
              userId={userId}
              sessionId={sessionId || undefined}
            />
          )}
          {view === "plan_review" &&
            migrationId &&
            migrationStatus?.plan && (
              <MigrationPlanReview
                migrationId={migrationId}
                plan={migrationStatus.plan}
                onApprove={handlePlanApproved}
                onReject={handlePlanRejected}
                onCancel={handleCancel}
              />
            )}
          {view === "progress" && migrationId && (
            <MigrationProgress
              migrationId={migrationId}
              onCancel={handleCancel}
              onComplete={handleProgressComplete}
            />
          )}
        </div>
      </div>
    </div>
  );
};

export default MigrationPanel;
