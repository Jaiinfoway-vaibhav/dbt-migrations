import axios, { AxiosInstance, AxiosRequestConfig, AxiosError } from "axios";
import { API_BASE_URL, WEBSOCKET_HTTP_URL } from "./config/api-urls";

// Create axios instance with default config
export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Request interceptor
apiClient.interceptors.request.use(
  (config) => {
    // Add auth token if available
    // const token = getAuthToken();
    // if (token) {
    //   config.headers.Authorization = `Bearer ${token}`;
    // }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor
apiClient.interceptors.response.use(
  (response) => {
    return response;
  },
  (error: AxiosError) => {
    // Handle common errors
    if (error.response) {
      // Server responded with error status
      switch (error.response.status) {
        case 401:
          // Handle unauthorized
          break;
        case 403:
          // Handle forbidden
          break;
        case 404:
          // Handle not found
          break;
        case 500:
          // Handle server error
          break;
      }
    } else if (error.request) {
      // Request made but no response received
      console.error("Network error:", error.request);
    } else {
      // Something else happened
      console.error("Error:", error.message);
    }
    return Promise.reject(error);
  }
);

// Helper function for file uploads
export const uploadFile = async (
  file: File,
  endpoint: string,
  onUploadProgress?: (progress: number) => void
) => {
  const formData = new FormData();
  formData.append("file", file);

  const config: AxiosRequestConfig = {
    headers: {
      "Content-Type": "multipart/form-data",
    },
    onUploadProgress: (progressEvent) => {
      if (progressEvent.total && onUploadProgress) {
        const progress = Math.round(
          (progressEvent.loaded * 100) / progressEvent.total
        );
        onUploadProgress(progress);
      }
    },
  };

  return apiClient.post(endpoint, formData, config);
};

/**
 * Transcribe audio file using Gemini via OpenRouter
 * @param audioBlob - Audio blob (WAV or WebM format)
 * @returns Transcribed text
 */
export async function transcribeAudio(audioBlob: Blob): Promise<string> {
  const formData = new FormData();
  formData.append("file", audioBlob, "audio.wav");

  const response = await axios.post(
    `${WEBSOCKET_HTTP_URL}/api/transcription/transcribe`,
    formData,
    {
      headers: {
        "Content-Type": "multipart/form-data",
      },
      timeout: 60000, // 60 seconds for transcription
    }
  );

  if (response.data.success && response.data.text) {
    return response.data.text;
  } else {
    const errorMessage = response.data.error || "Transcription failed";
    // Provide user-friendly error messages
    if (errorMessage.includes("Deepgram") || errorMessage.includes("API key")) {
      throw new Error("Transcription service is not configured. Please contact your administrator.");
    }
    throw new Error(errorMessage);
  }
}

/**
 * Helper to get HTTP URL from WebSocket URL
 */
const getHttpUrl = () => {
  return WEBSOCKET_HTTP_URL;
};

/**
 * Database Configuration API
 */
export interface DatabaseConfig {
  db_type: string;
  host: string;
  port: number;
  database: string;
  user: string;
  password: string;
  schema?: string;
  ssl_mode?: string;
  pool_size: number;
  max_overflow: number;
}

export interface DatabaseConfigResponse {
  success: boolean;
  session_id?: string;
  message?: string;
  configured?: boolean;
  config?: DatabaseConfig;
}

/**
 * Get database configuration for a session
 */
export const getDatabaseConfig = async (
  sessionId: string
): Promise<DatabaseConfigResponse> => {
  const httpUrl = getHttpUrl();
  const response = await axios.get(
    `${httpUrl}/api/sessions/${sessionId}/database/config`
  );
  return response.data;
};

/**
 * Save and test database configuration for a session
 */
export const saveDatabaseConfig = async (
  sessionId: string,
  config: DatabaseConfig
): Promise<DatabaseConfigResponse> => {
  const httpUrl = getHttpUrl();
  const response = await axios.post(
    `${httpUrl}/api/sessions/${sessionId}/database/config`,
    config,
    {
      timeout: 30000,
    }
  );
  return response.data;
};

/**
 * Delete database configuration for a session
 */
export const deleteDatabaseConfig = async (
  sessionId: string
): Promise<DatabaseConfigResponse> => {
  const httpUrl = getHttpUrl();
  const response = await axios.delete(
    `${httpUrl}/api/sessions/${sessionId}/database/config`
  );
  return response.data;
};

// Export default instance
export default apiClient;

