"use client";

import { useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Settings,
  Zap,
  Search,
  BarChart3,
  FileText,
  CheckCircle,
  AlertCircle,
  Loader2,
  ChevronDown,
  ChevronUp,
  Info,
} from "lucide-react";
import {
  ChunkingStrategy,
  evaluateRAGQuality,
  evaluateSingleResponse,
  getAvailableMetrics,
  EvaluationMetrics,
  EvaluationResult,
} from "@/lib/api/rag";

interface RAGSettingsProps {
  // Current settings
  chunkingStrategy: ChunkingStrategy;
  useHybridSearch: boolean;
  useReranking: boolean;
  // Callbacks
  onChunkingStrategyChange: (strategy: ChunkingStrategy) => void;
  onHybridSearchChange: (enabled: boolean) => void;
  onRerankingChange: (enabled: boolean) => void;
  // Optional: for evaluation
  sessionId?: string;
  documentId?: string;
}

const CHUNKING_STRATEGIES: { value: ChunkingStrategy; label: string; description: string }[] = [
  { value: "semantic", label: "Semantic", description: "Uses AI to find natural content boundaries" },
  { value: "recursive", label: "Recursive", description: "Splits on paragraphs, sentences, words" },
  { value: "paragraph", label: "Paragraph", description: "Simple paragraph-based splitting" },
  { value: "structure", label: "Structure", description: "Preserves document headings and sections" },
  { value: "sentence", label: "Sentence", description: "Groups sentences intelligently" },
];

