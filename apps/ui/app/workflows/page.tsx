"use client";

import { useState, useEffect } from "react";
import { useUser } from "@clerk/nextjs";
import { PageLayout } from "../components/PageLayout";
import {
  Workflow,
  Upload,
  FileText,
  Network,
  Sparkles,
  ArrowRight,
  CheckCircle2,
  BarChart3,
  Plus,
} from "lucide-react";
import { useRouter } from "next/navigation";

interface WorkflowStep {
  id: string;
  name: string;
  icon: React.ReactNode;
  description: string;
}

const DOCUMENT_WORKFLOW_STEPS: WorkflowStep[] = [
  {
    id: "upload",
    name: "Upload Document",
    icon: <Upload className="w-4 h-4" />,
    description: "PDF, DOCX, TXT, or other formats"
  },
  {
    id: "extract",
    name: "Extract & Chunk",
    icon: <FileText className="w-4 h-4" />,
    description: "Text extraction and intelligent chunking"
  },
  {
    id: "embed",
    name: "Generate Embeddings",
    icon: <Sparkles className="w-4 h-4" />,
    description: "Vector embeddings for semantic search"
  },
  {
    id: "index",
    name: "Index in RAG",
    icon: <Network className="w-4 h-4" />,
    description: "Store in ChromaDB and Neo4j"
  },
];

const MINDMAP_WORKFLOW_STEPS: WorkflowStep[] = [
  {
    id: "query",
    name: "Query Documents",
    icon: <FileText className="w-4 h-4" />,
    description: "Retrieve relevant document chunks"
  },
  {
    id: "extract-entities",
    name: "Extract Entities",
    icon: <Network className="w-4 h-4" />,
    description: "Identify key concepts and relationships"
  },
  {
    id: "build-graph",
    name: "Build Knowledge Graph",
    icon: <Network className="w-4 h-4" />,
    description: "Create hierarchical structure"
  },
  {
    id: "visualize",
    name: "Visualize Mind Map",
    icon: <BarChart3 className="w-4 h-4" />,
    description: "Interactive React Flow visualization"
  },
];

const CHAT_WORKFLOW_STEPS: WorkflowStep[] = [
  {
    id: "input",
    name: "User Query",
    icon: <FileText className="w-4 h-4" />,
    description: "Natural language question"
  },
  {
    id: "rag-search",
    name: "RAG Search",
    icon: <Sparkles className="w-4 h-4" />,
    description: "Semantic search in document database"
  },
  {
    id: "llm-response",
    name: "LLM Generation",
    icon: <Sparkles className="w-4 h-4" />,
    description: "Context-aware response with citations"
  },
  {
    id: "display",
    name: "Display Response",
    icon: <CheckCircle2 className="w-4 h-4" />,
    description: "Show answer with sources"
  },
];

