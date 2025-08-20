/**
 * Structured logging utility that sends logs to backend API
 * Focuses on user actions and problems, not system operations
 */

// Configuration
const isDebugMode = process.env.REACT_APP_DEBUG === "true";
const isProduction = process.env.NODE_ENV === "production";
const API_BASE_URL =
  process.env.REACT_APP_API_BASE_URL || "http://localhost:8000";
const LOG_ENDPOINT = `${API_BASE_URL}/logs`;
const BATCH_SIZE = 10;
const BATCH_TIMEOUT = 5000; // 5 seconds

// Rate limiting configuration
const RATE_LIMIT_WINDOW = 10000; // 10 seconds
const rateLimitTracker = new Map(); // Track when we last logged similar events

// Log buffer and timer
let logBuffer = [];
let batchTimer = null;

/**
 * Check if we should rate limit this log entry
 * @param {string} key - Rate limit key (combination of level + action)
 * @returns {boolean} - True if should be rate limited
 */
const shouldRateLimit = (key) => {
  const now = Date.now();
  const lastLogged = rateLimitTracker.get(key);

  if (!lastLogged || now - lastLogged > RATE_LIMIT_WINDOW) {
    rateLimitTracker.set(key, now);
    return false; // Don't rate limit
  }

  return true; // Rate limit this log
};

/**
 * Determine if a log should be sent based on our filtering strategy
 * @param {string} level - Log level
 * @param {string} message - Log message
 * @param {Object} context - Log context
 * @returns {boolean} - True if log should be sent
 */
const shouldLog = (level, message, context) => {
  // Always log errors and warnings
  if (level === "error" || level === "warn") {
    return true;
  }

  // In production, only log user actions and problems
  if (isProduction) {
    const userActions = [
      "user_login",
      "user_logout",
      "user_message_sent",
      "file_upload_started",
      "file_upload_completed",
      "conversation_created",
    ];

    // Only log info/debug if it's a user action
    if (
      level === "info" &&
      context.action &&
      userActions.includes(context.action)
    ) {
      return true;
    }

    // Skip all other info/debug logs in production
    return false;
  }

  // In development, allow more logs but still filter out noise
  const skipActions = [
    "api_request",
    "token_refresh",
    "conversation_list_request",
    "conversation_detail_request",
    "api_request_success",
  ];

  if (context.action && skipActions.includes(context.action)) {
    return false;
  }

  // Rate limit repetitive logs
  const rateKey = `${level}_${context.action || message.substring(0, 20)}`;
  if (shouldRateLimit(rateKey)) {
    return false;
  }

  return true;
};

/**
 * Send logs to backend API
 * @param {Array} logs - Array of log entries to send
 */
const sendLogsToBackend = async (logs) => {
  try {
    const response = await fetch(LOG_ENDPOINT, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        source: "frontend",
        logs: logs,
      }),
    });

    if (!response.ok) {
      // Fallback to localStorage if backend is unavailable
      const failedLogs = JSON.parse(
        localStorage.getItem("failed_logs") || "[]"
      );
      failedLogs.push(...logs);
      localStorage.setItem(
        "failed_logs",
        JSON.stringify(failedLogs.slice(-100))
      ); // Keep last 100
    }
  } catch (error) {
    // Fallback to localStorage on network error
    const failedLogs = JSON.parse(localStorage.getItem("failed_logs") || "[]");
    failedLogs.push(...logs);
    localStorage.setItem("failed_logs", JSON.stringify(failedLogs.slice(-100))); // Keep last 100

    if (isDebugMode) {
      console.warn("Failed to send logs to backend, stored locally:", error);
    }
  }
};

/**
 * Flush log buffer to backend
 */
const flushLogs = () => {
  if (logBuffer.length === 0) return;

  const logsToSend = [...logBuffer];
  logBuffer = [];

  if (batchTimer) {
    clearTimeout(batchTimer);
    batchTimer = null;
  }

  sendLogsToBackend(logsToSend);
};

