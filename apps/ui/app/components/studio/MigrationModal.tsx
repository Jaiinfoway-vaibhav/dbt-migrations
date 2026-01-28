"use client";

import { FC, useState } from "react";
import { X, ArrowLeft } from "lucide-react";
import MigrationWizard from "./MigrationWizard";
import MigrationProgress from "./MigrationProgress";
import { startMigration, StartMigrationRequest, MigrationResponse } from "@/lib/api/migration";

interface MigrationModalProps {
  isOpen: boolean;
  onClose: () => void;
  userId?: string;
  sessionId?: string;
}

const MigrationModal: FC<MigrationModalProps> = ({
  isOpen,
  onClose,
  userId,
  sessionId,
}) => {
  const [view, setView] = useState<"wizard" | "progress">("wizard");
  const [migrationId, setMigrationId] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleBack = () => {
    setView("wizard");
    setMigrationId(null);
  };

  return (
    <div className="fixed inset-0 z-[200] flex items-center justify-center bg-black/50 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div className="w-full max-w-4xl bg-white rounded-2xl shadow-2xl flex flex-col max-h-[90vh] overflow-hidden animate-in zoom-in-95 duration-300">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 shrink-0">
          <div className="flex items-center gap-3">
            {view === "progress" && (
              <button
                onClick={handleBack}
                className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors mr-2"
              >
                <ArrowLeft size={20} />
              </button>
            )}
            <div className="p-2 bg-cyan-100 rounded-lg">
              <svg
                className="w-6 h-6 text-cyan-600"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4m0 5c0 2.21-3.582 4-8 4s-8-1.79-8-4"
                />
              </svg>
            </div>
            <div>
              <h2 className="text-2xl font-semibold text-gray-900">Database Migration</h2>
              <p className="text-sm text-gray-500 mt-0.5">
                {view === "wizard" 
                  ? "Migrate your MySQL database to PostgreSQL with AI-powered assistance"
                  : "Migration in progress - view DBT and Airflow pipelines below"}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:bg-gray-100 rounded-full transition-colors"
          >
            <X size={24} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto">
          {view === "wizard" && (
            <div className="p-6">
              <MigrationWizard
                userId={userId}
                sessionId={sessionId}
                onStartMigration={async (request: StartMigrationRequest) => {
                  try {
                    const response: MigrationResponse = await startMigration(request, userId);
                    setMigrationId(response.migration_id);
                    setView("progress"); // Switch to progress view immediately
                  } catch (error) {
                    console.error("Failed to start migration:", error);
                    throw error;
                  }
                }}
                onCancel={onClose}
              />
            </div>
          )}
          {view === "progress" && migrationId && (
            <MigrationProgress
              migrationId={migrationId}
              onCancel={handleBack}
              showPipelines={true}
            />
          )}
        </div>
      </div>
    </div>
  );
};

export default MigrationModal;
