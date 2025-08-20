/**
 * Enhanced timestamp formatting utility
 * Supports both relative and absolute time formatting with real-time updates
 */

import { logger } from "./logger";

// Helper function to get relative time
const getRelativeTime = (date, now = new Date()) => {
  const diffMs = now - date;
  const diffSeconds = Math.floor(diffMs / 1000);
  const diffMinutes = Math.floor(diffMs / (1000 * 60));
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  const diffWeeks = Math.floor(diffDays / 7);
  const diffMonths = Math.floor(diffDays / 30);
  const diffYears = Math.floor(diffDays / 365);

  // Handle future dates (edge case)
  if (diffMs < 0) {
    return "Just now";
  }

  // Granular relative time formatting
  if (diffSeconds < 10) {
    return "Just now";
  }
  if (diffSeconds < 60) {
    return `${diffSeconds}s ago`;
  }
  if (diffMinutes < 60) {
    return `${diffMinutes}m ago`;
  }
  if (diffHours < 24) {
    return `${diffHours}h ago`;
  }
  if (diffDays < 7) {
    return `${diffDays}d ago`;
  }
  if (diffWeeks < 4) {
    return `${diffWeeks}w ago`;
  }
  if (diffMonths < 12) {
    return `${diffMonths}mo ago`;
  }

  return `${diffYears}yr ago`;
};

// Helper function to get smart absolute time
const getSmartAbsoluteTime = (date, now = new Date()) => {
  const isToday = date.toDateString() === now.toDateString();
  const yesterday = new Date(now);
  yesterday.setDate(yesterday.getDate() - 1);
  const isYesterday = date.toDateString() === yesterday.toDateString();

  const timeString = date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });

  if (isToday) {
    return `Today at ${timeString}`;
  } else if (isYesterday) {
    return `Yesterday at ${timeString}`;
  } else {
    // For older dates, show date + time
    const dateString = date.toLocaleDateString([], {
      month: "short",
      day: "numeric",
      year: date.getFullYear() !== now.getFullYear() ? "numeric" : undefined,
    });
    return `${dateString} at ${timeString}`;
  }
};

/**
 * Main timestamp formatting function
 * @param {string|Date} timestamp - UTC timestamp or Date object
 * @param {Object} options - Formatting options
 * @param {string} options.format - 'relative', 'absolute', 'smart', 'time-only'
 * @param {boolean} options.includeTooltip - Whether to include tooltip data
 * @returns {Object|string} Formatted timestamp or object with display and tooltip
 */
export const formatTimestamp = (timestamp, options = {}) => {
  if (!timestamp)
    return options.includeTooltip ? { display: "", tooltip: "" } : "";

  const { format = "relative", includeTooltip = false } = options;

  // Handle both string timestamps and Date objects
  let date;
  if (timestamp instanceof Date) {
    date = timestamp;
  } else {
    // Backend now sends proper UTC timestamps with 'Z' suffix
    // Just parse normally - JavaScript will handle UTC to local conversion
    date = new Date(timestamp);
  }
  if (isNaN(date)) {
    logger.debug("Invalid date detected", {
      action: "format_timestamp",
      timestamp: timestamp,
      component: "messageUtils",
    });
    return options.includeTooltip ? { display: "", tooltip: "" } : "";
  }
  const now = new Date();

  let displayText = "";
  let tooltipText = "";

  switch (format) {
    case "relative":
      displayText = getRelativeTime(date, now);
      tooltipText = getSmartAbsoluteTime(date, now);
      break;

    case "absolute":
      displayText = getSmartAbsoluteTime(date, now);
      tooltipText = `${date.toLocaleDateString()} ${date.toLocaleTimeString()}`;
      break;

    case "smart":
      // Show relative for recent, absolute for older
      const diffHours = Math.floor((now - date) / (1000 * 60 * 60));
      if (diffHours < 24) {
        displayText = getRelativeTime(date, now);
        tooltipText = getSmartAbsoluteTime(date, now);
      } else {
        displayText = getSmartAbsoluteTime(date, now);
        tooltipText = `${date.toLocaleDateString()} ${date.toLocaleTimeString()}`;
      }
      break;

    case "time-only":
    default:
      displayText = date.toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
      tooltipText = getSmartAbsoluteTime(date, now);
      break;
  }

  const result = includeTooltip
    ? { display: displayText, tooltip: tooltipText }
    : displayText;
  return result;
};

export const scrollToBottom = (ref) => {
  if (ref?.current) {
    ref.current.scrollIntoView({ behavior: "smooth" });
  }
};
