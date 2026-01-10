"use client";

import { useState, useRef, useCallback, useEffect } from "react";
import axios from "axios";

export interface LiveRecordingState {
  isRecording: boolean;
  duration: number;
  chunkCount: number;
  chunksProcessed: number;
  chunksPending: number;
  liveTranscript: string;
  error: string | null;
  sessionId: string | null;
}

export type AudioSourceType = 'microphone' | 'system' | 'both';

interface UseLiveRecordingOptions {
  chunkDuration?: number; // Duration in seconds for each chunk (default: 10)
  audioSource?: AudioSourceType; // Audio source: 'microphone', 'system', or 'both' (default: 'microphone')
  onTranscriptUpdate?: (transcript: string) => void;
  onError?: (error: string) => void;
  onSessionStart?: (sessionId: string) => void;
  onSessionStop?: () => void;
  userId?: string; // User ID for API requests
}

// Browser detection utility
function detectBrowser(): 'chrome' | 'firefox' | 'safari' | 'edge' | 'unknown' {
  if (typeof window === 'undefined') return 'unknown';
  
  const userAgent = navigator.userAgent.toLowerCase();
  if (userAgent.includes('chrome') && !userAgent.includes('edg')) return 'chrome';
  if (userAgent.includes('firefox')) return 'firefox';
  if (userAgent.includes('safari') && !userAgent.includes('chrome')) return 'safari';
  if (userAgent.includes('edg')) return 'edge';
  return 'unknown';
}

// Check if system audio is supported
function isSystemAudioSupported(): boolean {
  if (typeof navigator === 'undefined' || !navigator.mediaDevices) return false;
  if (!navigator.mediaDevices.getDisplayMedia) return false;
  
  const browser = detectBrowser();
  // Chrome/Edge support systemAudio option
  return browser === 'chrome' || browser === 'edge';
}

