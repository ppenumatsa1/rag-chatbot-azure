import axios from "axios";
import authService from "./authService";
import { logger } from "../utils/logger";

// API base URL - use environment variable or fallback to localhost
const API_BASE_URL =
  process.env.REACT_APP_API_BASE_URL || "http://localhost:8000";

// Create axios instance with default config
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 30000, // 30 seconds timeout
});

// Helper function to determine frontend event type based on API call
const getFrontendEventType = (config) => {
  const { method, url } = config;
  if (
    method === "GET" &&
    url.includes("/conversations") &&
    !url.includes("/messages")
  ) {
    return url.includes("?")
      ? "conversation_list_request"
      : "conversation_detail_request";
  }
  if (
    method === "POST" &&
    url.includes("/conversations") &&
    !url.includes("/messages")
  ) {
    return "conversation_create_request";
  }
  if (method === "POST" && url.includes("/stream")) {
    return "chat_message_request";
  }
  if (method === "POST" && url.includes("/upload")) {
    return "file_upload_request";
  }
  if (method === "GET" && url.includes("/files")) {
    return "file_list_request";
  }
  return "api_request";
};

// Helper function to get current component context
const getComponentContext = () => {
  // Try to determine component from URL path
  const path = window.location.pathname;
  if (path === "/" || path === "") return "chat_interface";
  if (path.includes("/conversation")) return "conversation_view";
  if (path.includes("/files")) return "file_management";
  return "unknown_component";
};

// Helper function to get or create session ID
const getSessionId = () => {
  let sessionId = sessionStorage.getItem("frontend_session_id");
  if (!sessionId) {
    sessionId = `session_${Date.now()}_${Math.random()
      .toString(36)
      .substr(2, 9)}`;
    sessionStorage.setItem("frontend_session_id", sessionId);
  }
  return sessionId;
};

// Request interceptor for authentication and logging
apiClient.interceptors.request.use(
  async (config) => {
    // Add frontend context headers for backend correlation
    const frontendContext = {
      event_type: getFrontendEventType(config),
      component: getComponentContext(),
      user_agent: navigator.userAgent,
      timestamp: new Date().toISOString(),
      session_id: getSessionId(),
      url: window.location.href,
    };

    config.headers["X-Frontend-Event"] = JSON.stringify(frontendContext);

    // Only log important API requests (user actions, not system operations)
    const importantEvents = [
      "stream_message",
      "stream_conversation",
      "file_upload",
      "conversation_create",
      "conversation_delete",
    ];

    if (importantEvents.includes(frontendContext.event_type)) {
      logger.info("User Action Started", {
        action: frontendContext.event_type,
        url: config.url,
      });
    }

    try {
      // Get access token from auth service
      const token = await authService.getAccessToken();
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    } catch (error) {
      logger.error("Failed to get access token for API request", {
        error: error.message,
        url: config.url,
        event_type: "api_auth_error",
      });

      // Check if it's an authentication expiry error
      if (
        error.name === "AuthenticationExpiredError" &&
        error.requiresInteraction
      ) {
        // Create a custom error that the UI can handle
        const authError = new Error("Authentication session expired");
        authError.name = "AuthenticationExpiredError";
        authError.requiresInteraction = true;
        return Promise.reject(authError);
      }

      // For other errors, continue with request without token
      // The backend will handle the lack of authentication
    }

    return config;
  },
  (error) => {
    logger.error("API Request Configuration Error", {
      error: error.message,
      event_type: "api_config_error",
    });
    return Promise.reject(error);
  }
);

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response) => {
    // Extract frontend context from request headers for logging
    const frontendEventHeader = response.config.headers["X-Frontend-Event"];
    let frontendContext = {};
    if (frontendEventHeader) {
      try {
        frontendContext = JSON.parse(frontendEventHeader);
      } catch (e) {
        // Ignore parsing errors
      }
    }

    // Don't log successful API responses - they create noise
    // Only errors are logged below in the error handler
    return response.data;
  },
  (error) => {
    // Extract frontend context from request headers for error logging
    const frontendEventHeader = error.config?.headers?.["X-Frontend-Event"];
    let frontendContext = {};
    if (frontendEventHeader) {
      try {
        frontendContext = JSON.parse(frontendEventHeader);
      } catch (e) {
        // Ignore parsing errors
      }
    }

    // Log API error with structured logging
    logger.error("API Response Error", {
      method: error.config?.method?.toUpperCase(),
      url: error.config?.url,
      status: error.response?.status,
      error: error.message,
      response_data: error.response?.data,
      event_type: frontendContext.event_type || "api_request_error",
      component: frontendContext.component,
    });

    if (error.response?.status === 401) {
      logger.warn("Unauthorized API response - token may be expired", {
        url: error.config?.url,
        event_type: "api_auth_expired",
      });
      // Token might be expired, auth service will handle token refresh automatically
      // on the next request via getAccessToken()
    }

    if (error.response) {
      // Server responded with error status
      const errorMessage =
        error.response.data?.message ||
        error.response.data?.detail ||
        "An error occurred";
      throw new Error(errorMessage);
    } else if (error.request) {
      // Request was made but no response received
      throw new Error("Network error - please check your connection");
    } else {
      // Something else happened
      throw new Error(error.message || "An unexpected error occurred");
    }
  }
);

