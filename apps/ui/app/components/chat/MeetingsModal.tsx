"use client";

import { useEffect, useState } from "react";
import { DateTime } from "luxon";
import { useRouter } from "next/navigation";
import { useLiveRecording } from "@/lib/useLiveRecording";
import {
  X,
  Mic,
  Square,
  Clock,
  Users,
  FileText,
  Calendar,
  Play,
  MoreVertical,
  Download,
  Trash2,
  Loader2,
} from "lucide-react";

interface Meeting {
  id: string;
  session_id?: string;
  title: string;
  summary?: string;
  duration: number; // in seconds
  participants?: number;
  timestamp: Date | string;
  transcript: string;
  status?: string;
  created_at?: string;
  stopped_at?: string;
}

interface MeetingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentUserId?: string;
  currentSessionId?: string | null;
  onSessionUpdate?: () => void;
  // Recording controls passed from parent (studio page)
  recordingState?: {
    isRecording: boolean;
    duration: number;
    chunkCount: number;
    chunksProcessed: number;
    chunksPending: number;
    liveTranscript: string;
    error: string | null;
    sessionId: string | null;
    startRecording: () => Promise<void>;
    stopRecording: () => Promise<void>;
    cancelRecording: () => void;
    formatDuration: (seconds: number) => string;
  };
}

