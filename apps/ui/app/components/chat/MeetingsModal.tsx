"use client";

import { useEffect, useState } from "react";
import { DateTime } from "luxon";
import { useRouter } from "next/navigation";
import { useLiveRecording, AudioSourceType } from "@/lib/useLiveRecording";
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
  Volume2,
  Monitor,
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
  transcript_segments?: Array<{
    start: number;
    end: number;
    speaker: string;
    speaker_id?: string;
    text: string;
  }>;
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

// Helper function to parse transcript with speaker labels
function parseTranscriptWithSpeakers(transcript: string): Array<{ speaker: string; text: string }> {
  if (!transcript) return [];
  
  // Check if transcript has speaker labels in format [Speaker] text
  const speakerPattern = /^\[([^\]]+)\]\s*(.+)$/gm;
  const segments: Array<{ speaker: string; text: string }> = [];
  
  // Try to parse speaker-labeled format
  const lines = transcript.split('\n');
  for (const line of lines) {
    const match = line.match(/^\[([^\]]+)\]\s*(.+)$/);
    if (match) {
      segments.push({
        speaker: match[1].trim(),
        text: match[2].trim(),
      });
    } else if (line.trim()) {
      // If no speaker label, treat as continuation or unknown speaker
      if (segments.length > 0) {
        segments[segments.length - 1].text += ' ' + line.trim();
      } else {
        segments.push({
          speaker: 'Unknown',
          text: line.trim(),
        });
      }
    }
  }
  
  // If no speaker labels found, return as single segment
  if (segments.length === 0 && transcript.trim()) {
    return [{ speaker: 'Transcript', text: transcript.trim() }];
  }
  
  return segments;
}