export default function WorkflowsPage() {
  const { isSignedIn, isLoaded } = useUser();
  const router = useRouter();
  const [stats, setStats] = useState({
    documentsProcessed: 0,
    mindMapsGenerated: 0,
    chatQueries: 0,
  });

  useEffect(() => {
    // In a real implementation, fetch these from the metrics API
    setStats({
      documentsProcessed: 18, // From RAG stats
      mindMapsGenerated: 5,
      chatQueries: 127,
    });
  }, []);

  if (!isLoaded || !isSignedIn) {
    return null;
  }

  return (
    <PageLayout
      title="Studio Workflows"
      description="Automated document processing and knowledge extraction pipelines"
      actions={
        <button
          onClick={() => router.push("/studio")}
          className="px-4 py-2 rounded-2xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-medium flex items-center gap-2 hover:from-indigo-600 hover:to-purple-700 transition-all shadow-lg shadow-indigo-500/20"
        >
          <Plus className="w-4 h-4" />
          Go to Studio
        </button>
      }
    >
      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <StatCard
          label="Documents Processed"
          value={stats.documentsProcessed.toString()}
          icon={<FileText className="w-5 h-5" />}
          color="text-blue-600"
        />
        <StatCard
          label="Mind Maps Generated"
          value={stats.mindMapsGenerated.toString()}
          icon={<Network className="w-5 h-5" />}
          color="text-purple-600"
        />
        <StatCard
          label="RAG Queries"
          value={stats.chatQueries.toString()}
          icon={<Sparkles className="w-5 h-5" />}
          color="text-green-600"
        />
      </div>

      {/* Workflow Cards */}
      <div className="space-y-6">
        {/* Document Processing Workflow */}
        <WorkflowCard
          title="Document Processing"
          description="Upload and index documents for intelligent search and retrieval"
          steps={DOCUMENT_WORKFLOW_STEPS}
          stats={{
            runs: stats.documentsProcessed,
            avgTime: "~15s",
            status: "active"
          }}
          color="from-blue-500 to-cyan-600"
        />

        {/* Mind Map Generation Workflow */}
        <WorkflowCard
          title="Mind Map Generation"
          description="Automatic knowledge graph creation from indexed documents"
          steps={MINDMAP_WORKFLOW_STEPS}
          stats={{
            runs: stats.mindMapsGenerated,
            avgTime: "~8s",
            status: "active"
          }}
          color="from-purple-500 to-pink-600"
        />

        {/* RAG Chat Workflow */}
        <WorkflowCard
          title="RAG-Powered Chat"
          description="Context-aware conversations with document citations"
          steps={CHAT_WORKFLOW_STEPS}
          stats={{
            runs: stats.chatQueries,
            avgTime: "~3s",
            status: "active"
          }}
          color="from-green-500 to-emerald-600"
        />
      </div>

      {/* Info Box */}
      <div className="mt-8 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-2xl border border-indigo-200/50 p-6">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 bg-indigo-100 rounded-xl flex items-center justify-center shrink-0">
            <Workflow className="w-6 h-6 text-indigo-600" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 mb-2">How Studio Workflows Work</h3>
            <p className="text-sm text-gray-600 mb-4">
              IntelliBooksStudio uses automated workflows to process your documents:
            </p>
            <ul className="space-y-2 text-sm text-gray-600">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-green-600 mt-0.5 shrink-0" />
                <span><strong>Document Processing:</strong> Upload files → Extract text → Generate embeddings → Index in vector database</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-green-600 mt-0.5 shrink-0" />
                <span><strong>Mind Map Generation:</strong> Query documents → Extract entities/relationships → Build knowledge graph → Visualize</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-green-600 mt-0.5 shrink-0" />
                <span><strong>RAG Chat:</strong> User question → Semantic search → LLM response with context → Citations</span>
              </li>
            </ul>
          </div>
        </div>
      </div>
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

function WorkflowCard({
  title,
  description,
  steps,
  stats,
  color,
}: {
  title: string;
  description: string;
  steps: WorkflowStep[];
  stats: { runs: number; avgTime: string; status: string };
  color: string;
}) {
  return (
    <div className="bg-white/60 backdrop-blur-xl rounded-2xl border border-gray-200/50 p-6 hover:shadow-lg transition-all">
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-4">
          <div className={`w-12 h-12 bg-gradient-to-br ${color} rounded-xl flex items-center justify-center text-white shadow-lg`}>
            <Workflow className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 text-lg">{title}</h3>
            <p className="text-sm text-gray-500">{description}</p>
          </div>
        </div>
        <span className="px-3 py-1 rounded-lg text-xs font-medium bg-green-100 text-green-700">
          {stats.status}
        </span>
      </div>

      {/* Steps Visualization */}
      <div className="mb-4 overflow-x-auto">
        <div className="flex items-start gap-3 min-w-max pb-2">
          {steps.map((step, index) => (
            <div key={step.id} className="flex items-start">
              <div className="flex flex-col items-center">
                <div className="w-10 h-10 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600 mb-2">
                  {step.icon}
                </div>
                <div className="text-center" style={{ minWidth: "140px", maxWidth: "140px" }}>
                  <div className="text-xs font-medium text-gray-900 mb-1">{step.name}</div>
                  <div className="text-xs text-gray-500 line-clamp-2">{step.description}</div>
                </div>
              </div>
              {index < steps.length - 1 && (
                <div className="flex items-center px-2 mt-4">
                  <ArrowRight className="w-5 h-5 text-gray-400" />
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Stats */}
      <div className="flex items-center justify-between pt-4 border-t border-gray-200">
        <div className="flex items-center gap-6 text-sm text-gray-600">
          <span className="flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4" />
            {stats.runs} runs
          </span>
          <span className="flex items-center gap-1.5">
            <BarChart3 className="w-4 h-4" />
            {stats.avgTime} avg
          </span>
        </div>
      </div>
    </div>
  );
}