const apiService = {
  // Create a new conversation
  async createConversation(content, modelPreference = "gpt-4o-mini") {
    try {
      const response = await apiClient.post("/chat/conversations", {
        content: content,
        model_preference: modelPreference,
      });
      return response;
    } catch (error) {
      console.error("Failed to create conversation:", error);
      throw error;
    }
  },

  // Get a specific conversation
  async getConversation(conversationId) {
    try {
      const response = await apiClient.get(
        `/chat/conversations/${conversationId}`
      );
      return response;
    } catch (error) {
      console.error("Failed to get conversation:", error);
      throw error;
    }
  },

  // Get list of conversations
  async getConversations(status = null, limit = 10) {
    try {
      const params = { limit };
      if (status) {
        params.status = status;
      }
      const response = await apiClient.get("/chat/conversations", { params });
      return response;
    } catch (error) {
      console.error("Failed to get conversations:", error);
      throw error;
    }
  },

  // Add message to existing conversation
  async addMessage(conversationId, content, modelPreference = "gpt-4o-mini") {
    try {
      const response = await apiClient.post(
        `/chat/conversations/${conversationId}/messages`,
        {
          content: content,
          model_preference: modelPreference,
        }
      );
      return response;
    } catch (error) {
      console.error("Failed to add message:", error);
      throw error;
    }
  },

  // Delete conversation
  async deleteConversation(conversationId) {
    try {
      await apiClient.delete(`/chat/conversations/${conversationId}`);
      return { status: "success" };
    } catch (error) {
      console.error("Failed to delete conversation:", error);
      throw error;
    }
  }, // Get authenticated user profile
  async getUserProfile() {
    try {
      logger.info("Fetching user profile", { action: "get_user_profile" });
      const response = await apiClient.get("/chat/user/profile");
      logger.info("User profile fetched successfully", {
        action: "get_user_profile",
        status: "success",
        user_id: response.user_id,
      });
      return response;
    } catch (error) {
      logger.error("Failed to get user profile", {
        action: "get_user_profile",
        status: "error",
        error_message: error.message,
      });
      throw error;
    }
  }, // Stream assistant response via SSE
  async streamMessage(
    conversationId,
    content,
    modelPreference = "gpt-4o-mini",
    fileIds = []
  ) {
    const params = { conversationId, content, modelPreference, fileIds };

    try {
      // Log the request
      logChatAction("stream_message", params, "started");

      // Get access token for the fetch request
      const token = await authService.getAccessToken();
      const headers = { "Content-Type": "application/json" };
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }

      const url = `${API_BASE_URL}/chat/conversations/${conversationId}/messages/stream`;
      const response = await fetch(url, {
        method: "POST",
        headers,
        body: JSON.stringify({
          content,
          model_preference: modelPreference,
          file_ids: fileIds,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        throw new Error(error || "Failed to start SSE stream");
      }

      // Log success
      logChatAction("stream_message", params, "success");
      return response;
    } catch (error) {
      logChatAction("stream_message", params, "error", error);
      throw error;
    }
  },
  // Stream assistant response via SSE for new conversation
  async streamConversation(
    content,
    modelPreference = "gpt-4o-mini",
    fileIds = []
  ) {
    const params = { content, modelPreference, fileIds };

    try {
      // Log the request
      logChatAction("stream_conversation", params, "started");

      // Get access token for the fetch request
      const token = await authService.getAccessToken();
      const headers = { "Content-Type": "application/json" };
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }

      const url = `${API_BASE_URL}/chat/conversations/stream`;
      const response = await fetch(url, {
        method: "POST",
        headers,
        body: JSON.stringify({
          content,
          model_preference: modelPreference,
          file_ids: fileIds,
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        throw new Error(
          error || "Failed to start SSE stream for new conversation"
        );
      }

      // Log success
      logChatAction("stream_conversation", params, "success");
      return response;
    } catch (error) {
      logChatAction("stream_conversation", params, "error", error);
      throw error;
    }
  },
  // Upload a single file
  async uploadSingleFile(file) {
    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await apiClient.post("/files/upload", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      return response;
    } catch (error) {
      console.error("Failed to upload file:", error);
      throw error;
    }
  },

  // Deprecated - use uploadFilesSequentially instead
  async uploadFiles(files, onProgress = null) {
    console.warn(
      "uploadFiles is deprecated. Please use uploadFilesSequentially instead."
    );
    return this.uploadFilesSequentially(files, onProgress);
  },

  // Upload files sequentially
  async uploadFilesSequentially(files, onProgress) {
    const results = {
      successful: [],
      failed: [],
    };

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      try {
        // Notify progress
        if (onProgress) {
          onProgress({
            fileName: file.name,
            fileIndex: i,
            progress: 0,
            status: "uploading",
          });
        }

        const response = await this.uploadSingleFile(file);

        results.successful.push({
          file: file,
          fileId: response.file_id,
          metadata: response,
        });

        // Notify progress
        if (onProgress) {
          onProgress({
            fileName: file.name,
            fileIndex: i,
            progress: 100,
            status: "success",
          });
        }
      } catch (error) {
        console.error(`Failed to upload ${file.name}:`, error);
        results.failed.push({
          file: file,
          error: error.message || "Upload failed",
        });

        // Notify progress
        if (onProgress) {
          onProgress({
            fileName: file.name,
            fileIndex: i,
            progress: 0,
            status: "failed",
            error: error.message,
          });
        }
      }
    }

    if (results.successful.length === 0 && results.failed.length > 0) {
      throw new Error("All file uploads failed");
    }

    return {
      ...results,
      summary: {
        total: files.length,
        successful: results.successful.length,
        failed: results.failed.length,
        status:
          results.failed.length === 0
            ? "success"
            : results.successful.length === 0
            ? "failure"
            : "partial_success",
      },
    };
  },
  /**
   * Upload files with streaming progress updates via SSE
   * @param {File[]} files - Array of files to upload
   * @param {Function} onProgress - Callback function for progress updates
   * @returns {Promise<void>}
   */ async uploadFilesWithProgress(files, options = {}) {
    const { onProgress, signal } = options;
    const formData = new FormData();
    files.forEach((file) => {
      formData.append("files", file);
    });

    try {
      // Get access token from auth service for manual fetch
      const token = await authService.getAccessToken();

      const response = await fetch(`${API_BASE_URL}/files/upload/stream`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
        signal: signal,
      });
      if (!response.ok) {
        throw new Error(`Upload failed: ${response.statusText}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      const uploadedFiles = [];
      const progressArray = files.map((file, index) => ({
        fileName: file.name,
        file: file.name,
        stage: "pending",
        progress: 0,
        percentage: 0,
      }));

      // Call initial progress
      if (onProgress) {
        onProgress([...progressArray]);
      }

      try {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop(); // Keep incomplete line in buffer

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const data = line.substring(6).trim();
              if (!data) continue;

              try {
                const event = JSON.parse(data);
                switch (event.type) {
                  case "upload_started":
                    // Initialize progress tracking
                    break;

                  case "file_stage":
                    if (progressArray[event.data.file_index]) {
                      progressArray[event.data.file_index] = {
                        ...progressArray[event.data.file_index],
                        stage: event.data.stage,
                        fileName: event.data.filename,
                      };
                    }
                    break;

                  case "file_progress":
                    if (progressArray[event.data.file_index]) {
                      progressArray[event.data.file_index] = {
                        ...progressArray[event.data.file_index],
                        stage: event.data.stage || "uploading",
                        progress: event.data.progress,
                        percentage: event.data.progress,
                        fileName: event.data.filename,
                      };
                    }
                    break;

                  case "file_complete":
                    if (progressArray[event.data.file_index]) {
                      progressArray[event.data.file_index] = {
                        ...progressArray[event.data.file_index],
                        stage: "completed",
                        progress: 100,
                        percentage: 100,
                        complete: true,
                        fileName: event.data.filename,
                      };
                      uploadedFiles.push({
                        id: event.data.file_id,
                        name:
                          event.data.filename ||
                          files[event.data.file_index].name,
                      });
                    }
                    break;

                  case "file_error":
                    if (progressArray[event.data.file_index]) {
                      progressArray[event.data.file_index] = {
                        ...progressArray[event.data.file_index],
                        stage: "error",
                        error: event.data.error,
                        complete: true,
                        fileName: event.data.filename,
                      };
                    }
                    break;

                  case "upload_complete":
                    // All files uploaded successfully - mark any remaining as completed
                    progressArray.forEach((progress, index) => {
                      if (
                        progress.stage !== "completed" &&
                        progress.stage !== "error"
                      ) {
                        progress.stage = "completed";
                        progress.progress = 100;
                        progress.percentage = 100;
                        progress.complete = true;
                      }
                    });
                    break;

                  case "error":
                    throw new Error(event.data.error || "Upload failed");

                  default:
                    // Unknown event type - log for debugging but don't break
                    logger.debug("Unknown upload event type", {
                      event_type: event.type,
                      event_data: event.data,
                    });
                    break;
                }

                // Call progress callback if provided
                if (onProgress) {
                  onProgress([...progressArray]);
                }
              } catch (parseError) {
                console.warn("Failed to parse SSE event:", data);
              }
            }
          }
        }
      } finally {
        reader.releaseLock();
      } // Fallback for non-SSE uploads - simulate stages for better UX
      if (uploadedFiles.length === 0 && progressArray.length > 0) {
        // If SSE didn't work, fall back to regular upload with simulated stages
        return this.uploadFilesWithSimulatedStages(files, options);
      }

      return { files: uploadedFiles };
    } catch (error) {
      console.error("Upload with progress failed:", error);
      throw error;
    }
  },

  /**
   * Fallback upload method with simulated stages for better UX
   */
  async uploadFilesWithSimulatedStages(files, options = {}) {
    const { onProgress, signal } = options;
    const uploadedFiles = [];
    const progressArray = files.map((file, index) => ({
      fileName: file.name,
      file: file.name,
      stage: "pending",
      progress: 0,
      percentage: 0,
    }));

    // Helper to update progress
    const updateProgress = (fileIndex, stage, percentage) => {
      if (progressArray[fileIndex]) {
        progressArray[fileIndex] = {
          ...progressArray[fileIndex],
          stage,
          progress: percentage,
          percentage,
        };
        if (onProgress) {
          onProgress([...progressArray]);
        }
      }
    };

    // Helper to delay execution
    const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

    try {
      for (let i = 0; i < files.length; i++) {
        if (signal?.aborted) {
          throw new Error("Upload cancelled");
        }

        const file = files[i];

        // Stage 1: Start uploading
        updateProgress(i, "uploading", 0);
        await delay(100);

        // Stage 2: Upload progress simulation
        for (let progress = 10; progress <= 40; progress += 10) {
          if (signal?.aborted) throw new Error("Upload cancelled");
          updateProgress(i, "uploading", progress);
          await delay(150);
        }

        // Upload the actual file
        try {
          const response = await this.uploadSingleFile(file);

          // Stage 3: Processing
          updateProgress(i, "processing", 60);
          await delay(300);

          // Stage 4: Indexing (can be skipped for small files)
          if (file.size > 100 * 1024) {
            // Only show indexing for files > 100KB
            updateProgress(i, "indexing", 80);
            await delay(200);
          }

          // Stage 5: Completed
          updateProgress(i, "completed", 100);

          uploadedFiles.push({
            id: response.file_id,
            name: file.name,
          });
        } catch (error) {
          updateProgress(i, "error", 0);
          progressArray[i].error = error.message;
          console.error(`Failed to upload ${file.name}:`, error);
        }

        await delay(100);
      }
    } catch (error) {
      if (error.message !== "Upload cancelled") {
        console.error("Upload process failed:", error);
        throw error;
      }
    }

    return { files: uploadedFiles };
  },
};

export default apiService;

/**
 * DRY helper function for logging chat API calls
 * @param {string} action - The action being performed (stream_message, stream_conversation)
 * @param {Object} params - Request parameters
 * @param {string} status - success or error
 * @param {Error} error - Error object if status is error
 */
const logChatAction = (action, params, status, error = null) => {
  const { content, modelPreference, fileIds, conversationId } = params;

  const context = {
    action,
    conversation_id: conversationId || "new",
    model_preference: modelPreference,
    message_length: content?.length || 0,
    has_files: Boolean(fileIds?.length),
    file_count: fileIds?.length || 0,
    status,
  };

  if (error) {
    context.error_message = error.message;
    logger.error(`Chat action failed: ${action}`, context);
  } else {
    logger.info(`Chat action: ${action}`, context);
  }
};
