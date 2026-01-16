import React, { useState, useCallback, useMemo, useEffect } from 'react';
import {
    ReactFlow,
    Background,
    Controls,
    MiniMap,
    Panel,
    Edge,
    Position,
    Handle,
    NodeProps,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { Maximize2, Download, ThumbsUp, ThumbsDown, ChevronLeft, ChevronRight, Loader2, RefreshCw, Expand, Minimize, XCircle, Database } from "lucide-react";
import { useUser } from '@clerk/nextjs';

// RAG API Configuration
import { RAG_SERVICE_URL } from "@/lib/config/api-urls";
const RAG_API_URL = RAG_SERVICE_URL;

// Types for knowledge graph
interface GraphNode {
    id: string;
    label: string;
    type: string;
    color: string;
    level: number;
    metadata?: Record<string, unknown>;
}

interface GraphEdge {
    id: string;
    source: string;
    target: string;
    label?: string;
}

interface GraphStatistics {
    tree_size: number;
    tree_height?: number;
    total_edges: number;
    leaf_nodes?: number;
    parent_nodes?: number;
    child_nodes?: number;
    nodes_by_level?: Record<number, number>;
    level_names?: Record<number, string>;
    entities?: number;
    relationships?: number;
}

interface KnowledgeGraphData {
    success: boolean;
    nodes: GraphNode[];
    edges: GraphEdge[];
    metadata?: Record<string, unknown>;
    statistics?: GraphStatistics;
    error?: string;
    source?: "neo4j" | "keyword";
}

// Entity type colors for Neo4j-based graph
const ENTITY_TYPE_COLORS: Record<string, { bg: string; hex: string; label: string }> = {
    person: { bg: "bg-[#bfdbfe]", hex: "#bfdbfe", label: "Person" },
    organization: { bg: "bg-[#dbeafe]", hex: "#dbeafe", label: "Organization" },
    concept: { bg: "bg-[#bbf7d0]", hex: "#bbf7d0", label: "Concept" },
    topic: { bg: "bg-[#fde68a]", hex: "#fde68a", label: "Topic" },
    event: { bg: "bg-[#fecaca]", hex: "#fecaca", label: "Event" },
    location: { bg: "bg-[#ddd6fe]", hex: "#ddd6fe", label: "Location" },
    product: { bg: "bg-[#a7f3d0]", hex: "#a7f3d0", label: "Product" },
    technology: { bg: "bg-[#7dd3fc]", hex: "#7dd3fc", label: "Technology" },
    date: { bg: "bg-[#fcd34d]", hex: "#fcd34d", label: "Date" },
    metric: { bg: "bg-[#fca5a5]", hex: "#fca5a5", label: "Metric" },
    root: { bg: "bg-gradient-to-r from-indigo-500 to-purple-600", hex: "#8b5cf6", label: "Root" },
    theme: { bg: "bg-[#bfdbfe]", hex: "#bfdbfe", label: "Theme" },
    subtopic: { bg: "bg-[#bbf7d0]", hex: "#bbf7d0", label: "Subtopic" },
    detail: { bg: "bg-[#f3f4f6]", hex: "#f3f4f6", label: "Detail" },
};

// --- Custom Node Component ---
const MindMapNode = ({ data }: NodeProps) => {
    const { label, color, isExpanded, hasChildren, onToggle, direction, onClick, nodeType: _nodeType } = data as any;

    const handleClick = (e: React.MouseEvent) => {
        if (onClick) {
            e.stopPropagation();
            onClick();
        }
    };

    return (
        <div className="relative group" onClick={handleClick}>
            {hasChildren && (
                <button
                    onClick={(e) => {
                        e.stopPropagation();
                        onToggle?.();
                    }}
                    className={`absolute ${direction === "left" ? "-left-6" : "-right-6"} top-1/2 -translate-y-1/2 w-5 h-5 bg-white border border-gray-200 rounded-full flex items-center justify-center text-blue-500 hover:bg-blue-50 transition-colors z-[100] shadow-sm cursor-pointer`}
                >
                    {isExpanded ? <ChevronLeft size={12} /> : <ChevronRight size={12} />}
                </button>
            )}

            <div
                className={`${color} px-4 py-2 rounded-xl shadow-md border border-black/5 min-w-[120px] max-w-[180px] flex items-center justify-center text-sm font-semibold text-gray-800 transition-all hover:scale-105 hover:shadow-lg cursor-pointer`}
                title={label}
            >
                <span className="truncate">{label}</span>
            </div>

            {/* Handles */}
            <Handle type="target" position={direction === "right" ? Position.Left : Position.Right} className="opacity-0" />
            <Handle type="source" position={direction === "right" ? Position.Right : Position.Left} className="opacity-0" />
        </div>
    );
};

const nodeTypes = {
    mindmap: MindMapNode,
};

interface ArchitectureViewProps {
    onClose?: () => void;
    onExpand?: () => void;
    isModal?: boolean;
    onNodeClick?: (nodeId: string, nodeData: any) => void;
    graphData?: KnowledgeGraphData | null;
    agentId?: string;
    sessionId?: string | null;
    documentId?: string | null; // Filter by specific document
    documentName?: string | null; // Document name to display in header
}

const ArchitectureView: React.FC<ArchitectureViewProps> = ({
    onClose,
    onExpand,
    isModal = true,
    onNodeClick,
    graphData: externalGraphData,
    agentId,
    sessionId,
    documentId,
    documentName,
}) => {
    const { user } = useUser();
    const [expandedNodes, setExpandedNodes] = useState<Set<string>>(new Set(['root']));
    const [graphData, setGraphData] = useState<KnowledgeGraphData | null>(externalGraphData || null);
    const [isLoading, setIsLoading] = useState(!externalGraphData);
    const [error, setError] = useState<string | null>(null);

    // Fetch knowledge graph data from API
    const fetchKnowledgeGraph = useCallback(async () => {
        console.log('[ArchitectureView] 🔍 fetchKnowledgeGraph called, user?.id:', user?.id);
        setIsLoading(true);
        setError(null);

        try {
            const requestBody = {
                user_id: user?.id || 'anonymous',
                max_nodes: 50,
                mode: 'auto',
                ...(documentId ? { document_id: documentId } : {}), // Priority: document_id
                ...(agentId ? { agent_id: agentId } : {}),
                ...(sessionId ? { session_id: sessionId } : {})
            };
            console.log('[ArchitectureView] 📤 Sending request:', requestBody);

            const response = await fetch(`${RAG_API_URL}/api/rag/knowledge-graph`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(requestBody),
            });

            console.log('[ArchitectureView] 📥 Response status:', response.status);

            if (!response.ok) {
                throw new Error('Failed to fetch knowledge graph');
            }

            const data: KnowledgeGraphData = await response.json();
            console.log('[ArchitectureView] 📥 Response data:', {
                success: data.success,
                nodesCount: data.nodes?.length || 0,
                edgesCount: data.edges?.length || 0,
                source: data.source,
                hasError: !!data.error
            });

            if (data.success && data.nodes.length > 0) {
                console.log('[ArchitectureView] ✅ Setting graph data with', data.nodes.length, 'nodes');
                setGraphData(data);
                // Auto-expand root node
                setExpandedNodes(new Set(['root']));
            } else {
                console.log('[ArchitectureView] ❌ No nodes or error:', data.error || 'No data available');
                const errorMsg = data.error || (documentId
                    ? 'No knowledge graph found for this document. The document may still be processing or may not have enough content to generate a graph.'
                    : 'No documents indexed yet. Upload documents to generate a knowledge graph.');
                setError(errorMsg);
            }
        } catch (err) {
            console.error('Error fetching knowledge graph:', err);
            const errorMsg = err instanceof Error ? err.message : 'Failed to load knowledge graph';
            setError(`⚠️ ${errorMsg}. Please try again or check your connection.`);
        } finally {
            setIsLoading(false);
        }
    }, [user, agentId, documentId, sessionId]);

    // Fetch data on mount if not provided externally, or when agentId changes
    useEffect(() => {
        if (!externalGraphData) {
            fetchKnowledgeGraph();
        }
    }, [externalGraphData, fetchKnowledgeGraph, agentId]);

    // Update when external data changes
    useEffect(() => {
        if (externalGraphData) {
            setGraphData(externalGraphData);
            setIsLoading(false);
        }
    }, [externalGraphData]);

    const toggleExpand = useCallback((nodeId: string) => {
        setExpandedNodes((prev) => {
            const next = new Set(prev);
            if (next.has(nodeId)) {
                next.delete(nodeId);
            } else {
                next.add(nodeId);
            }
            return next;
        });
    }, []);

    // Expand all nodes
    const expandAll = useCallback(() => {
        if (graphData) {
            const allNodeIds = new Set(graphData.nodes.map(n => n.id));
            setExpandedNodes(allNodeIds);
        }
    }, [graphData]);

    // Collapse all nodes (keep only root)
    const collapseAll = useCallback(() => {
        setExpandedNodes(new Set(['root']));
    }, []);

    const handleNodeClick = useCallback((nodeId: string, nodeData: any) => {
        if (onNodeClick) {
            // Include the root label (document context) in the node data
            const rootNode = graphData?.nodes.find(n => n.id === 'root');
            const enrichedNodeData = {
                ...nodeData,
                rootLabel: rootNode?.label || 'the knowledge base',
            };
            onNodeClick(nodeId, enrichedNodeData);

            // Close the modal after sending chat request
            if (onClose) {
                console.log('[ArchitectureView] 🔐 Closing modal after node click');
                // Small delay to ensure click is processed
                setTimeout(() => {
                    onClose();
                }, 100);
            }
        }
    }, [onNodeClick, graphData, onClose]);

    // Convert API graph data to React Flow format
    const { flowNodes, flowEdges } = useMemo(() => {
        if (!graphData || !graphData.nodes.length) {
            return { flowNodes: [], flowEdges: [] };
        }

        const nodes: any[] = [];
        const edges: Edge[] = [];

        // Group nodes by level for positioning
        const nodesByLevel: Record<number, GraphNode[]> = {};
        graphData.nodes.forEach(node => {
            const level = node.level || 0;
            if (!nodesByLevel[level]) {
                nodesByLevel[level] = [];
            }
            nodesByLevel[level].push(node);
        });

        // Calculate positions based on level - increased spacing for better visibility
        const xSpacing = 350;
        const ySpacing = 120;

        Object.entries(nodesByLevel).forEach(([levelStr, levelNodes]) => {
            const level = parseInt(levelStr);
            const totalHeight = (levelNodes.length - 1) * ySpacing;
            const startY = -totalHeight / 2;

            levelNodes.forEach((node, index) => {
                const x = level * xSpacing;
                const y = startY + index * ySpacing;

                // Determine if node has children
                const hasChildren = graphData.edges.some(e => e.source === node.id);
                const isExpanded = expandedNodes.has(node.id);

                // For Neo4j graphs (flat structure), show all nodes at level 1
                // For hierarchical graphs, only show nodes connected to expanded parents
                let shouldShow = true; // Default: show all nodes for flat graphs

                // If this is a hierarchical graph (has level 0 nodes), use expand/collapse logic
                const hasRootLevel = graphData.nodes.some(n => (n.level || 0) === 0);
                if (hasRootLevel) {
                    shouldShow = level === 0; // Always show root
                    if (level > 0) {
                        // Check if parent is expanded
                        const parentEdge = graphData.edges.find(e => e.target === node.id);
                        if (parentEdge) {
                            shouldShow = expandedNodes.has(parentEdge.source);
                        }
                    }
                }

                if (shouldShow) {
                    nodes.push({
                        id: node.id,
                        type: 'mindmap',
                        position: { x, y },
                        data: {
                            label: node.label,
                            color: node.color || 'bg-[#bfdbfe]',
                            hasChildren,
                            isExpanded,
                            onToggle: hasChildren ? () => toggleExpand(node.id) : undefined,
                            direction: 'right',
                            nodeType: node.type,
                            onClick: () => handleNodeClick(node.id, node),
                        },
                    });
                }
            });
        });

        // Create edges only for visible nodes
        const visibleNodeIds = new Set(nodes.map(n => n.id));
        const isNeo4jGraph = graphData.source === "neo4j";

        // Use a Set to track added edges and avoid duplicates
        const addedEdgeKeys = new Set<string>();

        graphData.edges.forEach((edge, index) => {
            if (visibleNodeIds.has(edge.source) && visibleNodeIds.has(edge.target)) {
                // Create a unique key for this edge
                const edgeKey = `${edge.source}-${edge.target}-${edge.label || ''}`;

                // Skip if we've already added this edge
                if (addedEdgeKeys.has(edgeKey)) {
                    return;
                }
                addedEdgeKeys.add(edgeKey);

                edges.push({
                    id: `${edge.id}-${index}`, // Make ID unique by adding index
                    source: edge.source,
                    target: edge.target,
                    animated: false,
                    style: { stroke: '#cbd5e1', strokeWidth: 2 },
                    type: 'smoothstep',
                    // Add label for Neo4j relationship edges
                    ...(isNeo4jGraph && edge.label && edge.label !== "RELATED_TO" ? {
                        label: edge.label.replace(/_/g, ' ').toLowerCase(),
                        labelStyle: { fontSize: 10, fill: '#6b7280' },
                        labelBgStyle: { fill: 'white', fillOpacity: 0.8 },
                        labelBgPadding: [4, 2] as [number, number],
                        labelBgBorderRadius: 4,
                    } : {}),
                });
            }
        });

        return { flowNodes: nodes, flowEdges: edges };
    }, [graphData, expandedNodes, toggleExpand, handleNodeClick]);

    // Get title from graph data
    const title = useMemo(() => {
        if (!graphData || !graphData.nodes.length) {
            return 'Knowledge Graph';
        }
        const rootNode = graphData.nodes.find(n => n.id === 'root');
        return rootNode?.label || 'Knowledge Graph';
    }, [graphData]);

    const sourceCount = (graphData?.metadata?.total_documents as number) || graphData?.nodes.filter(n => n.type === 'document').length || 1;

    return (
        <div className={isModal ? "fixed inset-0 z-[100] flex items-center justify-center bg-black/20 backdrop-blur-sm p-8" : "w-full h-full flex flex-col bg-white overflow-hidden p-4"}>
            <div className={isModal ? "w-full h-full bg-white border border-gray-200 rounded-[32px] flex flex-col relative overflow-hidden shadow-2xl animate-in fade-in zoom-in duration-300" : "flex-1 flex flex-col relative"}>

                {/* Header */}
                <div className="flex items-center justify-between p-4 border-b border-gray-50 bg-white/50 backdrop-blur-sm z-20">
                    <div className="space-y-1 flex-1 min-w-0">
                        {!isModal && (
                            <div className="flex items-center gap-2 text-[10px] text-gray-400 font-bold uppercase tracking-wider mb-2">
                                <span className="cursor-pointer hover:text-gray-900 transition-colors">Studio</span>
                                <span>&gt;</span>
                                <span className="text-gray-900">Mindmap</span>
                            </div>
                        )}
                        {/* Document name indicator */}
                        {documentName && (
                            <div className="flex items-center gap-2 mb-1">
                                <div className="px-2 py-1 bg-blue-50 rounded-md">
                                    <p className="text-xs font-medium text-blue-700 truncate max-w-[250px]" title={documentName}>
                                        📄 {documentName}
                                    </p>
                                </div>
                            </div>
                        )}
                        <h2 className={`${isModal ? 'text-xl' : 'text-sm'} font-semibold text-gray-800 tracking-tight truncate max-w-[300px] lg:max-w-none`}>
                            {isLoading ? 'Loading...' : title}
                        </h2>
                        <div className="flex items-center gap-3 text-[10px] text-gray-400 font-medium">
                            <span>Based on {sourceCount} source{sourceCount !== 1 ? 's' : ''}</span>
                        </div>
                    </div>
                    <div className="flex items-center gap-1">
                        {isModal && (
                            <button
                                onClick={onClose}
                                className="w-8 h-8 flex items-center justify-center bg-gray-100 text-gray-500 rounded-full hover:bg-gray-200 hover:text-gray-900 transition-all font-light text-xl"
                            >
                                ×
                            </button>
                        )}
                    </div>
                </div>

                {/* Mind Map Canvas with React Flow */}
                <div className="flex-1 relative bg-[#fcfcfc]">
                    {isLoading ? (
                        <div className="absolute inset-0 flex items-center justify-center">
                            <div className="flex flex-col items-center gap-3">
                                <Loader2 className="w-8 h-8 text-purple-500 animate-spin" />
                                <p className="text-sm text-gray-500">Generating knowledge graph...</p>
                            </div>
                        </div>
                    ) : error ? (
                        <div className="absolute inset-0 flex items-center justify-center">
                            <div className="flex flex-col items-center gap-4 text-center px-6 max-w-md">
                                <div className="p-3 bg-red-50 rounded-full">
                                    <XCircle className="w-8 h-8 text-red-500" />
                                </div>
                                <div>
                                    <p className="text-sm font-medium text-gray-900 mb-1">Unable to Load Knowledge Graph</p>
                                    <p className="text-sm text-gray-600">{error}</p>
                                    {documentName && (
                                        <p className="text-xs text-gray-400 mt-2">Document: {documentName}</p>
                                    )}
                                </div>
                                <button
                                    onClick={fetchKnowledgeGraph}
                                    className="flex items-center gap-2 px-4 py-2 bg-purple-500 text-white rounded-lg text-sm font-medium hover:bg-purple-600 transition-colors"
                                >
                                    <RefreshCw size={14} />
                                    Try Again
                                </button>
                            </div>
                        </div>
                    ) : flowNodes.length === 0 ? (
                        <div className="absolute inset-0 flex items-center justify-center">
                            <div className="flex flex-col items-center gap-3 text-center px-4">
                                <Database className="w-12 h-12 text-gray-300" />
                                <div>
                                    <p className="text-sm font-medium text-gray-600 mb-1">No Knowledge Graph Available</p>
                                    <p className="text-xs text-gray-400">Upload documents to generate a knowledge graph</p>
                                </div>
                            </div>
                        </div>
                    ) : (
                        <ReactFlow
                            nodes={flowNodes}
                            edges={flowEdges}
                            nodeTypes={nodeTypes}
                            fitView
                            fitViewOptions={{ padding: 0.3 }}
                            minZoom={0.1}
                            maxZoom={3}
                            className="cursor-grab active:cursor-grabbing"
                            colorMode="light"
                            proOptions={{ hideAttribution: true }}
                        >
                            <Background color="#f1f5f9" gap={20} />
                            <Controls
                                showInteractive={false}
                                className="bg-white border-gray-100 shadow-lg rounded-xl overflow-hidden"
                                position="bottom-right"
                            />
                            <MiniMap
                                className="bg-white/80 border border-gray-100 rounded-xl shadow-lg"
                                nodeColor={(node) => {
                                    const nodeType = (node.data as { nodeType?: string })?.nodeType?.toLowerCase() || '';
                                    const typeConfig = ENTITY_TYPE_COLORS[nodeType];
                                    if (typeConfig) return typeConfig.hex;

                                    // Fallback to color extraction from bg class
                                    const color = (node.data as { color?: string })?.color;
                                    if (!color) return '#bfdbfe';
                                    const match = color.match(/bg-\[#([a-fA-F0-9]+)\]/);
                                    return match ? `#${match[1]}` : '#bfdbfe';
                                }}
                                maskColor="rgba(0, 0, 0, 0.1)"
                                position="bottom-right"
                                style={{ marginBottom: 60 }}
                            />

                            {/* Expand/Collapse Controls */}
                            <Panel position="top-left" className="m-4">
                                <div className="bg-white/90 backdrop-blur-sm border border-gray-100 rounded-xl p-2 shadow-lg flex gap-2">
                                    <button
                                        onClick={expandAll}
                                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                                        title="Expand all nodes"
                                    >
                                        <Expand size={14} />
                                        Expand All
                                    </button>
                                    <button
                                        onClick={collapseAll}
                                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                                        title="Collapse all nodes"
                                    >
                                        <Minimize size={14} />
                                        Collapse
                                    </button>
                                </div>
                            </Panel>

                            {/* Statistics Panel */}
                            {graphData?.statistics && (
                                <Panel position="top-right" className="m-4">
                                    <div className="bg-white/90 backdrop-blur-sm border border-gray-100 rounded-xl p-3 shadow-lg max-w-[220px]">
                                        <div className="flex items-center justify-between mb-2">
                                            <h4 className="text-[10px] font-bold text-gray-500 uppercase tracking-wider">Graph Stats</h4>
                                            {graphData.source === "neo4j" && (
                                                <span className="text-[9px] bg-purple-100 text-purple-600 px-1.5 py-0.5 rounded font-medium">Neo4j</span>
                                            )}
                                        </div>
                                        <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px]">
                                            {graphData.source === "neo4j" ? (
                                                <>
                                                    <span className="text-gray-500">Entities:</span>
                                                    <span className="font-semibold text-purple-600">{graphData.statistics.entities || graphData.statistics.tree_size}</span>
                                                    <span className="text-gray-500">Relationships:</span>
                                                    <span className="font-semibold text-blue-600">{graphData.statistics.relationships || graphData.statistics.total_edges}</span>
                                                </>
                                            ) : (
                                                <>
                                                    <span className="text-gray-500">Tree Size:</span>
                                                    <span className="font-semibold text-gray-700">{graphData.statistics.tree_size}</span>
                                                    {graphData.statistics.tree_height && (
                                                        <>
                                                            <span className="text-gray-500">Tree Height:</span>
                                                            <span className="font-semibold text-gray-700">{graphData.statistics.tree_height}</span>
                                                        </>
                                                    )}
                                                    <span className="text-gray-500">Edges:</span>
                                                    <span className="font-semibold text-gray-700">{graphData.statistics.total_edges}</span>
                                                    {graphData.statistics.leaf_nodes && (
                                                        <>
                                                            <span className="text-gray-500">Leaf Nodes:</span>
                                                            <span className="font-semibold text-green-600">{graphData.statistics.leaf_nodes}</span>
                                                        </>
                                                    )}
                                                </>
                                            )}
                                        </div>
                                        {graphData.statistics.nodes_by_level && (
                                            <div className="mt-2 pt-2 border-t border-gray-100">
                                                <h5 className="text-[9px] font-bold text-gray-400 uppercase mb-1">By Level</h5>
                                                <div className="flex flex-wrap gap-1">
                                                    {Object.entries(graphData.statistics.nodes_by_level).map(([level, count]) => (
                                                        <span key={level} className="text-[10px] bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full">
                                                            L{level}: {count}
                                                        </span>
                                                    ))}
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                </Panel>
                            )}

                            {/* Entity Type Legend (for Neo4j graphs) */}
                            {graphData?.source === "neo4j" && graphData?.nodes.length > 0 && (
                                <Panel position="bottom-right" className="m-4 mb-32">
                                    <div className="bg-white/90 backdrop-blur-sm border border-gray-100 rounded-xl p-3 shadow-lg">
                                        <h4 className="text-[10px] font-bold text-gray-500 uppercase tracking-wider mb-2">Entity Types</h4>
                                        <div className="flex flex-wrap gap-1.5 max-w-[200px]">
                                            {/* Show only entity types present in current graph */}
                                            {Array.from(new Set(graphData.nodes.map(n => n.type.toLowerCase()))).map(type => {
                                                const config = ENTITY_TYPE_COLORS[type];
                                                if (!config) return null;
                                                return (
                                                    <div key={type} className="flex items-center gap-1.5">
                                                        <div className={`w-3 h-3 rounded ${config.bg}`} />
                                                        <span className="text-[10px] text-gray-600">{config.label}</span>
                                                    </div>
                                                );
                                            })}
                                        </div>
                                    </div>
                                </Panel>
                            )}

                            {/* Custom Bottom UI */}
                            <Panel position="bottom-left" className="m-6 flex gap-3">
                                <button className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-100 rounded-xl text-xs font-semibold text-gray-600 shadow-sm hover:bg-gray-50 transition-all">
                                    <ThumbsUp size={16} className="text-gray-400" />
                                    Good content
                                </button>
                                <button className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-100 rounded-xl text-xs font-semibold text-gray-600 shadow-sm hover:bg-gray-50 transition-all">
                                    <ThumbsDown size={16} className="text-gray-400" />
                                    Bad content
                                </button>
                            </Panel>

                            <Panel position="bottom-center" className="mb-2">
                                <p className="text-[10px] text-gray-400 font-medium">Click nodes to ask about them • Drag to pan • Scroll to zoom • Use controls to navigate</p>
                            </Panel>
                        </ReactFlow>
                    )}
                </div>
            </div>
        </div>
    );
};

export default ArchitectureView;
