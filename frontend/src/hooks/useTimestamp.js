/**
 * React hooks for timestamp management
 */
import { useState, useEffect, useRef } from "react";

/**
 * Hook for auto-updating timestamps
 * @param {Array} items - Array of items with timestamp properties
 * @param {string} timestampKey - Property name containing timestamp
 * @param {number} updateInterval - Update interval in milliseconds (default: 60000 = 1 minute)
 * @returns {number} Update counter to trigger re-renders
 */
export const useTimestampUpdates = (
  items = [],
  timestampKey = "timestamp",
  updateInterval = 60000
) => {
  const [updateCounter, setUpdateCounter] = useState(0);
  const intervalRef = useRef();

  useEffect(() => {
    // Only start updates if we have items with timestamps
    if (!items || items.length === 0) {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
      return;
    }

    // Clear existing interval
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
    }

    // Set up new interval
    intervalRef.current = setInterval(() => {
      setUpdateCounter((prev) => prev + 1);
    }, updateInterval);

    // Cleanup on unmount or dependency change
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [items.length, timestampKey, updateInterval]);

  return updateCounter;
};
