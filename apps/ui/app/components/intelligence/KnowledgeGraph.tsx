"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, Users, Briefcase, FileText, Hash, TrendingUp, Network, ZoomIn, ZoomOut, Maximize2, Search } from "lucide-react";
import { useEffect, useState, useMemo, useRef } from "react";
import { GRAPH_SERVICE_URL } from "@/lib/config/api-urls";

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

interface GraphStats {
  people: number;
  projects: number;
  documents: number;
  topics: number;
  tasks: number;
  teams: number;
}

// Interactive Network Visualization Component
function NetworkVisualization({ nodes, relationships, getNodeColor }: {
  nodes: EntityNode[];
  relationships: any[];
  getNodeColor: (type: string) => string;
}) {
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [visibleTypes, setVisibleTypes] = useState({
    person: true,
    project: true,
    document: true,
    topic: true,
  });
  const [searchQuery, setSearchQuery] = useState("");
  const svgRef = useRef<SVGSVGElement>(null);

  // Filter nodes by type visibility and search
  const filteredNodes = useMemo(() => {
    return nodes.filter(node => {
      const typeVisible = visibleTypes[node.type];
      const matchesSearch = searchQuery === "" ||
        node.label.toLowerCase().includes(searchQuery.toLowerCase());
      return typeVisible && matchesSearch;
    });
  }, [nodes, visibleTypes, searchQuery]);

  // Group filtered nodes by type for better layout
  const nodesByType = useMemo(() => {
    const groups = {
      person: filteredNodes.filter(n => n.type === 'person'),
      project: filteredNodes.filter(n => n.type === 'project'),
      document: filteredNodes.filter(n => n.type === 'document'),
      topic: filteredNodes.filter(n => n.type === 'topic'),
    };
    return groups;
  }, [filteredNodes]);

  // Create a grouped layout with nodes organized by type
  const nodePositions = useMemo(() => {
    const positions = new Map<string, { x: number; y: number }>();
    const width = 800;
    const height = 600;
    const padding = 100;

    // Define quadrants for each type
    const quadrants = {
      person: { centerX: width * 0.25, centerY: height * 0.25, radius: 80 },
      project: { centerX: width * 0.75, centerY: height * 0.25, radius: 80 },
      document: { centerX: width * 0.25, centerY: height * 0.75, radius: 80 },
      topic: { centerX: width * 0.75, centerY: height * 0.75, radius: 80 },
    };

    // Position nodes by type in quadrants
    Object.entries(nodesByType).forEach(([type, typeNodes]) => {
      const quadrant = quadrants[type as keyof typeof quadrants];
      typeNodes.forEach((node, index) => {
        const angle = (index / Math.max(typeNodes.length, 1)) * 2 * Math.PI;
        positions.set(node.id, {
          x: quadrant.centerX + quadrant.radius * Math.cos(angle),
          y: quadrant.centerY + quadrant.radius * Math.sin(angle),
        });
      });
    });

    return positions;
  }, [filteredNodes, nodesByType]);

  // Zoom and pan handlers
  const handleZoomIn = () => setZoom(prev => Math.min(prev * 1.2, 3));
  const handleZoomOut = () => setZoom(prev => Math.max(prev / 1.2, 0.5));
  const handleResetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isDragging) {
      setPan({
        x: e.clientX - dragStart.x,
        y: e.clientY - dragStart.y,
      });
    }
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? 0.9 : 1.1;
    setZoom(prev => Math.max(0.5, Math.min(3, prev * delta)));
  };

  const toggleType = (type: keyof typeof visibleTypes) => {
    setVisibleTypes(prev => ({ ...prev, [type]: !prev[type] }));
  };

  return (
    <div className="relative w-full h-[700px] bg-gray-950/30 rounded-xl border border-gray-700">
      {/* Controls Overlay */}
      <div className="absolute top-4 left-4 right-4 z-10 flex items-start justify-between gap-4">
        {/* Search */}
        <div className="flex-1 max-w-xs">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search entities..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 bg-gray-800/90 border border-gray-600 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        {/* Type Filters */}
        <div className="flex gap-2">
          {[
            { type: 'person', label: 'People', icon: '👥', color: '#3b82f6' },
            { type: 'project', label: 'Projects', icon: '📁', color: '#a855f7' },
            { type: 'document', label: 'Docs', icon: '📄', color: '#10b981' },
            { type: 'topic', label: 'Topics', icon: '🏷️', color: '#f59e0b' },
          ].map(({ type, label, icon, color }) => (
            <button
              key={type}
              onClick={() => toggleType(type as keyof typeof visibleTypes)}
              className={`px-3 py-2 rounded-lg text-sm font-medium transition-all ${
                visibleTypes[type as keyof typeof visibleTypes]
                  ? 'bg-gray-700 text-white border-2'
                  : 'bg-gray-800/50 text-gray-400 border border-gray-600'
              }`}
              style={{
                borderColor: visibleTypes[type as keyof typeof visibleTypes] ? color : undefined
              }}
            >
              {icon} {label}
            </button>
          ))}
        </div>

        {/* Zoom Controls */}
        <div className="flex gap-2 bg-gray-800/90 rounded-lg p-1 border border-gray-600">
          <button
            onClick={handleZoomOut}
            className="p-2 hover:bg-gray-700 rounded transition-colors"
            title="Zoom Out"
          >
            <ZoomOut className="w-4 h-4 text-white" />
          </button>
          <button
            onClick={handleResetView}
            className="p-2 hover:bg-gray-700 rounded transition-colors"
            title="Reset View"
          >
            <Maximize2 className="w-4 h-4 text-white" />
          </button>
          <button
            onClick={handleZoomIn}
            className="p-2 hover:bg-gray-700 rounded transition-colors"
            title="Zoom In"
          >
            <ZoomIn className="w-4 h-4 text-white" />
          </button>
        </div>
      </div>

      {/* Zoom Level Indicator */}
      <div className="absolute bottom-4 right-4 z-10 bg-gray-800/90 px-3 py-1 rounded-lg border border-gray-600 text-xs text-gray-300">
        Zoom: {(zoom * 100).toFixed(0)}%
      </div>

      {/* SVG Graph */}
      <svg
        ref={svgRef}
        width="100%"
        height="100%"
        viewBox="0 0 800 600"
        className={`${isDragging ? 'cursor-grabbing' : 'cursor-grab'}`}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
      >
        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
        {/* Draw quadrant labels */}
        <g>
          <text x="200" y="30" textAnchor="middle" fill="#3b82f6" fontSize="14" fontWeight="bold">
            👥 People ({nodesByType.person.length})
          </text>
          <text x="600" y="30" textAnchor="middle" fill="#a855f7" fontSize="14" fontWeight="bold">
            📁 Projects ({nodesByType.project.length})
          </text>
          <text x="200" y="590" textAnchor="middle" fill="#10b981" fontSize="14" fontWeight="bold">
            📄 Documents ({nodesByType.document.length})
          </text>
          <text x="600" y="590" textAnchor="middle" fill="#f59e0b" fontSize="14" fontWeight="bold">
            🏷️ Topics ({nodesByType.topic.length})
          </text>
        </g>

        {/* Draw relationships - only show a subset */}
        <g opacity="0.2">
          {relationships.slice(0, 100).map((rel, idx) => {
            const sourcePos = nodePositions.get(rel.source);
            const targetPos = nodePositions.get(rel.target);
            if (!sourcePos || !targetPos) return null;

            return (
              <line
                key={`rel-${idx}`}
                x1={sourcePos.x}
                y1={sourcePos.y}
                x2={targetPos.x}
                y2={targetPos.y}
                stroke="#4b5563"
                strokeWidth="0.5"
              />
            );
          })}
        </g>

        {/* Draw nodes */}
        <g>
          {filteredNodes.map((node) => {
            const pos = nodePositions.get(node.id);
            if (!pos) return null;

            const isHovered = hoveredNode === node.id;
            const radius = 10 + (node.connections / 10); // Size based on connections
            const color = getColorForType(node.type);
            const isTopConnected = node.connections > 20; // Show label for highly connected nodes

            return (
              <g
                key={node.id}
                onMouseEnter={() => setHoveredNode(node.id)}
                onMouseLeave={() => setHoveredNode(null)}
                style={{ cursor: 'pointer' }}
              >
                <circle
                  cx={pos.x}
                  cy={pos.y}
                  r={radius}
                  fill={color}
                  stroke={isHovered ? '#60a5fa' : '#1f2937'}
                  strokeWidth={isHovered ? 3 : 1.5}
                  opacity={isHovered ? 1 : 0.9}
                />
                {/* Show label on hover OR for highly connected nodes */}
                {(isHovered || isTopConnected) && (
                  <>
                    {/* Background for label */}
                    <rect
                      x={pos.x - 40}
                      y={pos.y - radius - 25}
                      width="80"
                      height="18"
                      fill="#1f2937"
                      opacity="0.9"
                      rx="4"
                    />
                    <text
                      x={pos.x}
                      y={pos.y - radius - 13}
                      textAnchor="middle"
                      fill="white"
                      fontSize="10"
                      fontWeight="600"
                      className="pointer-events-none"
                    >
                      {node.label.length > 12 ? node.label.substring(0, 12) + '...' : node.label}
                    </text>
                  </>
                )}
                {/* Connection count */}
                {isHovered && (
                  <text
                    x={pos.x}
                    y={pos.y + 4}
                    textAnchor="middle"
                    fill="white"
                    fontSize="9"
                    fontWeight="bold"
                    className="pointer-events-none"
                  >
                    {node.connections}
                  </text>
                )}
              </g>
            );
          })}
        </g>
        </g>
      </svg>
    </div>
  );
}