/**
 * Add log to buffer and handle batching
 * @param {Object} logEntry - The structured log entry
 */
const addLogToBuffer = (logEntry) => {
  logBuffer.push(logEntry);

  // Send immediately if buffer is full
  if (logBuffer.length >= BATCH_SIZE) {
    flushLogs();
  } else {
    // Schedule batch send if not already scheduled
    if (!batchTimer) {
      batchTimer = setTimeout(flushLogs, BATCH_TIMEOUT);
    }
  }
};

/**
 * Create structured log entry with consistent format
 * @param {string} level - Log level (error, warn, info, debug)
 * @param {string} message - Log message
 * @param {Object} context - Additional context data
 * @param {...any} args - Additional arguments
 */
const createLogEntry = (level, message, context = {}, ...args) => {
  // Apply filtering strategy - skip logs that are just noise
  if (!shouldLog(level, message, context)) {
    return null; // Skip this log
  }

  const logEntry = {
    level,
    message,
    timestamp: new Date().toISOString(),
    component: "frontend",
    // Reduce context noise - only include essential info
    ...(context.action && { action: context.action }),
    ...(context.error_message && { error_message: context.error_message }),
    ...(context.conversation_id && {
      conversation_id: context.conversation_id,
    }),
    ...(context.file_name && { file_name: context.file_name }),
    ...(context.status && { status: context.status }),
    // Only include user_agent and url for errors or important actions
    ...(level === "error" || context.action?.includes("user_")
      ? {
          user_agent: navigator.userAgent,
          url: window.location.href,
        }
      : {}),
    // Include any additional context that's not noise
    ...Object.fromEntries(
      Object.entries(context).filter(
        ([key, value]) =>
          ![
            "event_type",
            "component",
            "frontend_timestamp",
            "client_timestamp",
          ].includes(key) &&
          value !== undefined &&
          value !== null &&
          value !== ""
      )
    ),
  };

  // Add to buffer for backend sending
  addLogToBuffer(logEntry);

  // Only log to console in debug mode for development
  if (isDebugMode) {
    const emoji = {
      error: "❌",
      warn: "⚠️",
      info: "ℹ️",
      debug: "🔍",
    };
    console.log(
      `${emoji[level] || "📝"} [${level.toUpperCase()}] ${message}`,
      context
    );
  }

  return logEntry;
};

export const logger = {
  error: (message, context = {}, ...args) => {
    return createLogEntry("error", message, context, ...args);
  },

  warn: (message, context = {}, ...args) => {
    return createLogEntry("warn", message, context, ...args);
  },

  info: (message, context = {}, ...args) => {
    return createLogEntry("info", message, context, ...args);
  },

  debug: (message, context = {}, ...args) => {
    return createLogEntry("debug", message, context, ...args);
  },

  // Helper for creating event context
  createEventContext: (eventType, userSession = null, additionalData = {}) => {
    return {
      event_type: eventType,
      user_session: userSession,
      client_timestamp: new Date().toISOString(),
      ...additionalData,
    };
  },

  // Manually flush logs (useful before page unload)
  flush: () => {
    flushLogs();
  },

  // Retry failed logs from localStorage
  retryFailedLogs: async () => {
    try {
      const failedLogs = JSON.parse(
        localStorage.getItem("failed_logs") || "[]"
      );
      if (failedLogs.length > 0) {
        await sendLogsToBackend(failedLogs);
        localStorage.removeItem("failed_logs");
      }
    } catch (error) {
      if (isDebugMode) {
        console.warn("Failed to retry logs:", error);
      }
    }
  },
};

// Auto-flush logs on page unload
window.addEventListener("beforeunload", () => {
  logger.flush();
});

// Retry failed logs on page load
window.addEventListener("load", () => {
  logger.retryFailedLogs();
});
