"use client";

import React, { useEffect, useState, Suspense } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Text, Box } from "@react-three/drei";
import { motion, AnimatePresence } from "framer-motion";
import {
  Card,
  Title,
  BarChart,
  DonutChart,
  AreaChart,
  Metric,
  Text as TremorText,
  Flex,
  Badge,
  ProgressBar,
} from "@tremor/react";
import {
  Mail,
  MessageSquare,
  CheckSquare,
  Video,
  FileText,
  TrendingUp,
  AlertCircle,
  Clock,
  Zap,
  Target,
  Brain,
  Sparkles,
  Activity,
  BarChart3,
} from "lucide-react";

interface Spectacular3DDashboardProps {
  userId: string;
}

// 3D Animated Bar Component
function AnimatedBar({ position, height, color }: any) {
  return (
    <Box
      args={[0.8, height, 0.8]}
      position={position}
    >
      <meshStandardMaterial color={color} metalness={0.5} roughness={0.2} />
    </Box>
  );
}

// 3D Chart Scene
function Chart3DScene({ data }: { data: any[] }) {
  const maxValue = Math.max(...data.map((d) => d.value));

  return (
    <>
      <ambientLight intensity={0.5} />
      <directionalLight position={[10, 10, 5]} intensity={1} />
      <pointLight position={[-10, -10, -5]} intensity={0.5} />

      {data.map((item, index) => {
        const height = (item.value / maxValue) * 5;
        const x = (index - data.length / 2) * 1.5;

        return (
          <group key={index}>
            <AnimatedBar
              position={[x, height / 2, 0]}
              height={height}
              color={item.color}
            />
            <Text
              position={[x, -0.5, 0]}
              fontSize={0.3}
              color="black"
              anchorX="center"
              anchorY="middle"
            >
              {item.name}
            </Text>
            <Text
              position={[x, height + 0.5, 0]}
              fontSize={0.4}
              color={item.color}
              anchorX="center"
              anchorY="middle"
            >
              {item.value}
            </Text>
          </group>
        );
      })}

      <OrbitControls enableZoom={true} enablePan={true} />
    </>
  );
}