export function MeetingsModal({ isOpen, onClose, currentUserId, currentSessionId, onSessionUpdate, recordingState }: MeetingsModalProps) {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [isLoadingMeetings, setIsLoadingMeetings] = useState(false);
  const [expandedMeetingIds, setExpandedMeetingIds] = useState<Set<string>>(new Set());

  // Handle meeting completion
  const handleMeetingComplete = async () => {
    // Refresh the meetings list to include the newly completed meeting
    await fetchPastMeetings();
    setLiveTranscript("");
  };

  // Use recording state from parent if provided, otherwise create local hook
  // This allows recording to persist when modal closes
  const localRecordingHook = useLiveRecording({
    chunkDuration: 10,
    userId: currentUserId,
    onTranscriptUpdate: (transcript) => {
      setLiveTranscript(transcript);
    },
    onSessionStart: (sessionId) => {
      console.log("Recording session started:", sessionId);
    },
    onSessionStop: async () => {
      console.log("[MeetingsModal] Session stopped, will handle completion");
      await handleMeetingComplete();
    },
    onError: (error) => {
      console.error("Recording error:", error);
    },
  });

  // Use parent recording state if provided, otherwise use local hook
  const {
    isRecording,
    duration,
    chunkCount,
    chunksProcessed,
    chunksPending,
    liveTranscript: _recordingTranscript,
    error,
    sessionId,
    startRecording,
    stopRecording,
    cancelRecording,
    formatDuration,
  } = recordingState || localRecordingHook;

  // Fetch past meetings when modal opens and auto-refresh
  useEffect(() => {
    if (isOpen) {
      fetchPastMeetings();
      // Refresh meetings every 30 seconds to update status (less frequent to avoid closing expanded items)
      const interval = setInterval(() => {
        fetchPastMeetings();
      }, 30000); // Refresh every 30 seconds (increased from 10 to reduce interruptions)
      
      return () => clearInterval(interval);
    } else {
      // Clear expanded state when modal closes
      setExpandedMeetingIds(new Set());
    }
  }, [isOpen]);

  // Fetch past meetings from API
  const fetchPastMeetings = async () => {
    setIsLoadingMeetings(true);
    try {
      // Convert WebSocket URL to HTTP URL
      let websocketUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "http://localhost:8004";
      if (websocketUrl.startsWith("ws://")) {
        websocketUrl = websocketUrl.replace("ws://", "http://");
      } else if (websocketUrl.startsWith("wss://")) {
        websocketUrl = websocketUrl.replace("wss://", "https://");
      }
      
      const apiUrl = `${websocketUrl}/api/meetings/`;
      console.log("[MeetingsModal] Fetching past meetings from:", apiUrl);
      
      const headers: HeadersInit = {};
      if (currentUserId) {
        headers["X-User-Id"] = currentUserId;
      }
      
      const response = await fetch(apiUrl, { headers });
      if (!response.ok) {
        throw new Error(`Failed to fetch meetings: ${response.statusText}`);
      }
      
      const data = await response.json();
      console.log("[MeetingsModal] Fetched meetings:", data);
      
      // Transform API response to Meeting format
      const transformedMeetings: Meeting[] = (data.meetings || []).map((m: any) => ({
        id: m.id || m.session_id,
        session_id: m.session_id,
        title: m.title || "Meeting",
        summary: m.transcript ? (m.transcript.substring(0, 100) + (m.transcript.length > 100 ? "..." : "")) : "",
        duration: m.duration || 0,
        participants: 1, // Default, can be enhanced later
        timestamp: m.created_at ? new Date(m.created_at) : new Date(),
        transcript: m.transcript || "",
        status: m.status,
        created_at: m.created_at,
        stopped_at: m.stopped_at,
      }));
      
      setMeetings(transformedMeetings);
    } catch (error) {
      console.error("[MeetingsModal] Error fetching past meetings:", error);
      // Don't show error to user, just log it
    } finally {
      setIsLoadingMeetings(false);
    }
  };

  // Debug: Log hook state on mount/update
  useEffect(() => {
    console.log("[MeetingsModal] Hook initialized:", {
      hasStartRecording: typeof startRecording === 'function',
      isRecording,
      error,
      sessionId,
    });
  }, [startRecording, isRecording, error, sessionId]);

  const handleStartRecording = async () => {
    console.log("[MeetingsModal] 🎤 Button clicked - handleStartRecording called");
    console.log("[MeetingsModal] startRecording function:", typeof startRecording, startRecording);
    
    if (!startRecording) {
      console.error("[MeetingsModal] ❌ startRecording function is not available!");
      return;
    }
    
    try {
      console.log("[MeetingsModal] ✅ Calling startRecording()...");
      await startRecording();
      console.log("[MeetingsModal] ✅ Recording started successfully");
    } catch (error) {
      console.error("[MeetingsModal] ❌ Error starting recording:", error);
      console.error("[MeetingsModal] Error details:", {
        message: error instanceof Error ? error.message : String(error),
        stack: error instanceof Error ? error.stack : undefined
      });
      // Error is already handled by useLiveRecording hook
    }
  };

  const handleStopRecording = () => {
    // Don't await - let it process in background
    // The UI will update immediately when isRecording changes to false
    stopRecording().catch((error) => {
      console.error("[MeetingsModal] Error stopping recording:", error);
    });
  };

  const handleCancelRecording = () => {
    cancelRecording();
    setLiveTranscript("");
  };

  // Handle modal close - only close modal, don't stop recording
  const handleModalClose = () => {
    // Just close the modal - recording will continue in background
    // Only stop recording if user explicitly clicks "Stop Recording" button
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-2 min-[375px]:p-3 sm:p-4">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
        onClick={handleModalClose}
      />

      {/* Modal */}
      <div className="relative w-full max-w-4xl max-h-[95vh] min-[375px]:max-h-[90vh] bg-white rounded-lg min-[375px]:rounded-xl sm:rounded-2xl shadow-2xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-3 min-[375px]:px-4 sm:px-6 py-2.5 min-[375px]:py-3 sm:py-4 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-indigo-50">
          <div className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 min-w-0 flex-1">
            <div className="p-1.5 min-[375px]:p-2 bg-blue-100 rounded-lg shrink-0">
              <Users className="w-4 h-4 min-[375px]:w-4.5 min-[375px]:h-4.5 sm:w-5 sm:h-5 text-blue-600" />
            </div>
            <div className="min-w-0 flex-1">
              <h2 className="text-base min-[375px]:text-lg sm:text-xl font-semibold text-gray-900 truncate">Meetings</h2>
              <p className="text-xs min-[375px]:text-sm text-gray-500 truncate hidden min-[400px]:block">Record and manage your meetings</p>
            </div>
          </div>
          <button
            onClick={handleModalClose}
            className="p-1.5 min-[375px]:p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
            title={isRecording ? "Close (recording will continue)" : "Close"}
            aria-label="Close modal"
          >
            <X className="w-4 h-4 min-[375px]:w-5 min-[375px]:h-5 text-gray-500" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto">
          {/* Live Recording Section */}
          <div className="p-3 min-[375px]:p-4 sm:p-6 border-b border-gray-200 bg-gradient-to-br from-red-50 to-orange-50">
            <div className="flex items-center justify-between mb-3 min-[375px]:mb-4 gap-2">
              <h3 className="text-base min-[375px]:text-lg font-semibold text-gray-900">Live Recording</h3>
              {isRecording ? (
                <div className="flex items-center gap-1.5 min-[375px]:gap-2 px-2 min-[375px]:px-3 py-0.5 min-[375px]:py-1 bg-red-100 rounded-full shrink-0">
                  <div className="w-1.5 h-1.5 min-[375px]:w-2 min-[375px]:h-2 bg-red-500 rounded-full animate-pulse shrink-0" />
                  <span className="text-xs min-[375px]:text-sm font-medium text-red-700 whitespace-nowrap">Recording</span>
                </div>
              ) : sessionId && chunksPending > 0 && (
                <div className="flex items-center gap-1.5 min-[375px]:gap-2 px-2 min-[375px]:px-3 py-0.5 min-[375px]:py-1 bg-yellow-100 rounded-full shrink-0">
                  <Loader2 className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 text-yellow-700 animate-spin shrink-0" />
                  <span className="text-xs min-[375px]:text-sm font-medium text-yellow-700 whitespace-nowrap">Processing...</span>
                </div>
              )}
            </div>

            {!isRecording ? (
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 min-[375px]:gap-4">
                <button
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log("[MeetingsModal] 🔴 Button clicked - onClick handler fired");
                    console.log("[MeetingsModal] isRecording state:", isRecording);
                    console.log("[MeetingsModal] startRecording function available:", typeof startRecording);
                    handleStartRecording();
                  }}
                  type="button"
                  disabled={isRecording}
                  className="flex items-center justify-center gap-2 min-[375px]:gap-3 px-4 min-[375px]:px-5 sm:px-6 py-2.5 min-[375px]:py-3 bg-gradient-to-r from-red-500 to-red-600 hover:from-red-600 hover:to-red-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm min-[375px]:text-base font-medium rounded-lg min-[375px]:rounded-xl shadow-lg transition-all transform hover:scale-105 active:scale-95"
                >
                  <Mic className="w-4 h-4 min-[375px]:w-5 min-[375px]:h-5 shrink-0" />
                  <span className="whitespace-nowrap">Start Recording</span>
                </button>
                <p className="text-xs min-[375px]:text-sm text-gray-600 flex-1">
                  Click to start recording your meeting. The recording will continue until you stop it.
                </p>
              </div>
            ) : (
              <div className="space-y-3 min-[375px]:space-y-4">
                {/* Duration and Progress */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 min-[375px]:gap-4">
                  <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">Duration</span>
                      <span className="text-base min-[375px]:text-lg font-mono font-semibold text-gray-900">
                        {formatDuration(duration)}
                      </span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-1.5 min-[375px]:h-2">
                      <div
                        className="bg-gradient-to-r from-red-500 to-orange-500 h-1.5 min-[375px]:h-2 rounded-full transition-all duration-300"
                        style={{ width: `${Math.min((duration / 3600) * 100, 100)}%` }}
                      />
                    </div>
                  </div>
                  <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">Chunks</span>
                      <span className="text-base min-[375px]:text-lg font-mono font-semibold text-gray-900">
                        {chunksProcessed}/{chunkCount}
                      </span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-1.5 min-[375px]:h-2">
                      <div
                        className="bg-gradient-to-r from-blue-500 to-indigo-500 h-1.5 min-[375px]:h-2 rounded-full transition-all duration-300"
                        style={{
                          width: `${chunkCount > 0 ? (chunksProcessed / chunkCount) * 100 : 0}%`,
                        }}
                      />
                    </div>
                    {chunksPending > 0 && (
                      <p className="text-[10px] min-[375px]:text-xs text-gray-500 mt-1">
                        {chunksPending} chunk{chunksPending !== 1 ? "s" : ""} pending
                      </p>
                    )}
                  </div>
                </div>

                {/* Live Transcript */}
                {(liveTranscript || (sessionId && !isRecording)) && (
                  <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200 max-h-40 min-[375px]:max-h-48 overflow-y-auto">
                    <div className="flex items-center gap-1.5 min-[375px]:gap-2 mb-2">
                      {isRecording ? (
                        <>
                          <div className="w-1.5 h-1.5 min-[375px]:w-2 min-[375px]:h-2 bg-green-500 rounded-full animate-pulse shrink-0" />
                          <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">Live Transcript</span>
                        </>
                      ) : (
                        <>
                          <Loader2 className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 text-blue-500 animate-spin shrink-0" />
                          <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">
                            {chunksPending > 0 ? "Processing transcript..." : "Final transcript"}
                          </span>
                        </>
                      )}
                    </div>
                    {liveTranscript ? (
                      <p className="text-xs min-[375px]:text-sm text-gray-600 whitespace-pre-wrap break-words">{liveTranscript}</p>
                    ) : (
                      <p className="text-xs min-[375px]:text-sm text-gray-500 italic">Waiting for transcript...</p>
                    )}
                  </div>
                )}

                {/* Error Display */}
                {error && (
                  <div className="bg-red-50 border border-red-200 rounded-lg min-[375px]:rounded-xl p-2.5 min-[375px]:p-3">
                    <p className="text-xs min-[375px]:text-sm font-semibold text-red-700 mb-1">⚠️ Error:</p>
                    <p className="text-xs min-[375px]:text-sm text-red-600 break-words">{error}</p>
                    <p className="text-[10px] min-[375px]:text-xs text-red-500 mt-2">
                      💡 Check browser console (F12) for details. Make sure microphone permissions are granted.
                    </p>
                  </div>
                )}

                {/* Action Buttons */}
                <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 min-[375px]:gap-3 pt-2">
                  <button
                    onClick={handleStopRecording}
                    disabled={chunksPending > 0}
                    className="flex items-center justify-center gap-2 px-4 min-[375px]:px-5 sm:px-6 py-2.5 min-[375px]:py-3 bg-gradient-to-r from-red-500 to-red-600 hover:from-red-600 hover:to-red-700 disabled:from-gray-400 disabled:to-gray-500 disabled:cursor-not-allowed text-white text-sm min-[375px]:text-base font-semibold rounded-lg min-[375px]:rounded-xl shadow-lg transition-all transform hover:scale-105 active:scale-95 disabled:transform-none"
                  >
                    <Square className="w-4 h-4 min-[375px]:w-5 min-[375px]:h-5 shrink-0" />
                    <span className="whitespace-nowrap">Stop Recording</span>
                  </button>
                  <button
                    onClick={handleCancelRecording}
                    disabled={chunksPending > 0}
                    className="flex items-center justify-center gap-2 px-4 min-[375px]:px-5 py-2.5 min-[375px]:py-3 bg-white border-2 border-red-300 hover:border-red-400 hover:bg-red-50 disabled:opacity-50 disabled:cursor-not-allowed text-red-600 text-sm min-[375px]:text-base font-medium rounded-lg min-[375px]:rounded-xl transition-all"
                  >
                    <X className="w-4 h-4 min-[375px]:w-5 min-[375px]:h-5 shrink-0" />
                    <span className="whitespace-nowrap">Cancel</span>
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Meetings List */}
          <div className="p-3 min-[375px]:p-4 sm:p-6">
            <div className="flex items-center justify-between mb-3 min-[375px]:mb-4 gap-2">
              <h3 className="text-base min-[375px]:text-lg font-semibold text-gray-900">Past Meetings</h3>
              <div className="flex items-center gap-1.5 min-[375px]:gap-2 shrink-0">
                {isLoadingMeetings && (
                  <Loader2 className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 text-gray-400 animate-spin shrink-0" />
                )}
                <span className="text-xs min-[375px]:text-sm text-gray-500 whitespace-nowrap">{meetings.length} meetings</span>
              </div>
            </div>

            {isLoadingMeetings ? (
              <div className="text-center py-8 min-[375px]:py-10 sm:py-12">
                <Loader2 className="w-6 h-6 min-[375px]:w-7 min-[375px]:h-7 sm:w-8 sm:h-8 text-gray-400 animate-spin mx-auto mb-2" />
                <p className="text-xs min-[375px]:text-sm text-gray-500">Loading meetings...</p>
              </div>
            ) : meetings.length === 0 ? (
              <div className="text-center py-8 min-[375px]:py-10 sm:py-12">
                <div className="inline-flex items-center justify-center w-12 h-12 min-[375px]:w-14 min-[375px]:h-14 sm:w-16 sm:h-16 bg-gray-100 rounded-full mb-3 min-[375px]:mb-4">
                  <FileText className="w-6 h-6 min-[375px]:w-7 min-[375px]:h-7 sm:w-8 sm:h-8 text-gray-400" />
                </div>
                <h4 className="text-base min-[375px]:text-lg font-medium text-gray-900 mb-2">No meetings yet</h4>
                <p className="text-xs min-[375px]:text-sm text-gray-500 px-2">
                  Start recording a meeting to see it here
                </p>
              </div>
            ) : (
              <div className="space-y-2 min-[375px]:space-y-3">
                {meetings.map((meeting) => (
                  <MeetingCard 
                    key={meeting.id} 
                    meeting={meeting}
                    isExpanded={expandedMeetingIds.has(meeting.id)}
                    onToggleExpanded={(id) => {
                      setExpandedMeetingIds(prev => {
                        const newSet = new Set(prev);
                        if (newSet.has(id)) {
                          newSet.delete(id);
                        } else {
                          newSet.add(id);
                        }
                        return newSet;
                      });
                    }}
                    currentSessionId={currentSessionId}
                    currentUserId={currentUserId}
                    onSessionUpdate={() => {
                      if (onSessionUpdate) {
                        onSessionUpdate();
                      }
                      // Also refresh meetings list
                      fetchPastMeetings();
                    }}
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

interface MeetingCardProps {
  meeting: Meeting;
  isExpanded: boolean;
  onToggleExpanded: (id: string) => void;
  currentSessionId?: string | null;
  currentUserId?: string;
  onSessionUpdate?: () => void;
}

function MeetingCard({ meeting, isExpanded, onToggleExpanded, currentSessionId, currentUserId, onSessionUpdate }: MeetingCardProps) {
  const router = useRouter();

  // Format timestamp
  const formatTimestamp = (timestamp: Date | string | undefined) => {
    if (!timestamp) return "Unknown date";
    try {
      const date = typeof timestamp === "string" ? new Date(timestamp) : timestamp;
      return DateTime.fromJSDate(date).toFormat("MMM dd, yyyy 'at' hh:mm a");
    } catch {
      return "Invalid date";
    }
  };

  // Get relative time
  const getRelativeTime = (timestamp: Date | string | undefined) => {
    if (!timestamp) return "Unknown";
    try {
      const date = typeof timestamp === "string" ? new Date(timestamp) : timestamp;
      return DateTime.fromJSDate(date).toRelative();
    } catch {
      return "Unknown";
    }
  };

  return (
    <div className="bg-white border border-gray-200 rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 sm:p-5 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between gap-2 min-[375px]:gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 min-[375px]:gap-2.5 sm:gap-3 mb-2 flex-wrap">
            <div className="p-1.5 min-[375px]:p-2 bg-blue-100 rounded-lg shrink-0">
              <Calendar className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 text-blue-600" />
            </div>
            <h4 className="text-sm min-[375px]:text-base font-semibold text-gray-900 truncate flex-1 min-w-0">{meeting.title}</h4>
{/* Only show processing status if meeting has no transcript yet or was recently stopped */}
            {meeting.status === "processing" && (() => {
              const hasTranscript = meeting.transcript && meeting.transcript.trim().length > 0;
              const stoppedAt = meeting.stopped_at ? new Date(meeting.stopped_at) : null;
              const now = new Date();
              const minutesSinceStopped = stoppedAt ? (now.getTime() - stoppedAt.getTime()) / (1000 * 60) : Infinity;
              // Only show processing if: no transcript yet AND stopped less than 10 minutes ago
              // If transcript exists, don't show processing badge (transcript is ready)
              const shouldShow = !hasTranscript && minutesSinceStopped < 10;
              return shouldShow ? (
                <span className="px-1.5 min-[375px]:px-2 py-0.5 bg-yellow-100 text-yellow-700 text-[10px] min-[375px]:text-xs font-medium rounded-full flex items-center gap-1 shrink-0">
                  <Loader2 className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 animate-spin shrink-0" />
                  <span className="whitespace-nowrap">Processing</span>
                </span>
              ) : null;
            })()}
            {meeting.status === "completed" && (
              <span className="px-1.5 min-[375px]:px-2 py-0.5 bg-green-100 text-green-700 text-[10px] min-[375px]:text-xs font-medium rounded-full shrink-0 whitespace-nowrap">
                Completed
              </span>
            )}
            {meeting.status === "recording" && (
              <span className="px-1.5 min-[375px]:px-2 py-0.5 bg-red-100 text-red-700 text-[10px] min-[375px]:text-xs font-medium rounded-full shrink-0 whitespace-nowrap">
                Recording
              </span>
            )}
          </div>

          {meeting.summary && (
            <p className="text-xs min-[375px]:text-sm text-gray-600 mb-2 min-[375px]:mb-3 line-clamp-2">{meeting.summary}</p>
          )}

          <div className="flex items-center gap-2 min-[375px]:gap-3 sm:gap-4 text-[10px] min-[375px]:text-xs text-gray-500 flex-wrap">
            {meeting.duration > 0 && (
              <div className="flex items-center gap-1 min-[375px]:gap-1.5 shrink-0">
                <Clock className="w-3 h-3 min-[375px]:w-3.5 min-[375px]:h-3.5 shrink-0" />
                <span className="whitespace-nowrap">{formatMeetingDuration(meeting.duration)}</span>
              </div>
            )}
            {meeting.participants && meeting.participants > 0 && (
              <div className="flex items-center gap-1 min-[375px]:gap-1.5 shrink-0">
                <Users className="w-3 h-3 min-[375px]:w-3.5 min-[375px]:h-3.5 shrink-0" />
                <span className="whitespace-nowrap">{meeting.participants} participant{meeting.participants !== 1 ? "s" : ""}</span>
              </div>
            )}
            <div className="flex items-center gap-1 min-[375px]:gap-1.5 shrink-0" title={formatTimestamp(meeting.timestamp)}>
              <Calendar className="w-3 h-3 min-[375px]:w-3.5 min-[375px]:h-3.5 shrink-0" />
              <span className="whitespace-nowrap">{getRelativeTime(meeting.timestamp)}</span>
            </div>
            {meeting.created_at && (
              <div className="text-[10px] min-[375px]:text-xs text-gray-400 hidden sm:inline whitespace-nowrap">
                {formatTimestamp(meeting.created_at)}
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center gap-1.5 min-[375px]:gap-2 shrink-0">
          <button
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              onToggleExpanded(meeting.id);
            }}
            className="p-1.5 min-[375px]:p-2 hover:bg-gray-100 rounded-lg transition-colors shrink-0"
            title={isExpanded ? "Collapse" : "Expand"}
            aria-label={isExpanded ? "Collapse" : "Expand"}
          >
            {isExpanded ? (
              <X className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 text-gray-500" />
            ) : (
              <MoreVertical className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 text-gray-500" />
            )}
          </button>
        </div>
      </div>

      {isExpanded && (
        <div className="mt-3 min-[375px]:mt-4 pt-3 min-[375px]:pt-4 border-t border-gray-200 space-y-2 min-[375px]:space-y-3">
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 min-[375px]:gap-2.5 flex-wrap">
            <button
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log("[MeetingCard] Download button clicked");
                
                if (!meeting.transcript) {
                  alert("No transcript available for this meeting");
                  return;
                }
                
                try {
                  // Create a blob with the transcript
                  const blob = new Blob([meeting.transcript], { type: "text/plain" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `meeting-transcript-${meeting.id || meeting.session_id || "unknown"}.txt`;
                  document.body.appendChild(a);
                  a.click();
                  document.body.removeChild(a);
                  URL.revokeObjectURL(url);
                  console.log("[MeetingCard] Download initiated");
                } catch (error) {
                  console.error("[MeetingCard] Download error:", error);
                  alert("Failed to download transcript. Please try again.");
                }
              }}
              disabled={!meeting.transcript || meeting.transcript.trim().length === 0}
              className="flex items-center justify-center gap-1.5 min-[375px]:gap-2 px-3 min-[375px]:px-3.5 sm:px-3 py-2 min-[375px]:py-1.5 text-xs min-[375px]:text-sm bg-gray-100 hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed text-gray-700 rounded-lg transition-all active:scale-95"
            >
              <Download className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 shrink-0" />
              <span className="whitespace-nowrap">Download</span>
            </button>
            <button
              onClick={async (e) => {
                e.preventDefault();
                e.stopPropagation();
                
                if (!meeting.transcript) {
                  alert("No transcript available for this meeting");
                  return;
                }
                
                if (!currentUserId) {
                  alert("User ID is required to convert meeting to chat");
                  return;
                }
                
                try {
                  // Convert WebSocket URL to HTTP URL
                  let websocketUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "http://localhost:8004";
                  if (websocketUrl.startsWith("ws://")) {
                    websocketUrl = websocketUrl.replace("ws://", "http://");
                  } else if (websocketUrl.startsWith("wss://")) {
                    websocketUrl = websocketUrl.replace("wss://", "https://");
                  }
                  
                  // Build URL with optional target_session_id query parameter
                  let apiUrl = `${websocketUrl}/api/meetings/${meeting.id || meeting.session_id}/convert-to-chat`;
                  if (currentSessionId) {
                    apiUrl += `?target_session_id=${encodeURIComponent(currentSessionId)}`;
                  }
                  
                  console.log("[MeetingCard] Converting meeting to chat:", apiUrl);
                  
                  const response = await fetch(apiUrl, {
                    method: "POST",
                    headers: {
                      "X-User-Id": currentUserId,
                      "Content-Type": "application/json",
                    },
                  });
                  
                  if (!response.ok) {
                    const errorData = await response.json().catch(() => ({ detail: "Failed to convert meeting to chat" }));
                    throw new Error(errorData.detail || "Failed to convert meeting to chat");
                  }
                  
                  const data = await response.json();
                  console.log("[MeetingCard] Converted meeting to chat:", data);
                  
                  // Call onSessionUpdate callback to refresh the session
                  if (onSessionUpdate) {
                    onSessionUpdate();
                  }
                  
                  // Redirect to the session if a new one was created
                  if (!currentSessionId && data.session_id) {
                    router.push(`/studio?sessionId=${data.session_id}`);
                  }
                  
                  // Show success message
                  alert(`Meeting transcript ${currentSessionId ? 'added to current chat' : 'converted to new chat session'}`);
                } catch (error: any) {
                  console.error("[MeetingCard] Error converting meeting to chat:", error);
                  alert(error.message || "Failed to convert meeting to chat. Please try again.");
                }
              }}
              disabled={!meeting.transcript || meeting.transcript.trim().length === 0 || !currentUserId}
              className="flex items-center justify-center gap-1.5 min-[375px]:gap-2 px-3 min-[375px]:px-3.5 sm:px-3 py-2 min-[375px]:py-1.5 text-xs min-[375px]:text-sm bg-blue-100 hover:bg-blue-200 disabled:opacity-50 disabled:cursor-not-allowed text-blue-700 rounded-lg transition-all active:scale-95"
            >
              <FileText className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 shrink-0" />
              <span className="whitespace-nowrap">{currentSessionId ? "Add to Chat" : "Convert to Chat"}</span>
            </button>
            <button className="flex items-center justify-center gap-1.5 min-[375px]:gap-2 px-3 min-[375px]:px-3.5 sm:px-3 py-2 min-[375px]:py-1.5 text-xs min-[375px]:text-sm bg-red-100 hover:bg-red-200 text-red-600 rounded-lg transition-colors sm:ml-auto">
              <Trash2 className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 shrink-0" />
              <span className="whitespace-nowrap">Delete</span>
            </button>
          </div>
          {meeting.transcript && (
            <div className="bg-gray-50 rounded-lg p-3 min-[375px]:p-4">
              <h5 className="text-xs min-[375px]:text-sm font-medium text-gray-700 mb-2">Transcript</h5>
              <p className="text-xs min-[375px]:text-sm text-gray-600 whitespace-pre-wrap break-words">{meeting.transcript}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// Helper function for formatting duration (in seconds)
function formatMeetingDuration(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = seconds % 60;

  if (hours > 0) {
    return `${hours}:${minutes.toString().padStart(2, "0")}:${remainingSeconds.toString().padStart(2, "0")}`;
  }
  return `${minutes}:${remainingSeconds.toString().padStart(2, "0")}`;
}

