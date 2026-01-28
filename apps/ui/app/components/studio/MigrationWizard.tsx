"use client";

import { FC, useState } from "react";
import {
  Database,
  CheckCircle,
  AlertCircle,
  Loader2,
  ChevronRight,
  ChevronLeft,
  Settings,
  FileText,
  Play,
  TestTube,
} from "lucide-react";
import {
  DatabaseConnection,
  StartMigrationRequest,
  MigrationPlan,
  testConnection,
} from "@/lib/api/migration";

interface MigrationWizardProps {
  onStartMigration: (request: StartMigrationRequest) => Promise<void>;
  onCancel: () => void;
  userId?: string;
  sessionId?: string;
}

type WizardStep = "source" | "target" | "options" | "review";

const MigrationWizard: FC<MigrationWizardProps> = ({
  onStartMigration,
  onCancel,
  userId,
  sessionId,
}) => {
  const [currentStep, setCurrentStep] = useState<WizardStep>("source");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [connectionErrors, setConnectionErrors] = useState<{
    source?: string;
    target?: string;
  }>({});
  const [testingConnection, setTestingConnection] = useState<{
    source?: boolean;
    target?: boolean;
  }>({});
  const [connectionStatus, setConnectionStatus] = useState<{
    source?: "success" | "error" | null;
    target?: "success" | "error" | null;
  }>({});

  // Form state
  const [sourceDb, setSourceDb] = useState<DatabaseConnection>({
    host: "",
    port: 3306,
    database: "",
    user: "",
    password: "",
  });

  const [targetDb, setTargetDb] = useState<DatabaseConnection>({
    host: "",
    port: 5432,
    database: "",
    user: "",
    password: "",
  });

  const [migrationDirection, setMigrationDirection] = useState<"mysql_to_postgres" | "postgres_to_mysql">("mysql_to_postgres");
  
  const [options, setOptions] = useState({
    include_procedures: true,
    include_functions: true,
    include_triggers: true,
    include_views: true,
    tables: null as string[] | null,
    use_dbt: true, // Enable DBT by default
    use_airflow: true, // Enable Airflow orchestration by default
  });

  const [migrationPlan, setMigrationPlan] = useState<MigrationPlan | null>(
    null
  );

  const steps: { id: WizardStep; label: string; icon: any }[] = [
    { id: "source", label: "Source Database", icon: Database },
    { id: "target", label: "Target Database", icon: Database },
    { id: "options", label: "Migration Options", icon: Settings },
    { id: "review", label: "Review & Start", icon: FileText },
  ];

  const currentStepIndex = steps.findIndex((s) => s.id === currentStep);

  const handleNext = () => {
    if (currentStepIndex < steps.length - 1) {
      setCurrentStep(steps[currentStepIndex + 1].id);
    }
  };

  const handlePrevious = () => {
    if (currentStepIndex > 0) {
      setCurrentStep(steps[currentStepIndex - 1].id);
    }
  };

  const handleStartMigration = async () => {
    setIsSubmitting(true);
    try {
      const request: StartMigrationRequest = {
        source_db: sourceDb,
        target_db: targetDb,
        include_procedures: options.include_procedures,
        include_functions: options.include_functions,
        include_triggers: options.include_triggers,
        include_views: options.include_views,
        tables: options.tables,
        interface: "wizard",
        user_id: userId,
        session_id: sessionId,
        // @ts-ignore - Extended options
        direction: migrationDirection,
        use_dbt: options.use_dbt,
        use_airflow: options.use_airflow,
      };
      await onStartMigration(request);
    } catch (error: any) {
      console.error("Failed to start migration:", error);
      alert(`Failed to start migration: ${error.message || "Unknown error"}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const validateStep = (step: WizardStep): boolean => {
    switch (step) {
      case "source":
        return !!(
          sourceDb.host &&
          sourceDb.database &&
          sourceDb.user &&
          sourceDb.password
        );
      case "target":
        return !!(
          targetDb.host &&
          targetDb.database &&
          targetDb.user &&
          targetDb.password
        );
      default:
        return true;
    }
  };

  // Get source and target DB types based on migration direction
  const getSourceDbType = () => migrationDirection === "mysql_to_postgres" ? "mysql" : "postgresql";
  const getTargetDbType = () => migrationDirection === "mysql_to_postgres" ? "postgresql" : "mysql";

  const handleTestSourceConnection = async () => {
    if (!validateStep("source")) {
      setConnectionErrors({ source: "Please fill in all required fields" });
      return;
    }

    setTestingConnection({ ...testingConnection, source: true });
    setConnectionErrors({ ...connectionErrors, source: undefined });
    setConnectionStatus({ ...connectionStatus, source: null });

    try {
      const result = await testConnection(sourceDb, getSourceDbType() as "mysql" | "postgresql");
      if (result.success) {
        setConnectionStatus({ ...connectionStatus, source: "success" });
        setConnectionErrors({ ...connectionErrors, source: undefined });
      } else {
        setConnectionStatus({ ...connectionStatus, source: "error" });
        setConnectionErrors({
          ...connectionErrors,
          source: result.error || "Connection failed",
        });
      }
    } catch (error: any) {
      setConnectionStatus({ ...connectionStatus, source: "error" });
      setConnectionErrors({
        ...connectionErrors,
        source: error.message || "Connection test failed",
      });
    } finally {
      setTestingConnection({ ...testingConnection, source: false });
    }
  };

  const handleTestTargetConnection = async () => {
    if (!validateStep("target")) {
      setConnectionErrors({ target: "Please fill in all required fields" });
      return;
    }

    setTestingConnection({ ...testingConnection, target: true });
    setConnectionErrors({ ...connectionErrors, target: undefined });
    setConnectionStatus({ ...connectionStatus, target: null });

    try {
      const result = await testConnection(targetDb, getTargetDbType() as "mysql" | "postgresql");
      if (result.success) {
        setConnectionStatus({ ...connectionStatus, target: "success" });
        setConnectionErrors({ ...connectionErrors, target: undefined });
      } else {
        setConnectionStatus({ ...connectionStatus, target: "error" });
        setConnectionErrors({
          ...connectionErrors,
          target: result.error || "Connection failed",
        });
      }
    } catch (error: any) {
      setConnectionStatus({ ...connectionStatus, target: "error" });
      setConnectionErrors({
        ...connectionErrors,
        target: error.message || "Connection test failed",
      });
    } finally {
      setTestingConnection({ ...testingConnection, target: false });
    }
  };

  const canProceed = validateStep(currentStep);

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Step Indicator */}
      <div className="border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between">
          {steps.map((step, index) => {
            const Icon = step.icon;
            const isActive = step.id === currentStep;
            const isCompleted = currentStepIndex > index;

            return (
              <div key={step.id} className="flex items-center flex-1">
                <div className="flex items-center flex-1">
                  <div
                    className={`flex items-center justify-center w-10 h-10 rounded-full border-2 ${
                      isActive
                        ? "border-blue-600 bg-blue-50 text-blue-600"
                        : isCompleted
                        ? "border-green-500 bg-green-50 text-green-600"
                        : "border-gray-300 bg-white text-gray-400"
                    }`}
                  >
                    {isCompleted ? (
                      <CheckCircle className="w-6 h-6" />
                    ) : (
                      <Icon className="w-5 h-5" />
                    )}
                  </div>
                  <div className="ml-3 flex-1">
                    <div
                      className={`text-sm font-medium ${
                        isActive ? "text-blue-600" : "text-gray-500"
                      }`}
                    >
                      {step.label}
                    </div>
                  </div>
                </div>
                {index < steps.length - 1 && (
                  <ChevronRight className="w-5 h-5 text-gray-400 mx-2" />
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Step Content */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        {currentStep === "source" && (
          <div className="max-w-2xl mx-auto">
            {/* Migration Direction Selector */}
            <div className="mb-8 p-4 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg border border-blue-200">
              <h3 className="text-sm font-semibold text-gray-700 mb-3">Migration Direction</h3>
              <div className="flex gap-4">
                <button
                  type="button"
                  onClick={() => {
                    setMigrationDirection("mysql_to_postgres");
                    setSourceDb({ ...sourceDb, port: 3306 });
                    setTargetDb({ ...targetDb, port: 5432 });
                  }}
                  className={`flex-1 p-4 rounded-lg border-2 transition-all ${
                    migrationDirection === "mysql_to_postgres"
                      ? "border-blue-500 bg-blue-50"
                      : "border-gray-200 hover:border-gray-300"
                  }`}
                >
                  <div className="flex items-center justify-center gap-3">
                    <span className="text-lg font-bold text-orange-600">MySQL</span>
                    <span className="text-gray-400">→</span>
                    <span className="text-lg font-bold text-blue-600">PostgreSQL</span>
                  </div>
                  <p className="text-xs text-gray-500 mt-2">Migrate from MySQL to PostgreSQL</p>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMigrationDirection("postgres_to_mysql");
                    setSourceDb({ ...sourceDb, port: 5432 });
                    setTargetDb({ ...targetDb, port: 3306 });
                  }}
                  className={`flex-1 p-4 rounded-lg border-2 transition-all ${
                    migrationDirection === "postgres_to_mysql"
                      ? "border-blue-500 bg-blue-50"
                      : "border-gray-200 hover:border-gray-300"
                  }`}
                >
                  <div className="flex items-center justify-center gap-3">
                    <span className="text-lg font-bold text-blue-600">PostgreSQL</span>
                    <span className="text-gray-400">→</span>
                    <span className="text-lg font-bold text-orange-600">MySQL</span>
                  </div>
                  <p className="text-xs text-gray-500 mt-2">Migrate from PostgreSQL to MySQL</p>
                </button>
              </div>
            </div>

            <h2 className="text-2xl font-semibold mb-6">
              Source Database ({migrationDirection === "mysql_to_postgres" ? "MySQL" : "PostgreSQL"})
            </h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Host *
                </label>
                <input
                  type="text"
                  value={sourceDb.host}
                  onChange={(e) =>
                    setSourceDb({ ...sourceDb, host: e.target.value })
                  }
                  placeholder="localhost"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Port *
                </label>
                <input
                  type="number"
                  value={sourceDb.port}
                  onChange={(e) =>
                    setSourceDb({
                      ...sourceDb,
                      port: parseInt(e.target.value) || 3306,
                    })
                  }
                  placeholder="3306"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Database Name *
                </label>
                <input
                  type="text"
                  value={sourceDb.database}
                  onChange={(e) =>
                    setSourceDb({ ...sourceDb, database: e.target.value })
                  }
                  placeholder="mydb"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Username *
                </label>
                <input
                  type="text"
                  value={sourceDb.user}
                  onChange={(e) =>
                    setSourceDb({ ...sourceDb, user: e.target.value })
                  }
                  placeholder="root"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Password *
                </label>
                <input
                  type="password"
                  value={sourceDb.password}
                  onChange={(e) =>
                    setSourceDb({ ...sourceDb, password: e.target.value })
                  }
                  placeholder="••••••••"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div className="flex items-center gap-3 mt-4">
                <button
                  onClick={handleTestSourceConnection}
                  disabled={testingConnection.source || !validateStep("source")}
                  className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-blue-600 bg-blue-50 border border-blue-200 rounded-md hover:bg-blue-100 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {testingConnection.source ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Testing...
                    </>
                  ) : (
                    <>
                      <TestTube className="w-4 h-4" />
                      Test Connection
                    </>
                  )}
                </button>
                {connectionStatus.source === "success" && (
                  <div className="flex items-center text-green-600 text-sm">
                    <CheckCircle className="w-4 h-4 mr-2" />
                    Connection successful
                  </div>
                )}
              </div>
              {connectionErrors.source && (
                <div className="flex items-center text-red-600 text-sm mt-2">
                  <AlertCircle className="w-4 h-4 mr-2" />
                  {connectionErrors.source}
                </div>
              )}
            </div>
          </div>
        )}

        {currentStep === "target" && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-semibold mb-6">
              Target Database ({migrationDirection === "mysql_to_postgres" ? "PostgreSQL" : "MySQL"})
            </h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Host *
                </label>
                <input
                  type="text"
                  value={targetDb.host}
                  onChange={(e) =>
                    setTargetDb({ ...targetDb, host: e.target.value })
                  }
                  placeholder="localhost"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Port *
                </label>
                <input
                  type="number"
                  value={targetDb.port}
                  onChange={(e) =>
                    setTargetDb({
                      ...targetDb,
                      port: parseInt(e.target.value) || 5432,
                    })
                  }
                  placeholder="5432"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Database Name *
                </label>
                <input
                  type="text"
                  value={targetDb.database}
                  onChange={(e) =>
                    setTargetDb({ ...targetDb, database: e.target.value })
                  }
                  placeholder="mydb"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Username *
                </label>
                <input
                  type="text"
                  value={targetDb.user}
                  onChange={(e) =>
                    setTargetDb({ ...targetDb, user: e.target.value })
                  }
                  placeholder="postgres"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Password *
                </label>
                <input
                  type="password"
                  value={targetDb.password}
                  onChange={(e) =>
                    setTargetDb({ ...targetDb, password: e.target.value })
                  }
                  placeholder="••••••••"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div className="flex items-center gap-3 mt-4">
                <button
                  onClick={handleTestTargetConnection}
                  disabled={testingConnection.target || !validateStep("target")}
                  className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-blue-600 bg-blue-50 border border-blue-200 rounded-md hover:bg-blue-100 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {testingConnection.target ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Testing...
                    </>
                  ) : (
                    <>
                      <TestTube className="w-4 h-4" />
                      Test Connection
                    </>
                  )}
                </button>
                {connectionStatus.target === "success" && (
                  <div className="flex items-center text-green-600 text-sm">
                    <CheckCircle className="w-4 h-4 mr-2" />
                    Connection successful
                  </div>
                )}
              </div>
              {connectionErrors.target && (
                <div className="flex items-center text-red-600 text-sm mt-2">
                  <AlertCircle className="w-4 h-4 mr-2" />
                  {connectionErrors.target}
                </div>
              )}
            </div>
          </div>
        )}

        {currentStep === "options" && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-semibold mb-6">Migration Options</h2>
            <div className="space-y-4">
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="include_procedures"
                  checked={options.include_procedures}
                  onChange={(e) =>
                    setOptions({
                      ...options,
                      include_procedures: e.target.checked,
                    })
                  }
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                />
                <label
                  htmlFor="include_procedures"
                  className="ml-2 text-sm font-medium text-gray-700"
                >
                  Include Stored Procedures
                </label>
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="include_functions"
                  checked={options.include_functions}
                  onChange={(e) =>
                    setOptions({
                      ...options,
                      include_functions: e.target.checked,
                    })
                  }
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                />
                <label
                  htmlFor="include_functions"
                  className="ml-2 text-sm font-medium text-gray-700"
                >
                  Include Functions
                </label>
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="include_triggers"
                  checked={options.include_triggers}
                  onChange={(e) =>
                    setOptions({
                      ...options,
                      include_triggers: e.target.checked,
                    })
                  }
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                />
                <label
                  htmlFor="include_triggers"
                  className="ml-2 text-sm font-medium text-gray-700"
                >
                  Include Triggers
                </label>
              </div>
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="include_views"
                  checked={options.include_views}
                  onChange={(e) =>
                    setOptions({
                      ...options,
                      include_views: e.target.checked,
                    })
                  }
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                />
                <label
                  htmlFor="include_views"
                  className="ml-2 text-sm font-medium text-gray-700"
                >
                  Include Views
                </label>
              </div>
              <div className="mt-6">
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Specific Tables (optional - leave empty for all tables)
                </label>
                <textarea
                  value={
                    options.tables
                      ? options.tables.join(", ")
                      : ""
                  }
                  onChange={(e) => {
                    const tables = e.target.value
                      .split(",")
                      .map((t) => t.trim())
                      .filter((t) => t.length > 0);
                    setOptions({
                      ...options,
                      tables: tables.length > 0 ? tables : null,
                    });
                  }}
                  placeholder="users, orders, products (comma-separated)"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  rows={3}
                />
              </div>

              {/* Pipeline Options */}
              <div className="mt-8 pt-6 border-t border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Pipeline & Transformation Options</h3>
                
                <div className="space-y-4">
                  {/* DBT Option */}
                  <div className="flex items-start p-4 bg-purple-50 rounded-lg border border-purple-200">
                    <input
                      type="checkbox"
                      id="use_dbt"
                      checked={options.use_dbt}
                      onChange={(e) =>
                        setOptions({
                          ...options,
                          use_dbt: e.target.checked,
                        })
                      }
                      className="w-4 h-4 mt-1 text-purple-600 border-gray-300 rounded focus:ring-purple-500"
                    />
                    <div className="ml-3">
                      <label
                        htmlFor="use_dbt"
                        className="text-sm font-medium text-gray-900"
                      >
                        Enable DBT (Data Build Tool)
                      </label>
                      <p className="text-xs text-gray-600 mt-1">
                        Use DBT for data transformations, data quality tests, and documentation.
                        Changes will be tracked via Git commits with approval workflow.
                      </p>
                    </div>
                  </div>

                  {/* Airflow Option */}
                  <div className="flex items-start p-4 bg-orange-50 rounded-lg border border-orange-200">
                    <input
                      type="checkbox"
                      id="use_airflow"
                      checked={options.use_airflow}
                      onChange={(e) =>
                        setOptions({
                          ...options,
                          use_airflow: e.target.checked,
                        })
                      }
                      className="w-4 h-4 mt-1 text-orange-600 border-gray-300 rounded focus:ring-orange-500"
                    />
                    <div className="ml-3">
                      <label
                        htmlFor="use_airflow"
                        className="text-sm font-medium text-gray-900"
                      >
                        Enable Airflow Orchestration
                      </label>
                      <p className="text-xs text-gray-600 mt-1">
                        Use Apache Airflow to orchestrate the migration pipeline.
                        View real-time DAG progress and manage pipeline execution.
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {currentStep === "review" && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-semibold mb-6">Review & Start Migration</h2>
            <div className="space-y-6">
              <div className="bg-gray-50 rounded-lg p-4">
                <h3 className="font-semibold text-gray-900 mb-3">
                  Source Database ({migrationDirection === "mysql_to_postgres" ? "MySQL" : "PostgreSQL"})
                </h3>
                <div className="text-sm text-gray-600 space-y-1">
                  <div>
                    <span className="font-medium">Host:</span> {sourceDb.host}:
                    {sourceDb.port}
                  </div>
                  <div>
                    <span className="font-medium">Database:</span>{" "}
                    {sourceDb.database}
                  </div>
                  <div>
                    <span className="font-medium">User:</span> {sourceDb.user}
                  </div>
                </div>
              </div>
              <div className="bg-gray-50 rounded-lg p-4">
                <h3 className="font-semibold text-gray-900 mb-3">
                  Target Database ({migrationDirection === "mysql_to_postgres" ? "PostgreSQL" : "MySQL"})
                </h3>
                <div className="text-sm text-gray-600 space-y-1">
                  <div>
                    <span className="font-medium">Host:</span> {targetDb.host}:
                    {targetDb.port}
                  </div>
                  <div>
                    <span className="font-medium">Database:</span>{" "}
                    {targetDb.database}
                  </div>
                  <div>
                    <span className="font-medium">User:</span> {targetDb.user}
                  </div>
                </div>
              </div>
              <div className="bg-gray-50 rounded-lg p-4">
                <h3 className="font-semibold text-gray-900 mb-3">
                  Migration Options
                </h3>
                <div className="text-sm text-gray-600 space-y-1">
                  <div>
                    <span className="font-medium">Procedures:</span>{" "}
                    {options.include_procedures ? "Yes" : "No"}
                  </div>
                  <div>
                    <span className="font-medium">Functions:</span>{" "}
                    {options.include_functions ? "Yes" : "No"}
                  </div>
                  <div>
                    <span className="font-medium">Triggers:</span>{" "}
                    {options.include_triggers ? "Yes" : "No"}
                  </div>
                  <div>
                    <span className="font-medium">Views:</span>{" "}
                    {options.include_views ? "Yes" : "No"}
                  </div>
                  <div>
                    <span className="font-medium">Tables:</span>{" "}
                    {options.tables
                      ? options.tables.join(", ")
                      : "All tables"}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Navigation Buttons */}
      <div className="border-t border-gray-200 px-6 py-4 flex justify-between">
        <button
          onClick={currentStepIndex === 0 ? onCancel : handlePrevious}
          className="px-4 py-2 text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {currentStepIndex === 0 ? "Cancel" : "Previous"}
        </button>
        <div className="flex gap-3">
          {currentStepIndex < steps.length - 1 ? (
            <button
              onClick={handleNext}
              disabled={!canProceed}
              className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
            >
              Next
              <ChevronRight className="w-4 h-4 ml-2" />
            </button>
          ) : (
            <button
              onClick={handleStartMigration}
              disabled={isSubmitting || !canProceed}
              className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-green-500 disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Starting...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 mr-2" />
                  Start Migration
                </>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default MigrationWizard;
