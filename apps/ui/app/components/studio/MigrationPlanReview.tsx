"use client";

import { FC, useState } from "react";
import {
  CheckCircle,
  AlertCircle,
  Loader2,
  FileText,
  Database,
  Settings,
  Play,
  X,
  AlertTriangle,
} from "lucide-react";
import {
  MigrationPlan,
  MigrationStatus,
  approvePlan,
} from "@/lib/api/migration";

interface MigrationPlanReviewProps {
  migrationId: string;
  plan: MigrationPlan;
  onApprove: () => void;
  onReject: () => void;
  onCancel: () => void;
}

const MigrationPlanReview: FC<MigrationPlanReviewProps> = ({
  migrationId,
  plan,
  onApprove,
  onReject,
  onCancel,
}) => {
  const [isApproving, setIsApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleApprove = async () => {
    setIsApproving(true);
    setError(null);
    try {
      await approvePlan(migrationId, true);
      onApprove();
    } catch (err: any) {
      setError(err.message || "Failed to approve plan");
    } finally {
      setIsApproving(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Header */}
      <div className="border-b border-gray-200 px-6 py-4">
        <h2 className="text-xl font-semibold text-gray-900">
          Review Migration Plan
        </h2>
        <p className="text-sm text-gray-500 mt-1">
          Please review the migration plan before proceeding
        </p>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        <div className="max-w-4xl mx-auto space-y-6">
          {/* Warnings */}
          {plan.warnings && plan.warnings.length > 0 && (
            <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
              <div className="flex items-start">
                <AlertTriangle className="w-5 h-5 text-yellow-600 mr-3 mt-0.5" />
                <div className="flex-1">
                  <h3 className="font-semibold text-yellow-900 mb-2">Warnings</h3>
                  <ul className="list-disc list-inside space-y-1 text-sm text-yellow-800">
                    {plan.warnings.map((warning, index) => (
                      <li key={index}>{warning}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {/* Tables */}
          <div className="bg-gray-50 rounded-lg p-4">
            <h3 className="font-semibold text-gray-900 mb-3 flex items-center">
              <Database className="w-5 h-5 mr-2 text-blue-600" />
              Tables to Migrate
            </h3>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="text-sm font-medium text-gray-700 mb-2">
                  Source Tables ({plan.source_tables.length})
                </p>
                <div className="bg-white rounded-md p-3 max-h-48 overflow-y-auto">
                  <ul className="space-y-1">
                    {plan.source_tables.map((table, index) => (
                      <li
                        key={index}
                        className="text-sm text-gray-600 flex items-center"
                      >
                        <CheckCircle className="w-3 h-3 text-green-500 mr-2" />
                        {table}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-700 mb-2">
                  Target Tables ({plan.target_tables.length})
                </p>
                <div className="bg-white rounded-md p-3 max-h-48 overflow-y-auto">
                  <ul className="space-y-1">
                    {plan.target_tables.map((table, index) => (
                      <li
                        key={index}
                        className="text-sm text-gray-600 flex items-center"
                      >
                        <CheckCircle className="w-3 h-3 text-blue-500 mr-2" />
                        {table}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </div>

          {/* Procedures */}
          {plan.procedures_to_migrate && plan.procedures_to_migrate.length > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center">
                <Settings className="w-5 h-5 mr-2 text-purple-600" />
                Stored Procedures ({plan.procedures_to_migrate.length})
              </h3>
              <div className="bg-white rounded-md p-3 max-h-32 overflow-y-auto">
                <ul className="space-y-1">
                  {plan.procedures_to_migrate.map((proc, index) => (
                    <li key={index} className="text-sm text-gray-600">
                      • {proc}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Functions */}
          {plan.functions_to_migrate && plan.functions_to_migrate.length > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center">
                <Settings className="w-5 h-5 mr-2 text-indigo-600" />
                Functions ({plan.functions_to_migrate.length})
              </h3>
              <div className="bg-white rounded-md p-3 max-h-32 overflow-y-auto">
                <ul className="space-y-1">
                  {plan.functions_to_migrate.map((func, index) => (
                    <li key={index} className="text-sm text-gray-600">
                      • {func}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Triggers */}
          {plan.triggers_to_migrate && plan.triggers_to_migrate.length > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center">
                <Settings className="w-5 h-5 mr-2 text-orange-600" />
                Triggers ({plan.triggers_to_migrate.length})
              </h3>
              <div className="bg-white rounded-md p-3 max-h-32 overflow-y-auto">
                <ul className="space-y-1">
                  {plan.triggers_to_migrate.map((trigger, index) => (
                    <li key={index} className="text-sm text-gray-600">
                      • {trigger}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Views */}
          {plan.views_to_migrate && plan.views_to_migrate.length > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center">
                <FileText className="w-5 h-5 mr-2 text-green-600" />
                Views ({plan.views_to_migrate.length})
              </h3>
              <div className="bg-white rounded-md p-3 max-h-32 overflow-y-auto">
                <ul className="space-y-1">
                  {plan.views_to_migrate.map((view, index) => (
                    <li key={index} className="text-sm text-gray-600">
                      • {view}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* dbt Models */}
          {plan.dbt_models && plan.dbt_models.length > 0 && (
            <div className="bg-gray-50 rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center">
                <FileText className="w-5 h-5 mr-2 text-teal-600" />
                dbt Models ({plan.dbt_models.length})
              </h3>
              <div className="bg-white rounded-md p-3 max-h-32 overflow-y-auto">
                <ul className="space-y-1">
                  {plan.dbt_models.map((model, index) => (
                    <li key={index} className="text-sm text-gray-600">
                      • {model}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Estimates */}
          {(plan.estimated_time_minutes || plan.estimated_rows) && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <h3 className="font-semibold text-blue-900 mb-3">Estimates</h3>
              <div className="grid grid-cols-2 gap-4 text-sm">
                {plan.estimated_time_minutes && (
                  <div>
                    <span className="text-blue-700 font-medium">
                      Estimated Time:
                    </span>{" "}
                    <span className="text-blue-900">
                      {plan.estimated_time_minutes} minutes
                    </span>
                  </div>
                )}
                {plan.estimated_rows && (
                  <div>
                    <span className="text-blue-700 font-medium">
                      Estimated Rows:
                    </span>{" "}
                    <span className="text-blue-900">
                      {plan.estimated_rows.toLocaleString()}
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Error Display */}
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <div className="flex items-start">
                <AlertCircle className="w-5 h-5 text-red-600 mr-3 mt-0.5" />
                <div className="flex-1">
                  <h3 className="font-semibold text-red-900 mb-1">Error</h3>
                  <p className="text-sm text-red-700">{error}</p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Footer Actions */}
      <div className="border-t border-gray-200 px-6 py-4 flex justify-between">
        <button
          onClick={onCancel}
          className="px-4 py-2 text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          Cancel
        </button>
        <div className="flex gap-3">
          <button
            onClick={onReject}
            className="px-4 py-2 text-red-700 bg-white border border-red-300 rounded-md hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500"
          >
            Reject Plan
          </button>
          <button
            onClick={handleApprove}
            disabled={isApproving}
            className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-green-500 disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
          >
            {isApproving ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                Approving...
              </>
            ) : (
              <>
                <Play className="w-4 h-4 mr-2" />
                Approve & Start Migration
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default MigrationPlanReview;