export function MeetingsModal({ isOpen, onClose, currentUserId, currentSessionId, onSessionUpdate, recordingState }: MeetingsModalProps) {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [isLoadingMeetings, setIsLoadingMeetings] = useState(false);
  const [expandedMeetingIds, setExpandedMeetingIds] = useState<Set<string>>(new Set());
  const [audioSource, setAudioSource] = useState<AudioSourceType>('system'); // Default to system audio for meeting capture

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
    audioSource: audioSource, // Use selected audio source
    userId: currentUserId,
    onTranscriptUpdate: (transcript) => {
      // Show live transcript during recording (without speaker labels)
      // After diarization completes, it will be replaced with speaker-labeled version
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
  const recordingHookData = recordingState || localRecordingHook;
  const {
    isRecording,
    duration,
    chunkCount,
    chunksProcessed,
    chunksPending,
    liveTranscript: hookLiveTranscript,
    error,
    sessionId,
    startRecording,
    stopRecording,
    cancelRecording,
    formatDuration,
  } = recordingHookData;
  
  // Use transcript from hook if available, otherwise use local state
  // This ensures we show transcript whether using parent state or local hook
  const displayTranscript = hookLiveTranscript || liveTranscript;
  
  // Debug logging for transcript updates
  useEffect(() => {
    if (isRecording || displayTranscript) {
      console.log(`[MeetingsModal] 📝 Transcript state:`, {
        hookLiveTranscript: hookLiveTranscript ? `${hookLiveTranscript.length} chars` : 'empty',
        liveTranscript: liveTranscript ? `${liveTranscript.length} chars` : 'empty',
        displayTranscript: displayTranscript ? `${displayTranscript.length} chars` : 'empty',
        isRecording,
        sessionId,
        willShow: isRecording && displayTranscript,
      });
    }
  }, [hookLiveTranscript, liveTranscript, displayTranscript, isRecording, sessionId]);
  
  // Update local state when hook transcript changes (for parent-provided state)
  useEffect(() => {
    if (hookLiveTranscript && hookLiveTranscript !== liveTranscript) {
      console.log(`[MeetingsModal] 🔄 Syncing hook transcript to local state (${hookLiveTranscript.length} chars)`);
      setLiveTranscript(hookLiveTranscript);
    }
  }, [hookLiveTranscript, liveTranscript]);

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
        transcript_segments: m.transcript_segments || null, // Add speaker segments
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

  const handleStopRecording = async () => {
    await stopRecording();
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
              <div className="space-y-3 min-[375px]:space-y-4">
                {/* Audio Source Selection */}
                <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200">
                  <label className="block text-xs min-[375px]:text-sm font-medium text-gray-700 mb-2">
                    Audio Source
                  </label>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    <button
                      onClick={() => setAudioSource('system')}
                      disabled={isRecording}
                      className={`flex items-center justify-center gap-2 px-3 py-2 rounded-lg border-2 transition-all ${
                        audioSource === 'system'
                          ? 'border-blue-500 bg-blue-50 text-blue-700'
                          : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'
                      } disabled:opacity-50 disabled:cursor-not-allowed`}
                    >
                      <Monitor className="w-4 h-4 shrink-0" />
                      <span className="text-xs min-[375px]:text-sm font-medium">System Audio</span>
                    </button>
                    <button
                      onClick={() => setAudioSource('microphone')}
                      disabled={isRecording}
                      className={`flex items-center justify-center gap-2 px-3 py-2 rounded-lg border-2 transition-all ${
                        audioSource === 'microphone'
                          ? 'border-blue-500 bg-blue-50 text-blue-700'
                          : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'
                      } disabled:opacity-50 disabled:cursor-not-allowed`}
                    >
                      <Mic className="w-4 h-4 shrink-0" />
                      <span className="text-xs min-[375px]:text-sm font-medium">Microphone</span>
                    </button>
                    <button
                      onClick={() => setAudioSource('both')}
                      disabled={isRecording}
                      className={`flex items-center justify-center gap-2 px-3 py-2 rounded-lg border-2 transition-all ${
                        audioSource === 'both'
                          ? 'border-blue-500 bg-blue-50 text-blue-700'
                          : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'
                      } disabled:opacity-50 disabled:cursor-not-allowed`}
                    >
                      <Volume2 className="w-4 h-4 shrink-0" />
                      <span className="text-xs min-[375px]:text-sm font-medium">Both</span>
                    </button>
                  </div>
                  <p className="text-[10px] min-[375px]:text-xs text-gray-500 mt-2">
                    {audioSource === 'system' && (
                      <>
                        <span className="font-semibold text-blue-600">⚠️ Important:</span> When the browser dialog appears, you MUST check <strong>"Share system audio"</strong> or <strong>"Share tab audio"</strong> to capture meeting participants. (Chrome/Edge recommended)
                      </>
                    )}
                    {audioSource === 'microphone' && 'Captures only your microphone'}
                    {audioSource === 'both' && (
                      <>
                        <span className="font-semibold text-blue-600">⚠️ Important:</span> When the browser dialog appears, check <strong>"Share system audio"</strong> or <strong>"Share tab audio"</strong> to capture meeting participants + your microphone.
                      </>
                    )}
                  </p>
                </div>

                {/* Start Recording Button */}
                <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 min-[375px]:gap-4">
                <button
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log("[MeetingsModal] 🔴 Button clicked - onClick handler fired");
                    console.log("[MeetingsModal] isRecording state:", isRecording);
                    console.log("[MeetingsModal] startRecording function available:", typeof startRecording);
                      console.log("[MeetingsModal] Audio source:", audioSource);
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
                    {audioSource === 'system' 
                      ? 'Recording will capture all meeting participants. Transcript will be processed with speaker identification after recording stops.'
                      : audioSource === 'microphone'
                      ? 'Recording will capture your microphone only. For multi-speaker meetings, use System Audio.'
                      : 'Recording will capture both system audio and your microphone. Transcript will be processed with speaker identification after recording stops.'}
                  </p>
                </div>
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

                {/* Live Transcript During Recording */}
                {isRecording && displayTranscript && displayTranscript.trim().length > 0 && (
                  <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200 max-h-40 min-[375px]:max-h-48 overflow-y-auto">
                    <div className="flex items-center gap-1.5 min-[375px]:gap-2 mb-2">
                      <div className="w-1.5 h-1.5 min-[375px]:w-2 min-[375px]:h-2 bg-green-500 rounded-full animate-pulse shrink-0" />
                      <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">Live Transcript</span>
                      <span className="text-[10px] text-gray-500 ml-auto">(Speaker labels after processing)</span>
                    </div>
                    <p className="text-xs min-[375px]:text-sm text-gray-700 whitespace-pre-wrap break-words">
                      {displayTranscript}
                    </p>
                  </div>
                )}

                {/* Recording Status (when no transcript yet) */}
                {isRecording && !displayTranscript && (
                  <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200">
                    <div className="flex items-center gap-2 text-sm text-gray-600">
                      <Loader2 className="w-4 h-4 animate-spin text-blue-500" />
                      <span>Recording in progress... Transcript will appear here in real-time.</span>
                    </div>
                  </div>
                )}

                {/* Final Transcript with Speaker Labels (After Processing) */}
                {(displayTranscript || (sessionId && !isRecording && chunksPending === 0)) && !isRecording && (
                  <div className="bg-white rounded-lg min-[375px]:rounded-xl p-3 min-[375px]:p-4 border border-gray-200 max-h-40 min-[375px]:max-h-48 overflow-y-auto">
                    <div className="flex items-center gap-1.5 min-[375px]:gap-2 mb-2">
                      {chunksPending > 0 ? (
                        <>
                          <Loader2 className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 text-blue-500 animate-spin shrink-0" />
                          <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">Processing with Speaker Identification...</span>
                        </>
                      ) : (
                        <>
                          <Users className="w-2.5 h-2.5 min-[375px]:w-3 min-[375px]:h-3 text-green-500 shrink-0" />
                          <span className="text-xs min-[375px]:text-sm font-medium text-gray-700">Final Transcript with Speaker Labels</span>
                        </>
                      )}
                    </div>
                    {displayTranscript ? (
                      <div className="space-y-2">
                        {/* Check if transcript has speaker labels (from diarization) */}
                        {displayTranscript.includes('[You]') || displayTranscript.includes('[Participant') ? (
                          // Show with speaker labels (after diarization)
                          parseTranscriptWithSpeakers(displayTranscript).map((segment, idx) => (
                            <div key={idx} className="text-xs min-[375px]:text-sm">
                              <span className={`font-semibold ${
                                segment.speaker === 'You' 
                                  ? 'text-blue-600' 
                                  : segment.speaker.startsWith('Participant')
                                  ? 'text-purple-600'
                                  : 'text-gray-700'
                              }`}>
                                [{segment.speaker}]
                              </span>
                              <span className="text-gray-700 ml-1">{segment.text}</span>
                            </div>
                          ))
                        ) : (
                          // Show plain transcript (during processing or before diarization)
                          <p className="text-xs min-[375px]:text-sm text-gray-700 whitespace-pre-wrap break-words">
                            {displayTranscript}
                          </p>
                        )}
                      </div>
                    ) : (
                      <p className="text-xs min-[375px]:text-sm text-gray-500">
                        Processing transcript with speaker identification...
                      </p>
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
  const [isIndexing, setIsIndexing] = useState(false);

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
                
                // Set loading state
                setIsIndexing(true);
                
                try {
                  // Convert WebSocket URL to HTTP URL
                  let websocketUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "http://localhost:8004";
                  if (websocketUrl.startsWith("ws://")) {
                    websocketUrl = websocketUrl.replace("ws://", "http://");
                  } else if (websocketUrl.startsWith("wss://")) {
                    websocketUrl = websocketUrl.replace("wss://", "https://");
                  }
                  
                  // Always create a new session (don't pass target_session_id)
                  // This ensures the transcript is added to knowledge base first
                  const apiUrl = `${websocketUrl}/api/meetings/${meeting.id || meeting.session_id}/convert-to-chat`;
                  
                  console.log("[MeetingCard] Converting meeting to new chat session and indexing to knowledge base:", apiUrl);
                  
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
                  console.log("[MeetingCard] Converted meeting to new chat session:", data);
                  
                  // Get the new session ID
                  const newSessionId = data.session_id;
                  if (!newSessionId) {
                    throw new Error("No session ID returned from conversion");
                  }
                  
                  // Check if transcript was indexed (RAG upload status)
                  const ragIndexed = data.rag_indexed !== false; // Default to true if not specified
                  console.log("[MeetingCard] RAG indexing status:", ragIndexed);
                  
                  // Open new tab with the new session
                  const studioUrl = `/studio?sessionId=${newSessionId}`;
                  console.log("[MeetingCard] Opening new tab with URL:", studioUrl);
                  const newTab = window.open(studioUrl, '_blank');
                  
                  // Show success message
                  if (ragIndexed) {
                    alert(`✅ Meeting transcript indexed to knowledge base and ready for chat! Opening in new tab...`);
                  } else {
                    alert(`⚠️ Meeting transcript added to chat. Indexing to knowledge base in background...`);
                  }
                } catch (error: any) {
                  console.error("[MeetingCard] Error converting meeting to chat:", error);
                  alert(error.message || "Failed to convert meeting to chat. Please try again.");
                } finally {
                  setIsIndexing(false);
                }
              }}
              disabled={!meeting.transcript || meeting.transcript.trim().length === 0 || !currentUserId || isIndexing}
              className="flex items-center justify-center gap-1.5 min-[375px]:gap-2 px-3 min-[375px]:px-3.5 sm:px-3 py-2 min-[375px]:py-1.5 text-xs min-[375px]:text-sm bg-blue-100 hover:bg-blue-200 disabled:opacity-50 disabled:cursor-not-allowed text-blue-700 rounded-lg transition-all active:scale-95"
            >
              {isIndexing ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 shrink-0 animate-spin" />
                  <span className="whitespace-nowrap">Indexing...</span>
                </>
              ) : (
                <>
                  <FileText className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 shrink-0" />
                  <span className="whitespace-nowrap">Add to Chat</span>
                </>
              )}
            </button>
            <button className="flex items-center justify-center gap-1.5 min-[375px]:gap-2 px-3 min-[375px]:px-3.5 sm:px-3 py-2 min-[375px]:py-1.5 text-xs min-[375px]:text-sm bg-red-100 hover:bg-red-200 text-red-600 rounded-lg transition-colors sm:ml-auto">
              <Trash2 className="w-3.5 h-3.5 min-[375px]:w-4 min-[375px]:h-4 shrink-0" />
              <span className="whitespace-nowrap">Delete</span>
            </button>
          </div>
          {(meeting.transcript || meeting.transcript_segments) && (
            <div className="bg-gray-50 rounded-lg p-3 min-[375px]:p-4">
              <h5 className="text-xs min-[375px]:text-sm font-medium text-gray-700 mb-2 flex items-center gap-2">
                <Users className="w-3.5 h-3.5" />
                {meeting.transcript_segments ? "Transcript with Speaker Labels" : "Transcript"}
              </h5>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {meeting.transcript_segments && meeting.transcript_segments.length > 0 ? (
                  // Use transcript_segments if available (from diarization)
                  meeting.transcript_segments.map((segment, idx) => (
                    <div key={idx} className="text-xs min-[375px]:text-sm">
                      <span className={`font-semibold ${
                        segment.speaker === 'You' 
                          ? 'text-blue-600' 
                          : segment.speaker && segment.speaker.startsWith('Participant')
                          ? 'text-purple-600'
                          : 'text-gray-700'
                      }`}>
                        [{segment.speaker || 'Unknown'}]
                      </span>
                      <span className="text-gray-700 ml-1">{segment.text || ''}</span>
                    </div>
                  ))
                ) : meeting.transcript ? (
                  // Fallback to parsing transcript string
                  parseTranscriptWithSpeakers(meeting.transcript).map((segment, idx) => (
                    <div key={idx} className="text-xs min-[375px]:text-sm">
                      <span className={`font-semibold ${
                        segment.speaker === 'You' 
                          ? 'text-blue-600' 
                          : segment.speaker.startsWith('Participant')
                          ? 'text-purple-600'
                          : 'text-gray-700'
                      }`}>
                        [{segment.speaker}]
                      </span>
                      <span className="text-gray-700 ml-1">{segment.text}</span>
                    </div>
                  ))
                ) : (
                  <p className="text-xs min-[375px]:text-sm text-gray-500 italic">No transcript available</p>
                )}
              </div>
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

