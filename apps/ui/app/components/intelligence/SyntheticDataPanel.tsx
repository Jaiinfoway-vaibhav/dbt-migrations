"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Database, Trash2, RefreshCw, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { DAILY_BRIEFING_URL, GRAPH_SERVICE_URL } from "@/lib/config/api-urls";

interface SyntheticDataPanelProps {
  userId: string;
  onClose: () => void;
  onDataChanged: () => void;
}

export function SyntheticDataPanel({ userId, onClose, onDataChanged }: SyntheticDataPanelProps) {
  const [generating, setGenerating] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [status, setStatus] = useState<{type: 'success' | 'error', message: string} | null>(null);

  const handleGenerateData = async () => {
    try {
      setGenerating(true);
      setStatus(null);

      console.log('🚀 Starting data generation...');

      // Call the NEW realistic work graph endpoint with both user_email and user_id
      // This ensures the generated data includes the current user as a team member
      const response = await fetch(`${DAILY_BRIEFING_URL}/api/data/generate-realistic?user_email=${encodeURIComponent(userId)}&user_id=${encodeURIComponent(userId)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });

      console.log('📡 Response status:', response.status, response.statusText);

      if (!response.ok) {
        const errorText = await response.text();
        console.error('❌ Response error:', errorText);
        throw new Error(`Failed to generate realistic work graph: ${response.statusText}`);
      }

      const result = await response.json();
      console.log('✅ Response data:', result);

      // Extract stats from the response
      const stats = result.ingestion_stats || {};
      const people = stats.persons || result.metadata?.total_people || 0;
      const projects = stats.projects || result.metadata?.total_projects || 0;
      const tasks = stats.tasks || result.metadata?.total_tasks || 0;

      console.log(`📊 Stats: ${people} people, ${projects} projects, ${tasks} tasks`);

      setStatus({
        type: 'success',
        message: `Successfully generated realistic work graph! ${people} people, ${projects} projects, ${tasks} tasks created.`
      });

      console.log('✅ Success message set, notifying parent...');

      // Notify parent to refresh
      onDataChanged();
    } catch (error) {
      console.error('❌ Error generating data:', error);
      setStatus({
        type: 'error',
        message: error instanceof Error ? error.message : 'Failed to generate realistic work graph. Please try again.'
      });
    } finally {
      setGenerating(false);
      console.log('🏁 Generation complete, generating:', false);
    }
  };

  const handleClearData = async () => {
    if (!confirm('This will delete ALL your activities, insights, briefings, AND knowledge graph data. Are you sure?')) {
      return;
    }

    try {
      setClearing(true);
      setStatus(null);

      console.log('🗑️ Clearing PostgreSQL activities...');

      // Step 1: Clear activities from PostgreSQL (daily-briefing service)
      const activitiesResponse = await fetch(`${DAILY_BRIEFING_URL}/api/activities/clear?user_id=${encodeURIComponent(userId)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });

      if (!activitiesResponse.ok) {
        throw new Error('Failed to clear activities from PostgreSQL');
      }

      const activitiesResult = await activitiesResponse.json();
      console.log('✅ PostgreSQL cleared:', activitiesResult);

      console.log('🗑️ Clearing Neo4j knowledge graph...');

      // Step 2: Clear knowledge graph from Neo4j
      const graphResponse = await fetch(`${GRAPH_SERVICE_URL}/api/graph/clear`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });

      if (!graphResponse.ok) {
        console.warn('⚠️ Failed to clear knowledge graph, continuing anyway');
      }

      const graphResult = await graphResponse.json();
      console.log('✅ Neo4j cleared:', graphResult);

      setStatus({
        type: 'success',
        message: `Successfully cleared: ${activitiesResult.deleted.activities} activities, ${activitiesResult.deleted.insights} insights, ${activitiesResult.deleted.briefings} briefings, ${graphResult.stats?.nodes_deleted || 0} graph nodes.`
      });

      // Notify parent to refresh
      onDataChanged();
    } catch (error) {
      console.error('Error clearing data:', error);
      setStatus({
        type: 'error',
        message: error instanceof Error ? error.message : 'Failed to clear data. Please try again.'
      });
    } finally {
      setClearing(false);
    }
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20 }}
          animate={{ scale: 1, y: 0 }}
          exit={{ scale: 0.9, y: 20 }}
          onClick={(e) => e.stopPropagation()}
          className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-indigo-50 to-purple-50">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 bg-gradient-to-r from-indigo-600 to-purple-600 rounded-xl flex items-center justify-center">
                <Database className="w-6 h-6 text-white" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-gray-900">Synthetic Data Controls</h3>
                <p className="text-sm text-gray-600">Manage test data generation</p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/50 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-gray-600" />
            </button>
          </div>

          {/* Content */}
          <div className="p-6 space-y-6">
            {/* Status Message */}
            {status && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                className={`p-4 rounded-lg border-2 flex items-start gap-3 ${
                  status.type === 'success'
                    ? 'bg-green-50 border-green-200'
                    : 'bg-red-50 border-red-200'
                }`}
              >
                {status.type === 'success' ? (
                  <CheckCircle2 className="w-5 h-5 text-green-600 flex-shrink-0 mt-0.5" />
                ) : (
                  <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
                )}
                <div className="flex-1">
                  <p className={`text-sm font-medium ${
                    status.type === 'success' ? 'text-green-900' : 'text-red-900'
                  }`}>
                    {status.message}
                  </p>
                </div>
              </motion.div>
            )}

            {/* Generate Data Card */}
            <div className="bg-gradient-to-br from-green-50 to-emerald-50 border-2 border-green-200 rounded-xl p-6">
              <div className="flex items-start gap-4 mb-4">
                <div className="w-10 h-10 bg-green-500 rounded-lg flex items-center justify-center flex-shrink-0">
                  <RefreshCw className="w-5 h-5 text-white" />
                </div>
                <div className="flex-1">
                  <h4 className="text-lg font-bold text-gray-900 mb-1">Generate Fresh Data</h4>
                  <p className="text-sm text-gray-700">
                    Create a realistic work graph with projects, people, tasks, and relationships for the Knowledge Graph.
                  </p>
                  <ul className="mt-2 text-xs text-gray-600 space-y-1">
                    <li>• Generates 3 projects, 8 people, 30 tasks</li>
                    <li>• Creates meaningful blocking relationships</li>
                    <li>• Populates the Knowledge Graph with data</li>
                  </ul>
                </div>
              </div>
              <button
                onClick={handleGenerateData}
                disabled={generating || clearing}
                className="w-full px-6 py-3 bg-gradient-to-r from-green-600 to-emerald-600 text-white font-medium rounded-xl hover:from-green-700 hover:to-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg flex items-center justify-center gap-2"
              >
                {generating ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    Generating Data...
                  </>
                ) : (
                  <>
                    <RefreshCw className="w-5 h-5" />
                    Generate Fresh Data
                  </>
                )}
              </button>
            </div>

            {/* Clear Data Card */}
            <div className="bg-gradient-to-br from-red-50 to-rose-50 border-2 border-red-200 rounded-xl p-6">
              <div className="flex items-start gap-4 mb-4">
                <div className="w-10 h-10 bg-red-500 rounded-lg flex items-center justify-center flex-shrink-0">
                  <Trash2 className="w-5 h-5 text-white" />
                </div>
                <div className="flex-1">
                  <h4 className="text-lg font-bold text-gray-900 mb-1">Clear All Data</h4>
                  <p className="text-sm text-gray-700">
                    Delete all activities, insights, briefings, and knowledge graph data.
                  </p>
                  <ul className="mt-2 text-xs text-gray-600 space-y-1">
                    <li>• ⚠️ This action cannot be undone</li>
                    <li>• Removes all activities from PostgreSQL</li>
                    <li>• Deletes all insights and briefings</li>
                    <li>• Clears all nodes and relationships from Neo4j</li>
                  </ul>
                </div>
              </div>
              <button
                onClick={handleClearData}
                disabled={generating || clearing}
                className="w-full px-6 py-3 bg-gradient-to-r from-red-600 to-rose-600 text-white font-medium rounded-xl hover:from-red-700 hover:to-rose-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg flex items-center justify-center gap-2"
              >
                {clearing ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    Clearing Data...
                  </>
                ) : (
                  <>
                    <Trash2 className="w-5 h-5" />
                    Clear All Data
                  </>
                )}
              </button>
            </div>

            {/* Info */}
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-xs text-blue-900">
                <strong>💡 Tip:</strong> Use synthetic data for development and testing without making real API calls to Gmail, Slack, ClickUp, etc.
              </p>
            </div>
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end p-6 border-t border-gray-200 bg-gray-50">
            <button
              onClick={onClose}
              className="px-6 py-2 text-sm font-medium text-gray-700 hover:bg-gray-200 rounded-lg transition-colors"
            >
              Close
            </button>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
