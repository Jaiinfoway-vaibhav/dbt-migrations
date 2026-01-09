"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, Users, Briefcase, FileText, Hash, TrendingUp, Network } from "lucide-react";
import { useEffect, useState } from "react";

interface KnowledgeGraphProps {
  activities: any[];
  onClose: () => void;
}

interface EntityNode {
  id: string;
  type: "person" | "project" | "document" | "topic";
  label: string;
  connections: number;
  activities: string[];
}

interface EntityConnection {
  source: string;
  target: string;
  strength: number;
  type: string;
}

export function KnowledgeGraph({ activities, onClose }: KnowledgeGraphProps) {
  const [nodes, setNodes] = useState<EntityNode[]>([]);
  const [connections, setConnections] = useState<EntityConnection[]>([]);
  const [selectedNode, setSelectedNode] = useState<EntityNode | null>(null);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);

  useEffect(() => {
    buildGraph();
  }, [activities]);

  const buildGraph = () => {
    // Validate activities is an array
    if (!Array.isArray(activities) || activities.length === 0) {
      setNodes([]);
      setConnections([]);
      return;
    }

    // Extract entities from activities
    const entityMap = new Map<string, EntityNode>();
    const connectionMap = new Map<string, EntityConnection>();

    activities.forEach((activity) => {
      // Handle both nested and flat entity structures
      const entities = activity.entities || {};
      const data = activity.data || {};
      const activityId = activity.activity_id || activity.id;

      // Debug: Log first activity to see structure
      if (activities.indexOf(activity) === 0) {
        console.log('Activity structure:', activity);
        console.log('Entities:', entities);
        console.log('Data:', data);
      }

      // Process people (handle both string arrays and object arrays)
      (entities.people || []).forEach((person: any) => {
        // Handle both string and object formats
        const personName = typeof person === 'string' ? person : (person?.name || person?.email || '');
        if (!personName || personName.trim() === "") return;

        const personId = `person_${personName}`;
        if (!entityMap.has(personId)) {
          entityMap.set(personId, {
            id: personId,
            type: "person",
            label: personName,
            connections: 0,
            activities: [],
          });
        }
        entityMap.get(personId)!.activities.push(activityId);
      });

      // Process projects (handle both string arrays and object arrays)
      (entities.projects || []).forEach((project: any) => {
        const projectName = typeof project === 'string' ? project : (project?.name || '');
        if (!projectName || projectName.trim() === "") return;

        const projectId = `project_${projectName}`;
        if (!entityMap.has(projectId)) {
          entityMap.set(projectId, {
            id: projectId,
            type: "project",
            label: projectName,
            connections: 0,
            activities: [],
          });
        }
        entityMap.get(projectId)!.activities.push(activityId);
      });

      // Process documents (handle both string arrays and object arrays)
      (entities.documents || []).forEach((doc: any) => {
        const docName = typeof doc === 'string' ? doc : (doc?.name || doc?.id || '');
        if (!docName || docName.trim() === "") return;

        const docId = `document_${docName}`;
        if (!entityMap.has(docId)) {
          entityMap.set(docId, {
            id: docId,
            type: "document",
            label: docName.length > 30 ? docName.substring(0, 30) + "..." : docName,
            connections: 0,
            activities: [],
          });
        }
        entityMap.get(docId)!.activities.push(activityId);
      });

      // Process topics (handle both string arrays and object arrays)
      (entities.topics || []).forEach((topic: any) => {
        const topicName = typeof topic === 'string' ? topic : (topic?.name || '');
        if (!topicName || topicName.trim() === "") return;

        const topicId = `topic_${topicName}`;
        if (!entityMap.has(topicId)) {
          entityMap.set(topicId, {
            id: topicId,
            type: "topic",
            label: topicName,
            connections: 0,
            activities: [],
          });
        }
        entityMap.get(topicId)!.activities.push(activityId);
      });

      // Create connections between entities in the same activity
      const activityEntities = [
        ...(entities.people || []).map((p: any) => {
          const name = typeof p === 'string' ? p : (p?.name || p?.email || '');
          return `person_${name}`;
        }),
        ...(entities.projects || []).map((p: any) => {
          const name = typeof p === 'string' ? p : (p?.name || '');
          return `project_${name}`;
        }),
        ...(entities.documents || []).map((d: any) => {
          const name = typeof d === 'string' ? d : (d?.name || d?.id || '');
          return `document_${name}`;
        }),
        ...(entities.topics || []).map((t: any) => {
          const name = typeof t === 'string' ? t : (t?.name || '');
          return `topic_${name}`;
        }),
      ].filter((e) => e.split("_")[1] && e.split("_")[1].trim() !== "");

      for (let i = 0; i < activityEntities.length; i++) {
        for (let j = i + 1; j < activityEntities.length; j++) {
          const source = activityEntities[i];
          const target = activityEntities[j];
          const connectionId = [source, target].sort().join("_");

          if (!connectionMap.has(connectionId)) {
            connectionMap.set(connectionId, {
              source,
              target,
              strength: 1,
              type: "collaborated",
            });
          } else {
            connectionMap.get(connectionId)!.strength++;
          }

          // Update connection counts
          if (entityMap.has(source)) {
            entityMap.get(source)!.connections++;
          }
          if (entityMap.has(target)) {
            entityMap.get(target)!.connections++;
          }
        }
      }
    });

    setNodes(Array.from(entityMap.values()));
    setConnections(Array.from(connectionMap.values()));
  };

  const getNodeColor = (type: string) => {
    switch (type) {
      case "person":
        return "from-blue-500 to-blue-600";
      case "project":
        return "from-purple-500 to-purple-600";
      case "document":
        return "from-green-500 to-green-600";
      case "topic":
        return "from-orange-500 to-orange-600";
      default:
        return "from-gray-500 to-gray-600";
    }
  };

  const getNodeIcon = (type: string) => {
    switch (type) {
      case "person":
        return <Users className="w-4 h-4" />;
      case "project":
        return <Briefcase className="w-4 h-4" />;
      case "document":
        return <FileText className="w-4 h-4" />;
      case "topic":
        return <Hash className="w-4 h-4" />;
      default:
        return null;
    }
  };

  const topNodes = nodes
    .sort((a, b) => b.connections - a.connections)
    .slice(0, 20);

  const groupedNodes = {
    people: nodes.filter((n) => n.type === "person").length,
    projects: nodes.filter((n) => n.type === "project").length,
    documents: nodes.filter((n) => n.type === "document").length,
    topics: nodes.filter((n) => n.type === "topic").length,
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20 }}
          animate={{ scale: 1, y: 0 }}
          exit={{ scale: 0.9, y: 20 }}
          onClick={(e) => e.stopPropagation()}
          className="bg-gradient-to-br from-gray-900 via-gray-800 to-gray-900 rounded-2xl shadow-2xl w-full max-w-6xl max-h-[90vh] overflow-hidden border border-gray-700"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-700">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-gradient-to-br from-purple-500 to-blue-600 rounded-lg">
                <Network className="w-6 h-6 text-white" />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-white">Knowledge Graph</h2>
                <p className="text-sm text-gray-400">
                  Discover relationships across {activities.length} activities
                </p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-gray-700 rounded-lg transition-colors"
            >
              <X className="w-6 h-6 text-gray-400" />
            </button>
          </div>

          {/* Stats */}
          <div className="grid grid-cols-4 gap-4 p-6 border-b border-gray-700">
            <div className="bg-gradient-to-br from-blue-500/10 to-blue-600/10 border border-blue-500/20 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Users className="w-5 h-5 text-blue-400" />
                <span className="text-sm text-gray-400">People</span>
              </div>
              <div className="text-3xl font-bold text-white">{groupedNodes.people}</div>
            </div>

            <div className="bg-gradient-to-br from-purple-500/10 to-purple-600/10 border border-purple-500/20 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Briefcase className="w-5 h-5 text-purple-400" />
                <span className="text-sm text-gray-400">Projects</span>
              </div>
              <div className="text-3xl font-bold text-white">{groupedNodes.projects}</div>
            </div>

            <div className="bg-gradient-to-br from-green-500/10 to-green-600/10 border border-green-500/20 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <FileText className="w-5 h-5 text-green-400" />
                <span className="text-sm text-gray-400">Documents</span>
              </div>
              <div className="text-3xl font-bold text-white">{groupedNodes.documents}</div>
            </div>

            <div className="bg-gradient-to-br from-orange-500/10 to-orange-600/10 border border-orange-500/20 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Hash className="w-5 h-5 text-orange-400" />
                <span className="text-sm text-gray-400">Topics</span>
              </div>
              <div className="text-3xl font-bold text-white">{groupedNodes.topics}</div>
            </div>
          </div>

          {/* Graph Content */}
          <div className="p-6 overflow-y-auto max-h-[calc(90vh-300px)]">
            {nodes.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <Network className="w-16 h-16 text-gray-600 mb-4" />
                <h3 className="text-xl font-semibold text-white mb-2">No Data Available</h3>
                <p className="text-gray-400 max-w-md">
                  Generate synthetic data from the "My Day" dashboard to populate the knowledge graph with entities and relationships.
                </p>
              </div>
            ) : (
              <div className="mb-6">
                <div className="flex items-center gap-2 mb-4">
                  <TrendingUp className="w-5 h-5 text-yellow-400" />
                  <h3 className="text-lg font-semibold text-white">
                    Top Connected Entities
                  </h3>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {topNodes.map((node) => (
                  <motion.div
                    key={node.id}
                    whileHover={{ scale: 1.02 }}
                    onMouseEnter={() => setHoveredNode(node.id)}
                    onMouseLeave={() => setHoveredNode(null)}
                    onClick={() => setSelectedNode(node)}
                    className={`cursor-pointer p-4 rounded-xl border transition-all ${
                      hoveredNode === node.id
                        ? "border-blue-500 bg-blue-500/10"
                        : "border-gray-700 bg-gray-800/50"
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div
                        className={`p-2 bg-gradient-to-br ${getNodeColor(
                          node.type
                        )} rounded-lg`}
                      >
                        {getNodeIcon(node.type)}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-white truncate">
                          {node.label}
                        </div>
                        <div className="text-sm text-gray-400 capitalize">
                          {node.type}
                        </div>
                        <div className="flex items-center gap-4 mt-2">
                          <div className="text-xs text-gray-500">
                            <span className="font-semibold text-blue-400">
                              {node.connections}
                            </span>{" "}
                            connections
                          </div>
                          <div className="text-xs text-gray-500">
                            <span className="font-semibold text-green-400">
                              {node.activities.length}
                            </span>{" "}
                            activities
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Connection strength indicator */}
                    <div className="mt-3 w-full bg-gray-700 rounded-full h-1.5">
                      <div
                        className={`h-1.5 rounded-full bg-gradient-to-r ${getNodeColor(
                          node.type
                        )}`}
                        style={{
                          width: `${Math.min(
                            (node.connections / Math.max(...nodes.map((n) => n.connections))) *
                              100,
                            100
                          )}%`,
                        }}
                      />
                    </div>
                  </motion.div>
                  ))}
                </div>
              </div>
            )}

            {/* Insights - Only show when there's data */}
            {nodes.length > 0 && (
              <div className="mt-6 p-4 bg-gradient-to-br from-blue-500/10 to-purple-500/10 border border-blue-500/20 rounded-xl">
              <h3 className="text-lg font-semibold text-white mb-3">
                Knowledge Graph Insights
              </h3>
              <div className="space-y-2 text-sm text-gray-300">
                <p>
                  • <span className="font-semibold text-blue-400">{nodes.length}</span> total
                  entities discovered across your activities
                </p>
                <p>
                  • <span className="font-semibold text-purple-400">{connections.length}</span>{" "}
                  relationships identified between entities
                </p>
                {topNodes.length > 0 && (
                  <p>
                    • Most connected entity:{" "}
                    <span className="font-semibold text-green-400">
                      {topNodes[0].label}
                    </span>{" "}
                    ({topNodes[0].type}) with {topNodes[0].connections} connections
                  </p>
                )}
                <p className="text-xs text-gray-500 mt-3 pt-3 border-t border-gray-700">
                  💡 This knowledge graph helps you discover hidden patterns, collaboration
                  networks, and frequently referenced topics across your work.
                </p>
              </div>
              </div>
            )}
          </div>

          {/* Selected Node Detail */}
          {selectedNode && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="absolute bottom-6 left-6 right-6 bg-gray-800 border border-gray-700 rounded-xl p-4 shadow-xl"
            >
              <div className="flex items-start justify-between">
                <div className="flex items-start gap-3 flex-1">
                  <div
                    className={`p-2 bg-gradient-to-br ${getNodeColor(
                      selectedNode.type
                    )} rounded-lg`}
                  >
                    {getNodeIcon(selectedNode.type)}
                  </div>
                  <div className="flex-1">
                    <h4 className="font-semibold text-white">{selectedNode.label}</h4>
                    <p className="text-sm text-gray-400 capitalize">{selectedNode.type}</p>
                    <div className="mt-2 flex gap-4 text-xs text-gray-500">
                      <span>
                        {selectedNode.connections} connections across{" "}
                        {selectedNode.activities.length} activities
                      </span>
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => setSelectedNode(null)}
                  className="p-1 hover:bg-gray-700 rounded"
                >
                  <X className="w-4 h-4 text-gray-400" />
                </button>
              </div>
            </motion.div>
          )}
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