export function RAGSettings({
  chunkingStrategy,
  useHybridSearch,
  useReranking,
  onChunkingStrategyChange,
  onHybridSearchChange,
  onRerankingChange,
  sessionId,
  documentId,
}: RAGSettingsProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [showEvaluation, setShowEvaluation] = useState(false);

  return (
    <div className="bg-white dark:bg-zinc-900 rounded-xl border border-zinc-200 dark:border-zinc-800 overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full px-4 py-3 flex items-center justify-between hover:bg-zinc-50 dark:hover:bg-zinc-800/50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Settings className="w-4 h-4 text-indigo-500" />
          <span className="font-medium text-sm">RAG Settings</span>
          <span className="text-xs text-zinc-500 dark:text-zinc-400">
            {chunkingStrategy} • {useHybridSearch ? "Hybrid" : "Vector"} • {useReranking ? "Reranked" : "Basic"}
          </span>
        </div>
        {isExpanded ? (
          <ChevronUp className="w-4 h-4 text-zinc-400" />
        ) : (
          <ChevronDown className="w-4 h-4 text-zinc-400" />
        )}
      </button>

      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="border-t border-zinc-200 dark:border-zinc-800"
          >
            <div className="p-4 space-y-4">
              {/* Chunking Strategy */}
              <div>
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-2">
                  <FileText className="w-3 h-3 inline mr-1" />
                  Chunking Strategy
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {CHUNKING_STRATEGIES.map((strategy) => (
                    <button
                      key={strategy.value}
                      onClick={() => onChunkingStrategyChange(strategy.value)}
                      className={`px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                        chunkingStrategy === strategy.value
                          ? "bg-indigo-100 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 ring-1 ring-indigo-300 dark:ring-indigo-700"
                          : "bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200 dark:hover:bg-zinc-700"
                      }`}
                      title={strategy.description}
                    >
                      {strategy.label}
                    </button>
                  ))}
                </div>
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  {CHUNKING_STRATEGIES.find((s) => s.value === chunkingStrategy)?.description}
                </p>
              </div>

              {/* Retrieval Options */}
              <div className="space-y-3">
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
                  <Search className="w-3 h-3 inline mr-1" />
                  Retrieval Options
                </label>

                {/* Hybrid Search Toggle */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Zap className="w-4 h-4 text-amber-500" />
                    <div>
                      <span className="text-sm font-medium">Hybrid Search</span>
                      <p className="text-xs text-zinc-500 dark:text-zinc-400">
                        Combines vector + keyword (BM25) search
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => onHybridSearchChange(!useHybridSearch)}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                      useHybridSearch ? "bg-indigo-600" : "bg-zinc-300 dark:bg-zinc-600"
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                        useHybridSearch ? "translate-x-6" : "translate-x-1"
                      }`}
                    />
                  </button>
                </div>

                {/* Reranking Toggle */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <BarChart3 className="w-4 h-4 text-emerald-500" />
                    <div>
                      <span className="text-sm font-medium">Cross-Encoder Reranking</span>
                      <p className="text-xs text-zinc-500 dark:text-zinc-400">
                        Improves accuracy by 20-30%
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => onRerankingChange(!useReranking)}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                      useReranking ? "bg-indigo-600" : "bg-zinc-300 dark:bg-zinc-600"
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                        useReranking ? "translate-x-6" : "translate-x-1"
                      }`}
                    />
                  </button>
                </div>
              </div>

              {/* Evaluation Section */}
              <div className="pt-2 border-t border-zinc-200 dark:border-zinc-800">
                <button
                  onClick={() => setShowEvaluation(!showEvaluation)}
                  className="flex items-center gap-2 text-sm font-medium text-indigo-600 dark:text-indigo-400 hover:text-indigo-700"
                >
                  <BarChart3 className="w-4 h-4" />
                  {showEvaluation ? "Hide" : "Show"} Quality Evaluation
                </button>

                <AnimatePresence>
                  {showEvaluation && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      className="mt-3"
                    >
                      <RAGEvaluationPanel sessionId={sessionId} documentId={documentId} />
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

interface RAGEvaluationPanelProps {
  sessionId?: string;
  documentId?: string;
}

function RAGEvaluationPanel({ sessionId, documentId }: RAGEvaluationPanelProps) {
  const [testQuestions, setTestQuestions] = useState<string>("");
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationResult, setEvaluationResult] = useState<EvaluationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleEvaluate = useCallback(async () => {
    const questions = testQuestions
      .split("\n")
      .map((q) => q.trim())
      .filter((q) => q.length > 0);

    if (questions.length === 0) {
      setError("Please enter at least one test question");
      return;
    }

    setIsEvaluating(true);
    setError(null);

    try {
      const result = await evaluateRAGQuality({
        questions,
        sessionId,
        documentId,
      });
      setEvaluationResult(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setIsEvaluating(false);
    }
  }, [testQuestions, sessionId, documentId]);

  return (
    <div className="space-y-4">
      {/* Test Questions Input */}
      <div>
        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
          Test Questions (one per line)
        </label>
        <textarea
          value={testQuestions}
          onChange={(e) => setTestQuestions(e.target.value)}
          placeholder="What is the main topic?&#10;Who are the key people mentioned?&#10;What are the conclusions?"
          className="w-full h-24 px-3 py-2 text-sm bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
      </div>

      {/* Evaluate Button */}
      <button
        onClick={handleEvaluate}
        disabled={isEvaluating}
        className="w-full px-4 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
      >
        {isEvaluating ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Evaluating...
          </>
        ) : (
          <>
            <BarChart3 className="w-4 h-4" />
            Run Evaluation
          </>
        )}
      </button>

      {/* Error Display */}
      {error && (
        <div className="flex items-center gap-2 p-3 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300 rounded-lg text-sm">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          {error}
        </div>
      )}

      {/* Results Display */}
      {evaluationResult && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-medium text-zinc-700 dark:text-zinc-300">
            <CheckCircle className="w-4 h-4 text-emerald-500" />
            Evaluation Complete ({evaluationResult.successful_evaluations}/{evaluationResult.sample_count} samples)
          </div>

          {/* Aggregate Metrics */}
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(evaluationResult.aggregate_metrics).map(([key, value]) => (
              <MetricCard key={key} name={key} value={value} />
            ))}
          </div>

          {/* Individual Results */}
          {evaluationResult.individual_results.length > 0 && (
            <div className="mt-3">
              <span className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                Individual Results
              </span>
              <div className="mt-1 space-y-2 max-h-48 overflow-y-auto">
                {evaluationResult.individual_results.map((result, idx) => (
                  <div
                    key={idx}
                    className="p-2 bg-zinc-50 dark:bg-zinc-800 rounded-lg text-xs"
                  >
                    <div className="font-medium truncate">{result.question}</div>
                    <div className="flex gap-2 mt-1 text-zinc-500 dark:text-zinc-400">
                      {result.metrics.faithfulness !== null && (
                        <span>Faith: {(result.metrics.faithfulness * 100).toFixed(0)}%</span>
                      )}
                      {result.metrics.answer_relevancy !== null && (
                        <span>Rel: {(result.metrics.answer_relevancy * 100).toFixed(0)}%</span>
                      )}
                      {result.metrics.context_utilization !== null && (
                        <span>Util: {(result.metrics.context_utilization * 100).toFixed(0)}%</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function MetricCard({ name, value }: { name: string; value: number }) {
  const displayName = name
    .replace("avg_", "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (l) => l.toUpperCase());

  const percentage = value * 100;
  const color =
    percentage >= 70
      ? "text-emerald-600 dark:text-emerald-400"
      : percentage >= 50
      ? "text-amber-600 dark:text-amber-400"
      : "text-red-600 dark:text-red-400";

  return (
    <div className="p-3 bg-zinc-50 dark:bg-zinc-800 rounded-lg">
      <div className="text-xs text-zinc-500 dark:text-zinc-400">{displayName}</div>
      <div className={`text-lg font-bold ${color}`}>{percentage.toFixed(1)}%</div>
    </div>
  );
}

/**
 * Compact metrics display for showing in query results
 */
export function RAGMetricsDisplay({
  metrics,
  className = "",
}: {
  metrics: {
    retrieval_method?: string;
    chunks_found?: number;
    avg_score?: number;
    use_hybrid?: boolean;
    use_reranking?: boolean;
  };
  className?: string;
}) {
  return (
    <div className={`flex flex-wrap items-center gap-2 text-xs ${className}`}>
      {metrics.retrieval_method && (
        <span className="px-2 py-0.5 bg-indigo-100 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 rounded-full">
          {metrics.retrieval_method}
        </span>
      )}
      {metrics.chunks_found !== undefined && (
        <span className="text-zinc-500 dark:text-zinc-400">
          {metrics.chunks_found} chunks
        </span>
      )}
      {metrics.avg_score !== undefined && (
        <span className="text-zinc-500 dark:text-zinc-400">
          Avg: {(metrics.avg_score * 100).toFixed(0)}%
        </span>
      )}
      {metrics.use_hybrid && (
        <span className="flex items-center gap-1 text-amber-600 dark:text-amber-400">
          <Zap className="w-3 h-3" /> Hybrid
        </span>
      )}
      {metrics.use_reranking && (
        <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
          <BarChart3 className="w-3 h-3" /> Reranked
        </span>
      )}
    </div>
  );
}

export default RAGSettings;