export function useLiveRecording(options: UseLiveRecordingOptions = {}) {
  const {
    chunkDuration = 10, // 10 seconds per chunk
    audioSource = 'microphone', // Default to microphone for backward compatibility
    onTranscriptUpdate,
    onError,
    onSessionStart,
    onSessionStop,
    userId,
  } = options;

  const [state, setState] = useState<LiveRecordingState>({
    isRecording: false,
    duration: 0,
    chunkCount: 0,
    chunksProcessed: 0,
    chunksPending: 0,
    liveTranscript: "",
    error: null,
    sessionId: null,
  });

  const audioContextRef = useRef<AudioContext | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const audioBufferRef = useRef<Float32Array[]>([]);
  const timerRef = useRef<NodeJS.Timeout | null>(null);
  const isRecordingRef = useRef<boolean>(false);
  const chunkIndexRef = useRef<number>(0);
  const chunkQueueRef = useRef<Array<{ blob: Blob; index: number }>>([]);
  const isUploadingRef = useRef<boolean>(false);
  const sessionIdRef = useRef<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const bufferSize = 4096;
  const sampleRate = 16000; // Whisper native sample rate
  const samplesPerChunk = sampleRate * chunkDuration;

  // WAV encoding utilities (same as useAudioRecorder)
  const floatTo16BitPCM = useCallback((input: Float32Array): Int16Array => {
    const output = new Int16Array(input.length);
    for (let i = 0; i < input.length; i++) {
      const s = Math.max(-1, Math.min(1, input[i]));
      output[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return output;
  }, []);

  const writeString = useCallback((view: DataView, offset: number, string: string) => {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  }, []);

  const addWAVHeader = useCallback(
    (samples: Int16Array): ArrayBuffer => {
      const buffer = new ArrayBuffer(44 + samples.length * 2);
      const view = new DataView(buffer);

      // RIFF chunk descriptor
      writeString(view, 0, "RIFF");
      view.setUint32(4, 36 + samples.length * 2, true);
      writeString(view, 8, "WAVE");

      // fmt sub-chunk
      writeString(view, 12, "fmt ");
      view.setUint32(16, 16, true); // Subchunk1Size (16 for PCM)
      view.setUint16(20, 1, true); // AudioFormat (1 for PCM)
      view.setUint16(22, 1, true); // NumChannels (1 for Mono)
      view.setUint32(24, sampleRate, true); // SampleRate
      view.setUint32(28, sampleRate * 2, true); // ByteRate
      view.setUint16(32, 2, true); // BlockAlign
      view.setUint16(34, 16, true); // BitsPerSample

      // data sub-chunk
      writeString(view, 36, "data");
      view.setUint32(40, samples.length * 2, true);

      // Write samples
      const sampleBytes = new Int16Array(buffer, 44);
      sampleBytes.set(samples);

      return buffer;
    },
    [sampleRate, writeString]
  );

  const processBuffer = useCallback((): Blob | null => {
    if (audioBufferRef.current.length === 0) {
      return null;
    }

    // Flatten buffer
    const totalLength = audioBufferRef.current.reduce((acc, chunk) => acc + chunk.length, 0);
    const result = new Float32Array(totalLength);
    let offset = 0;
    for (const chunk of audioBufferRef.current) {
      result.set(chunk, offset);
      offset += chunk.length;
    }

    // Clear buffer for next chunk
    audioBufferRef.current = [];

    // Convert to 16-bit PCM
    const pcm16 = floatTo16BitPCM(result);

    // Add WAV header
    const wavBytes = addWAVHeader(pcm16);

    // Create blob
    return new Blob([wavBytes], { type: "audio/wav" });
  }, [floatTo16BitPCM, addWAVHeader]);

  const sendChunk = useCallback(
    async (audioBlob: Blob, index: number) => {
      if (!sessionIdRef.current) return;

      try {
        const formData = new FormData();
        formData.append("audio_chunk", audioBlob, `chunk_${index}.wav`);
        formData.append("chunk_index", index.toString());

        // Convert WebSocket URL to HTTP URL for axios
        let websocketUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "http://localhost:8004";
        if (websocketUrl.startsWith("ws://")) {
          websocketUrl = websocketUrl.replace("ws://", "http://");
        } else if (websocketUrl.startsWith("wss://")) {
          websocketUrl = websocketUrl.replace("wss://", "https://");
        }
        
        const response = await axios.post(
          `${websocketUrl}/api/meetings/${sessionIdRef.current}/chunk`,
          formData,
          {
            headers: {
              "Content-Type": "multipart/form-data",
            },
            timeout: 30000, // 30 seconds timeout
          }
        );

        if (response.data) {
          console.log(`Chunk ${index} processed successfully`);
          setState((prev) => ({
            ...prev,
            chunksProcessed: prev.chunksProcessed + 1,
            chunksPending: Math.max(0, prev.chunksPending - 1),
          }));
        }
      } catch (error) {
        console.error(`Failed to send chunk ${index}:`, error);
        const errorMessage =
          axios.isAxiosError(error) && error.response?.data?.error
            ? error.response.data.error
            : axios.isAxiosError(error)
            ? error.message
            : error instanceof Error
            ? error.message
            : "Failed to send chunk";
        setState((prev) => ({ ...prev, error: errorMessage }));
        onError?.(errorMessage);
      }
    },
    [onError]
  );

  const processQueue = useCallback(async () => {
    if (isUploadingRef.current || chunkQueueRef.current.length === 0) return;

    isUploadingRef.current = true;

    try {
      while (chunkQueueRef.current.length > 0) {
        const item = chunkQueueRef.current.shift();
        if (item) {
          await sendChunk(item.blob, item.index);
        }
      }
    } catch (error) {
      console.error("Queue processing error:", error);
    } finally {
      isUploadingRef.current = false;
      // Check if more items were added while we were processing
      if (chunkQueueRef.current.length > 0) {
        processQueue();
      }
    }
  }, [sendChunk]);

  const connectWebSocket = useCallback((sessionId: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return; // Already connected
    }

    const protocol = process.env.NODE_ENV === "production" ? "wss" : "ws";
    const wsHost = process.env.NEXT_PUBLIC_WEBSOCKET_HOST || "localhost";
    const wsPort = process.env.NEXT_PUBLIC_WEBSOCKET_PORT || "8004";
    const wsUrl = `${protocol}://${wsHost}:${wsPort}/ws/chat/${sessionId}`;

    try {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log(`WebSocket connected for meeting session: ${sessionId}`);
      };

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          
          // Handle transcript updates (during recording and background processing)
          if (message.type === "transcript_update" && message.session_id === sessionId) {
            const transcript = message.content || "";
            console.log(`[useLiveRecording] ✅ Received transcript update: ${transcript.length} chars`);
            console.log(`[useLiveRecording] Transcript preview: ${transcript.substring(0, 100)}...`);
            setState((prev) => {
              const newState = { ...prev, liveTranscript: transcript };
              console.log(`[useLiveRecording] Updated state, transcript length: ${newState.liveTranscript.length}`);
              return newState;
            });
            onTranscriptUpdate?.(transcript);
            console.log(`[useLiveRecording] Called onTranscriptUpdate callback`);
          }
          
          // Handle meeting stopped event
          if (message.type === "system" && message.event === "meeting_stopped") {
            console.log("[useLiveRecording] Meeting stopped event received, background processing started");
            setState((prev) => ({ ...prev, isRecording: false }));
          }
          
          // Handle diarization status updates
          if (message.type === "system" && message.event === "diarization_started") {
            console.log("[useLiveRecording] Diarization started - processing speaker identification");
            setState((prev) => ({ 
              ...prev, 
              liveTranscript: "Processing with speaker identification..." 
            }));
          }
          
          if (message.type === "system" && message.event === "diarization_completed") {
            const speakersCount = message.metadata?.speakers_count || 0;
            console.log(`[useLiveRecording] Diarization completed - ${speakersCount} speakers identified`);
            // Transcript will be updated via transcript_update event
          }
          
          // Handle meeting completed event
          if (message.type === "system" && message.event === "meeting_completed") {
            console.log("[useLiveRecording] Meeting completed event received");
            // Keep WebSocket open for a bit, then disconnect
            setTimeout(() => {
              disconnectWebSocket();
            }, 2000); // Disconnect 2 seconds after completion
          }
        } catch (error) {
          console.error("Error parsing WebSocket message:", error);
        }
      };

      ws.onerror = (error) => {
        console.error("WebSocket error:", error);
      };

      ws.onclose = () => {
        console.log(`WebSocket disconnected for meeting session: ${sessionId}`);
        wsRef.current = null;
      };
    } catch (error) {
      console.error("Failed to create WebSocket connection:", error);
    }
  }, [onTranscriptUpdate]);

  const disconnectWebSocket = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  const startRecording = useCallback(async () => {
    console.log(`[useLiveRecording] 🎬 startRecording() called, userId: ${userId}`);
    try {
      // Reset state
      audioBufferRef.current = [];
      chunkQueueRef.current = [];
      chunkIndexRef.current = 0;
      isUploadingRef.current = false;
      isRecordingRef.current = true;

      console.log(`[useLiveRecording] 📝 State reset complete`);

      setState((prev) => ({
        ...prev,
        isRecording: true,
        duration: 0,
        chunkCount: 0,
        chunksProcessed: 0,
        chunksPending: 0,
        liveTranscript: "",
        error: null,
        sessionId: null,
      }));

      console.log(`[useLiveRecording] 📝 setState called with isRecording: true`);

      // Start recording session on server
      // Convert WebSocket URL to HTTP URL for axios requests
      let websocketUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "http://localhost:8004";

      // If it's a WebSocket URL (ws:// or wss://), convert to HTTP/HTTPS
      if (websocketUrl.startsWith("ws://")) {
        websocketUrl = websocketUrl.replace("ws://", "http://");
      } else if (websocketUrl.startsWith("wss://")) {
        websocketUrl = websocketUrl.replace("wss://", "https://");
      }

      const apiUrl = `${websocketUrl}/api/meetings/start`;

      console.log(`[useLiveRecording] 🎤 Starting meeting session...`);
      console.log(`[useLiveRecording] Original URL: ${process.env.NEXT_PUBLIC_WEBSOCKET_URL || 'not set'}`);
      console.log(`[useLiveRecording] Converted HTTP URL: ${websocketUrl}`);
      console.log(`[useLiveRecording] API URL: ${apiUrl}`);
      console.log(`[useLiveRecording] userId: ${userId}`);
      
      let response;
      try {
        const headers: Record<string, string> = {};
        if (userId) {
          headers["X-User-Id"] = userId;
        }
        
        response = await axios.post(apiUrl, {}, {
          timeout: 10000, // 10 seconds timeout
          headers,
        });
        
        console.log(`[useLiveRecording] ✅ Meeting session response:`, response.data);
        console.log(`[useLiveRecording] Response status: ${response.status}`);
      } catch (apiError) {
        console.error(`[useLiveRecording] ❌ API call failed:`, apiError);
        if (axios.isAxiosError(apiError)) {
          console.error(`[useLiveRecording] Error details:`, {
            message: apiError.message,
            status: apiError.response?.status,
            statusText: apiError.response?.statusText,
            data: apiError.response?.data,
            url: apiError.config?.url,
          });
        }
        throw apiError; // Re-throw to be caught by outer catch
      }

      if (!response || !response.data) {
        throw new Error("No response data from server");
      }

      const sessionId = response.data.session_id || response.data.session?.session_id;
      if (!sessionId) {
        throw new Error("No session ID received from server");
      }

      sessionIdRef.current = sessionId;
      setState((prev) => ({ ...prev, sessionId }));
      console.log(`[useLiveRecording] ✅ Session ID set: ${sessionId}`);
      onSessionStart?.(sessionId);
      console.log(`[useLiveRecording] ✅ onSessionStart callback called`);

      // Connect WebSocket for real-time transcript updates
      connectWebSocket(sessionId);
      console.log(`[useLiveRecording] ✅ WebSocket connection initiated`);

      // Get audio stream based on source type
      let stream: MediaStream;
      const browser = detectBrowser();
      console.log(`[useLiveRecording] 🔍 Browser detected: ${browser}`);
      console.log(`[useLiveRecording] 🔍 Audio source: ${audioSource}`);

      if (audioSource === 'system' || audioSource === 'both') {
        // Try to get system audio
        if (isSystemAudioSupported()) {
          try {
            // Chrome/Edge: Use getDisplayMedia with systemAudio
            // Note: User MUST select "Share system audio" or "Share tab audio" in the browser dialog
            const displayStream = await navigator.mediaDevices.getDisplayMedia({
              video: true, // Some browsers require video to be true to get system audio
              audio: {
                echoCancellation: false, // Disable for system audio
                noiseSuppression: false,
                autoGainControl: false,
                // @ts-ignore - systemAudio is Chrome/Edge specific
                systemAudio: 'include',
              } as MediaTrackConstraints,
            });
            
            // Check if we got audio track
            const audioTracks = displayStream.getAudioTracks();
            console.log(`[useLiveRecording] Display stream audio tracks: ${audioTracks.length}`);
            audioTracks.forEach((track, idx) => {
              console.log(`[useLiveRecording] Audio track ${idx}:`, {
                label: track.label,
                enabled: track.enabled,
                muted: track.muted,
                kind: track.kind,
                settings: track.getSettings(),
              });
            });
            
            if (audioTracks.length > 0) {
              // Remove video tracks if we only want audio
              const videoTracks = displayStream.getVideoTracks();
              videoTracks.forEach(track => {
                track.stop(); // Stop video track
                displayStream.removeTrack(track); // Remove from stream
              });
              
              stream = displayStream;
              console.log('[useLiveRecording] ✅ System audio captured successfully');
            } else {
              throw new Error('No audio track in display stream. Please make sure to check "Share system audio" or "Share tab audio" in the browser dialog.');
            }
          } catch (systemError) {
            console.warn('[useLiveRecording] ⚠️ System audio capture failed, falling back to microphone:', systemError);
            // Fallback to microphone
            if (audioSource === 'system') {
              throw new Error(
                `System audio not available. ${browser === 'firefox' 
                  ? 'Firefox requires an extension for system audio. Please use Chrome/Edge or enable microphone recording.' 
                  : browser === 'safari' 
                  ? 'Safari does not support system audio capture. Please use Chrome/Edge or enable microphone recording.'
                  : 'Please check your browser permissions or use microphone recording.'}`
              );
            }
            // If 'both', continue to microphone capture
            stream = await navigator.mediaDevices.getUserMedia({
              audio: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true,
              },
            });
          }
        } else {
          // Browser doesn't support system audio
          if (audioSource === 'system') {
            throw new Error(
              `System audio is not supported in ${browser === 'firefox' ? 'Firefox' : browser === 'safari' ? 'Safari' : 'this browser'}. ` +
              `Please use Chrome or Edge, or switch to microphone recording.`
            );
          }
          // Fallback to microphone for 'both' mode
          console.warn('[useLiveRecording] ⚠️ System audio not supported, using microphone only');
          stream = await navigator.mediaDevices.getUserMedia({
            audio: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
        }
      } else {
        // Microphone only (default)
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
      }
      
      // If 'both' mode and we only got system audio, also get microphone
      if (audioSource === 'both' && stream) {
        try {
          const micStream = await navigator.mediaDevices.getUserMedia({
            audio: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
          
          // Combine streams by adding microphone tracks to system audio stream
          const micTracks = micStream.getAudioTracks();
          console.log(`[useLiveRecording] Adding ${micTracks.length} microphone track(s) to system audio stream`);
          micTracks.forEach(track => {
            // Clone track to add to the combined stream
            const clonedTrack = track.clone();
            stream.addTrack(clonedTrack);
            console.log(`[useLiveRecording] Added microphone track: ${track.label}`);
          });
          
          // Stop the original mic stream (we're using cloned tracks)
          micStream.getTracks().forEach(track => track.stop());
          
          console.log(`[useLiveRecording] ✅ Combined system audio + microphone. Total audio tracks: ${stream.getAudioTracks().length}`);
        } catch (micError) {
          console.warn('[useLiveRecording] ⚠️ Could not add microphone, using system audio only:', micError);
        }
      }
      
      // Log final stream configuration
      if (stream) {
        const finalAudioTracks = stream.getAudioTracks();
        console.log(`[useLiveRecording] 📊 Final stream configuration:`, {
          audioTracks: finalAudioTracks.length,
          trackLabels: finalAudioTracks.map(t => t.label),
          audioSource,
        });
      } else {
        console.error(`[useLiveRecording] ❌ No stream obtained!`);
        throw new Error("Failed to obtain audio stream");
      }

      console.log(`[useLiveRecording] ✅ Audio stream obtained, setting up audio processing...`);

      mediaStreamRef.current = stream;

      // Initialize AudioContext
      const AudioContextClass =
        window.AudioContext ||
        (window as typeof window & { webkitAudioContext: typeof AudioContext })
          .webkitAudioContext;
      const audioContext = new AudioContextClass({
        sampleRate: sampleRate,
      });
      audioContextRef.current = audioContext;

      const source = audioContext.createMediaStreamSource(stream);

      // Use ScriptProcessor for wide compatibility
      const processor = audioContext.createScriptProcessor(bufferSize, 1, 1);
      processorRef.current = processor;

      source.connect(processor);
      processor.connect(audioContext.destination);

      processor.onaudioprocess = (e) => {
        // Strictly check if we are still recording
        if (!isRecordingRef.current || !sessionIdRef.current) return;

        const inputData = e.inputBuffer.getChannelData(0);
        // Clone data to avoid reference issues
        const pcmData = new Float32Array(inputData);
        audioBufferRef.current.push(pcmData);

        // Check if we have enough data for a chunk
        const currentLength = audioBufferRef.current.reduce(
          (acc, chunk) => acc + chunk.length,
          0
        );
        if (currentLength >= samplesPerChunk) {
          const blob = processBuffer();
          if (blob) {
            const index = chunkIndexRef.current;
            chunkQueueRef.current.push({ blob, index });
            chunkIndexRef.current++;
            setState((prev) => ({
              ...prev,
              chunkCount: prev.chunkCount + 1,
              chunksPending: prev.chunksPending + 1,
            }));
            processQueue();
          }
        }
      };

      // Start timer for duration
      timerRef.current = setInterval(() => {
        setState((prev) => ({ ...prev, duration: prev.duration + 1 }));
      }, 1000);

      console.log(`[useLiveRecording] 🎉 Recording setup complete! Now capturing audio...`);
    } catch (error) {
      console.error("[useLiveRecording] ❌ Error in startRecording:", error);
      console.error("[useLiveRecording] Error stack:", error instanceof Error ? error.stack : 'No stack trace');
      const errorMessage =
        axios.isAxiosError(error) && error.response?.data?.error
          ? error.response.data.error
          : axios.isAxiosError(error)
          ? error.message
          : error instanceof Error
          ? error.message
          : "Failed to start recording";
      
      // More specific error messages
      let userFriendlyMessage = errorMessage;
      if (errorMessage.includes("getUserMedia")) {
        userFriendlyMessage = "Microphone access denied. Please allow microphone permissions in your browser settings.";
      } else if (errorMessage.includes("Network") || errorMessage.includes("ECONNREFUSED")) {
        userFriendlyMessage = "Cannot connect to server. Make sure the WebSocket service is running on port 8004.";
      } else if (errorMessage.includes("timeout")) {
        userFriendlyMessage = "Request timed out. The server may be busy. Please try again.";
      }
      
      isRecordingRef.current = false;
      setState((prev) => ({ ...prev, error: userFriendlyMessage, isRecording: false }));
      onError?.(userFriendlyMessage);
    }
  }, [sampleRate, bufferSize, samplesPerChunk, processBuffer, processQueue, connectWebSocket, onError, onSessionStart, userId, audioSource]);

  const stopRecording = useCallback(async () => {
    if (!isRecordingRef.current) return;

    try {
      // Stop accepting new data immediately
      isRecordingRef.current = false;

      // Stop timer
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }

      // Keep WebSocket open for background processing updates
      // Don't disconnect here - we need to receive transcript updates during processing

      // Stop capturing audio hardware
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
      }

      // Disconnect audio processing nodes
      if (processorRef.current) {
        processorRef.current.disconnect();
        processorRef.current = null;
      }

      if (audioContextRef.current) {
        await audioContextRef.current.close();
        audioContextRef.current = null;
      }

      // Process whatever is left in the buffer (final chunk)
      if (audioBufferRef.current.length > 0) {
        console.log("Processing final buffer...");
        const blob = processBuffer();
        if (blob) {
          const index = chunkIndexRef.current;
          chunkQueueRef.current.push({ blob, index });
          chunkIndexRef.current++;
          setState((prev) => ({
            ...prev,
            chunkCount: prev.chunkCount + 1,
            chunksPending: prev.chunksPending + 1,
          }));
          await processQueue();
        }
      }

      // Wait for queue to drain
      console.log("Waiting for uploads to complete...");
      while (chunkQueueRef.current.length > 0 || isUploadingRef.current) {
        await new Promise((resolve) => setTimeout(resolve, 500));
      }

      // Finally, tell backend to stop the session
      if (sessionIdRef.current) {
        console.log("Stopping session on server...");
        // Convert WebSocket URL to HTTP URL for axios
        let websocketUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "http://localhost:8004";
        if (websocketUrl.startsWith("ws://")) {
          websocketUrl = websocketUrl.replace("ws://", "http://");
        } else if (websocketUrl.startsWith("wss://")) {
          websocketUrl = websocketUrl.replace("wss://", "https://");
        }
        
        const response = await axios.post(
          `${websocketUrl}/api/meetings/${sessionIdRef.current}/stop`,
          {},
          {
            timeout: 30000, // 30 seconds timeout for final processing
          }
        );

        if (response.data) {
          console.log("[useLiveRecording] Session stopped, background processing started");
          // Update state to show processing
          setState((prev) => ({ 
            ...prev, 
            isRecording: false,
            // Keep WebSocket connected for background updates
          }));
          // Final transcript will be received via WebSocket during background processing
          onSessionStop?.();
        } else {
          throw new Error("Failed to stop recording session");
        }
      }

      // Don't set isRecording to false here - it's already set above
      // WebSocket stays connected to receive background processing updates
    } catch (error) {
      const errorMessage =
        axios.isAxiosError(error) && error.response?.data?.error
          ? error.response.data.error
          : axios.isAxiosError(error)
          ? error.message
          : error instanceof Error
          ? error.message
          : "Failed to stop recording";
      setState((prev) => ({ ...prev, error: errorMessage }));
      onError?.(errorMessage);
    }
  }, [processBuffer, processQueue, disconnectWebSocket, onError, onSessionStop]);

  const cancelRecording = useCallback(() => {
    // Stop recording immediately
    isRecordingRef.current = false;

    // Stop timer
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    // Disconnect WebSocket
    disconnectWebSocket();

    // Stop capturing audio hardware
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }

    // Disconnect audio processing nodes
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current = null;
    }

    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }

    // Reset state
    audioBufferRef.current = [];
    chunkQueueRef.current = [];
    chunkIndexRef.current = 0;
    isUploadingRef.current = false;
    sessionIdRef.current = null;

    setState({
      isRecording: false,
      duration: 0,
      chunkCount: 0,
      chunksProcessed: 0,
      chunksPending: 0,
      liveTranscript: "",
      error: null,
      sessionId: null,
    });
  }, [disconnectWebSocket]);

  const formatDuration = useCallback((seconds: number) => {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = seconds % 60;

    if (hours > 0) {
      return `${hours}:${minutes.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
    }
    return `${minutes}:${secs.toString().padStart(2, "0")}`;
  }, []);

  // Cleanup on unmount - but DON'T stop recording if it's active
  // Recording should only stop when user explicitly clicks "Stop Recording"
  useEffect(() => {
    return () => {
      // Only cleanup if NOT actively recording
      // This allows the modal to close while recording continues
      if (!isRecordingRef.current) {
        if (timerRef.current) {
          clearInterval(timerRef.current);
        }
        if (wsRef.current) {
          wsRef.current.close();
        }
        if (mediaStreamRef.current) {
          mediaStreamRef.current.getTracks().forEach((track) => track.stop());
        }
        if (processorRef.current) {
          processorRef.current.disconnect();
        }
        if (audioContextRef.current) {
          audioContextRef.current.close();
        }
      } else {
        // If recording is active, just close WebSocket for transcript updates
        // but keep media stream and audio context running
        if (wsRef.current) {
          wsRef.current.close();
        }
        // Don't stop media stream or audio context - recording continues!
        console.log("[useLiveRecording] Component unmounted but recording continues in background");
      }
    };
  }, [disconnectWebSocket]);

  return {
    ...state,
    startRecording,
    stopRecording,
    cancelRecording,
    formatDuration,
  };
}