function getColorForType(type: string): string {
  switch (type) {
    case "person": return "#3b82f6";
    case "project": return "#a855f7";
    case "document": return "#10b981";
    case "topic": return "#f59e0b";
    default: return "#6b7280";
  }
}

export function KnowledgeGraph({ activities, onClose }: KnowledgeGraphProps) {
  const [nodes, setNodes] = useState<EntityNode[]>([]);
  const [connections, setConnections] = useState<EntityConnection[]>([]);
  const [selectedNode, setSelectedNode] = useState<EntityNode | null>(null);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);
  const [graphStats, setGraphStats] = useState<GraphStats | null>(null);
  const [loadingStats, setLoadingStats] = useState(true);
  const [graphData, setGraphData] = useState<{ nodes: EntityNode[], relationships: any[] } | null>(null);
  const [loadingGraph, setLoadingGraph] = useState(true);

  // Fetch real-time stats from Neo4j
  useEffect(() => {
    async function fetchGraphStats() {
      try {
        setLoadingStats(true);
        const response = await fetch(`${GRAPH_SERVICE_URL}/api/graph/stats`);
        if (response.ok) {
          const data = await response.json();
          const stats = data.stats || data; // Handle both {stats: {...}} and direct object
          console.log('📊 Neo4j Knowledge Graph Stats:', stats);
          setGraphStats({
            people: stats.Person || stats.people || 0,
            projects: stats.Project || stats.projects || 0,
            documents: stats.Document || stats.documents || 0,
            topics: stats.Topic || stats.topics || 0,
            tasks: stats.Task || stats.tasks || 0,
            teams: stats.Team || stats.teams || 0,
          });
        } else {
          console.error('Failed to fetch graph stats:', response.status);
          // Fallback to counting from activities
          setGraphStats(null);
        }
      } catch (error) {
        console.error('Error fetching graph stats:', error);
        // Fallback to counting from activities
        setGraphStats(null);
      } finally {
        setLoadingStats(false);
      }
    }
    fetchGraphStats();
  }, []);

  // Fetch graph visualization data from Neo4j
  useEffect(() => {
    async function fetchGraphVisualization() {
      try {
        setLoadingGraph(true);
        const response = await fetch(`${GRAPH_SERVICE_URL}/api/graph/visualization?limit=30`);
        if (response.ok) {
          const data = await response.json();
          console.log('🔗 Neo4j Graph Visualization Data:', data);

          // Transform Neo4j data to EntityNode format
          const transformedNodes: EntityNode[] = data.nodes.map((node: any) => ({
            id: node.id,
            type: node.type as "person" | "project" | "document" | "topic",
            label: node.label,
            connections: node.connections,
            activities: [] // Not needed for Neo4j visualization
          }));

          setGraphData({
            nodes: transformedNodes,
            relationships: data.relationships || []
          });
        } else {
          console.error('Failed to fetch graph visualization:', response.status);
          setGraphData(null);
        }
      } catch (error) {
        console.error('Error fetching graph visualization:', error);
        setGraphData(null);
      } finally {
        setLoadingGraph(false);
      }
    }
    fetchGraphVisualization();
  }, []);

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

  // Use Neo4j graph data if available, otherwise use activity-based nodes
  const displayNodes = graphData?.nodes || nodes;
  const displayRelationships = graphData?.relationships || connections;

  const topNodes = displayNodes
    .sort((a, b) => b.connections - a.connections)
    .slice(0, 20);

  // Use Neo4j stats if available, otherwise count from activities
  const groupedNodes = graphStats || {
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
                  Discover relationships across {activities?.length || 0} activities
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
            {loadingGraph ? (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <div className="w-16 h-16 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin mb-4"></div>
                <h3 className="text-xl font-semibold text-white mb-2">Loading Knowledge Graph...</h3>
                <p className="text-gray-400 max-w-md">
                  Fetching entities and relationships from Neo4j
                </p>
              </div>
            ) : displayNodes.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <Network className="w-16 h-16 text-gray-600 mb-4" />
                <h3 className="text-xl font-semibold text-white mb-2">No Data Available</h3>
                <p className="text-gray-400 max-w-md">
                  Generate synthetic data from the "My Day" dashboard to populate the knowledge graph with entities and relationships.
                </p>
              </div>
            ) : (
              <>
                {/* Network Graph Visualization */}
                <div className="mb-6">
                  <div className="flex items-center gap-2 mb-4">
                    <Network className="w-5 h-5 text-purple-400" />
                    <h3 className="text-lg font-semibold text-white">
                      Network Graph
                    </h3>
                    <span className="text-xs text-gray-400 ml-auto">
                      Showing {displayNodes.length} nodes, {displayRelationships.length} relationships
                    </span>
                  </div>

                  <NetworkVisualization
                    nodes={displayNodes}
                    relationships={displayRelationships}
                    getNodeColor={getNodeColor}
                  />
                </div>

                {/* Top Connected Entities */}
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
                            (node.connections / Math.max(...displayNodes.map((n) => n.connections))) *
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
              </>
            )}

            {/* Insights - Only show when there's data */}
            {displayNodes.length > 0 && (
              <div className="mt-6 p-4 bg-gradient-to-br from-blue-500/10 to-purple-500/10 border border-blue-500/20 rounded-xl">
              <h3 className="text-lg font-semibold text-white mb-3">
                Knowledge Graph Insights
              </h3>
              <div className="space-y-2 text-sm text-gray-300">
                <p>
                  • <span className="font-semibold text-blue-400">{displayNodes.length}</span> total
                  entities discovered in the knowledge graph
                </p>
                <p>
                  • <span className="font-semibold text-purple-400">{displayRelationships.length}</span>{" "}
                  relationships connecting these entities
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