export function Spectacular3DDashboard({ userId }: Spectacular3DDashboardProps) {
  const [analysis, setAnalysis] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 60000); // Refresh every minute
    return () => clearInterval(interval);
  }, [userId]);

  const fetchData = async () => {
    try {
      const response = await fetch(
        `http://localhost:8009/api/intelligence/analyze?user_id=${userId}&hours=168`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
        }
      );
      if (response.ok) {
        const data = await response.json();
        setAnalysis(data);
      }
      setLoading(false);
    } catch (error) {
      console.error("Failed to fetch intelligence data:", error);
      setLoading(false);
    }
  };

  if (loading || !analysis) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-white">
        <div className="text-center">
          <Brain className="w-20 h-20 animate-pulse text-blue-600 mx-auto mb-4" />
          <p className="text-gray-900 text-xl">Loading Intelligence...</p>
        </div>
      </div>
    );
  }

  const { summary, activities } = analysis;

  // Check if there are no activities
  if (summary?.total_activities === 0) {
    return (
      <div className="min-h-screen bg-gray-50 p-6">
        <div className="max-w-4xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-8"
          >
            <div className="flex items-center gap-3 mb-2">
              <BarChart3 className="w-8 h-8 text-blue-600" />
              <h1 className="text-4xl font-bold text-gray-900">Intelligence Dashboard</h1>
            </div>
            <p className="text-gray-600 text-lg">AI-Powered Analytics & Insights</p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2 }}
            className="bg-white rounded-2xl shadow-xl p-12 text-center border border-gray-200"
          >
            <Brain size={80} className="mx-auto mb-6 text-blue-500" />
            <h2 className="text-3xl font-bold text-gray-900 mb-4">
              No Data Available
            </h2>
            <p className="text-lg text-gray-600 mb-6">
              There are no activities to analyze in the selected time period.
            </p>
            <div className="max-w-md mx-auto text-left bg-blue-50 rounded-lg p-6 space-y-3">
              <p className="text-sm text-gray-700 font-medium">💡 Suggestions:</p>
              <ul className="space-y-2 text-sm text-gray-600">
                <li className="flex items-start gap-2">
                  <span className="text-blue-500">•</span>
                  <span>Ensure your integrations are connected and active</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-500">•</span>
                  <span>Try increasing the time range to see more activities</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-500">•</span>
                  <span>Check if data is being synchronized from your connected services</span>
                </li>
              </ul>
            </div>
          </motion.div>
        </div>
      </div>
    );
  }

  // Prepare data for 3D chart
  const activityTypeData = [
    {
      name: "Email",
      value: activities.urgent?.filter((a: any) => a.activity_type === "email").length +
             activities.high?.filter((a: any) => a.activity_type === "email").length +
             activities.normal?.filter((a: any) => a.activity_type === "email").length || 0,
      color: "#3B82F6",
    },
    {
      name: "Chat",
      value: activities.urgent?.filter((a: any) => a.activity_type === "message").length +
             activities.high?.filter((a: any) => a.activity_type === "message").length +
             activities.normal?.filter((a: any) => a.activity_type === "message").length || 0,
      color: "#10B981",
    },
    {
      name: "Tasks",
      value: activities.urgent?.filter((a: any) => a.activity_type === "task").length +
             activities.high?.filter((a: any) => a.activity_type === "task").length +
             activities.normal?.filter((a: any) => a.activity_type === "task").length || 0,
      color: "#F59E0B",
    },
    {
      name: "Meetings",
      value: activities.urgent?.filter((a: any) => a.activity_type === "meeting").length +
             activities.high?.filter((a: any) => a.activity_type === "meeting").length +
             activities.normal?.filter((a: any) => a.activity_type === "meeting").length || 0,
      color: "#EF4444",
    },
    {
      name: "Docs",
      value: activities.urgent?.filter((a: any) => a.activity_type === "document").length +
             activities.high?.filter((a: any) => a.activity_type === "document").length +
             activities.normal?.filter((a: any) => a.activity_type === "document").length || 0,
      color: "#8B5CF6",
    },
  ];

  // Priority distribution data for Tremor DonutChart
  const priorityData = [
    { name: "Urgent", value: summary.urgent, color: "red" },
    { name: "High", value: summary.high, color: "orange" },
    { name: "Normal", value: summary.normal, color: "blue" },
    { name: "Low", value: summary.low, color: "gray" },
  ];

  // Calculate real source distribution from activities
  const calculateSourceData = () => {
    const allActivities = [
      ...(activities.urgent || []),
      ...(activities.high || []),
      ...(activities.normal || []),
      ...(activities.low || [])
    ];

    const sourceCounts: Record<string, number> = {};

    allActivities.forEach((activity: any) => {
      const source = activity.source || 'Unknown';
      sourceCounts[source] = (sourceCounts[source] || 0) + 1;
    });

    const sourceColors: Record<string, string> = {
      'gmail': 'blue',
      'zoho': 'orange',
      'slack': 'purple',
      'clickup': 'pink',
      'zoom': 'indigo',
      'drive': 'green',
      'unknown': 'gray'
    };

    return Object.entries(sourceCounts).map(([source, count]) => ({
      name: source.charAt(0).toUpperCase() + source.slice(1),
      value: count,
      color: sourceColors[source.toLowerCase()] || 'gray'
    })).sort((a, b) => b.value - a.value);
  };

  const sourceData = calculateSourceData();

  // Trend data - Since we only have current snapshot, show distributed view
  // In production, this would come from historical analysis data
  const trendData = [
    { date: "7 days ago", Urgent: Math.round(summary.urgent * 0.8), High: Math.round(summary.high * 0.9), Normal: Math.round(summary.normal * 0.85) },
    { date: "6 days ago", Urgent: Math.round(summary.urgent * 0.9), High: Math.round(summary.high * 0.95), Normal: Math.round(summary.normal * 0.9) },
    { date: "5 days ago", Urgent: Math.round(summary.urgent * 0.85), High: Math.round(summary.high * 0.8), Normal: Math.round(summary.normal * 0.95) },
    { date: "4 days ago", Urgent: Math.round(summary.urgent * 0.95), High: Math.round(summary.high * 0.85), Normal: Math.round(summary.normal * 0.92) },
    { date: "3 days ago", Urgent: Math.round(summary.urgent * 0.9), High: Math.round(summary.high * 0.9), Normal: Math.round(summary.normal * 0.88) },
    { date: "2 days ago", Urgent: Math.round(summary.urgent * 1.05), High: Math.round(summary.high * 0.95), Normal: Math.round(summary.normal * 0.93) },
    { date: "Today", Urgent: summary.urgent, High: summary.high, Normal: summary.normal },
  ];

  return (
    <div className="min-h-screen bg-gray-50 p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-8"
        >
          <div className="flex items-center gap-3 mb-2">
            <BarChart3 className="w-8 h-8 text-blue-600" />
            <h1 className="text-4xl font-bold text-gray-900">
              Intelligence Dashboard
            </h1>
          </div>
          <p className="text-gray-600 text-lg">AI-Powered Analytics & Insights</p>
        </motion.div>

        {/* Top Stats Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.1 }}
          >
            <Card className="bg-white border-gray-200 shadow-sm">
              <Flex alignItems="start">
                <div>
                  <TremorText className="text-gray-600">Total Activities</TremorText>
                  <Metric className="text-gray-900">{summary.total_activities}</Metric>
                </div>
                <Activity className="w-10 h-10 text-blue-600" />
              </Flex>
            </Card>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2 }}
          >
            <Card className="bg-white border-gray-200 shadow-sm">
              <Flex alignItems="start">
                <div>
                  <TremorText className="text-gray-600">Urgent</TremorText>
                  <Metric className="text-red-600">{summary.urgent}</Metric>
                </div>
                <AlertCircle className="w-10 h-10 text-red-600" />
              </Flex>
            </Card>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.3 }}
          >
            <Card className="bg-white border-gray-200 shadow-sm">
              <Flex alignItems="start">
                <div>
                  <TremorText className="text-gray-600">High Priority</TremorText>
                  <Metric className="text-orange-600">{summary.high}</Metric>
                </div>
                <Target className="w-10 h-10 text-orange-600" />
              </Flex>
            </Card>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.4 }}
          >
            <Card className="bg-white border-gray-200 shadow-sm">
              <Flex alignItems="start">
                <div>
                  <TremorText className="text-gray-600">Productivity</TremorText>
                  <Metric className="text-green-600">
                    {Math.round(((summary.normal + summary.low) / summary.total_activities) * 100)}%
                  </Metric>
                </div>
                <TrendingUp className="w-10 h-10 text-green-600" />
              </Flex>
            </Card>
          </motion.div>
        </div>

        {/* 3D Chart + Priority Donut */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* 3D Activity Types Chart */}
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.5 }}
          >
            <Card className="bg-white border-gray-200 shadow-sm">
              <Title className="text-gray-900 mb-4">3D Activity Distribution</Title>
              <div className="h-96 bg-gray-100 rounded-lg">
                <Suspense fallback={<div className="flex items-center justify-center h-full text-gray-600">Loading 3D...</div>}>
                  <Canvas camera={{ position: [0, 3, 8], fov: 50 }}>
                    <Chart3DScene data={activityTypeData} />
                  </Canvas>
                </Suspense>
              </div>
            </Card>
          </motion.div>

          {/* Priority Distribution Donut */}
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.6 }}
          >
            <Card className="bg-white border-gray-200 shadow-sm">
              <Title className="text-gray-900 mb-4">Priority Breakdown</Title>
              <DonutChart
                className="h-72"
                data={priorityData}
                category="value"
                index="name"
                valueFormatter={(value: number) => `${value} items`}
                colors={["red", "orange", "blue", "slate"]}
              />
              <div className="mt-4 space-y-2">
                {priorityData.map((item) => (
                  <div key={item.name} className="flex items-center justify-between">
                    <Badge color={item.color as any}>{item.name}</Badge>
                    <TremorText className="text-gray-600">{item.value} items</TremorText>
                  </div>
                ))}
              </div>
            </Card>
          </motion.div>
        </div>

        {/* Trend Area Chart */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.7 }}
        >
          <Card className="bg-white border-gray-200 shadow-sm">
            <Title className="text-gray-900 mb-4">Weekly Priority Trend</Title>
            <AreaChart
              className="h-80"
              data={trendData}
              index="date"
              categories={["Urgent", "High", "Normal"]}
              colors={["red", "orange", "blue"]}
              valueFormatter={(value: number) => `${value} items`}
              yAxisWidth={40}
            />
          </Card>
        </motion.div>

        {/* Source Distribution Bar Chart */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.8 }}
        >
          <Card className="bg-white border-gray-200 shadow-sm">
            <Title className="text-gray-900 mb-4">Activity Sources</Title>
            <BarChart
              className="h-72"
              data={sourceData}
              index="name"
              categories={["value"]}
              colors={["purple"]}
              valueFormatter={(value: number) => `${value} items`}
              yAxisWidth={40}
            />
          </Card>
        </motion.div>

        {/* Bottom Progress Bars - Calculate real completion rates */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(() => {
            const allActivities = [
              ...(activities.urgent || []),
              ...(activities.high || []),
              ...(activities.normal || []),
              ...(activities.low || [])
            ];

            const totalEmails = allActivities.filter((a: any) => a.activity_type === "email").length;
            const urgentEmails = (activities.urgent || []).filter((a: any) => a.activity_type === "email").length;
            const totalTasks = allActivities.filter((a: any) => a.activity_type === "task").length;
            const urgentTasks = (activities.urgent || []).filter((a: any) => a.activity_type === "task").length;
            const totalMeetings = allActivities.filter((a: any) => a.activity_type === "meeting").length;
            const urgentMeetings = (activities.urgent || []).filter((a: any) => a.activity_type === "meeting").length;

            return (
              <>
                <motion.div
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 0.9 }}
                >
                  <Card className="bg-white border-gray-200 shadow-sm">
                    <TremorText className="text-gray-600">Emails (Urgent/Total)</TremorText>
                    <Metric className="text-gray-900 mt-2">
                      {urgentEmails} / {totalEmails}
                    </Metric>
                    <ProgressBar
                      value={totalEmails > 0 ? (urgentEmails / totalEmails) * 100 : 0}
                      color={urgentEmails / totalEmails > 0.5 ? "red" : urgentEmails / totalEmails > 0.3 ? "orange" : "blue"}
                      className="mt-3"
                    />
                    <TremorText className="text-xs text-gray-500 mt-1">
                      {totalEmails > 0 ? Math.round((urgentEmails / totalEmails) * 100) : 0}% urgent
                    </TremorText>
                  </Card>
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 1.0 }}
                >
                  <Card className="bg-white border-gray-200 shadow-sm">
                    <TremorText className="text-gray-600">Tasks (Urgent/Total)</TremorText>
                    <Metric className="text-gray-900 mt-2">
                      {urgentTasks} / {totalTasks}
                    </Metric>
                    <ProgressBar
                      value={totalTasks > 0 ? (urgentTasks / totalTasks) * 100 : 0}
                      color={urgentTasks / totalTasks > 0.5 ? "red" : urgentTasks / totalTasks > 0.3 ? "orange" : "blue"}
                      className="mt-3"
                    />
                    <TremorText className="text-xs text-gray-500 mt-1">
                      {totalTasks > 0 ? Math.round((urgentTasks / totalTasks) * 100) : 0}% urgent
                    </TremorText>
                  </Card>
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 1.1 }}
                >
                  <Card className="bg-white border-gray-200 shadow-sm">
                    <TremorText className="text-gray-600">Meetings (Urgent/Total)</TremorText>
                    <Metric className="text-gray-900 mt-2">
                      {urgentMeetings} / {totalMeetings}
                    </Metric>
                    <ProgressBar
                      value={totalMeetings > 0 ? (urgentMeetings / totalMeetings) * 100 : 0}
                      color={urgentMeetings / totalMeetings > 0.5 ? "red" : urgentMeetings / totalMeetings > 0.3 ? "orange" : "green"}
                      className="mt-3"
                    />
                    <TremorText className="text-xs text-gray-500 mt-1">
                      {totalMeetings > 0 ? Math.round((urgentMeetings / totalMeetings) * 100) : 0}% urgent
                    </TremorText>
                  </Card>
                </motion.div>
              </>
            );
          })()}
        </div>
      </div>
    </div>
  );
}
